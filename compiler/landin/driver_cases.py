"""Build the independent driver and retain both sides of each native comparison."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import difflib
import hashlib
import json
import os
import platform
import re
import signal
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from files_cases import PLATFORM, ROOT
import stack_reports_cases as stack

sys.path.insert(0, str(ROOT / 'scripts'))
import lane_refine  # noqa: E402
import build_identity  # noqa: E402

sys.path.insert(0, str(ROOT / 'compiler/tests'))
import fixture_meta  # noqa: E402

FIXTURES = ROOT / 'compiler/tests/fixtures'
CONSTANT = 'runtime/constant-return-exits-with-its-code'


def stage_library(out, driver, installed):
    """Keep both executables under one prefix, including paths in diagnostics."""
    if installed:
        prefix = driver.resolve().parents[1]
        for folder in ('lib', 'libexec'):
            shutil.copytree(prefix / folder, out / folder)
    else:
        (out / 'lib').mkdir()
        (out / 'lib/landin').symlink_to(ROOT, target_is_directory=True)


def metadata(path, mode):
    """Use the bootstrap build inputs and the same documented explanation sources."""
    sys.path.insert(0, str(ROOT))
    import check
    revision, digest, dirty, mode, version = build_identity.identity(ROOT, mode)
    triplet = subprocess.check_output(['gcc', '-dumpmachine'], text=True).strip()
    names = ' '.join(name for name, _, _ in build_identity.split_commands(ROOT))
    external = ROOT / 'compiler/ada/src/driver/landin-commands-external.ads'
    protocol, = re.findall(r'Description_Format\s*:\s*constant String := "([^"]+)";',
                           external.read_text())
    fields = dict(shipped=names, protocol=protocol, digest=digest, revision=revision, mode=mode,
                  release=version, triplet=triplet)
    sections, problems = check.explanation_sections()
    if problems:
        raise ValueError(problems)
    rows = check.catalogue_rows()
    lines = ['import compiler/landin/driver', '', 'identity: driver.identity = (']
    for key, value in fields.items():
        lines.append(f'    {key}: {json.dumps(value)},')
    lines += [f'    dirty: {str(dirty).lower()})', '',
              f'explanations: [{len(rows)}]driver.explanation = [']
    for row in rows:
        code = row['code']
        _, prose, example = sections[code]
        sample = check.EXPLANATION_FIXTURES.get(code)
        fixture = check.fixture_example_text(sample[1]) if sample else ''
        values = dict(code=code, prose=prose, example=example, fixture=fixture)
        lines.append('    (' + ', '.join(f'{k}: {json.dumps(v, ensure_ascii=False)}'
                                         for k, v in values.items()) + '),')
    lines[-1] = lines[-1][:-1] + ']'
    path.write_text('\n'.join(lines) + '\n')


def build(refine, out):
    # Link only the platform primitives already used by the host probes.
    names = ('file_identity', 'format_replace', 'executable', 'publication',
             'tool_process', 'channel', 'resource_usage')
    objects = []
    for name in names:
        source = PLATFORM / f'landin_{name}.c'
        obj = out / (source.stem + '.o')
        subprocess.run(['cc', '-O2', '-c', source, '-o', obj], check=True)
        objects.append(obj)
    subprocess.run(['ar', 'rcs', out / 'libhostfiles.a', *objects], check=True)
    # The driver, its split tools and citations share the bootstrap digest.
    identity = out / 'identity.ldn'
    metadata(identity, 'release' if 'release' in Path(refine).parts else 'debug')
    exe = out / 'independent'
    subprocess.run([*lane_refine.command(refine, 'compile'), '--root=.', '--library=.',
                    '--link=libc', '-L', out, 'compiler/landin/native_driver/main.ldn', identity, '-o', exe],
                   cwd=ROOT, timeout=900, check=True)
    return exe


def source(fixture):
    return (FIXTURES / fixture / 'main.ldn').read_bytes()


def loan_cases():
    """Compare the complete L0315 note, including which part the live view holds."""
    declarations = """pair: type = struct
    a: u32
    b: u32
end pair
space: type = struct
    nested: pair
end space
via: type = struct
    shared: ptr mut pair
end via
field: (inout value: u32) -> (p: ptr mut u32 from value) =
    p = addr value
end field
both: (inout value: pair) -> (p: ptr mut u32 from value) =
    p = addr value.b
end both
"""
    for name, binding, argument in (
            ('a-first', 'first := if which then field(state.nested.a) else field(state.nested.b) end if',
             'both(state.nested)'),
            ('b-first', 'first := if which then field(state.nested.b) else field(state.nested.a) end if',
             'both(state.nested)'),
            ('copied', 'choice := if which then field(state.nested.a) else field(state.nested.b) end if\n'
             '    first := choice', 'both(state.nested)'),
            # Replacing an older local forces the loan prefix to be copied.
            ('retained', 'mut older: u32 = 0\n'
             '    first := if which then field(state.nested.a) else field(state.nested.b) end if\n'
             '    older += 1', 'both(state.nested)'),
            ('enclosing', 'mut first := both(state.nested)\n'
             '    if which then first = field(state.nested.b) end if', 'field(state.nested.b)')):
        yield name, (declarations + f"""
use: (inout state: space, which: bool) -> (n: u32) =
    {binding}
    second := {argument}
    n = first.val + second.val
end use
public main: () -> (code: i32) =
    mut state: space = zeroed
    code = i32(use(state, true))
end main
""").encode()
    yield 'descriptor', (declarations + """
mut spare: pair = zeroed
public main: () -> (code: i32) =
    mut local: via = (shared: addr spare)
    first := field(local.shared.val.a)
    second := field(local.shared.val.b)
    code = i32(first.val + second.val)
end main
""").encode()


def parity_cases(library):
    """Compare the complete reports, including the related source spans."""
    check = ['check', library, 'main.ldn']
    result_arm = """box: type = struct
    value: u32
end box
split: () -> (x: box, y: box) =
    x = (value: 1)
    y = (value: 2)
end split
stop_here: () -> none = return end stop_here
one: atom
two: atom
kind: type = one | two
pick: (which: bool, k: kind, r: u32) -> (n: u32) =
    (x: x, y: y) := split()
    first := {value}
    n = first.value
end pick
"""
    nested = 'if which then x else y end if'
    bad_field = 'if which then r.value else x end if'
    for name, value in (
        ('result-arm', nested),
        ('result-arm-if-if', f'if which then {nested} else y end if'),
        ('result-arm-if-match', 'if which then match k one: x two: y end match else y end if'),
        ('result-arm-elsif', f'if which then {nested} elsif which then x else y end if'),
        ('result-arm-match-if', f'match k one: {nested} two: y end match'),
        ('result-arm-both', f'if which then {nested} else if which then y else x end if end if'),
        # A failed first answer ends inference before a later result name.
        ('result-arm-bad-match', 'match k one: n.value two: x end match'),
        ('result-arm-bad-if', bad_field),
        ('result-arm-bad-nested', f'if which then {bad_field} else y end if'),
        ('result-arm-bad-operator', 'if which then 1 + true else x end if'),
        ('result-arm-none', 'if which then stop_here() else x end if'),
        # A refused descriptor also precedes contextual checks and flow.
        ('result-arm-condition', 'if 3 then x else y end if'),
        ('result-arm-statement', 'if which then\n        z: bool = 3\n        x\n    else y end if'),
        ('result-arm-return', 'if which then return else x end if'),
        ('result-arm-read', f'if which then {nested} else n.value end if'),
    ):
        yield name, check, result_arm.format(value=value).encode(), 1
    # Operand mismatches preserve the inferred type and its flow effects.
    # A failed field selection leaves no type, so the sink stays available.
    for name, value in (
        ('inferred-left-read', '1.5 + n'),
        ('inferred-left-comparison', '1.5 == n'),
        ('inferred-left-bool', '1 == flag(n)'),
        ('inferred-left-consumption', '1.5 + eat(s)'),
        ('inferred-left-comparison-consumption', '1.5 == eat(s)'),
        # A refused numeric tree still had a family before the operator
        # required a width. Check both operand orders and nested results.
        ('inferred-negated-left', '-(1.5) + n'),
        ('inferred-negated-right', 'n + -1.5'),
        ('inferred-complement-left', '~1 == flag(n)'),
        ('inferred-complement-right', 'flag(n) == ~1'),
        ('inferred-compound-left', '((1 + 2) * 3) == flag(n)'),
        ('inferred-compound-right', 'flag(n) == (1 << 2)'),
        ('inferred-nested-negation', '-(n + -1.5)'),
        ('inferred-compound-consumption-left', '-(1.5 + 2.5) == eat(s)'),
        ('inferred-compound-consumption-right', 'eat(s) + (-(1.5 + 2.5))'),
        ('inferred-logical-left', '(1 + 2) and flag(n)'),
        ('inferred-logical-right', 'flag(eat(s)) or ~1'),
        ('inferred-logical-zeroed', 'zeroed and flag(n)'),
        ('inferred-nonnumeric-left', '"x" + n'),
        ('inferred-invalid-shift', 'n + (1.5 << 2.5)'),
        ('inferred-read', 'n + true'),
        ('inferred-comparison', 'n == true'),
        ('inferred-consumption', 'eat(s) + true'),
        ('inferred-arm-consumption', 'if which then eat(s) + true else 4 end if'),
        ('inferred-bad-selection', 'if which then n.value else eat(s) end if'),
    ):
        yield name, check, f"""box: type = struct
    value: u32
end box
eat: (sink b: box) -> (n: u32) = n = b.value end eat
flag: (x: u32) -> (b: bool) = b = x == 0 end flag
pick: (which: bool, sink s: box) -> (n: u32) =
    t := {value}
    n = eat(s)
end pick
""".encode(), 1
    # Argument conventions and recovery are checked even when an
    # inferred initializer has no type and therefore no flow facts.
    for name, value in (
        ('sink-right', 'true + eat(make())'),
        ('sink-left', 'eat(make()) == q'),
        ('sink-distinct', 'tg + eat(make())'),
        ('sink-nested', '-nothing(eat(make()))'),
        ('sink-array', '[tg + eat(make()), n]'),
        ('sink-typed', 'eat(make()) + 1'),
        ('inout-temporary', 'true + bump(1)'),
        ('inout-immutable', 'true + bump(r)'),
        ('inout-read-only', 'true + bump(p.val)'),
        ('inout-duplicate', 'true + both(right: n, left: n)'),
        ('recovery-none', 'true + (attempt() else none)'),
    ):
        yield 'argument-' + name, check, f"""box: type = struct
    value: u32
end box
tag: type = distinct u32
make: () -> (b: box) = b = (value: 4) end make
eat: (sink b: box) -> (n: u32) = n = b.value end eat
nothing: (x: u32) -> none = _ = x end nothing
bump: (inout x: u32) -> (n: u32) = n = x end bump
both: (inout left: u32, inout right: u32) -> (n: u32) = n = left + right end both
refused: atom
attempt: () -> (n: u32) ! refused = fail refused end attempt
pick: (tg: tag, q: box, r: u32, p: ptr u32) -> (n: u32) =
    n = 0
    t := {value}
end pick
""".encode(), 1
    for name, value in (('refused', '(ar / 0) == which'), ('accepted', 'ar / 0'),
                        ('index', 'ar[ar / 0]')):
        yield 'lifted-divisor-' + name, check, f"""pick: (ar: [4]u32, which: bool) -> none =
    t := {value}
end pick
""".encode(), 1
    for name, binding in (('typed', 'm: u32 = '), ('inferred', 'm := ')):
        yield 'argument-module-' + name, check, f"""make: () -> (x: u32) = x = 1 end make
eat: (sink x: u32) -> (n: u32) = n = x end eat
{binding}eat(make()) + 1
""".encode(), 1
    for name, body in (
        ('sink-typed', 't: bool = gulp(make())'),
        ('sink-operand', 't := true + gulp(make())'),
        ('sink-flow', 't := gulp(make()) + eat(s) + eat(s)'),
        ('sink-context', 't := identity(make())\n    u: bool = t'),
        ('nested-call', 't: bool = mix(make(), eat(make()))'),
        ('nested-sink', 't := identity(identity(make()))\n    u: bool = t'),
        ('refused-sink', '_ = eat(identity(identity(make())))'),
        ('nested-flow', 't := mix(make(), mix(make(), 1)) + eat(s) + eat(s)'),
        ('nested-inout', 't: bool = identity(t: u32, x: bump(x: r))'),
        ('nested-duplicate', 't: bool = identity(identity(both(m, m)))'),
        ('nested-conflict', 't: bool = mix(t: bool, x: eat(make()), n: 1)'),
        ('sink-result', 't := identity(make())\n    u := t.zz'),
        ('inout-typed', 't: bool = bump(r)'),
        ('inout-inferred', 't := bump(x: r)\n    u: bool = t'),
        ('duplicate-typed', 't: bool = both(m, m)'),
        ('duplicate-inferred', 't := both(y: m, x: m)\n    u: bool = t'),
    ):
        yield 'generic-place-' + name, check, f"""box: type = struct
    value: u32
end box
make: () -> (b: box) = b = (value: 4) end make
eat: (sink b: box) -> (n: u32) = n = b.value end eat
mix: (t: type, sink x: t, n: u32) -> (y: u32) = y = n end mix
gulp: (t: type, sink x: t) -> (n: u32) = n = 1 end gulp
identity: (t: type, sink x: t) -> (y: t) = y = x end identity
bump: (t: type, inout x: t) -> (n: u32) = n = 1 end bump
both: (t: type, inout x: t, inout y: t) -> (n: u32) = n = 1 end both
pick: (r: u32, sink s: box) -> none =
    mut m: u32 = 0
    {body}
end pick
""".encode(), 1
    for name, body in (
        ('typed', 't: bool = gd(s, 256)'),
        ('parentheses', 't: bool = gd(s, (256))'),
        ('aggregate', 't: box = gd(s, 256)'),
        ('return', 'return gd(s, 256)'),
        ('argument', 'take(gd(s, 256))'),
        ('float', 't: bool = gd(f, 1.0e60)'),
        ('inferred', 't := gd(s, 256)\n    u: bool = t'),
        ('negative', 't: bool = gd(s, -1)'),
        ('operator', 't: bool = gd(s, s + 256)'),
        ('nested', 't: bool = gd(s, gd(s, 256))'),
    ):
        yield 'generic-range-' + name, check, f"""box: type = struct
    value: u32
end box
gd: (t: type, x: t, y: t) -> (k: t) = k = x end gd
take: (b: bool) -> none = end take
pick: (s: u8, f: f32) -> none =
    {body}
end pick
""".encode(), 1
    yield 'module-float-overflow', check, b'a: u8 = u8(1.0e400) + 300\n', 1
    for name, body in (
        ('inferred', 'u := gd(x, 256)\n    v: bool = u'),
        ('nested', 'u: bool = gd(x, gd(x, 256))'),
        ('negative', 'u: bool = gd(x, -1)'),
        ('negative-inferred', 'u := gd(x, -1)\n    v: bool = u'),
    ):
        for suffix, extra in (('', ''), ('-twice', '    h(r, s)\n')):
            yield 'instance-range-' + name + suffix, check, f"""gd: (t: type, x: t, y: t) -> (k: t) = k = x end gd
h: (t: type, x: t, s: u8) -> none =
    {body}
end h
pick: (s: u8, r: u16) -> none =
    h(s, s)
{extra}end pick
""".encode(), 1
    for name, call in (
        ('negative', 'g4(t: u32, x: -1.5, y: r, n: 1)'),
        ('wrapped', 'g4(t: u32, x: (-1.5), y: r, n: 1)'),
        ('repeated', 'g4(t: bool, x: r, y: r, n: 1)'),
        ('aggregate', 'g4(t: bool, x: r, y: q, n: 1)'),
        ('reordered', 'g4(t: bool, y: r, x: r, n: 1)'),
        ('literal', 'gp(t: bool, x: r, p: 1)'),
        ('negative-literals', 'gp(t: u32, x: -1.5, p: -1)'),
        ('member', 'g4(t: bool, x: r, y: bg.inner, n: 1)'),
        ('construction', 'g4(t: bool, x: r, y: (value: 1), n: 1)'),
        ('array', 'g4(t: bool, x: r, y: [1, 2], n: 1)'),
        ('text', 'g4(t: bool, x: r, y: "a", n: 1)'),
        ('control', 'g4(t: bool, x: r, y: if true then r else r end if, n: 1)'),
        ('referent', 'gpt(t: bool, x: addr m, y: addr m)'),
        ('element', 'ga(t: bool, x: ar, y: r)'),
    ):
        yield 'generic-conflict-' + name, check, f"""box: type = struct
    value: u32
end box
big: type = struct
    inner: box
end big
g4: (t: type, x: t, y: t, n: u32) -> (k: u32) = k = n end g4
gp: (t: type, x: t, p: ptr u32) -> (n: u32) = n = 1 end gp
gpt: (t: type, x: ptr t, y: ptr t) -> (n: u32) = n = 1 end gpt
ga: (t: type, x: [2]t, y: t) -> (n: u32) = n = 1 end ga
pick: (r: u32, q: box, bg: big) -> none =
    mut m: u32 = 0
    mut ar: [2]u8 = [1, 2]
    t: bool = {call}
end pick
""".encode(), 1
    for actual, status in (('bool', 1), ('a', 0)):
        yield 'generic-twice-' + actual, check, f"""g4: (t: type, x: t, y: t, n: u32) -> (k: u32) = k = n end g4
wrap: (a: type, v: a) -> none =
    _ = g4(t: {actual}, x: v, y: v, n: 1)
end wrap
pick: (r: u32, s: u8) -> none =
    wrap(r)
    wrap(s)
end pick
""".encode(), status
    for size, args, status in ((4, 'pair, base', 0),
                               (5, 'count: 2, pair: pair, base: base', 1)):
        yield f'generic-alias-bound-{size}', check, f"""twice: type (fixed n: u32) = [n * 2]u8
take: (fixed count: u32, pair: twice(count), base: [count]u8) -> none =
end take
pick: (pair: [{size}]u8, base: [2]u8) -> none =
    take({args})
end pick
""".encode(), status
    yield 'generic-place-imported', ['check', library, '--root=.', 'main.ldn'], b"""import helpers
one: () -> (v: u32) = v = 1 end one
pick: () -> none =
    t: bool = helpers.read(t: u32, x: helpers.take(one()))
end pick
""", 1
    for name, value in (('call', 'attempt() else none'),
                        ('operand', 'true + (attempt() else none)'),
                        ('array', '[attempt() else none, 1]')):
        yield 'module-recovery-' + name, check, f"""refused: atom
attempt: () -> (n: u32) ! refused = fail refused end attempt
m := {value}
""".encode(), 1
    yield 'array-alias-operand', check, b"""choice: type = struct
    kind: variant
        leaf |
        row: (values: [2]u8)
    end kind
end choice
size: (x: []u8) -> (n: u8) = n = x[0] end size
pick: (state: choice) -> none =
    match state.kind
        leaf: return
        row(values): if true then
            for value in values do _ = value end for
            t := true + size(values)
        end if
    end match
end pick
""", 1
    yield 'first-consumption', check, b"""eat: (sink r: u32) -> none = _ = r end eat
twice: (r: u32) -> (n: u32) =
    eat(r)
    eat(r)
    n = r
end twice
""", 1
    yield 'loop-loan', check, b"""pair: type = struct
    a: u32
    b: u32
end pair
field: (inout value: u32) -> (p: ptr mut u32 from value) =
    p = addr value
end field
both: (inout value: pair) -> (p: ptr mut u32 from value) =
    p = addr value.b
end both
use: (inout state: pair, which: bool) -> (n: u32) =
    mut first := field(state.a)
    n = 0
    while which do
        if which then first = field(state.b) end if
        second := both(state)
        n = first.val + second.val
    end while
end use
""", 1

    # A missing platform conformance leaves both the inferred result
    # and the recovery's atom set unknown.
    for name in ('run-shell', 'windows-run-programs', 'network-multicast'):
        yield 'wasi-' + name, ['compile', library, '--target=wasm32-wasi',
                               'main.ldn', '-o', 'product'], source('runtime/' + name), 1

    # Compare the emitted bytes, including names, frame slots and debug
    # identities which an execution-only test could not distinguish.
    for name, target, options in (
            ('for-iterable-evidence-traversal', 'wasm32', ['--optimize=none']),
            ('statistics-chi-squared', 'rv32', []),
            ('multiple-named-returns', 'linux-rv64', ['--debug=full']),
            ('events-close-wakes-waiter', 'linux-rv64', ['--debug=full']),
            # A named callback and repeated erased calls share their
            # original signatures outside a generic instantiation.
            ('r490-generic-static-selection-descriptors', 'linux-rv64', ['--debug=full']),
            ('r480-generic-provider-entry', 'linux-rv64', ['--debug=full']),
            ('library-shared-log', 'linux-rv64', ['--debug=full']),
            ('benchmark-game-regex-redux', 'windows-x86-64', ['--optimize=speed', '--debug=full']),
            ('codec-cross', 'windows-arm64', ['--optimize=none', '--specialize=off'])):
        args = ['compile', library, '--target=' + target, *options, 'main.ldn', '-o', 'product']
        if target != 'wasm32':
            args.append('--emit=asm')
        yield 'emission-' + name, args, source('runtime/' + name), 0


def recursive_field_cases(base):
    # Measuring node can intern cell(node) before node's layout is complete.
    cell = """cell: type (item: type) = struct
    count: u8
    items: [2]u8
end cell

"""
    value = '(count: 40, items: [2, 0])'
    for shape, field, setup, initial, argument in (
            ('direct', 'cell(node)', '', value, 'n.next'),
            ('pointer', 'ptr cell(node)', f'    c: cell(node) = {value}\n', 'addr c', 'n.next.val'),
            ('nested', 'branch', '', f'(leaf: {value})', 'n.next.leaf'),
            ('generic', 'cell(node)', '', value, 'n.next')):
        node = f"""node: type = struct
    next: {field}
    weight: u8
end node

"""
        if shape == 'nested':
            node += """branch: type = struct
    leaf: cell(node)
end branch

"""
        formal = 't: type, value: cell(t)' if shape == 'generic' else 'value: cell(node)'
        body = f"""total: ({formal}) -> (result: u8) =
    result = value.count + value.items[0]
end total

public main: () -> (code: i32) =
{setup}    n: node = (next: {initial}, weight: 1)
    code = i32(total({argument}))
end main
"""
        for order, types in (('cell-first', cell + node), ('node-first', node + cell)):
            for command, status in (('check', 0), ('run', 42)):
                name = f'recursive-field-{shape}-{order}-{command}'
                yield name, [command, *base, 'main.ldn'], (types + body).encode(), status


def cases(library_root=ROOT):
    simple = source(CONSTANT)
    trap_status = 128 + (signal.SIGTRAP if platform.machine() in ('aarch64', 'arm64') else signal.SIGILL)
    base = ['--library=' + str(library_root), '--link=libc']
    yield from recursive_field_cases(base)
    asm = ['compile', *base, '--emit=asm', 'main.ldn', '-o', 'out.s']
    reports = ['--build-report=build.json', '--stack-report=stack.json', '--stage-report=stage.json']
    for name, args in (
            ('missing-source', []),
            ('missing-value', ['-L']),
            ('missing-before-flag', ['--stdout', '-L', '--check']),
            ('detached', ['-L', 'absent']),
            ('attached', ['--check', '-Labsent']),
            ('equals', ['--stdout', '-L=absent']),
            ('repeat', ['--check', 'main.ldn', '--check']),
            ('flag-value', ['--stdout=yes']),
            ('conflict', ['--stdout', 'main.ldn', '--check']),
            ('repeat-source', ['main.ldn', 'main.ldn']),
            ('many-sources', ['--stdout', 'main.ldn', 'other.ldn']),
            ('stdin', ['-']),
            ('invalid-emit', ['--emit=invalid']),
            ('compile-option', ['--emit=asm']),
            ('warning', ['--warn=all']),
            ('invalid-warning', ['--warn=invalid']),
            ('shared', ['-q', '--color=never', '--check', '--target=linux-arm64'])):
        yield 'fmt-' + name, ['fmt', *args], simple, 2
    for mode in ('', '--check', '--stdout'):
        yield 'fmt-valid' + mode, ['fmt', *([mode] if mode else []), 'main.ldn'], (
            b'public main:()->(code:i32)=code=42 end main\n'), int(mode == '--check')
    yield 'compile-check', ['compile', '--check', 'main.ldn'], simple, 2
    yield 'check-stdout', ['check', '--stdout', 'main.ldn'], simple, 2
    for name, tail, expected in (
            ('identify', ['--identify'], 0), ('compile', ['compile'], 2),
            ('source', ['main.ldn'], 2), ('json', ['--diagnostics=json', 'compile'], 2),
            ('version', ['--version'], 2), ('alone', [], 2)):
        yield 'placement-' + name, ['--target=synthetic-32', *tail], simple, expected
    yield 'placement-unknown-target', ['--target=x', '--identify'], simple, 1
    yield 'help-empty', ['help', ''], simple, 2
    yield 'placement-output', ['-o', 'out', 'check'], simple, 2
    yield 'placement-quoted', ['--emit=asm', "one's file.ldn"], simple, 2
    yield 'before-unknown', ['--target=synthetic-32', '--wat'], simple, 2
    yield 'before-value', ['--root', 'missing', '--emit=invalid'], simple, 2
    yield 'before-repeat', ['--optimize=none', '--optimize=speed'], simple, 2
    yield 'before-directory', ['-Lmissing', '--wat', 'compile'], simple, 2
    yield 'before-warning', ['--warnings=none', '--wat'], simple, 2
    yield 'identify-operand', ['--identify', 'x'], simple, 2
    yield 'identify-command', ['compile', '--identify'], simple, 2
    yield 'identify-repeat', ['--identify', '--identify'], simple, 2
    yield 'identify-shared', ['--color=never', '--identify'], simple, 0
    yield 'directory-first', ['check', *base, 'tmp', 'main.ldn'], simple, 1
    yield 'directory-last', ['check', *base, 'main.ldn', 'tmp'], simple, 1
    yield 'directory-mixed', ['check', *base, '--root=.', 'tmp', 'main.ldn'], simple, 2
    yield 'together', [*asm, '--debug=full', *reports], simple, 0
    yield 'clock', ['check', *base, '--stage-report=stage.json', '--build-report=build.json', 'main.ldn'], simple, 0
    yield 'check-alias', ['check', *base, '--stage-report=main.ldn', 'main.ldn'], simple, 2
    yield 'check-stack', ['check', *base, '--stack-report=stack.json', 'main.ldn'], simple, 2
    yield 'response-alias', ['@request'], simple, 2
    yield 'directory', ['run', *base, '--root=.', 'entry'], simple, 42
    yield 'unrooted', ['run', *base, 'entry'], simple, 1
    for name in ('unresolved', 'configuration-only'):
        declaration = b'option absent: i32 = 1\n' if name == 'configuration-only' else b''
        yield name, ['check', *base, '--stage-report=stage.json', 'main.ldn'], (
            declaration + simple.replace(b'42', b'absent')), 1
    yield 'trap', ['run', *base, 'main.ldn'], b"""public main: () -> (code: i32) =
    compiler.unreachable()
end main
""", trap_status
    yield 'linked', ['compile', *base, *reports, 'main.ldn', '-o', 'program'], simple, 0
    yield 'configuration', ['run', *base, '--option=yes=true', 'main.ldn'], b"""option yes: bool = false
fixed if yes then
    answer: i32 = 42
else
    answer: i32 = 1
end if
public main: () -> (code: i32) =
    code = answer
end main
""", 42
    yield 'dry-reports', [*asm, '--dry-run', '--debug=full', *reports], simple, 0
    yield 'dry-link', ['compile', *base, '--dry-run', 'main.ldn', '-o', 'test'], simple, 0
    yield 'run-reports', ['run', *base, *reports, 'main.ldn'], simple, 42
    yield 'collision', [*asm, '--stage-report=out.s'], simple, 2
    library = '--library=' + str(library_root)
    for module in ('core/text', 'core/io', 'core/math', 'hosted/blocking'):
        program = b'import ' + module.encode() + b'\n' + simple
        yield 'import-' + module.replace('/', '-'), ['check', library, 'main.ldn'], program, 0
    # Exercise run with only the source and library, independently
    # of the launcher's metadata (extra roots, C linkage or run args).
    for name, status in (
            ('core-text-search-everyday', 42), ('fractional-conversions', 42),
            ('complex-signs', 42), ('filter-fractional-q15', 42),
            ('encoding-utf-3', 42), ('any-aggregate-storage', 42),
            ('checked-negation-traps', trap_status), ('hosted-system-alone', 2),
            ('benchmark-game-binary-trees', 1), ('cstring-first-nul-validation', 1),
            ('dense-lapack-symmetric-drivers-f64', 1)):
        yield name, ['run', library, 'main.ldn'], source('runtime/' + name), status
    yield 'naked-view', ['run', library, 'main.ldn'], source('runtime/assembly-naked-labels'), 42
    cortex = ['compile', library, '--target=cortex-m0', '--emit=asm', 'main.ldn', '-o', 'out.s']
    routine = b'start: () -> none =\nend start\n'
    yield 'private-entry', [*cortex, '--firmware-entry=start'], routine, 0
    yield 'missing-entry', [*cortex, '--firmware-entry=nope'], routine, 1
    yield 'wrong-entry', [*cortex, '--firmware-entry=start'], (
        b'start: (n: i32) -> none =\nend start\n'), 1
    yield 'two-locals', ['compile', library, '--target=cortex-m0', '--firmware-entry=start',
                         '--emit=asm', 'main.ldn', '-o', 'out.s'], b"""start: () -> none =
    mut first: [2304]u8 = zeroed
    mut second: [2304]u8 = zeroed
    first[20] = 3
    second[10] = first[20]
    _ = first[20] + second[10]
end start
""", 1
    yield 'argument-root', ['run', library, 'main.ldn', '--', 'one', 'input.txt'], source('runtime/hosted-system-alone'), 0
    yield 'binary-trees', ['run', library, 'main.ldn', '--', '10'], source('runtime/benchmark-game-binary-trees'), 0
    yield 'unused-provider', ['run', library, 'main.ldn'], source('runtime/hosted-assembly-reaches-no-evidence-entry'), 0
    yield 'empty-result', ['check', library, 'main.ldn'], (
        FIXTURES / 'negative/one-line-handler-without-value/program.ldn').read_bytes(), 1
    yield 'rotate', ['run', library, 'main.ldn'], source('runtime/bitwise-identities'), 42
    yield 'always-error', ['check', *base, '--color=always', 'main.ldn'], simple.replace(b'42', b'absent'), 1
    yield 'run-output', ['run', *base, '-o', 'out', 'main.ldn'], simple, 2
    yield 'always', ['check', *base, '--color=always', 'main.ldn'], simple, 0
    yield 'check-emit', ['check', *base, '--emit=asm', 'main.ldn'], simple, 2
    warning = b"""public main: () -> (code: i32) =
    mut a: i32 = 2147483647
    mut b: i32 = 1
    a = a + i32(1)
    code = a
end main
"""
    diagnostics = b"""public main: () -> (code: i32) =
    mut value: i32 = 1
    unused: i32 = 42
    code = value - 1
end main
"""
    for style in ('human', 'short', 'json'):
        flags = ['--diagnostics=' + style]
        for name, rules, status in (
                ('base', [], 0), ('all', ['--warnings=all'], 0),
                ('none', ['--warnings=none'], 0),
                ('last', ['--warn=L0326', '--warnings=none', '--deny=all',
                          '--allow=all', '--warn=L0349'], 0),
                ('promote', ['--warnings=none', '--deny=L0326'], 1),
                ('deny', ['--deny=all'], 1), ('invalid', ['--allow=L0002'], 2)):
            yield f'warning-{name}-{style}', ['check', *base, *flags, *rules, 'main.ldn'], diagnostics, status
        for name in ('r491-match-extra-paren', 'r491-public-import'):
            yield f'located-{name}-{style}', ['check', *base, *flags, 'main.ldn'], source('negative/' + name), 1
        yield 'verbose-' + style, ['check', *base, *flags, '-vv', 'main.ldn'], simple, 0
        yield 'missing-' + style, ['check', *base, *flags, 'missing.ldn'], simple, 1
        yield 'denied-' + style, [*asm, *flags, '--deny=all'], diagnostics, 1
    yield 'lossy-path', ['check', *base, '--diagnostics=json', os.fsdecode(b'bad-\xff.ldn')], warning, 0
    yield 'verbose-static', ['check', '-v', library, 'main.ldn'], simple, 0
    yield 'denied-run', ['run', *base, '--deny=all', 'main.ldn'], diagnostics, 1
    yield 'denied-color', ['check', *base, '--color=always', '--deny=all', 'main.ldn'], diagnostics, 1
    yield 'quiet', ['check', *base, '--quiet', 'main.ldn'], diagnostics, 0
    yield 'unwritten', ['run', *base, 'main.ldn'], warning, trap_status
    yield 'unwritten-color', ['run', *base, '--color=always', 'main.ldn'], warning, trap_status
    yield 'positive', ['check', *base, 'main.ldn'], source('positive/r491-loop-assignment'), 0
    yield from parity_cases(library)
    for name, data in loan_cases():
        yield 'loan-' + name, ['check', library, 'main.ldn'], data, 1
    for name in ('r491-match-extra-paren', 'r491-public-import'):
        yield name, ['check', *base, '--stage-report=stage.json', 'main.ldn'], source('negative/' + name), 1
    yield 'option', ['check', '--unknown', 'main.ldn'], simple, 2
    yield 'missing-response', ['check', '@missing'], simple, 2
    yield 'response', ['@request'], simple, 42
    yield 'dry', [*asm, '--dry-run'], simple, 0
    yield 'alias', [*asm[:-1], 'alias.ldn'], simple, 2
    yield 'missing-parent', [*asm[:-1], 'absent/a.s'], simple, 2
    yield 'root', ['run', *base, '--root=.', 'main.ldn'], (
        b'import sibling\npublic main: () -> (code: i32) =\n    code = sibling.answer()\nend main\n'), 42
    yield 'streams', ['run', *base, 'main.ldn', '--', 'space here', '@literal'], b"""
extern(c) putchar: (b: i32) -> (written: i32)
public main: () -> (code: i32) =
    _ = putchar(65)
    code = 23
end main
""", 23
    yield 'static', ['run', '--library=' + str(library_root), 'main.ldn'], simple, 42
    yield 'exe', ['compile', *base, 'main.ldn', '-o', 'program'], simple, 0
    yield 'abi', asm, source('abi/link-symbol-exports'), 0
    for name in ('fail', 'cancel'):
        yield name, ['compile', *base, *reports, '--toolchain=./tool', 'main.ldn', '-o', 'program'], simple, (
            143 if name == 'cancel' else 1)
    arithmetic = source('runtime/add-exits-with-its-sum')
    for target in ('cortex-m0', 'rv32', 'xtensa'):
        # Assembly alone has no reset entry. Lines work with or without
        # startup, and the full-debug refusal must suggest the right mode.
        flags = ['compile', f'--library={library_root}', '--target=' + target,
                 '--emit=asm', 'main.ldn', '-o', 'out.s']
        for mode, status in (('none', 0), ('lines', 0), ('full', 1)):
            args = [*flags, '--debug=' + mode]
            yield f'{target}-{mode}', args, arithmetic, status
            yield f'{target}-entry-{mode}', [*args, '--firmware-entry=reset'], (
                b'mut ticks: u32 = 1\nreset: () -> none = ticks += 1 end reset\n'), status
    private = b'mut count: u32 = 1\nstart: () -> none = count += 1 end start\n'
    mixed = b"""mut count: u32 = 1
helper: () -> none =
    count += 1
end helper
public tick: () -> none =
    helper()
end tick
unused: () -> none =
    count += 2
end unused
"""
    for target, level in (('cortex-m0', 'armv6-m'), ('cortex-m0', 'armv7e-m'),
                          ('cortex-m0', 'armv8-m.main'), ('rv32', 'rv32imc'),
                          ('xtensa', 'xtensa-esp32'), ('xtensa', 'xtensa-esp32s3')):
        flags = ['compile', library, '--target=' + target, '--level=' + level,
                 '--emit=linker-script', '--build-report=build.json', 'main.ldn']
        yield 'script-' + level, flags, private, 0
    for flag in ('--debug=lines', '--panic-map', '--stack-report=stack.json', '--keep-asm'):
        yield 'script-' + flag[2:].split('=')[0], [
            'compile', library, '--target=cortex-m0', '--emit=linker-script', flag, 'main.ldn'], private, 2
    yield 'script-stage', ['compile', library, '--target=cortex-m0', '--stage-report=stage.json',
                           '--emit=linker-script', 'main.ldn'], private, 0
    yield 'script-preview', ['compile', library, '--target=cortex-m0', '--dry-run',
                             '--emit=linker-script', 'main.ldn', '-o', 'profile.ld'], private, 0
    yield 'script-hosted', ['compile', library, '--target=linux-rv64',
                            '--emit=linker-script', 'main.ldn'], private, 2
    yield 'rv32-level-hook', ['compile', library, '--target=rv32', '--emit=asm',
                              'main.ldn', '-o', 'out.s'], (
        b'public extern(c) _landin_host_check_level: () -> none = end _landin_host_check_level\n'
        b'public main: () -> (code: i32) = code = 42 end main\n'), 0
    # Compile whole fixture modules, including the large frame and loop
    # register saves in the optimized RV64 translation of the C listings.
    for target, fixture, extra, status in (
            ('cortex-m0', 'r660-machine-directives', [], 1),
            ('cortex-m0', 'any-slice-dispatch', [], 0),
            ('cortex-m0', 'written-type-scalar-families', ['--optimize=none'], 0),
            ('cortex-m0', 'written-type-machine-function', [], 0),
            ('cortex-m0', 'firmware-image-from-a-handler', ['--firmware-entry=start'], 0),
            ('rv32', 'ramtext-esp32c3', [], 0),
            ('rv32', 'hosted-initializer-normalized', [], 0),
            ('linux-rv64', 'from-c', ['--optimize=speed'], 0)):
        folder = FIXTURES / 'positive' / fixture
        flags = ['compile', library, '--target=' + target, '--root=' + str(ROOT),
                 '--emit=asm', *extra, str(folder), '-o', 'out.s']
        yield 'assembly-' + fixture, flags, private, status
    # A public main is always visible. These sources have no such root.
    for target in ('cortex-m0', 'rv32', 'xtensa'):
        flags = ['compile', library, '--target=' + target, '--emit=asm', 'main.ldn', '-o', 'out.s']
        for name, program in (('private', private), ('mixed', mixed)):
            yield f'{target}-{name}', flags, program, 0
            yield f'{target}-{name}-lines', [*flags, '--debug=lines'], program, 0
        yield f'{target}-start', [*flags, '--firmware-entry=start'], private, 0
        yield f'{target}-build-report', [
            *flags, '--firmware-entry=start', '--build-report=build.json'], private, 0
        yield f'{target}-ram-layout', [*flags, '--firmware-layout=ram'], mixed, 0
        # The selected root follows two pruned routines. Number it after
        # pruning and use the handler's atom ranks for overflow and return.
        yield f'{target}-late-entry', [*flags, '--firmware-entry=unused'], mixed, 0
        handler = b"import core/panic\n" + mixed + b"""public panic_handler: (kind: panic.panic_kind, site: u32) -> noreturn =
    _ = kind
    _ = site
    count += 3
    loop do
    end loop
end panic_handler
"""
        for opt in ('none', 'size', 'speed'):
            yield f'{target}-panic-{opt}', [
                *flags, '--firmware-entry=tick', '--optimize=' + opt], handler, 0
    yield 'thumb2-wide-shifts', [
        'compile', library, '--target=cortex-m0', '--level=armv7e-m', '--emit=asm',
        '--build-report=build.json', 'main.ldn', '-o', 'out.s'], b"""public across: (x: u64) -> (n: u64) =
    n = (x << 7) | (x >> 19) | (x << 32) | (x >> 32) | (x << 37)
end across
public signed_word: (x: i64) -> (n: i64) =
    n = (x >> 3) | (x >> 43)
end signed_word
""", 0
    prepared = source('runtime/stack-exhausted-reaches-the-handler')
    # The handler reads its kind. At size the destination can be r4,
    # also the scratch register for the two validity bounds.
    yield 'cortex-m0-panic-prepared', [
        'compile', library, '--target=cortex-m0', '--emit=asm', '--optimize=size',
        'main.ldn', '-o', 'out.s'], prepared, 0
    setup = 'compiler.stack_prepare(memory[0..<2048], fibre, 3)'
    recursive = stack.HANDLER.replace('BODY', stack.RECURSIVE).replace('SETUP', setup)
    large = stack.HANDLER.replace('BODY', stack.LARGE.replace('512', '1024')).replace('SETUP', setup)
    deep = stack.HANDLER.replace('BODY', '    deep()').replace('SETUP', setup).replace(
        'public panic_handler', 'deep: () -> none =\n' + stack.LARGE.replace('512', '1024') +
        '\nend deep\npublic panic_handler')
    fixed = stack.HANDLER.replace('BODY', stack.SMALL).replace('SETUP', setup).replace(
        'seen = i32(argument)', 'seen = i32(assembler.block("adds {r}, {s}, #1", '
        'in s: u32 at r0 = u32(argument), out r: u32 at r1))')
    yield 'cortex-m0-check-fixed', [
        'check', library, '--target=cortex-m0', 'main.ldn'], fixed.encode(), 0
    for target in ('linux-rv64', 'rv32', 'cortex-m0'):
        flags = ['check', library, '--target=' + target, 'main.ldn']
        yield f'{target}-check-deep', [*flags, '--optimize=none'], deep.encode(), 1
        yield f'{target}-compile-deep', [
            'compile', *flags[1:], '--emit=asm', '--optimize=none', '-o', 'out.s'], deep.encode(), 1
        yield f'{target}-check-prepared', flags, prepared, 0
        yield f'{target}-check-recursive', flags, recursive.encode(), 1
        yield f'{target}-check-large', [*flags, '--optimize=none'], large.encode(), 1
    for target in ('wasm32', 'wasm32-wasi', 'wasm32-browser'):
        flags = ['compile', f'--library={library_root}', '--target=' + target, 'main.ldn', '-o', 'out.wasm']
        yield target, flags, arithmetic, 0
        yield target + '-library', flags, b'public identity: (x: i64) -> (y: i64) = x end identity\n', 0
        yield target + '-debug', [*flags, '--debug=lines'], arithmetic, 1
        yield target + '-assembly', [*flags, '--emit=asm'], arithmetic, 1
        yield target + '-assembly-entry', [*flags, '--emit=asm', '--firmware-entry=start'], arithmetic, 1
        yield target + '-debug-entry', [*flags, '--debug=lines', '--firmware-entry=start'], arithmetic, 1
    for target, data in (
            ('wasm32-wasi', (ROOT / 'compiler/tests/wasi/pages.ldn').read_bytes()),
            ('wasm32-browser', b'import platform/browser\npublic main: () -> (code: i32) = i32(browser.finish()) end main\n')):
        yield target + '-import', [
            'compile', f'--library={library_root}', '--target=' + target,
            'main.ldn', '-o', 'out.wasm'], data, 0
    # Aggregate result addresses are already in the lowered parameter
    # list. Exercise their signatures, indirect loads and error codes.
    for fixture in ('infallible-function-values', 'declared-errors-direct-and-inferred',
                    'declared-errors-indirect-abi'):
        yield 'wasm32-' + fixture, [
            'compile', f'--library={library_root}', '--target=wasm32', '--optimize=speed',
            'main.ldn', '-o', 'out.wasm'], source('runtime/' + fixture), 0
    yield 'wasm32-data', ['compile', f'--library={library_root}', '--target=wasm32',
                          '--optimize=none', 'main.ldn', '-o', 'out.wasm'], b"""mut items: [3]i32 = [5, 37, 0]
public main: () -> (code: i32) =
    items[2] = items[0] + items[1]
    code = items[2]
end main
""", 0
    yield 'linux-rv64-libc', [*asm, '--target=linux-rv64', '--debug=full'], arithmetic, 0
    for cpu in ('linux-x86-64', 'linux-arm64'):
        yield cpu + '-debug', [*asm, '--target=' + cpu, '--debug=full'], simple, 0
        for opt in ('none', 'size', 'speed'):
            yield cpu + '-' + opt, [*asm, '--target=' + cpu, '--optimize=' + opt,
                                    '--stack-report=stack.json', '--build-report=build.json'], source('runtime/add-exits-with-its-sum'), 0
    # Use the platform default link here. The static Linux startup and
    # FreeBSD libc entry both contribute library files to the debug map.
    hosted = ['compile', base[0], '--emit=asm', 'main.ldn', '-o', 'out.s']
    addition = source('runtime/add-exits-with-its-sum')
    for target in ('linux-x86-64', 'linux-arm64', 'darwin-arm64', 'freebsd-x86-64',
                   'freebsd-arm64', 'windows-x86-64', 'windows-arm64'):
        args = [*hosted, '--target=' + target]
        if target in ('freebsd-arm64', 'windows-arm64'):
            yield target + '-inlined-slice', [
                *args, '--optimize=speed', '--specialize=auto'], source('runtime/static-origin-satisfies-from'), 0
        if target == 'windows-arm64':
            yield target + '-switch-tls', [*args, '--debug=full'], source('runtime/stack-switch-frames'), 0
        if target.startswith('freebsd-'):
            # Exercise the actual link. The bootstrap's dry run skips
            # the search for unsatisfied imports.
            link = ['compile', library, '--target=' + target, '--toolchain=./tool',
                    'main.ldn', '-o', 'program']
            declaration = b'extern(c) pthread_create: () -> (status: i32)\n'
            yield target + '-threads', link, declaration + (
                b'public main: () -> (code: i32) = code = pthread_create() end main\n'), 0
            yield target + '-no-threads', link, declaration + addition, 0
        yield target + '-stack-trap', args, source('runtime/stack-prepare-too-small-traps'), 0
        yield target + '-reciprocals', [*args, '--optimize=speed'], source(
            'runtime/division-by-constants-agrees-with-division'), 0
        yield target + '-startup', [*args, '--debug=full'], addition, 0
        if target.endswith('x86-64'):
            yield target + '-loop-lines', [*args, '--debug=full', '--optimize=speed'], addition, 0
        yield target + '-reporter', [*args, '--optimize=none'], addition, 0
    for level in ('x86-64-v1', 'x86-64-v3'):
        yield 'freebsd-' + level, [*hosted, '--target=freebsd-x86-64', '--level=' + level], addition, 0
    x86 = [*asm, '--target=linux-x86-64']
    yield 'discard-hidden', [*x86, '--optimize=size'], b"""bad: atom
pair: type = struct
    a: usize
    b: usize
end pair
try_pair: (n: usize) -> (p: pair) ! bad =
    fail bad when n == 0
    p = (a: n, b: n)
end try_pair
try_slice: (s: []u8) -> (t: []u8 from s) ! bad =
    fail bad when lenof s == 0
    t = s[1..<lenof s]
end try_slice
public discard: (s: []u8) -> none =
    _ = try_pair(lenof s) else none
    _ = try_slice(s) else none
end discard
""", 0
    # A record copy transfers its fields. A read of an atom for
    # comparison still has to reject an invalid representation.
    yield 'field-copy', x86, b"""free: atom
used: atom
state: type = free | used
cell: type = struct
    value: state
    n: usize
end cell
record: type = struct
    flag: bool
    part: cell
end record
copy: (a: record) -> (result: cell) =
    result = a.part
end copy
""", 0
    yield 'field-read', x86, source('runtime/atom-out-of-its-set-traps'), 0
    # A nonescaping indirect call does not expose the result to the
    # earlier constructor. Its fields can be initialized in place.
    yield 'indirect-view', [*asm, '--optimize=none'], b"""pair: type = struct
    a: usize
    b: usize
end pair
reader: type = (inout value: pair) -> none
one: () -> (n: usize) = n = 1 end one
fill: (read: reader) -> (result: pair) =
    result = (a: one(), b: 0)
    read(result)
end fill
""", 0
    # A caller parameter in an unused library routine creates no map.
    yield 'pruned-callers', asm, b'import core/args\n' + simple, 0
    yield 'live-callers', [*asm, 'other.ldn'], source('runtime/caller-parameters'), 0
    trees = source('runtime/benchmark-game-binary-trees')
    for cpu in ('linux-x86-64', 'linux-arm64'):
        for opt in ('none', 'size', 'speed'):
            yield cpu + '-trees-' + opt, [*hosted, '--target=' + cpu, '--optimize=' + opt,
                                           '--specialize=auto'], trees, 0
    for name in ('VALUE', 'OPEN', 'RATIO', 'ERASED', 'SWITCH'):
        yield name, [*asm, '--optimize=none', '--specialize=off', '--stack-report=stack.json'], (
            getattr(stack, name).encode()), 0


def prepare(work, name, data):
    work.mkdir()
    (work / 'tmp').mkdir()
    (work / 'main.ldn').write_bytes(data)
    if name == 'generic-place-imported':
        (work / 'helpers').mkdir()
        (work / 'helpers/value.ldn').write_text("""public measure: type = concept (t: type)
    size: (v: t) -> (n: u32)
end measure
public size32: (v: u32) -> (n: u32) = n = v end size32
u32 is measure (size: size32)
public read: (t: type is measure, sink x: t) -> (n: u32) = n = t.size(x) end read
public take: (sink x: u32) -> (n: u32) = n = x end take
""")
    if name == 'live-callers':
        shutil.copyfile(FIXTURES / 'runtime/caller-parameters/other.ldn', work / 'other.ldn')
    if name == 'lossy-path':
        (work / os.fsdecode(b'bad-\xff.ldn')).write_bytes(data)
    if name.startswith('denied-'):
        (work / 'out.s').write_bytes(b'prior')
    if name == 'argument-root':
        shutil.copyfile(FIXTURES / 'runtime/hosted-system-alone/input.txt', work / 'input.txt')
    if name == 'alias':
        os.link(work / 'main.ldn', work / 'alias.ldn')
    if name == 'root':
        (work / 'sibling').mkdir()
        (work / 'sibling/value.ldn').write_text('public answer: () -> (n: i32) =\n    n = 42\nend answer\n')
    if name in ('directory', 'unrooted'):
        (work / 'entry').mkdir()
        (work / 'entry/main.ldn').write_bytes(data)
    if name == 'response-alias':
        (work / 'request').write_text('compile\n--link=libc\n--emit=asm\nmain.ldn\n-o\nrequest\n')
    if name == 'response':
        (work / 'request').write_text('run\n--link=libc\nmain.ldn\n')
    if name == 'abi':
        shutil.copyfile(FIXTURES / 'abi/link-symbol-exports/peer.c', work / 'peer.c')
    if name.startswith('freebsd-') and name.endswith('-threads'):
        (work / 'tool').write_text(f'#!{sys.executable}\n' + """
import os, sys
from pathlib import Path
expected = 0 if os.environ['DRIVER_MARKER'].endswith('-no-threads') else 1
if sys.argv.count('-lthr') != expected:
    sys.exit(f'expected {expected} FreeBSD thread libraries')
Path(sys.argv[sys.argv.index('-o') + 1]).write_bytes(b'linked')
""")
        (work / 'tool').chmod(0o700)
    if name in ('fail', 'cancel'):
        (work / 'program').write_bytes(b'prior')
        (work / 'tool').write_text(f'#!{sys.executable}\n' + """
import os, signal, sys
from pathlib import Path
Path(os.environ['DRIVER_RECORD']).write_text(os.environ['DRIVER_MARKER'])
Path(sys.argv[sys.argv.index('-o') + 1]).write_bytes(b'partial')
if os.environ['DRIVER_MARKER'] == 'cancel':
    os.kill(os.getppid(), signal.SIGTERM)
    signal.pause()
else:
    print('injected failure', file=sys.stderr)
    sys.exit(17)
""")
        (work / 'tool').chmod(0o700)


def run(exe, work, name, args, data):
    prepare(work, name, data)
    env = os.environ | {'TMPDIR': str(work / 'tmp'), 'DRIVER_MARKER': name,
                        'DRIVER_RECORD': str(work / 'environment')}
    result = subprocess.run([exe, *args], cwd=work, capture_output=True, timeout=60, env=env)
    (work / 'stdout').write_bytes(result.stdout)
    (work / 'stderr').write_bytes(result.stderr)
    (work / 'status').write_text(str(result.returncode))
    if result.returncode == 0 and name in ('abi', 'exe'):
        if name == 'abi':
            subprocess.run(['cc', 'out.s', 'peer.c', '-o', 'program'], cwd=work, check=True)
        child = subprocess.run(['./program'], cwd=work, timeout=10, capture_output=True)
        if (child.returncode, child.stdout, child.stderr) != (42, b'', b''):
            raise AssertionError((name, child))
    return result.returncode


def generic_pattern_cases(refine, driver, out, library_root):
    """The renderers describe closed patterns differently. Pin both labels."""
    cases = (
        ('negative-pointer', 'gp(r, -1)', [('-1', 'ptr u32')]),
        ('complement-pointer', 'gp(r, ~1)', [('~1', 'ptr u32')]),
        # Parentheses are transparent. The operand span ends at the last digit.
        ('binary-pointer', 'gp(r, ~(1 + 2))', [('~(1 + 2', 'ptr u32')]),
        ('typed-pointer', 'gp(t: bool, x: r, p: r)', [('r', 't: bool'), ('r', 'ptr u32')]),
        ('closed-after-conflict', 'g4(t: bool, x: r, y: r, n: true)',
         [('r', 't: bool'), ('true', 'u32')]),
    )
    for name, call, labels in cases:
        folder = out / ('generic-pattern-' + name)
        folder.mkdir()
        source = f"""g4: (t: type, x: t, y: t, n: u32) -> (k: u32) = k = n end g4
gp: (t: type, x: t, p: ptr u32) -> (n: u32) = n = 1 end gp
pick: (r: u32) -> none =
    t: bool = {call}
end pick
""".encode()
        args = ['check', f'--library={library_root}', '--diagnostics=json', 'main.ldn']
        expected = []
        cursor = source.index(call.encode())
        for value, related in labels:
            start = source.index(value.encode(), cursor)
            cursor = start + len(value)
            other = source.rindex(related.encode()) if related == 't: bool' else source.index(related.encode())
            expected.append(('L0340', [(True, start, start + len(value)),
                                       (False, other, other + len(related))]))
        for label, exe in (('ada', refine), ('landin', driver)):
            work = folder / label
            status = run(exe, work, name, args, source)
            reports = map(json.loads, (work / 'stderr').read_bytes().splitlines())
            actual = [(item['code'], [(span['primary'], span['first_byte'], span['last_byte'])
                                      for span in item['labels']]) for item in reports]
            if status != 1 or actual != expected:
                raise AssertionError((name, label, status, actual, expected))
    print(f'{len(cases)} paired generic pattern codes and spans matched', flush=True)


def array_member_cases(refine, driver, out, library_root):
    """Pin the diagnostic and both spans. The two renderers differ on lenof advice."""
    for field in ('len', 'zz'):
        name = 'array-alias-' + field
        folder = out / name
        folder.mkdir()
        source = f"""choice: type = struct
    kind: variant
        leaf |
        row: (values: [2]u8)
    end kind
end choice
pick: (state: choice) -> none =
    match state.kind
        leaf: return
        row(values): _ = values.{field}
    end match
end pick
""".encode()
        args = ['check', f'--library={library_root}', '--diagnostics=json', 'main.ldn']
        for label, exe in (('ada', refine), ('landin', driver)):
            work = folder / label
            status = run(exe, work, name, args, source)
            report = json.loads((work / 'stderr').read_bytes())
            spans = [(item['primary'], item['first_byte'], item['last_byte'])
                     for item in report['labels']]
            use = source.index(b'values.')
            binding = source.index(b'values)')
            if (status != 1 or report['code'] != 'L0301' or report['severity'] != 'error'
                    or spans != [(True, use, use + 6), (False, binding, binding + 6)]):
                raise AssertionError((name, label, status, report))
    print('2 paired array member codes and spans matched', flush=True)


def pointer_float_cases(refine, driver, out, library_root):
    """An untyped float needs only the address mismatch. Wording differs."""
    for name, source in (
        ('module', b'p: ptr u8 = ptr(1.0e60)\n'),
        ('local', b'pick: () -> none =\n    p: ptr u8 = ptr(1.0e60)\nend pick\n'),
    ):
        folder = out / ('pointer-float-' + name)
        folder.mkdir()
        args = ['check', f'--library={library_root}', '--diagnostics=json', 'main.ldn']
        for label, exe in (('ada', refine), ('landin', driver)):
            work = folder / label
            status = run(exe, work, name, args, source)
            report = json.loads((work / 'stderr').read_bytes())
            spans = [(item['primary'], source[item['first_byte']:item['last_byte']])
                     for item in report['labels']]
            if (status != 1 or report['code'] != 'L0301' or report['severity'] != 'error'
                    or spans != [(True, b'1.0e60'), (False, b'ptr u8')]):
                raise AssertionError((name, label, status, report))
    print('2 paired pointer conversion codes and spans matched', flush=True)


def compare(refine, driver, out, library_root=ROOT):
    failures = []
    count = 0
    for name, args, data, expected in cases(library_root):
        folder = out / name
        folder.mkdir()
        (folder / 'arguments.json').write_text(json.dumps(args))
        before, after = folder / 'ada', folder / 'landin'
        try:
            # Debug records include the absolute working directory. Reuse
            # its spelling while retaining disjoint, unmodified products.
            statuses = []
            work = folder / 'work'
            for exe, path in ((refine, before), (driver, after)):
                try:
                    statuses.append(run(exe, work, name, args, data))
                finally:
                    work.rename(path)
            for path in (before, after):
                if list((path / 'tmp').iterdir()) or list(path.rglob('.refine-publication-*')):
                    raise AssertionError(('temporary files retained', path))
                if name != 'fmt-valid' and (path / 'main.ldn').read_bytes() != data:
                    raise AssertionError(('source replaced', path))
                if name.startswith('denied-') and (path / 'out.s').read_bytes() != b'prior':
                    raise AssertionError(('denied warning replaced output', path))
                if name == 'lossy-path':
                    label = json.loads((path / 'stderr').read_bytes())['labels'][0]
                    if label['path'] != 'bad-\ufffd.ldn' or bytes.fromhex(label['path_hex']) != b'bad-\xff.ldn':
                        raise AssertionError(('lost path bytes', label))
                if name in ('fail', 'cancel') and ((path / 'program').read_bytes() != b'prior'
                        or (path / 'environment').read_text() != name):
                    raise AssertionError(('prior generation or child environment', path))
            if statuses != [expected, expected]:
                raise AssertionError((statuses, [(p / 'stderr').read_bytes()[:400] for p in (before, after)]))
            files = {f.relative_to(p) for p in (before, after) for f in p.rglob('*') if f.is_file()}
            for file in sorted(files):
                a, b = (before / file).read_bytes(), (after / file).read_bytes()
                if file.name == 'stage.json':
                    # Measurements vary. Keep every other byte, including
                    # the stage order, source counts and step boundaries.
                    for data in (a, b):
                        json.loads(data)
                    metric = rb'("(?:processor_us|peak_kib)":)[0-9]+'
                    a, b = (re.sub(metric, rb'\g<1>0', data) for data in (a, b))
                if a != b:
                    diff = difflib.diff_bytes(difflib.unified_diff, a.splitlines(True), b.splitlines(True))
                    raise AssertionError((file, b''.join(diff)[:600]))
            count += 1
        except (AssertionError, OSError, subprocess.SubprocessError) as problem:
            print(name, problem, flush=True)
            failures.append(name)
    generic_pattern_cases(refine, driver, out, library_root)
    array_member_cases(refine, driver, out, library_root)
    pointer_float_cases(refine, driver, out, library_root)
    print(f'{count} paired driver cases matched', flush=True)
    if failures:
        raise SystemExit('mismatches: ' + ', '.join(failures))


def negative_streams(refine, driver, out):
    """Retain the complete report even where metadata pins only codes."""
    # A library-shadow warning quotes the executable's library path. Give
    # both drivers the same prefix and leave the fixture arguments alone.
    exe = out / 'bin/refine'
    exe.parent.mkdir()
    (out / 'lib').mkdir()
    (out / 'lib/landin').symlink_to(ROOT, target_is_directory=True)
    cases = list(fixture_meta.discover(['negative']))
    failures = []

    def capture(meta):
        base = '../tests/fixtures/' + meta.label
        args = meta.verdict_arguments(base)
        if not meta.get('expect') and not meta.get('root') and meta.args:
            args += meta.module_arguments(base)
        folder = out / meta.name
        folder.mkdir(exist_ok=True)
        (folder / 'arguments.json').write_text(json.dumps(args))
        run = subprocess.run([exe, *args], cwd=ROOT / 'compiler/ada',
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        (folder / label).write_bytes(run.stdout)
        (folder / f'{label}.status').write_text(str(run.returncode))
        codes = re.findall(rb'(?m)^(?:error|warning)\[(L[0-9]+)\]', run.stdout)
        report = fixture_meta.recorded_report(run.stdout, base)
        if run.returncode != meta.status or [code.decode() for code in codes] != meta.codes:
            return f'{label} verdict'
        if meta.get('expect') and report != (meta.directory / meta['expect']).read_bytes():
            return f'{label} recording'
        if label == 'landin' and report != fixture_meta.recorded_report((folder / 'ada').read_bytes(), base):
            return 'different reports'

    # Compile requests without -o share the working directory's default
    # destination. Keep them serial even in a disposable checkout.
    checks, compile_cases = [], []
    for meta in cases:
        args = meta.verdict_arguments('../tests/fixtures/' + meta.label)
        (compile_cases if args[0] == 'compile' else checks).append(meta)
    jobs = int(os.environ.get('LANDIN_TEST_JOBS', '1'))
    for label, binary in [('ada', refine), ('landin', driver)]:
        exe.unlink(missing_ok=True)
        shutil.copy2(binary, exe)
        with ThreadPoolExecutor(jobs) as pool:
            for meta, error in zip(checks, pool.map(capture, checks)):
                if error:
                    failures.append(f'{meta.name}: {error}')
        for meta in compile_cases:
            if error := capture(meta):
                failures.append(f'{meta.name}: {error}')
    print(f'{len(cases)} paired negative fixtures, {len(failures)} differences')
    if failures or not cases:
        raise SystemExit('\n'.join(failures) or 'no negative fixtures')


def checked_map(path):
    """Check both digests before comparing the source table across emissions."""
    side = (path / 'output.s.sources.json').read_bytes()
    doc = json.loads(side)
    assembly = (path / 'output.s').read_bytes()
    body, marker, trailer = assembly.rpartition(b'# Landin caller files ')
    rows = side.split(b'"files": [\n', 1)[1].rsplit(b'\n  ]', 1)[0]
    identity = hashlib.sha256(b'Landin caller files\n' + rows + b'\n' + body).hexdigest()
    if (not marker or trailer.splitlines()[0] != identity.encode()
            or doc.pop('build_id') != identity
            or doc.pop('assembly_sha256') != hashlib.sha256(assembly).hexdigest()):
        raise ValueError(f'invalid caller map in {path}')
    return doc


def assemble(path):
    """Check the file with the host assembler and retain its external symbols."""
    obj = path / 'output.o'
    subprocess.run(['cc', '-c', path / 'products/output.s', '-o', obj], check=True, timeout=120)
    symbols = subprocess.check_output(['nm', '-g', '-P', obj], timeout=30)
    (path / 'symbols').write_bytes(symbols)
    return sorted(line.split()[:2] for line in symbols.splitlines())


def positive_products(refine, driver, out):
    """Retain native emission and every recorded positive or end-to-end command."""
    from assemble_targets import host_target

    target = host_target()
    if not target:
        raise SystemExit('no native fixture lane for this host')
    commands = []
    for meta in fixture_meta.discover(['positive', 'end-to-end']):
        base = '../tests/fixtures/' + meta.label
        if meta.cls == 'positive' and meta.applies_to(target):
            commands.append((meta, 'emit', ['compile', *meta.module_arguments(base),
                                            '--emit=asm', '-o', 'output.s']))
        if meta.get('expect'):
            commands.append((meta, 'recorded', meta.verdict_arguments(base)))

    def capture(command):
        meta, mode, args = command
        folder = out / mode / meta.label
        folder.mkdir(parents=True)
        (folder / 'arguments.json').write_text(json.dumps(args))
        problems = []
        # A fresh sibling of compiler/ada preserves both ../tests and
        # --library=../.. while isolating even the default destinations.
        for label, exe in [('ada', refine), ('landin', driver)]:
            path = folder / label
            path.mkdir()
            products = path / 'products'
            with tempfile.TemporaryDirectory(dir=ROOT / 'compiler') as work:
                (Path(work) / 'build').mkdir()
                run = subprocess.run([exe, *args], cwd=work, capture_output=True, timeout=120)
                shutil.copytree(work, products, symlinks=True)
            (path / 'stdout').write_bytes(run.stdout)
            (path / 'stderr').write_bytes(run.stderr)
            (path / 'status').write_text(str(run.returncode))
            if mode == 'emit':
                asm = products / 'output.s'
                if run.returncode or not asm.is_file() or not asm.stat().st_size:
                    problems.append(label + ' emission')
                codes = re.findall(rb'(?m)^(?:error|warning)\[(L[0-9]+)\]', run.stderr)
                if [code.decode() for code in codes] != meta.codes:
                    problems.append(label + ' codes')
            else:
                report = run.stdout if meta.stream == 'output' else run.stdout + run.stderr
                base = '../tests/fixtures/' + meta.label
                if (run.returncode != meta.status or (meta.stream == 'output' and run.stderr)
                        or fixture_meta.recorded_report(report, base) != (meta.directory / meta['expect']).read_bytes()):
                    problems.append(label + ' recording')
        left, right = folder / 'ada', folder / 'landin'
        for stream in ('status', 'stdout', 'stderr'):
            if (left / stream).read_bytes() != (right / stream).read_bytes():
                problems.append(stream)
        a, b = left / 'products', right / 'products'
        # Native positives pin successful emission and the ordered codes.
        # Inventory code generation differences independently of that verdict.
        different = False
        for name in sorted({f.relative_to(p) for p in (a, b) for f in p.rglob('*')}):
            x, y = a / name, b / name
            if x.is_symlink() or y.is_symlink():
                if not x.is_symlink() or not y.is_symlink() or x.readlink() != y.readlink():
                    problems.append(str(name))
            elif x.is_dir() and y.is_dir():
                continue
            elif not x.is_file() or not y.is_file():
                problems.append(str(name))
            elif mode == 'emit' and name == Path('output.s'):
                different = x.read_bytes() != y.read_bytes()
                if assemble(left) != assemble(right):
                    problems.append('external symbols')
            elif mode == 'emit' and name == Path('output.s.sources.json'):
                if checked_map(a) != checked_map(b):
                    problems.append('source table')
            elif x.read_bytes() != y.read_bytes():
                problems.append(str(name) + ' bytes')
        return problems, different

    failures, changed = [], []
    with ThreadPoolExecutor(int(os.environ.get('LANDIN_TEST_JOBS', '1'))) as pool:
        for (meta, mode, _), (problems, different) in zip(commands, pool.map(capture, commands)):
            if problems:
                failures.append(f'{mode} {meta.label}: {", ".join(problems)}')
            if different:
                changed.append(meta.label)
    emitted = sum(mode == 'emit' for _, mode, _ in commands)
    print(f'{emitted} paired emissions, {len(commands) - emitted} paired recordings, {len(failures)} failures')
    print(f'{emitted - len(changed)} byte-identical assemblies, {len(changed)} different:', *changed)
    if failures or not emitted or emitted == len(commands):
        raise SystemExit('\n'.join(failures) or 'empty comparison')


def negative_products(refine, driver, out):
    """Check both an empty destination and a prior generation on refusal."""
    failures = []
    count = 0
    for meta in fixture_meta.discover(['negative']):
        args = meta.verdict_arguments('../tests/fixtures/' + meta.label)
        if args[0] != 'compile' or meta.status != 1:
            continue
        folder = out / meta.name
        folder.mkdir()
        # Preserve the cwd-relative arguments in the recording, including
        # a module root that climbs out of the fixture into the library.
        (folder / 'tests').symlink_to(ROOT / 'compiler/tests', target_is_directory=True)
        args.extend(['--library=' + str(ROOT), '-o', 'products/output'])
        (folder / 'arguments.json').write_text(json.dumps(args))
        for label, exe in [('ada', refine), ('landin', driver)]:
            work = folder / label
            products = work / 'products'
            products.mkdir(parents=True)
            for phase in ('absent', 'prior'):
                if phase == 'prior':
                    for name in ('output', 'output.sources.json'):
                        (products / name).write_bytes(b'prior ' + name.encode())
                before = {p.name: (p.stat().st_ino, p.read_bytes()) for p in products.iterdir()}
                result = subprocess.run([exe, *args], cwd=work, capture_output=True, timeout=60)
                for stream in ('stdout', 'stderr'):
                    (work / f'{phase}.{stream}').write_bytes(getattr(result, stream))
                (work / f'{phase}.status').write_text(str(result.returncode))
                codes = re.findall(rb'(?m)^(?:error|warning)\[(L[0-9]+)\]', result.stderr)
                after = {p.name: (p.stat().st_ino, p.read_bytes()) for p in products.iterdir()}
                if (result.returncode != meta.status or [code.decode() for code in codes] != meta.codes
                        or before != after or list(work.rglob('.refine-publication-*'))):
                    failures.append((meta.name, label, phase, result.returncode, codes,
                                     list(before), list(after)))
        count += 1
    if failures or not count:
        raise SystemExit(f'failed compilation product checks: {failures}')
    print(f'{count} paired compilation refusals left empty and prior destinations intact')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    lane_refine.argument(parser)
    parser.add_argument('out', type=Path)
    parser.add_argument('--driver', type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--build-only', action='store_true')
    modes.add_argument('--negative-streams', action='store_true',
                       help='retain and compare every negative report in a disposable checkout')
    modes.add_argument('--negative-products', action='store_true',
                       help='check publication on every shared negative compile refusal')
    modes.add_argument('--positive-products', action='store_true',
                       help='retain native positive assembly and recorded command products and streams')
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir()
    driver = args.driver.resolve() if args.driver else build(args.refine, out)
    if args.negative_streams:
        negative_streams(args.refine, driver, out)
    elif args.negative_products:
        negative_products(args.refine, driver, out)
    elif args.positive_products:
        positive_products(args.refine, driver, out)
    elif not args.build_only:
        compare(args.refine, driver, out)


if __name__ == '__main__':
    main()
