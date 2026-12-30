"""Compare sources, tokens, syntax trees, diagnostics, projects, resolution, checking, lowering, optimization, C ABI plans, placement and emission from the repository root on Linux x86-64."""
import argparse
from contextlib import contextmanager
import hashlib
import py_compile
from pathlib import Path
import re
import resource
import subprocess
import sys

import expression_cases
import instance_cases
import flow_cases
import scalar_cases
import lowering_cases
import liveness_cases
import layout_cases
import transport_cases
import specialization_cases
import inlining_cases
import slot_cases
import bit_cases
import motion_cases
import vector_cases
import aggregate_cases
import pipeline_cases
import abi_cases
import target_abi_cases
import placement_cases
import allocation_cases
import rv_cases
import static_cases
import routine_cases
import debug_cases
import emission_cases
import proof_cases
import local_cases
import local_reference
import type_cases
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


def modules():
    # Keep whole files, including declarations following a damaged body.
    cases = [
        b"import core/io\r\npublic run: () -> none = end run\r\nready: atom",
        b"f: () -> none = end\ng: () -> none = end\nx := 1",
        b"public extern(c) cb: (v: i32) -> (r: i32) = v end cb",
        b'link(symbol: "f") public f: () -> none = end f',
        b"extern(interrupt) tick: () -> none = end tick",
        b"callback: () -> none = util.run\nrun: () -> none = callback() end run",
        b"f: () -> none = local: () -> none = other\nlocal() end f",
        b"f: () -> none =\n  g: () -> none = end g\nend f\nok: atom",
        b"f: () -> none = use(() -> none = inner() end, last) end f",
        b"x := () -> (v: i32) ! bad = if a then fail bad else 2 end if end",
        b"x := () -> none = use(() -> none = a() end) end",
        b"f: () -> none =\n  mut a, b: i32 = make()\n  x, y: t = zeroed\nend f",
        b"f: () -> none = (a: (x, y: z), _, b: _) := pair() end f",
        b"f: () -> none = defer close() undo drop() try act() end f",
        b"f: () -> none = unchecked begin inc p.val dec a[i] end unchecked end f",
        b"f: () -> none = public public x := 1\nreturn 2\nend f",
        b"f: () -> (n: i32) = return 1 end f",
        b"f: () -> (n: i32) = f() + 1 end f",
        b"f: () -> (n: i32) = x := a()\nif x then 1 elsif y then 2 else 3 end if end f",
        b"f: () -> (n: i32) = if x then return end if\n3 end f",
        b"f: () -> (n: i32) = if x := next() then x else 1 end if end f",
        b"f: () -> none = while mut x := next() do x += 2 end while end f",
        b"f: () -> none = for elem, i in items do use(elem, i) end for end f",
        b"f: () -> none = for i in 0..5 do a[i] +%= 1 end for end f",
        b"f: () -> none = outer: loop do for i in 0..<n do continue outer when skip"
        b" break when stop end for break outer end outer end f",
        b"f: () -> none = done: begin break done when stop end done end f",
        b"f: () -> none = break\ncontinue\nend f",
        b"f: () -> none = try for x in seq do act(x) end for end f",
        b"f: () -> none = while ok do act()\ncomplete\n  finish()\nend while end f",
        b"x := loop do break with 1 end loop",
        b"x := match a red, blue: begin act() 1 end green: 2 _: 3 end match",
        b"x := match a some(pkg.pair((first, second: z), inout y), sink w): y _: 0 end match",
        b"x := match p ptr(y): y.val none_case: 0 end match",
        b"x := match p end match",
        b"f: () -> none = match p a: x, y: t = v b: inc x _: return end match end f",
        b"f: () -> none = match p a: loop do break end loop b: while c do end while"
        b" _: for x in seq do end for end match end f",
        b"first := checked(0) else (problem)\n    _ = problem\n    5\nend",
        b"x := if a then f() else g() end if",
        b"x := if a then f() else (err) fail err end else 1 end if",
        b"x := if a then f() else none else 1 end if",
        b"x := if a then (f() else 0) else g() end if",
        b"x := if a then h(a: f() else 1) else 2 end if",
        b"x := if a then a[f() else 1] else 2 end if",
        b"x := if a then [f() else 1] else [2] end if",
        b"x := if a then f() else (v) end if",
        b"x := f() else (a) << 1",
        b"x := f() else (e) e\ny := 1",
        b"x := f() else (e) g() else (inner) h() return end 42 end",
        b"f: () -> none = g() else return end f",
        b"f: () -> none = g() else (e) fail e end f\nok: atom",
        b"f: () -> none = if x then g() end f\nok: atom",
        b"f: () -> none = begin inc x end f\nok: atom",
        b"f: () -> none =\n  call(1\nend f\ng: () -> none = end g",
        b"f: () -> none = end wrong\ng: () -> none = end g",
        b"import a\nf: () -> none = end f\nimport b/c as d\nok: atom",
        b"x: atom\nimport a/b (c, d)\nrun: () -> none = end run",
        b"fixed if yes then f: () -> none = end f elsif no then x: atom else y := 1 end if",
        b"fixed if yes then x: atom",
        b"fixed if b then f: () -> none = end else f: () -> none = end f end if",
        b"f: () -> none = begin x() end f() end f",
        b"f: () -> none = if a then begin x() end if\nend f",
        b"f: () -> none = if x then\n    a() else begin return end\n    b()\nend if end f",
        b"f: () -> none = if x then\n    a(y,\n      3) else begin return end\n    b()\nend if end f",
        b"x := if a then f() else (v) := g() end if",
        b"f: () -> none = x := a() else (e) _ = e\nend\nif a then b() end if end f",
        b"f: () -> none = end\nsquare is shape (area: square_area)",
        b"f: () -> none = end\noption value: i32 = 1",
        b"f: () -> none = end\ncompiler.assert(true)",
        b'f: () -> none = end\nlink(symbol: "g") g: () -> none = end g',
        b"compiler.assert(true)\nlinker.section(1)\nrun: () -> none = end run",
    ]
    return [(f"module-{i}".encode(), data) for i, data in enumerate(cases)]


def body_files():
    paths = [
        "positive/function-expression-body/program.ldn",
        "positive/infallible-function-values/program.ldn",
        "positive/r491-bare-block-examples/program.ldn",
        "positive/r491-loop-assignment/main.ldn",
        "positive/variant-match-payload-bindings/program.ldn",
        "positive/fixed-conditional-generic-activity/main.ldn",
        "positive/multiple-named-returns/program.ldn",
        "negative/r491-shared-declaration/program.ldn",
        "negative/anonymous-function-is-declared-by-name/program.ldn",
        "negative/r480-nested-infallible-recovery/main.ldn",
        "negative/recovery-clause-unclosed/program.ldn",
        "negative/bare-block-unclosed/program.ldn",
        "negative/r491-match-extra-paren/main.ldn",
        "negative/fixed-if-in-a-body/main.ldn",
        "negative/result-destructuring-by-position/main.ldn",
        "negative/r491-public-import/main.ldn",
        "negative/a-forgotten-end-is-not-the-functions/program.ldn",
        "negative/match-arm-second-statement-names-the-bare-block/program.ldn",
        "negative/unchecked-region-end-name-mismatch/program.ldn",
        "negative/else-before-an-elsif-divides-nothing/program.ldn",
        "negative/names-assigned-as-a-list-are-refused-there/program.ldn",
        "negative/stray-end-in-a-statement-is-removed/program.ldn",
        "negative/stray-end-before-the-first-statement/program.ldn",
        "runtime/r491-function-final-values/main.ldn",
        "runtime/closers-are-read-by-the-grammar/main.ldn",
        "runtime/target-hosted-system-facts/main.ldn",
    ]
    return [(path.encode(), (FIXTURES / path).read_bytes()) for path in paths]


def body_limits(depth):
    # The call inside begin adds a descent of its own. After refusal
    # the enclosing routine must still yield to the next declaration.
    shapes = [
        (b"f: () -> none = ", b"begin ", b"go()", b" end", b" end f\nok: atom"),
        (b"f: () -> none = ", b"if ok then ", b"inc a", b" end if", b" end f\nok: atom"),
        (b"", b"fixed if ok then ", b"a: atom", b" end if", b""),
        (b"x := ", b"f() else (err) ", b"1", b" end", b""),
        (b"x := match a ", b"case_a(", b"z", b")", b": 0 end match"),
        (b"x := ", b"begin ", b"0", b" end", b""),
        (b"f: () -> none = ", b"loop do ", b"break", b" end loop", b" end f"),
        (b"x := ", b"() -> none = use(", b"1", b") end", b""),
    ]
    return [(f"body-{depth}-{i}".encode(), start + left * depth + value + right * depth + end)
            for i, (start, left, value, right, end) in enumerate(shapes)]


def recovery():
    # Keep whole files, including malformed bytes, and check where
    # parsing resumes after a broken statement or declaration.
    cases = [
        b"@", b"\xff", b"bad: @\ngood: atom", b"x := @\nok: atom",
        b"v := 1 + @\ngood: atom", b"v := f(1,,]\r\n\xff", b"call(1,,]\r\n\xff",
        b"v = 4 >> 1", b"v := 4 >> 1", b"x := 16 >> 2 << 1\ny := 1 +\r\n  2",
        b"v := 0b102 + 1\r\ngood: atom", b"x := (1 +\nok: atom",
        b"x := 1 +\nend\nok: atom", b"x := a && b\nok: atom", b"fn f()\nok: atom",
        b"from: atom\nfrom: atom", b"from: u32 = 1\na := from",
        b"any: u32 = 1", b"begin: u32 = 1", b"bad: (begin: i32) -> none = end bad",
        b"x: [3]i32 = [1,\n 2,\n 3]\nok: atom", b"extern(c) FOO: () -> none\nok: atom",
        b"extern(c x: () -> none\nok: atom", b"public", b"public public main: () -> none = end main",
        b"link()", b'link(symbol: "z")', b"f: () -> none = if x then return",
        b"f: () -> none = if a then g: () -> none = end end if end f\nok: atom",
        b"f: () -> none =\n  if a then\n    g: () -> none = end\n  end if\nend f\nok: atom",
    ]
    for body in [
        b"@", b"from := 1\n    a := from", b"if a then\n        @\n    end if",
        b"if a then\n        inc x\n    end if", b"if a thne\n        inc x\n    end if",
        b"if a\n        inc x\n    end if", b"if a then\n        inc x",
        b"if a then\n        inc x\n    end loop", b"if !x then\n        a = 1\n    end if",
        b"while x != 3 do\n        inc x\n    end while",
        b"for n in 1..=4 do\n        inc x\n    end for",
        b"x =\n    inc a", b"x =\n    y = 2", b"x = 1 +\n    inc a",
        b"x = 1 +\n    y = 2", b"x = foo(1,\n        2", b"x = (1 + 2",
        b"x = 1 >>\n    y = 2", b"x := 1 << 2\n    x >>= 1",
        b"foo(1,,2)", b"foo(@, 2)", b"a := 0xff\n    b := a >> 3",
        b"total++", b"total--", b"pubilc x: u32 = 1",
        b"if a then\n        return\n    else\n        return\n    end if",
        b"match make().tag\n        leaf: x = 1\n    end match",
        b"arena a do\n        x = 1\n    end a",
        b"match x\n        1: x = 10\n        _: x = 0\n    end match",
        b"if a then\n        g: () -> none = end\n    end if",
        b"x = 1 +\n        2", b"x = bad.\n    inc x",
        b"begin\n        dec x\n    end", b"a := foo(\n        1,\n        2\n    )",
    ]:
        cases.append(b"f: () -> none =\n    " + body + b"\n    keep()\nend f\nok: atom")
    cases.extend([
        b"f: () -> none =\n    if x thne\n        inc v\n    end if\n    v: u32 mut = 1\nend f\nok: atom",
        b"f: () -> none =\n    v = 1 +\n\n    y = 2\nend f\nok: atom",
        b"f: () -> none =\n    x = := 1\n    @\n    v: u32 mut = 2\nend f\nok: atom",
        b"x: atom\nimport one/two -- keep\n",
        b"import a\r\nx: atom\r\nimport b/c",
        b"x: atom\rimport one",
        b"x: atom\nimport one as two\n",
        b"x: atom\nimport one (two)\n",
        b"f: () -> none =\r\n    x =\r\n    y = 2\r\nend f",
        b"f: () -> none =\n" + b"    x = = 1\n" * 17 + b"end f",
        b"f: () -> none =\n    x = = " + b"1 + " * 20 + b"1\nend f",
    ])
    return [(f"repair-{i}".encode(), text) for i, text in enumerate(cases)]


def truncations():
    # Keep whitespace runs as cuts in their own right. In particular
    # a missing operand before trailing blanks stands at the operator.
    pieces = re.compile(rb"\s+|[A-Za-z_][A-Za-z_0-9]*|\d+|.", re.S)
    for name in ("r440-origin-forwarding-positions/program.ldn",
                 "variant-whole-copy/program.ldn",
                 "struct-array-field-local-storage/program.ldn",
                 "r430-inactive-tools/main.ldn",
                 "fixed-conditional-selects-declarations/main.ldn",
                 "token-separation/program.ldn"):
        text = (FIXTURES / "positive" / name).read_bytes()
        for match in pieces.finditer(text):
            if match.end() < len(text):
                yield f"{name}@{match.end()}".encode(), text[:match.end()]


def damaged_declarations():
    cases = [
        b"f: () -> none =\n    x = ",
        b"f: () -> none =\n    x = \n",
        b"extern(c) :FOO () -> none\nok: atom",
        b"extern(c) FOO () -> none\nok: atom",
        b"f: () -> none =\n    mut words [2]u32\nend f\n",
        b"f: () -> none =\n    arena a do\n        x = 1\n    ] a\n    keep()\nend f\nok: atom",
        b"f: () -> none =\n    if x then return\n    end",
        b"f: () -> none =\n    code = compileros.\nend f\n",
        b"f: () -> none =\n    foo(@, 2)\n    keep()\nend++ f\nok: atom",
        b"f: () -> none =\n    total--\n    keep()\nend\"f\nok: atom",
        b"f: () -> none =\n    a := foo(\n        1,\n        2\n    )keep\n    ()\nend f\nok: atom",
        b"f: () -> none =\n    seen: u32@= 0\n    keep()\nend f",
        b"f: () -> none =\n    x\xff = 1 +\n    inc a\n    keep()\nend f\nok: atom",
        b"f: () \xff> none =@if x then return",
        b"f: (: type, value: t) -> none = end f",
        b"x\ni32 is c ()\n",
        b"x\nptr a is c ()\n",
        b"c: type = concept (t: type)\nendc\n\ni32 is c ()\n",
        b"extern(c[ F:",
        b"extern(c[ FOO: () -> none",
        b" the b it is,\n",
        b"f: () -> none =\n    end = 1 +\n    inc a\n    keep()\nend f\nok: atom",
        b"f: () -> none =\n    g(1)(2)\nend f\n",
        b"f: () -> none =\n    base(choice)(hidden)\nend f\n",
        b"f: () -> none =\n    g(1)\n    (2)\nend f\n",
        b"f: () -> none =\n    g(1)\n    [2]\nend f\n",
        b"f: () -> none =\n    g(1)\n    (a, b) := pair()\nend f\n",
        b"f: () -> none =\n    match x\n        absent: _ = 0\n        ptr (v): keep(v)\n    end match\nend f\n",
    ]
    return [(f"damaged-{i}".encode(), text) for i, text in enumerate(cases)]


def audit():
    # Keep statement boundaries and the next declaration in the dump.
    cases = [
        b"holder: type = struct\n    row: [2]u8\nend\nother := 1\n",
        b"holder: type = struct\n    row: [2]u8\nend\nother is c ()\n",
        b"holder: type = struct\n    row: [2]u8\nend other := 1\n",
        b"holder: type = struct\n    row: [2]u8\nend\n-- note\nother := 1\n",
        b"holder: type = struct\n    row: [2]u8\nend wrong\nother := 1\n",
        b"link(keep, keep)\nok: atom", b"link(keep,)\nok: atom",
        b"link()\nok: atom", b"link(keep)\nok: type = u32",
        b"end", b"link(", b"link(=)", b"link(symbol: \"z\"=)",
        b"f: () -> none =\n    for", b"f: () -> none =\n    for x,",
        b"module := [0 of 1", b"under: i8 = -129++\n",
        b"c: concept =\n    g: () > none\nend c",
        b'f: () -> none =\n    mut words: [2]u32\n    words[0] = 1\n    _ = words[1:=]\nend f\n',
        b'f: () -> none =\n    ++foo(1,,2)\n    keep',
        b'f: () -> none =\n    g(1)[2]\nend f\n',
        b'f: () -> none =\n    match x\n        a: g(1)\n        [b]: keep(v)\n    end match\nend f\n',
        b'f: () -> none =\n    g(1)\n    (2) else 3\nend f\n',
        b'f: () -> none =\n    g(1)\n    (2) else begin\nend f\nh: () -> none =\n    work()\nend h\n',
        b'f: () -> none =\n    g(1)\n    (2) elsif a then\nend f\nh: () -> none =\n    work()\nend h\n',
        b'f: () -> none =\n    g(1)\n    (2) else match x\nend f\nh: () -> none =\n    work()\nend h\n',
        b'f: () -> none =\n    g(1).x()\nend f\n',
        b"f: () -> none =\n    g(1)[2]\n    keep()\nend f\nok: atom",
        b"f: () -> none =\n    g(1).x()\n    keep()\nend f\nok: atom",
        b"f: () -> none =\n    a := 1 >> 2 << 3\n    b := a > > 1\nend f",
        b"\t" + b" " * 170 + b"@ " + b" " * 189,
        b"extern(c) HTTPServer: () -> none\r\nextern(c) IF: () -> none",
        b'--\xff\xe2\x80\xae\nname := "bad\\q"\n',
    ]
    # Repeated paths with controls and well-formed UTF-8 test both escaping
    # and retention of the selected snapshot across identical names.
    return [(b"same\t\x1b/\xc3\xa9\xe2\x80\xae", text) for text in cases]


def modules_in_batches(files):
    group = []
    used = 0
    for name, text in files:
        size = len(name) + len(text)
        if group and (len(group) == 257 or used + size > 262144):
            yield group
            group = []
            used = 0
        group.append((name, text))
        used += size
    if group:
        yield group


def frame(group, wide=False):
    def size(n):
        return n.to_bytes(2, "big")
    return size(len(group)) + b"".join(
        size(len(name)) + name + len(text).to_bytes(4 if wide else 2, "big") + text
        for name, text in group)


def run(command, path, data=b"", status=0):
    with path.open("wb") as stream:
        job = subprocess.run(command, input=data, stdout=stream, timeout=120)
    if job.returncode != status:
        raise RuntimeError(f"{command} returned {job.returncode}, expected {status}: {path}")
    return path.read_bytes()


def lexical_scopes():
    # The outcome here is resolution only. A non-type used as a type,
    # for example, is bound successfully and rejected later by checking.
    for name in ("positive/arm-scopes-are-siblings", "positive/local-shadows-a-parameter",
                 "positive/module-array-literal-forward-scalar-reference",
                 "positive/name-shadows-an-outer-one", "positive/condition-declarations",
                 "negative/r491-local-shadowed-type",
                 "negative/bare-block-scope-does-not-leak",
                 "negative/condition-declaration-body-shadowing",
                 "negative/condition-declaration-out-of-scope",
                 "negative/duplicate-in-a-body", "negative/duplicate-in-a-module",
                 "negative/duplicate-parameter", "negative/multiple-return-name-duplicate",
                 "negative/r491-local-self-initializer", "negative/lenof-unresolved-name"):
        files = sorted((FIXTURES / name).glob("*.ldn"))
        if not files:
            raise ValueError(name)
        yield [(p.name.encode(), p.read_bytes()) for p in files]

    # Reordering files changes identities but preserves which name is seen.
    reader = b"public read: (x: word) -> (r: word) = x + value end read\n"
    provider = b"value: word = later\nword: type = u32\n"
    tail = b"public later: word = 42\n"
    for texts in [(reader, provider, tail), (tail, provider, reader),
                  (b"a := missing\n", b"a := other\na := a\n"),
                  (b"f: (x: y, y: u32) -> (x: u32) = x end f\n",),
                  (b"f: () -> none =\n _ = x\n x := x\n _ = x\nend f\n",),
                  (b"f: () -> none =\n if x := true then\n _ = x\n"
                   b" elsif x then\n _ = x\n else\n _ = x\n end if\nend f\n",),
                  (b"f: (x: u32) -> (r: u32) =\n x := x\n"
                   b" r = begin\n x := x + 1\n x\n end\n r = x\nend f\n",),
                  (b"f: (x: u32) -> (r: u32) =\n r = if true then x else x end if\nend f\n",),
                  (b"f: (a, b: word) -> (r: word) = a + b end f\n", provider, tail),
                  (b"compiler := 1\ncompiler := 2\n",),
                  (b"f: (assembler: i32) -> (linker: i32) = assembler end f\n",),
                  (b"first := last\nlast := first\n",),
                  (b"f: () -> none =\n while a := false do\n _ = a\n end while\n _ = a\nend f\n",),
                  (b"truth: type = bool\nf: () -> none =\n if truth: truth = true then\n"
                   b" _ = truth\n end if\nend f\n",),
                  (b"f: (x: usize) -> none =\n x: [x]u8 = zeroed\n _ = x[0]\nend f\n",)]:
        yield [(f"part{i}.ldn".encode(), source) for i, source in enumerate(texts)]

    # Vary lookup depth, which arm declares the name and which arm uses it.
    for name in ("x", "outer", "absent"):
        for left in ("x", "outer", "inner"):
            for right in ("x", "outer", "inner"):
                yield [(b"arms.ldn", f"""outer: u32 = 1
f: (x: u32) -> (r: u32) =
    if x == 0 then
        {left} := {name}
        r = {right}
    else
        {right} := {name}
        r = {left}
    end if
    r = {name}
end f
""".encode())]

    # This framing reports resolution outcomes. A fixture rejected by the
    # checker can still supply an accepted resolution table.
    for category, fixtures in (
        # Static binders, concept entries, conformance mappings.
        ("positive", (
            "caller-parameters", "shared-names-in-lists",
            "generic-routine-formals", "generic-structural-deduction",
            "concepts-and-conformances", "multiple-named-generic-nominal-results",
            # Payload scopes and application kinds, including type actuals,
            # fills, variant construction and compact projections.
            "variant-match-payload-bindings", "variant-case-construction",
            "alias-conversion", "struct-construction-contexts",
            "r491-construction-static-arguments",
        )),
        ("runtime", (
            "for-range-traversal", "generic-scalar-result-origin",
            "r491-static-entry-labels-reversed", "r491-static-receiver-label",
            "r720-labelled-block-transfers",
        )),
        ("negative", (
            "generic-signature-names-nothing", "generic-function-type-names-nothing",
            "parameter-hides-a-concept", "conformance-duplicate-label",
            "conformance-label-typo", "nested-patterns-names",
            "r440-origin-expression-multi-from", "escaping-into-target",
            "construction-value-without-a-label", "indirect-call-static-role-label",
            "inferred-error-unresolved-recovered-call",
            "misspelt-name-is-offered-its-neighbour",
            "misspelt-type-is-offered-its-neighbour",
            "misspelt-argument-label-is-offered-its-parameter",
        )),
    ):
        for name in fixtures:
            files = sorted((FIXTURES / category / name).glob("*.ldn"))
            if not files:
                raise ValueError(f"missing resolution fixture {category}/{name}")
            yield [(path.name.encode(), path.read_bytes()) for path in files]

    # Repeated actual label, and one spelling occurring as both an input and
    # an output label. A written function type supplies labels without lexical
    # declarations. Compare matching/association even when checking refuses it.
    yield [(b"labels.ldn", b"""
view: type = (input: []u8) -> (output: []u8 from input)
read: (input: []u8) -> (output: []u8 from input) = input end read
f: (input: []u8, indirect: view) -> none =
    _ = read(input: input, input: input)
    _ = indirect(input: input)
end f
same: (item: []u8) -> (item: []u8 from item) = item end same
""")]

    # Nested function type labels, recovery binder and its block.
    yield [(b"nested-recovery.ldn", b"""
absent: atom
read: (value: i32) -> (result: i32) ! absent =
    fail absent when value == 0
    result = value
end read
outer: (value: i32) -> (result: i32) =
    inner: (arg: i32) -> (output: i32) = read
    result = read(value) else (problem)
        _ = problem
        value := inner(value)
        value
    end
    _ = problem
end outer
""")]

    # Iterable binders and indices shadow the outer parameter only inside the loop.
    yield [(b"iterable.ldn", b"""
f: (items: []u8, item: u8) -> none =
    for item, index in items do
        _ = item
        _ = index
    end for
    _ = item
    _ = index
end f
""")]

    # Static labels win even on a duplicate declaration. Unknown labels
    # keep their expression view, and caller slots consume no positionals.
    yield [(b"ambiguous.ldn", b"""
apply: (t: type, caller here: i32, t: i32, fixed size: usize) -> none =
end apply
run: () -> none =
    apply(1, t: u32, size: 2, bad: unknown)
end run
""")]
    yield [(b"rootless.ldn", b"import absent as gone\na := gone.x + gone.x\n")]
    yield [(b"rootless-selected.ldn", b"import absent(one, two)\na := one + two + one\n")]

    # Many definitions, block scopes and diagnostics in discovery order.
    # Run both source orders while keeping the forest under 4096 nodes.
    early = b"".join(f"early_{i}: u32 = late_{i}\n".encode() for i in range(144))
    late = b"".join(f"late_{i}: u32 = {i}\n".encode() for i in range(144))
    bodies = b"".join(
        (f"read_{i}: (value: u32) -> (result: u32) =\n"
         f"    begin\n        value := value + early_{i}\n"
         "        result = value\n    end\n"
         f"    _ = lat_{i}\nend read_{i}\n").encode()
        for i in range(40)
    )
    group = [(b"early.ldn", early), (b"bodies.ldn", bodies), (b"late.ldn", late)]
    yield group
    yield list(reversed(group))


def compare_resolution(reference, programs, output):
    digest = hashlib.sha256()
    files = accepted = rejected = declarations = reports = nodes = 0
    for i, group in enumerate(lexical_scopes()):
        name = f"resolution-{i}"
        data = b"\xff\xf9" + frame(group)
        (output / f"{name}.in").write_bytes(data)
        pair = run([reference], output / f"{name}.ada", data)
        expected = pair[:len(pair) // 2]
        if not expected or pair != expected * 2:
            raise ValueError(f"{name}: x86-64 and RV32 resolution differ")
        lines = expected.splitlines()
        scopes, decls, issues = map(int, lines[0].split())
        if scopes < len(group) + 2 or len(lines) <= 1 + scopes + decls + issues:
            raise ValueError(f"{name}: incomplete resolution")
        for tag, command in programs.items():
            path = output / f"{name}.{tag}"
            if run(command, path, data) != expected:
                raise ValueError(f"{path} differs from {name}.ada")
        files += len(group)
        accepted += issues == 0
        rejected += issues != 0
        declarations += decls
        reports += issues
        nodes += len(lines) - 1 - scopes - decls - issues
        digest.update(expected)
    if not accepted or not rejected:
        raise ValueError("need successful and failed resolutions")
    print("resolution", files, "files", accepted, "accepted", rejected, "rejected",
          declarations, "declarations", nodes, "nodes", reports, "reports", digest.hexdigest())


def host(main, files=None, *, roots=("root",), entry="entry", library="",
         directories=(), unreadable=(), denied=(), options=(), aliases=()):
    records = [(entry, library)] + [("@", root) for root in roots]
    records.extend(("=" + key, value) for key, value in options)
    contents = {entry + "/main.ldn": main, **(files or {})}
    dirs = set(directories)
    for path in [*contents, *unreadable, *denied, *directories]:
        dirs.update(str(parent) for parent in Path(path).parents if str(parent) != ".")
    records.extend(("+", name) for name in sorted(dirs.difference(denied)))
    records.extend(("?", name) for name in denied)
    records.extend(("!", name) for name in unreadable)
    records.extend(contents.items())
    records.extend(("~" + a, b) for a, b in aliases)
    return [(key.encode(), value.encode()) for key, value in records]


def projects():
    """A fake host in insertion order. Only the loader may choose the files."""


    value = "public value: i32 = 42\n"
    use = "import lib\nanswer: i32 = lib.value\n"
    lib = {"root/lib/a.ldn": value}
    yield "siblings", host(use, {"root/lib/z.ldn": value, "root/lib/a.ldn": "other := value\n",
                                 "entry/a.ldn": "earlier := answer\n", "entry/a_test.ldn": "?",
                                 "entry/skip.txt": "?", "entry/sub/f.ldn": "?"})
    yield "fifo", host("import a\nimport b\nv := a.v + b.value\n", {
        "root/b/b.ldn": "import c\n" + value, "root/c/c.ldn": "import a\n" + value,
        "root/a/a.ldn": "import c\npublic v := c.value\n"})
    yield "back", host("import util\n" + value, {
        "root/util/f.ldn": "import app\nv := app.value\n"}, entry="root/app")
    yield "alias-dir", host("import app\n" + value, directories=["root/app"],
                            aliases=[("entry", "root/app")], unreadable=["root/app/trap.ldn"])
    for roots in [("root", "second"), ("second", "root"), ("absent", "root")]:
        yield "roots-" + roots[0], host(use, {**lib, "second/lib/z.ldn": value}, roots=roots)
    yield "retired", host("import core/heap as mem\nimport core/unicode/data\n"
                          "import core/failure\nimport core/failure/sub\n", library="std")
    yield "no-library", host("import core/heap\n")
    yield "present", host("import core/heap\nx := heap.value\n",
                          {"std/core/heap/m.ldn": value}, library="std")
    yield "empty", host(use, lib, roots=["first", "root"], directories=["first/lib"])
    yield "denied", host(use, lib, roots=["first", "root"], denied=["first"])
    yield "denied-child", host(use, denied=["root/lib"])
    yield "read", host(use, unreadable=["root/lib/f.ldn"])
    yield "missing", host("import absent\nimport other\n")
    yield "library", host("import core/lib\nv := lib.value\n", {
        "root/core/lib/f.ldn": "?", "std/core/lib/g.ldn": value}, library="std")
    for path in ("hosted/io", "platform/posix", "platform/unknown", "platform/riscv",
                 "platform/riscv/timer", "platform/cortex_m/device", "platform/c"):
        yield path.replace("/", "-"), host("import " + path + " as api\n", {
            f"root/{path}/test.ldn": value})
    for tool in ("compiler", "assembler", "linker"):
        yield tool, host(f"import landin/{tool} as renamed\n", {f"root/landin/{tool}/trap.ldn": "?"})
        yield tool + "-alias", host(f"import lib as {tool}\n", lib)
        yield tool + "-member", host(f"v := {tool}.unavailable\n")
    yield "alias", host("import lib as other\nx := other.value\n", lib)
    yield "file-scope", host("import lib as other\nx := other.value\n",
                             {**lib, "entry/z.ldn": "y := other.value\n"})
    yield "collision", host("import lib\nimport lib as lib\n", lib)
    yield "private", host(use, {"root/lib/n.ldn": "value: i32 = 7\n"})
    yield "absent", host(use, {"root/lib/n.ldn": "public other: i32 = 7\n"})
    yield "shadow", host(use + "lib := 9\nf: (lib: i32) -> (r: i32) = r = lib end f\n", lib)
    yield "selected", host("import lib(value, hidden, missing)\nx := value + hidden + missing\n",
                           {"root/lib/n.ldn": value + "hidden := 9\n"})
    yield "cycle", host("option a: u8 = b\noption b: u8 = a\n")
    yield "duplicate", host("import lib\noption x: bool = true\n",
                            {"root/lib/x.ldn": "option x: bool = false\n"})
    for key in ["linux", "rv32", "compiler", "debug"]:
        yield "reserved-" + key, host(f"option {key}: bool = true\n")
    yield "nested-option", host("fixed if false then\noption x: bool = true\nend if\n")
    yield "independent", host("import lib\noption value: i32 = 3\nx := lib.value\n", lib)
    for kind, body in [("binding", "answer := 2\n"), ("alias", "import lib as answer\n")]:
        yield "option-" + kind, host(body, {**lib, "entry/options.ldn": "option answer: i32 = 1\n",
                                            "entry/z.ldn": body})
    for n, settings in enumerate([[], [("count", "5"), ("enabled", "true")],
                                  [("enabled", "true"), ("count", "5")],
                                  [("count", "256")], [("count", "x")], [("absent", "1")]]):
        yield f"override-{n}", host("option next: u32 = count + 1\n"
            "fixed if enabled and next == 6 then\nx := 1\nelse\ny := 2\nend if\n",
            {"entry/z.ldn": "option count: u8 = 2\noption enabled: bool = false\n"}, options=settings)
    yield "width", host(use, {"root/lib/a.ldn":
        "fixed if compiler.word_size == 32 then\npublic value := 1\n"
        "elsif compiler.word_size == 64 then\npublic value := 2\nelse\nbad := nope\nend if\n"})
    yield "nested", host("fixed if compiler.arch == rv32 then\n"
        "fixed if compiler.os == freestanding then\nx := 1\nelse\ny := bad\nend if\n"
        "else\nx := 3\nend if\nv := x\n")
    yield "facts", host("bits := compiler.word_size\nnative := compiler.os == linux\n"
                        "abi := compiler.c_sysv_lp64\ncompiler.assert(compiler.byte_order == little)\n")
    yield "range", host("option n: usize = 4294967296\n")
    yield "assert", host("compiler.assert(compiler.word_size == 32)\n")
    yield "type", host("option n: bool = 1\n")
    yield "wrong", host("fixed if 1 then\nv := 2\nend if\n")
    yield "unknown", host("fixed if bad then\nv := 2\nend if\n")
    yield "directive", host("compiler.missing(true)\n")
    yield "calls", host("import lib as l\nf: () -> (r: i32) = r = l.read() end f\n", {
        "root/lib/f.ldn": "public read: () -> (r: i32) = r = value end read\n", **lib})
    yield "cross-option", host(use + "option token: i32 = 7\n", {
        "root/lib/defs.ldn": "token := 0\nfixed if token == 9 then\n" + value +
        "else\nx := bad\nend if\n"}, options=[("token", "9")])
    yield "option-uses", host("import lib as token\noption token: i32 = 7\n"
                              "v := token.value + token.value\n", lib)
    yield "qualified-type", host("import lib\nv: lib.number = 1\n",
                                 {"root/lib/types.ldn": "public number: type = i32\n"})
    yield "aliases", host("import lib as a\nimport lib as b\nx := a.value + b.value\n", lib)
    yield "private-type", host("import lib\nv: lib.number = 1\n",
                               {"root/lib/types.ldn": "number: type = i32\n"})
    yield "later-guard", host("fixed if true then\nx := 1\nelsif unknown then\ny := 2\nend if\n")
    yield "inactive-member", host(use, {"root/lib/n.ldn":
        "fixed if compiler.word_size == 32 then\n" + value + "end if\n"})
    yield "features", host("compiler.assert(compiler.feature.m == (compiler.arch == rv32))\n"
                           "simd := compiler.feature.avx2\ncache := compiler.feature.cache\n")
    yield "unknown-feature", host("fixed if compiler.feature.missing then\nx := 1\nend if\n")
    yield "array-length", host("word: type = [compiler.word_size]u8\n")
    yield "scalar", host("compiler.assert(alignof u128 == 8 and sizeof i128 == 16)\n"
                         "compiler.assert(compiler.c_riscv_ilp32 == (compiler.arch == rv32))\n")
    yield "signed", host("option a: i8 = -128\noption b: u32 = 0xff_ff\n"
                         "compiler.assert(a < 0 and a / 2 == -64 and b == 65535)\n")
    yield "min", host("option low: i64 = 0\ncompiler.assert(low < 0)\n",
                      options=[("low", "-9223372036854775808")])
    yield "overflow", host("option n: u64 = 18446744073709551615 + 1\n")
    yield "divide", host("option n: u32 = 1 / 0\n")
    yield "invalid-default", host("option n: u8 = 256\n", options=[("n", "1")])
    yield "link", host('linker.library("m")\nlinker.directory("lib")\nlinker.library("m")\n')
    yield "bad-link", host(r'linker.library("\x2dflag")' + "\n" + r'linker.directory("\x00")' + "\n")
    for group in ("positive", "negative"):
        for path in sorted((FIXTURES / group).glob("r430-*/main.ldn")):
            yield path.parent.name, host(path.read_text())

    # Qualified calls, types and construction, selected identities, private
    # names, and name suggestions/fixes at qualified and sibling-file uses.
    for name, main in (
        ("runtime/import-alias-selected-identities", "main.ldn"),
        ("negative/imported-private-name", "entry/main.ldn"),
        ("negative/import-alias-original-unbound", "entry/main.ldn"),
        ("negative/sibling-file-import-is-named", "main.ldn"),
        ("negative/misspelt-module-member-is-offered-a-public-one", "program.ldn"),
        ("negative/an-imported-case-is-offered-qualified", "main.ldn"),
        ("negative/module-value-imported-field", "main.ldn"),
    ):
        directory = FIXTURES / name
        files = {"entry/main.ldn": (directory / main).read_text()}
        for path in sorted(directory.rglob("*.ldn")):
            relative = path.relative_to(directory)
            if relative.as_posix() != main:
                key = "entry/" + path.name if len(relative.parts) == 1 else relative.as_posix()
                files[key] = path.read_text()
        yield "resolution-" + directory.name, host(files.pop("entry/main.ldn"), files)

    # A local hides the qualifier as well as the module value.
    # A sibling has a different import
    # with the same spelling. A third file has only the module's value.
    yield "resolution-cross-file-shadow", host("""
import first as shared
shared: i32 = 3
read: (shared: i32) -> (result: i32) =
    begin
        shared := shared + 1
        result = shared + shared.value
    end
end read
""", {
        "entry/sibling.ldn": "import second as shared\nanswer := shared.value\n",
        "entry/unimported.ldn": "bare := shared\n",
        "root/first/value.ldn": "public value: i32 = 11\n",
        "root/second/value.ldn": "public value: i32 = 22\n",
    })

    # The module loads successfully. Private and absent selected imports
    # reach resolution, where subsequent uses must respect the refusal.
    yield "resolution-repeated-refused-import", host("""
import lib(visible, hidden, absent)
first := hidden + hidden
second := absent + absent
third := visible
fourth: () -> (result: i32) = hidden + absent end fourth
""", {
        "root/lib/items.ldn": "public visible: i32 = 11\nhidden: i32 = 22\n",
    })

    yield "resolution-already-whole", host("import lib\nimport lib(value) -- redundant\nx := value\n", lib)
    yield "resolution-unavailable", host("import lib\nx := lib.value\n", {
        "root/lib/m.ldn": "fixed if false then\npublic value := 1\nend if\npublic values := 2\n"})
    yield "resolution-qualified", host("import lib as m\nx := m.make(t: i32, v: m.leaf(n: 2))\n", {
        "root/lib/a.ldn": "public make: (t: type, v: t) -> (r: t) = v end make\n",
        "root/lib/b.ldn": "public tree: type = struct\nkind: variant\nleaf: (n: i32)\nend kind\nend tree\n"})
    # Exercise every member rewrite, including intentionally manual repairs.
    for tag, path, body in (
        ("rename", "mem", "x := mem.free(1)"),
        ("swap", "mem", "x := mem.transfer_prefix(11, 22, 3)"),
        ("moved", "map", "x := map.missing\ny := map.missing"),
        ("manual", "map", "x := map.end_of_entries"),
        ("leaves", "tree", "x := try tree.count_leaves(a, b)"),
        ("compiler", "args", "x := args.words(1)\ny := lenof args.words(2)"),
        ("union", "io", "f: () -> none ! io.no_argument | io.no_variable = end f"),
    ):
        yield "resolution-retired-" + tag, host(f"import core/{path}\n{body}\n",
                                              {f"std/core/{path}/lib.ldn": value}, library="std")

    # A bare namespace needs a selection in a value position. The same
    # spelling in a constraint still admits a nearby concept.
    yield "resolution-concept-namespace", host("""
import shapes
shape: type = concept (t: type)
end shape
f: (t: type is shapes) -> none =
    _ = shapes
end f
""", {"root/shapes/a.ldn": value})
    yield "resolution-after-import", host("import lib\nx := other.value\n", {
        **lib, "entry/b.ldn": "import tools as other\n", "root/tools/a.ldn": value})

    # Successor already in scope, aliased or unavailable under its short
    # name. A labelled call retains argument order. The first member of
    # an error union may already have its replacement later in the union.
    for tag, main in (
        ("present", "import core/map\nimport core/mem\nx := map.missing"),
        ("alias", "import core/map\nimport core/mem as m\nx := map.missing"),
        ("taken", "import core/map\nimport lib as mem\nx := map.missing"),
        ("labelled", "import core/mem\nx := mem.transfer_prefix(a: 11, b: 22)"),
        ("first", "import core/io\nimport core/mem\nf: () -> none ! io.no_argument | mem.not_found = end f"),
    ):
        yield "resolution-successor-" + tag, host(main + "\n", {
            **lib, "std/core/map/lib.ldn": value, "std/core/io/lib.ldn": value,
            "std/core/mem/lib.ldn": "public not_found: atom\n"}, library="std")


def compare_projects(reference, programs, output):
    digest = hashlib.sha256()
    stages = [0, 0, 0]
    modules = files = issues = nodes = inactive = edges = 0
    controls = {
        "resolution-concept-namespace": [201, 201], "resolution-after-import": [201],
        "resolution-repeated-refused-import": [696, 202, 201],
        "resolution-cross-file-shadow": [], "resolution-qualified": [],
        "resolution-unavailable": [201], "resolution-already-whole": [696],
        "retired": [696, 696, 696, 6], "no-library": [6], "present": [],
        "empty": [532], "denied": [7], "denied-child": [7], "read": [3],
        "missing": [6, 6], "library": [16], "alias-dir": [], "fifo": [],
        "private": [202], "collision": [200], "selected": [696, 202, 201],
        "option-alias": [200], "option-binding": [200], "option-uses": [200],
        "width": [], "nested": [], "features": [], "calls": [], "scalar": [],
        "signed": [], "min": [], "invalid-default": [300], "overflow": [300],
        "hosted-io": [15], "range": [300], "platform-riscv-timer": [],
    }
    for name, group in projects():
        results = []
        for width, prefix in [(64, b"\xff\xf8"), (32, b"\xff\xf7")]:
            key = f"project-{name}-{width}"
            data = prefix + frame(group)
            (output / f"{key}.in").write_bytes(data)
            expected = run([reference], output / f"{key}.ada", data)
            lines = expected.splitlines()
            stage, reached, sources, reports = map(int, lines[0].split())
            at = 1 + reached
            for _ in range(sources):
                count = int(lines[at].split()[-1])
                at += 1
                for row in lines[at:at + count]:
                    fields = row.split()
                    edges += fields[0] != b"0"
                    inactive += stage > 0 and fields[1] == b"0"
                nodes += count
                at += count
            if stage == 2:
                scopes, decls = map(int, lines[at].split())
                at += 1 + scopes + decls
            codes = [int(line.split()[0]) for line in lines[at:]]
            wanted = controls.get(name)
            if name.startswith("resolution-") and stage != 2:
                raise ValueError(f"{key}: did not reach resolution")
            if name.startswith(("resolution-retired-", "resolution-successor-")) and 696 not in codes:
                raise ValueError(f"{key}: did not diagnose a removed member")
            if width == 64:
                wanted = {"hosted-io": [], "range": [], "platform-riscv-timer": [15]}.get(name, wanted)
            if len(codes) != reports or (wanted is not None and codes != wanted):
                raise ValueError(f"{key}: unexpected diagnostics {codes}")
            if name in ("alias-dir", "back", "fifo") and reached != {"alias-dir": 1, "back": 2, "fifo": 4}[name]:
                raise ValueError(f"{key}: wrong number of modules")
            stages[stage] += 1
            modules += reached
            files += sources
            issues += reports
            results.append(expected)
            digest.update(expected)
            for tag, command in programs.items():
                path = output / f"{key}.{tag}"
                if run(command, path, data) != expected:
                    raise ValueError(f"{path} differs from {key}.ada")
        if name == "width" and results[0] == results[1]:
            raise ValueError("the two widths selected the same declaration")
    if not all(stages) or not issues:
        raise ValueError("incomplete project comparison")
    print("projects", stages, "modules", modules, "files", files, "edges", edges,
          "nodes", nodes, "inactive", inactive, "reports", issues, digest.hexdigest())


def compare_checks(reference, programs, output, *, bodies=False):
    label = "expressions" if bodies else "types"
    groups = expression_cases.cases(host) if bodies else type_cases.cases()
    header64 = 65524 if bodies else 65526
    bindings = expressions = calls = 0
    digest = hashlib.sha256()
    accepted = rejected = reports = differences = 0
    names = set()
    for name, group in groups:
        if name in names:
            raise ValueError(f"{label}: duplicate comparison group {name}")
        names.add(name)
        answers = []
        for width, header in ((64, header64), (32, header64 - 1)):
            key = f"{label}-{name}-{width}"
            data = header.to_bytes(2, "big") + frame(group)
            (output / f"{key}.in").write_bytes(data)
            expected = run([reference], output / f"{key}.ada", data)
            lines = expected.splitlines()
            issues = int(lines[0])
            if issues:
                if len(lines) != issues + 1:
                    raise ValueError(f"{key}: incomplete refusal")
                rejected += 1
                reports += issues
            else:
                if len(lines) < 2:
                    raise ValueError(f"{key}: no checked nodes")
                if bodies:
                    # Each binding starts with its declaration id, each
                    # expression with a source and node id. Read to the
                    # first expression using the Ada declaration count.
                    count = int(lines[1])
                    if len(lines) < count + 2:
                        raise ValueError(f"{key}: incomplete binding table")
                    bindings += count
                    for line in lines[2 + count:]:
                        _, _, kind, *_ = map(int, line.split())
                        expressions += 1
                        calls += kind in (33, 34)
                accepted += 1
            for tag, command in programs.items():
                path = output / f"{key}.{tag}"
                if run(command, path, data) != expected:
                    raise ValueError(f"{path} differs from {key}.ada")
            answers.append(expected)
            digest.update(expected)
        differences += answers[0] != answers[1]
    if not accepted or not rejected or not differences:
        raise ValueError("need successful, refused and target-dependent type checks")
    if bodies:
        if not bindings or not expressions or not calls:
            raise ValueError("incomplete expression comparison")
        print(bindings, "bindings", expressions, "typed nodes", calls, "applications")
    print("expressions" if bodies else "declarations", accepted, "accepted", rejected, "rejected", reports,
          "reports", differences, "target differences", digest.hexdigest(), flush=True)


def compare_instances(reference, programs, output, *, flow=False):
    label = "flow" if flow else "instances"
    groups = flow_cases.cases(host) if flow else instance_cases.cases(host)
    origins = set()

    # Interning order is private. Compare the multiset of records by
    # semantic key. Neither entry order inside a record nor diagnostic
    # order on a refusal may be normalized.
    def records(data):
        lines = data.splitlines(keepends=True)
        if int(lines[0]):
            if len(lines) != int(lines[0]) + 1:
                raise ValueError("incomplete instance refusal")
            return data
        return lines[0] + b"".join(sorted(lines[1:]))

    counts = [0] * 6
    accepted = rejected = reports = differences = 0
    digest = hashlib.sha256()
    names = set()
    for name, group in groups:
        if name in names:
            raise ValueError(f"duplicate instance group {name}")
        names.add(name)
        answers = []
        for width, header in ((64, 65522), (32, 65521)):
            key = f"{label}-{name}-{width}"
            data = header.to_bytes(2, "big") + frame(group)
            (output / f"{key}.in").write_bytes(data)
            expected = records(run([reference], output / f"{key}.ada", data))
            lines = expected.splitlines()
            issues = int(lines[0])
            if issues:
                rejected += 1
                reports += issues
            else:
                accepted += 1
                for line in lines[1:]:
                    counts[int(line.split()[0])] += 1
            if name.startswith("set-"):
                _, shape, actual, claimed = name.split("-")
                if not issues:
                    origins.add((width, shape, int(actual), int(claimed)))
                elif issues != 1 or lines[1].split()[0] != b"316":
                    raise ValueError(f"{key}: expected a return-source disagreement")
            if name == "reverse" and (issues or not any(
                    line.split()[0] == b"4" for line in lines[1:])):
                raise ValueError("missing imported scalar selection")
            if name == "reverse-broken" and not issues:
                raise ValueError("unchecked imported provider")
            for tag, command in programs.items():
                path = output / f"{key}.{tag}"
                if records(run(command, path, data)) != expected:
                    raise ValueError(f"{path} differs from {key}.ada")
            answers.append(expected)
            digest.update(expected)
        differences += answers[0] != answers[1]
    if flow:
        required = {(width, shape, mask, mask) for width in (32, 64)
                    for shape in ("ptr", "slice") for mask in range(1, 8)}
        if origins != required or sum(n.startswith("set-") for n in names) != 112 or not counts[5]:
            raise ValueError(f"incomplete origin or effect comparison: {origins ^ required}")
    elif not all(counts[1:]) or not rejected or not differences:
        raise ValueError("incomplete instance comparison")
    print(label, accepted, "accepted", rejected, "rejected", reports,
          "reports", differences, "target differences", counts[1:], digest.hexdigest(),
          flush=True)


@contextmanager
def probe_stack(programs, output, mib):
    """Keep the caller-owned analysis tables off the parser's stack budget."""
    stack = mib << 20
    probes = dict(programs)
    probes["arm64"] = ["qemu-aarch64", "-s", str(stack), output / "arm64"]
    soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
    if soft != resource.RLIM_INFINITY and soft < stack:
        resource.setrlimit(resource.RLIMIT_STACK, (stack, hard))
    try:
        yield probes
    finally:
        resource.setrlimit(resource.RLIMIT_STACK, (soft, hard))


def compare(refine, reference, output, resolution_only=False, projects_only=False, semantics_only=False, types_only=False, expressions_only=False, instances_only=False, flow_only=False, scalar_only=False, lowering_only=False, liveness_only=False, layout_only=False, transport_only=False, specialization_only=False, inlining_only=False, slots_only=False, bits_only=False, local_only=False, proof_only=False, motion_only=False, vectors_only=False, aggregates_only=False, pipeline_only=False, abi_only=False, placement_only=False, allocation_only=False, static_only=False, routines_only=False, debug_only=False, emission_only=False, riscv_only=False, rv64_only=False, cortex_only=False, native_only=False):
    if vocabulary.REMOVED.read_text() != vocabulary.members():
        raise ValueError("stale removed members, run python3 compiler/landin/vocabulary.py")
    if vocabulary.OUTPUT.read_text() != vocabulary.vocabulary():
        raise ValueError("stale scanner vocabulary, run python3 compiler/landin/vocabulary.py")
    if vocabulary.KINDS.read_text() != vocabulary.syntax_kinds():
        raise ValueError("stale syntax kinds, run python3 compiler/landin/vocabulary.py")
    if vocabulary.CATALOGUE.read_text() != vocabulary.catalogue():
        raise ValueError("stale diagnostic catalogue, run python3 compiler/landin/vocabulary.py")
    # Private probes keep the largest fixture and its entire syntax
    # table in caller-owned arrays. Leave the compiler stack unchanged.
    stack = 192 * 1024 * 1024
    output.mkdir()
    programs = {}
    for arch, target in [("x86_64", "x86-64"), ("arm64", "arm64")]:
        if not native_only:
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

    # The rooted checker keeps the instance views in caller storage.
    # Limit the extra stack to those probes. Parser depth controls below
    # still run at the original stack limit.
    semantic = dict(programs)
    semantic["arm64"] = ["qemu-aarch64", "-s", str(32 << 20), output / "arm64"]
    soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
    if soft != resource.RLIM_INFINITY and soft < 32 << 20:
        resource.setrlimit(resource.RLIMIT_STACK, (32 << 20, hard))
    try:
        if cortex_only or rv64_only or riscv_only or emission_only or debug_only or routines_only or static_only or allocation_only or placement_only or abi_only or not any((
                resolution_only, projects_only, types_only, expressions_only, instances_only,
                flow_only, scalar_only, lowering_only, liveness_only, layout_only, transport_only,
                specialization_only, inlining_only, slots_only, bits_only, local_only, proof_only,
                motion_only, vectors_only, aggregates_only, pipeline_only)):
            readers = dict(semantic)
            if not native_only:
                for arch in ("x86_64", "arm64"):
                    cached = py_compile.compile(str(output / f"{arch}.py"), doraise=True)
                    readers[arch + "-python"] = PYTHON + [cached]
            with probe_stack(readers, output, 512) as probes:
                if cortex_only or not (rv64_only or riscv_only or emission_only or debug_only or routines_only or static_only or abi_only or placement_only or allocation_only):
                    import cortex_cases
                    cortex_cases.compare(reference, probes, output, host, frame, run)
                if cortex_only:
                    return
                if rv64_only or not (riscv_only or emission_only or debug_only or routines_only or static_only or abi_only or placement_only or allocation_only):
                    import rv_hosted
                    rv_hosted.compare(reference, probes, output, host, frame, run)
                if rv64_only:
                    return
                if riscv_only or not (emission_only or debug_only or routines_only or static_only or abi_only or placement_only or allocation_only):
                    rv_cases.compare(reference, probes, output, host, frame, run)
                if riscv_only:
                    return
                if emission_only or not (debug_only or routines_only or static_only or abi_only or placement_only or allocation_only):
                    emission_cases.compare(reference, probes, output, host, frame, run)
                if emission_only:
                    return
                if debug_only or not (routines_only or static_only or abi_only or placement_only or allocation_only):
                    debug_cases.compare(reference, probes, output, host, frame, run)
                if debug_only:
                    return
                if routines_only or not (static_only or abi_only or placement_only or allocation_only):
                    routine_cases.compare(reference, probes, output, host, frame, run)
                    routine_cases.compare(reference, probes, output, host, frame, run, arm=True)
                if routines_only:
                    return
                if not abi_only and not placement_only and not allocation_only:
                    static_cases.compare(reference, probes, output, host, frame, run)
                if static_only:
                    return
                if not abi_only and not placement_only:
                    allocation_cases.compare(reference, probes, output, host, frame, run)
                if not abi_only and not allocation_only:
                    placement_cases.compare(reference, probes, output, host, frame, run)
                if not placement_only and not allocation_only:
                    target_abi_cases.compare(reference, probes, output, host, frame, run)
                    abi_cases.compare(reference, probes, output, host, frame, run)
        if allocation_only or placement_only or abi_only:
            return
        if pipeline_only or not any((
                resolution_only, projects_only, types_only, expressions_only, instances_only,
                flow_only, scalar_only, lowering_only, liveness_only, layout_only, transport_only,
                specialization_only, inlining_only, slots_only, bits_only, local_only, proof_only,
                motion_only, vectors_only, aggregates_only)):
            readers = dict(semantic)
            for arch in ("x86_64", "arm64"):
                cached = py_compile.compile(str(output / f"{arch}.py"), doraise=True)
                pipeline_cases.controls(output / f"{arch}.py", host, frame)
                readers[arch + "-python"] = PYTHON + [cached]
            with probe_stack(readers, output, 512) as probes:
                pipeline_cases.compare(reference, probes, output, host, frame, run)
        if pipeline_only:
            return
        if aggregates_only or not any((
                resolution_only, projects_only, types_only, expressions_only, instances_only,
                flow_only, scalar_only, lowering_only, liveness_only, layout_only, transport_only,
                specialization_only, inlining_only, slots_only, bits_only, local_only, proof_only,
                motion_only, vectors_only)):
            readers = dict(semantic)
            for arch in ("x86_64", "arm64"):
                aggregate_cases.controls(output / f"{arch}.py", host, frame)
                cached = py_compile.compile(str(output / f"{arch}.py"), doraise=True)
                readers[arch + "-python"] = PYTHON + [cached]
            with probe_stack(readers, output, 320) as probes:
                aggregate_cases.compare(reference, probes, output, host, frame, run)
        if aggregates_only:
            return
        if vectors_only or not any((
                resolution_only, projects_only, types_only, expressions_only, instances_only,
                flow_only, scalar_only, lowering_only, liveness_only, layout_only, transport_only,
                specialization_only, inlining_only, slots_only, bits_only, local_only, proof_only, motion_only)):
            readers = dict(semantic)
            for arch in ("x86_64", "arm64"):
                vector_cases.controls(output / f"{arch}.py", host, frame)
                cached = py_compile.compile(str(output / f"{arch}.py"), doraise=True)
                readers[arch + "-python"] = PYTHON + [cached]
            with probe_stack(readers, output, 320) as probes:
                vector_cases.compare(reference, probes, output, host, frame, run)
        if vectors_only:
            return
        if motion_only or not any((
                resolution_only, projects_only, types_only, expressions_only, instances_only,
                flow_only, scalar_only, lowering_only, liveness_only, layout_only, transport_only,
                specialization_only, inlining_only, slots_only, bits_only, local_only, proof_only)):
            readers = dict(semantic)
            for arch in ("x86_64", "arm64"):
                motion_cases.controls(output / f"{arch}.py", host, frame)
                cached = py_compile.compile(str(output / f"{arch}.py"), doraise=True)
                readers[arch + "-python"] = PYTHON + [cached]
            with probe_stack(readers, output, 288) as probes:
                motion_cases.compare(reference, probes, output, host, frame, run)
        if motion_only:
            return
        if proof_only or not any((
                resolution_only, projects_only, types_only, expressions_only, instances_only,
                flow_only, scalar_only, lowering_only, liveness_only, layout_only, transport_only,
                specialization_only, inlining_only, slots_only, bits_only, local_only)):
            observed = local_reference.build(output / "proof-observation", reference, proofs=True)
            # Each request still gets a fresh process. Compile each
            # deterministic translation once for this many invocations.
            readers = dict(semantic)
            for arch in ("x86_64", "arm64"):
                script = output / f"{arch}.py"
                proof_cases.controls(script, host, frame)
                cached = py_compile.compile(str(script), doraise=True)
                readers[arch + "-python"] = PYTHON + [cached]
            with probe_stack(readers, output, 224) as probes:
                proof_cases.compare(observed, probes, output, host, frame, run)
        if proof_only:
            return
        if local_only or not any((
                resolution_only, projects_only, types_only, expressions_only, instances_only,
                flow_only, scalar_only, lowering_only, liveness_only, layout_only, transport_only,
                specialization_only, inlining_only, slots_only, bits_only)):
            observed = local_reference.build(output / "observation", reference)
            for arch in ("x86_64", "arm64"):
                local_cases.controls(output / f"{arch}.py", host, frame)
            with probe_stack(semantic, output, 160) as probes:
                local_cases.compare(observed, probes, output, host, frame, run)
        if local_only:
            return
        if bits_only or not any((
                resolution_only, projects_only, types_only, expressions_only, instances_only,
                flow_only, scalar_only, lowering_only, liveness_only, layout_only, transport_only,
                specialization_only, inlining_only, slots_only)):
            for arch in ("x86_64", "arm64"):
                bit_cases.controls(output / f"{arch}.py", host, frame)
            with probe_stack(semantic, output, 96) as bits:
                bit_cases.compare(reference, bits, output, host, frame, run)
        if bits_only:
            return
        if slots_only or not any((
                resolution_only, projects_only, types_only, expressions_only, instances_only,
                flow_only, scalar_only, lowering_only, liveness_only, layout_only, transport_only,
                specialization_only, inlining_only)):
            for arch in ("x86_64", "arm64"):
                slot_cases.controls(output / f"{arch}.py", host, frame)
            with probe_stack(semantic, output, 96) as slots:
                slot_cases.compare(reference, slots, output, host, frame, run)
        if slots_only:
            return
        if inlining_only or not any((
                resolution_only, projects_only, types_only, expressions_only, instances_only,
                flow_only, scalar_only, lowering_only, liveness_only, layout_only, transport_only,
                specialization_only)):
            for arch in ("x86_64", "arm64"):
                inlining_cases.controls(output / f"{arch}.py", host, frame)
            with probe_stack(semantic, output, 96) as inlined:
                inlining_cases.compare(reference, inlined, output, host, frame, run)
        if inlining_only:
            return
        if specialization_only or not any((
                resolution_only, projects_only, types_only, expressions_only, instances_only,
                flow_only, scalar_only, lowering_only, liveness_only, layout_only, transport_only)):
            for arch in ("x86_64", "arm64"):
                specialization_cases.controls(output / f"{arch}.py", host, frame)
            with probe_stack(semantic, output, 64) as specialized:
                specialization_cases.compare(reference, specialized, output, host, frame, run)
        if specialization_only:
            return
        if transport_only or not (resolution_only or projects_only or types_only or
                                  expressions_only or instances_only or flow_only or
                                  scalar_only or lowering_only or liveness_only or layout_only):
            for arch in ("x86_64", "arm64"):
                transport_cases.controls(output / f"{arch}.py", host, frame)
            # Two independent units keep the original available on a short fill.
            with probe_stack(semantic, output, 64) as transport:
                lowering_cases.compare(reference, transport, output, host, frame, run,
                                       transport=True, refine=refine)
        if transport_only:
            return
        if layout_only or not (resolution_only or projects_only or types_only or
                               expressions_only or instances_only or flow_only or
                               scalar_only or lowering_only or liveness_only):
            for arch in ("x86_64", "arm64"):
                layout_cases.controls(output / f"{arch}.py")
            # Layout holds the graph, permutation and decision buffer
            # alongside the lowered unit. Scope the extra stack to it.
            with probe_stack(semantic, output, 48) as layout:
                lowering_cases.compare(reference, layout, output, host, frame, run, layout=True,
                                       refine=refine)
        if layout_only:
            return
        if liveness_only or not (resolution_only or projects_only or types_only or
                                 expressions_only or instances_only or flow_only or scalar_only or lowering_only):
            for arch in ("x86_64", "arm64"):
                liveness_cases.controls(output / f"{arch}.py")
            # The graph and intervals coexist with the full instruction
            # table, which now carries source loop depth for each call.
            with probe_stack(semantic, output, 48) as live:
                lowering_cases.compare(reference, live, output, host, frame, run, analysis=True)
        if liveness_only:
            return
        if lowering_only or not (resolution_only or projects_only or types_only or
                                 expressions_only or instances_only or flow_only or scalar_only):
            lowering_cases.compare(reference, semantic, output, host, frame, run)
        if lowering_only:
            return
        if scalar_only or not (resolution_only or projects_only or types_only or
                               expressions_only or instances_only or flow_only):
            scalar_cases.compare(refine, reference, semantic, output, host, frame, run)
        if scalar_only:
            return
        if flow_only or not (resolution_only or projects_only or types_only or expressions_only or instances_only):
            compare_instances(reference, semantic, output, flow=True)
        if flow_only:
            return
        if instances_only or not (resolution_only or projects_only or types_only or expressions_only):
            compare_instances(reference, semantic, output)
        if instances_only:
            return
        if not (resolution_only or projects_only or types_only):
            compare_checks(reference, semantic, output, bodies=True)
        if expressions_only:
            return
        if not (resolution_only or projects_only):
            compare_checks(reference, semantic, output)
        if types_only:
            return
    finally:
        resource.setrlimit(resource.RLIMIT_STACK, (soft, hard))
    if not resolution_only:
        compare_projects(reference, programs, output)
    if projects_only:
        return
    compare_resolution(reference, programs, output)
    if resolution_only or semantics_only:
        return

    data = b"\xff\xfa"
    expected = run([reference], output / "catalogue.ada", data)
    if not expected or int(expected.splitlines()[0]) != len(expected.splitlines()) - 1:
        raise ValueError("incomplete diagnostic catalogue")
    for tag, command in programs.items():
        path = output / f"catalogue.{tag}"
        if run(command, path, data) != expected:
            raise ValueError(f"{path} differs from catalogue.ada")
    print("catalogue", len(expected.splitlines()) - 1, hashlib.sha256(expected).hexdigest())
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
                                ("modules", b"\xff\xfc", modules()),
                                ("body-files", b"\xff\xfc", body_files()),
                                *((f"body-{n}", b"\xff\xfc", body_limits(n))
                                  for n in (127, 128, 129)),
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
    # Wide frames need the larger stack. Keep nesting-limit
    # comparisons above on the normal native and emulator stacks.
    programs["arm64"][1:1] = ["-s", str(stack)]
    soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
    if soft != resource.RLIM_INFINITY and soft < stack:
        resource.setrlimit(resource.RLIMIT_STACK, (stack, hard))

    required = list(corpus())
    covered = {name for name, _ in required}
    extra = [(str(path).encode(), path.read_bytes())
             for path in sorted(FIXTURES.rglob("*.ldn")) if str(path).encode() not in covered]
    for label, files in [("audit", audit()), ("recovery", recovery()), ("damaged", damaged_declarations()),
                         ("truncations", list(truncations())), ("corpus", required),
                         ("remaining", extra)]:
        digest_tree = hashlib.sha256()
        length_tree = 0
        for i, group in enumerate(modules_in_batches(files)):
            name = f"{label}-{i}"
            data = b"\xff\xfb" + frame(group, wide=True)
            (output / f"{name}.in").write_bytes(data)
            expected = run([reference], output / f"{name}.ada", data)
            if expected.count(b" PROGRAM [") != len(group) or expected.count(b"\nD ") != len(group):
                raise ValueError(f"incomplete {name} reference")
            for tag, command in programs.items():
                if label in ("remaining", "truncations") and tag.endswith("-python"):
                    continue
                path = output / f"{name}.{tag}"
                if run(command, path, data) != expected:
                    raise ValueError(f"{path} differs from {name}.ada")
            digest_tree.update(expected)
            length_tree += len(expected)
            print(name, "matched", len(group), flush=True)
        print(label, len(files), "files", sum(len(t) for _, t in files), "source bytes",
              length_tree, "output bytes", digest_tree.hexdigest(), flush=True)

    print(total, "snapshots", length, "bytes", total + length, "positions", digest.hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("output", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--resolution-only", action="store_true")
    mode.add_argument("--projects-only", action="store_true")
    mode.add_argument("--semantics-only", action="store_true")
    mode.add_argument("--types-only", action="store_true")
    mode.add_argument("--scalar-only", action="store_true")
    mode.add_argument("--specialization-only", action="store_true")
    mode.add_argument("--motion-only", action="store_true")
    mode.add_argument("--pipeline-only", action="store_true")
    mode.add_argument("--static-only", action="store_true")
    mode.add_argument("--debug-only", action="store_true")
    mode.add_argument("--emission-only", action="store_true")
    mode.add_argument("--routines-only", action="store_true")
    mode.add_argument("--riscv-only", action="store_true")
    mode.add_argument("--cortex-only", action="store_true")
    mode.add_argument("--rv64-only", action="store_true")
    mode.add_argument("--allocation-only", action="store_true")
    mode.add_argument("--placement-only", action="store_true")
    mode.add_argument("--abi-only", action="store_true")
    mode.add_argument("--aggregates-only", action="store_true")
    mode.add_argument("--vectors-only", action="store_true")
    mode.add_argument("--proof-only", action="store_true")
    mode.add_argument("--local-only", action="store_true")
    mode.add_argument("--bits-only", action="store_true")
    mode.add_argument("--slots-only", action="store_true")
    mode.add_argument("--inlining-only", action="store_true")
    mode.add_argument("--transport-only", action="store_true")
    mode.add_argument("--layout-only", action="store_true")
    mode.add_argument("--liveness-only", action="store_true")
    mode.add_argument("--lowering-only", action="store_true")
    mode.add_argument("--flow-only", action="store_true")
    mode.add_argument("--instances-only", action="store_true")
    mode.add_argument("--expressions-only", action="store_true")
    parser.add_argument("--native-only", action="store_true",
                        help="compare compiled probes on both architectures without the historical Python translation")
    args = parser.parse_args()
    if args.native_only and not (args.debug_only or args.routines_only):
        parser.error("--native-only requires --debug-only or --routines-only")
    compare(args.refine.resolve(), args.reference.resolve(), args.output.resolve(), args.resolution_only, args.projects_only, args.semantics_only, args.types_only, args.expressions_only, args.instances_only, args.flow_only, args.scalar_only, args.lowering_only, args.liveness_only, args.layout_only, args.transport_only, args.specialization_only, args.inlining_only, args.slots_only, args.bits_only, args.local_only, args.proof_only, args.motion_only, args.vectors_only, args.aggregates_only, args.pipeline_only, args.abi_only, args.placement_only, args.allocation_only, args.static_only, args.routines_only, args.debug_only, args.emission_only, args.riscv_only, args.rv64_only, args.cortex_only, args.native_only)
