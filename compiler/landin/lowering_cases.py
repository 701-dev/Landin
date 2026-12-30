"""Compare units and ordered refusals on two target widths."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
from collections import Counter
from pathlib import Path

import layout_cases
import transport_cases


def cases():
    for name in """
        runtime/module-struct-literal-array-image-copy-is-independent
        runtime/module-struct-literal-selected-field-image-is-independent
        runtime/r1990-repetition-and-lenof-of-structs
        runtime/r250-references
        runtime/r490-generic-atom-arrays
        runtime/r490-review-generic-distinct-atom-array
        runtime/sizeof-of-nominal-element-array
        runtime/slice-place-in-value-arm
        runtime/static-origin-satisfies-from
        runtime/steps-divide-together-overflow-traps
        runtime/vector-slot-literal-seen-through-its-address
        runtime/variant-module-array-payload-image-copy-is-distinct
        runtime/r491-generic-empty-slice-contexts
        runtime/r490-distinct-generic-dispatch
        runtime/r491-variant-array-construction
        runtime/r491-payload-alias-last-use
        runtime/r420-static-nested-array-stores
        runtime/control-expression-aggregate-joins
        runtime/r640-overlapping-array-copy
        runtime/r640-packed-array-copy
        runtime/ranged-checks-at-their-edges
        runtime/r470-nested-guarded-field-range
        runtime/nested-variant-parts
        runtime/computed-aggregate-elements
        runtime/copies-and-clears-by-alignment
        runtime/variant-struct-payloads
        runtime/variant-selected-payload-representation
        runtime/any-parameterized-provider-variant-payload
        runtime/recursive-module-images-are-laid-out-and-distinct
        runtime/aggregates-read-in-place-keep-their-bytes
        runtime/by-value-records-stay-independent
        runtime/in-array-argument-precedes-later-argument
        runtime/in-struct-argument-precedes-later-argument
        runtime/in-place-parameters
        runtime/zeroed-aggregate-carrier-order
        runtime/distinct-ordering
        runtime/bool-to-float-conversions
        runtime/choices-over-nan-comparisons
        runtime/cstring-conversion-truncated-traps
        runtime/float-comparisons-branch-on-nan
        runtime/float-decimal-rounding
        runtime/float-decimal-runtime
        runtime/float-hexadecimal-runtime
        runtime/float-named-specials
        runtime/float-operations-by-arguments
        runtime/float-to-bool-conversions
        runtime/float-to-bool-invalid-traps
        runtime/float-to-integer-conversions
        runtime/float-to-integer-nan-traps
        runtime/float-to-integer-out-of-range-traps
        runtime/float-width-conversion-overflow-traps
        runtime/float-width-conversions
        runtime/integer-to-float-conversions
        runtime/module-float-arithmetic
        runtime/module-float-declared-below-is-known
        runtime/r450-array-float-order
        runtime/text-conversion-invalid-traps
        runtime/text-conversion-operand-exit
        runtime/text-conversion-out-of-range-traps
        runtime/text-conversion-overlong-traps
        runtime/text-conversion-truncated-traps
        runtime/text-ordinary-conversions
        runtime/text-range-slicing
        runtime/utf16-conversion-invalid-traps
        runtime/utf16-conversion-unpaired-high-traps
        runtime/utf16-conversions
        runtime/utf16-slice-not-boundary-traps
        runtime/utf8-slice-lower-not-boundary-traps
        runtime/utf8-slice-upper-not-boundary-traps
        runtime/utf8-unvalidated-does-not-scan
        runtime/written-type-text-conversions
        runtime/written-type-text-invalid-traps
        runtime/written-type-unchecked-text-traps
        runtime/generic-parameterized-evidence
        runtime/generic-reference-carriers
        runtime/generic-routine-inferred-errors
        runtime/r480-generic-provider-entry
        runtime/r490-generic-erased-recovery-views
        runtime/any-compiler-constraint
        runtime/control-expression-edges-keep-source-order
        runtime/r490-generic-fill-recovery
        runtime/r491-cleanup-verifier-storage
        runtime/standalone-try-discards-a-stored-result
        runtime/r450-contextual-nested-returns
        runtime/r450-review-frontend-scalar-return
        runtime/r491-callee-errors
        runtime/r490-generic-distinct-float-images
        runtime/r490-distinct-generic-pointer-images
        runtime/lenof-slice-operands-run-once
        runtime/pointer-union-atom-comparison
        runtime/fixed-array-reference-shapes
        runtime/r440-contextual-compound-array-child-copies
        runtime/variant-array-payload-compound-element
        runtime/hosted-text-views
        runtime/generic-from-reference-free-handle-beside-inout
        runtime/module-struct-array-before-slice
        runtime/trapping-arm-leaves-a-statement
        runtime/r640-generic-encoding
        runtime/r640-packed-encoded
        runtime/r640-packed-enum-array
        runtime/r640-packed-evidence
        runtime/r640-packed-hole
        runtime/r640-packed-nested-copy
        runtime/r640-packed-small-space
        runtime/r640-packed-static
        runtime/r640-prototype-config
        runtime/r640-static-hole
        runtime/r640-volatile-hole
        runtime/r490-review-generic-distinct-bool
        runtime/wide-integers
        runtime/wide-variant-payloads
        runtime/wide-integer-fixed-updates
        runtime/wide-integer-products
        runtime/wide-integer-quotients
        runtime/wide-integer-conversion-assignment
        runtime/wide-integer-signed-product-traps
        runtime/wide-field-copy
        runtime/module-array-from-a-call
        runtime/module-array-from-struct-field-is-independent
        runtime/module-array-initializers-copy-images
        runtime/module-array-literal-infers-static-image
        runtime/text-literal-bytes
        runtime/generic-error-set-formal
        runtime/match-arm-names-several-cases
        runtime/match-sink-binding
        runtime/static-image-runs
        runtime/variant-match-array-payload-bindings-update-storage
        runtime/variant-match-origin-channels
        runtime/variant-match-referenced-payload-places
        runtime/variant-match-referenced-payload-storage
        runtime/match-expressions-produce-values
        runtime/r720-labelled-block-transfers
        runtime/for-aggregate-element-traversal
        runtime/for-any-element-traversal
        runtime/for-collection-traversal
        runtime/for-value-block-statements
        runtime/loop-control-flow
        runtime/loop-fields
        runtime/r450-array-large-loop
        runtime/r480-loop-fresh-view
        runtime/r480-recovery-loop-transfer
        runtime/r491-loop-assignment
        runtime/r690-recovery-loop-context
        runtime/c-packed-record-fields
        runtime/function-valued-struct-fields
        runtime/erased-self-snapshot-transport
        runtime/erased-shaped-argument-spills
        runtime/generic-entry-recovery-refails
        runtime/distinct-equality-and-flags
        runtime/variant-module-case-image-is-distinct
        runtime/variant-match-selects-tag
        runtime/variant-match-payload-bindings-update-storage
        runtime/r640-packed-fields
        runtime/r640-packed-construction
        runtime/r450-array-compound-snapshot
        runtime/r450-array-arithmetic-composition
        runtime/any-converts-to-parents
        runtime/array-arguments-cross-calls
        runtime/array-field-passed-inout
        runtime/array-lent-to-slice
        runtime/array-literal-assignment-reads-old-value
        runtime/array-of-structs
        runtime/array-parameter-into-array-field
        runtime/array-repetition-evaluates-once
        runtime/array-returns-cross-calls
        runtime/array-zeroed-assignment-clears-storage
        runtime/defer-at-return-edge
        runtime/defer-call-shapes
        runtime/defer-cleanups-follow-control-edges
        runtime/defer-does-not-unwind-traps
        runtime/deferred-call-drops-its-result
        runtime/undo-cleanups-follow-failure-edges
        runtime/erased-call-no-conformance-answers
        runtime/erased-call-no-conformance-traps
        runtime/erased-named-recovery
        runtime/erased-parameterized-recovery
        runtime/generic-identity-deduction
        runtime/generic-composed-evidence
        runtime/generic-declared-errors
        runtime/generic-evidence-indirect
        runtime/generic-erased-aggregate-try
        runtime/generic-explicit-static
        runtime/generic-contextual-text-literals
        runtime/generic-explicit-parameterized-actuals
        runtime/written-function-values
        runtime/inferred-function-values
        runtime/infallible-function-values
        runtime/control-expression-function-values
        runtime/aggregate-assignment-reads-old-value-through-aliases
        runtime/aggregate-assignment-reads-old-value-through-views
        runtime/computed-array-index-reads-and-writes
        runtime/for-range-traversal
        negative/variant-match-reference-payload-live-view
        negative/r440-optional-origin-multi-frame
        negative/r440-optional-origin-frame-retained
        negative/lenof-slice-element-frame-escape
        negative/array-literal-assignment-reads-incoming-state
        negative/defer-read-not-assigned-on-return
        negative/generic-routine-repeated-deduction-conflict
        negative/erased-typed-call-unhandled
        negative/generic-pointer-result-live-view
        negative/array-return-unassigned
    """.split():
        directory = Path("compiler/tests/fixtures") / name
        source, = directory.glob("*.ldn")
        yield name.split("/")[1], source.read_text(), name.startswith("negative/")

    # Each source also exercises the same storage after a short fill.
    for name, source in [
        ("ops-module-index", r"""handler: type = (x: i32) -> (r: i32)
one: (x: i32) -> (r: i32) = x + 1 end one
two: (x: i32) -> (r: i32) = x + 2 end two
table: [2]handler = [one, two]
public main: () -> (code: i32) =
    i: usize = 1
    code = table[i](20)
end main
"""),
        ("ops-local-index", r"""handler: type = (x: i32) -> (r: i32)
one: (x: i32) -> (r: i32) = x + 1 end one
two: (x: i32) -> (r: i32) = x + 2 end two
public main: () -> (code: i32) =
    t: [2]handler = [one, two]
    code = t[1](20)
end main
"""),
        ("ops-module-capture", r"""handler: type = (x: i32) -> (r: i32)
one: (x: i32) -> (r: i32) = x + 1 end one
two: (x: i32) -> (r: i32) = x + 2 end two
table: [2]handler = [one, two]
public main: () -> (code: i32) =
    f: handler = table[1]
    code = f(20)
end main
"""),
        ("ops-pointer", r"""handler: type = (x: i32) -> (r: i32)
one: (x: i32) -> (r: i32) = x + 1 end one
two: (x: i32) -> (r: i32) = x + 2 end two
public main: () -> (code: i32) =
    f: handler = one
    p: ptr handler = addr f
    code = p.val(20)
end main
"""),
        ("ops-slice", r"""handler: type = (x: i32) -> (r: i32)
one: (x: i32) -> (r: i32) = x + 1 end one
two: (x: i32) -> (r: i32) = x + 2 end two
public main: () -> (code: i32) =
    t: [2]handler = [one, two]
    s: []handler = t[0..<2]
    code = s[1](20)
end main
"""),
        ("ops-parameter", r"""handler: type = (x: i32) -> (r: i32)
one: (x: i32) -> (r: i32) = x + 1 end one
two: (x: i32) -> (r: i32) = x + 2 end two
call: (t: [2]handler) -> (r: i32) = t[1](20) end call
public main: () -> (code: i32) =
    t: [2]handler = [one, two]
    code = call(t)
end main
"""),
        ("ops-slice-size", r"""a: type = struct x: u8 y: u64 end a
public main: () -> (code: i32) =
    i32(sizeof a - sizeof []u8)
end main
"""),
        ("err-guard-try", r"""bad: atom
leaf: (x: i32, y: i32) -> (v: i32) ! bad =
    fail bad when x == 0 or y == 0
    v = x + y
end leaf
relay: (n: i32) -> (v: i32) ! bad =
    v = 2 + try leaf(n, 3)
end relay
public main: () -> (code: i32) =
    code = relay(0) else 42
end main
"""),
        ("err-discard-atom", r"""bad: atom
low: atom
high: atom
level: (n: i32) -> (v: low | high) ! bad =
    fail bad when n < 0
    v = low
end level
public main: () -> (code: i32) =
    code = 0
    _ = level(-1) else (problem)
        if problem == bad then code = 42 end if
    end
end main
"""),
        ("err-refail", r"""bad: atom
leaf: () -> none ! bad = fail bad end leaf
relay: () -> none ! ... =
    leaf() else (err)
        fail err
    end
end relay
public main: () -> (code: i32) =
    code = 0
    relay() else (problem)
        if problem == bad then code = 42 end if
    end
end main
"""),
        ("err-no-success", r"""bad: atom
die: () -> noreturn ! bad = fail bad end die
public main: () -> (code: i32) =
    code = 0
    die() else (problem)
        _ = problem
        code = 42
    end
end main
"""),
        ("err-unwind", r"""bad: atom
mut trace: i32 = 0
mark: (x: i32) -> none = trace = trace * 10 + x end mark
leaf: () -> none ! bad = fail bad end leaf
relay: (stop: bool) -> none ! bad =
    mut late: i32 = 0
    defer mark(late)
    undo mark(4)
    late = 2
    return when stop
    try leaf()
end relay
public main: () -> (code: i32) =
    relay(false) else none
    code = trace
end main
"""),
        ("err-loop", r"""mut trace: i32 = 0
mark: (x: i32) -> none = trace = trace * 10 + x end mark
public main: () -> (code: i32) =
    mut n: i32 = 0
    defer mark(7)
    loop do
        defer mark(n)
        inc n
        continue when n == 1
        break
    end loop
    code = trace
end main
"""),
        ("err-nested-return", r"""mut trace: i32 = 0
mark: (x: i32) -> none = trace = trace * 10 + x end mark
run: () -> (r: i32) =
    defer mark(2)
    defer mark(begin
        r = 42
        return
    end)
    defer mark(4)
end run
public main: () -> (code: i32) =
    _ = run()
    code = trace
end main
"""),
        ("err-region", r"""mut trace: i32 = 0
mark: (x: i32) -> none = trace = x end mark
run: (x: i32) -> none =
    defer mark(x + 1)
    unchecked begin
        defer mark(x + 2)
        return
    end unchecked
end run
public main: () -> (code: i32) =
    run(41)
    code = trace
end main
"""),
        ("err-match", r"""bad: atom
missing: atom
other: atom
get: () -> (v: i32) ! bad | missing | other = fail missing end get
public main: () -> (code: i32) =
    code = get() else (problem)
        match problem
            bad, missing: 42
            other: 0
        end match
    end
end main
"""),
        ("ops-callback", r"""handler: type = (x: i32, y: i32) -> (r: i32)
combine: (x: i32, y: i32) -> (r: i32) = x + y end combine
apply: (f: handler, x: i32) -> (r: i32) =
    r = f(x, if x == 40 then 2 else 1 end if)
end apply
public main: () -> (code: i32) = apply(combine, 40) end main
"""),
        ("ops-image", r"""handler: type = () -> (r: i32)
saved: handler = answer
answer: () -> (r: i32) = 42 end answer
public main: () -> (code: i32) = saved() end main
"""),
        ("ops-c-abi", r"""handler: type = extern(c) (x: i32) -> (r: i32)
extern(c) plus_one: (x: i32) -> (r: i32) = x + 1 end plus_one
public main: () -> (code: i32) =
    f: handler = plus_one
    code = f(41)
end main
"""),
        ("ops-export", r"""public extern(c) increment: (x: i32) -> (r: i32) = x + 1 end increment
public main: () -> (code: i32) = increment(41) end main
"""),
        ("ops-switch", r"""public extern(c) swap: (save: ptr mut usize, resume: usize) -> none =
    compiler.stack_switch(save, resume)
end swap
public main: () -> (code: i32) = 42 end main
"""),
        ("ops-import", r"""extern(c) read_value: () -> (r: i32)
public main: () -> (code: i32) = read_value() end main
"""),
        ("ops-code-guard", r"""handler: type = extern(c) (x: i32) -> (r: i32)
public main: () -> (code: i32) =
    unchecked begin
        f: handler = handler(usize(0))
        code = f(42)
    end unchecked
end main
"""),
        ("ops-register", r"""public main: () -> (code: i32) =
    mut word: u32 = 0
    unchecked begin
        compiler.register_write(addr word, u32(0), compiler.normal_write, compiler.write_zero, 0xff)
    end unchecked
    code = 42
end main
"""),
        ("ops-sqrt", r"""public main: () -> (code: i32) =
    x: f64 = 1764.0
    code = i32(compiler.square_root(x))
end main
"""),
        ("inst-two-views", r"""identity: (t: type, x: t) -> (y: t) = x end identity
outer: (t: type, x: t) -> (y: t) = identity(x) end outer
public main: () -> (code: i32) =
    a: u8 = 3
    b: i32 = 4
    code = i32(outer(a)) + outer(b)
end main
"""),
        ("inst-fixed", r"""plus: (fixed n: usize, x: i32) -> (v: i32) = x + i32(n) end plus
public main: () -> (code: i32) = plus(n: 7, x: 5) end main
"""),
        ("inst-second-only", r"""reader: type = concept (t: type)
    read: (x: t) -> (v: i32)
end reader
take: (x: i32) -> (v: i32) = x end take
i32 is reader (read: take)
use: (t: type is reader, u: type is reader, x: t, y: u) -> (v: i32) = u.read(y) end use
public main: () -> (code: i32) =
    x: i32 = 3
    code = use(x, x) + i32.read(x)
end main
"""),
        ("inst-through", r"""reader: type = concept (t: type)
    read: (x: t) -> (v: i32)
end reader
take: (x: i32) -> (v: i32) = x end take
i32 is reader (read: take)
box: type = struct
    n: i32
end box
box is reader through n
public main: () -> (code: i32) =
    b: box = (n: 9)
    code = box.read(b)
end main
"""),
        ("inst-erased", r"""reader: type = concept (t: type)
    read: (self: ptr t, n: i32) -> (v: i32)
end reader
take: (p: ptr i32, k: i32) -> (v: i32) = k end take
i32 is reader (read: take)
use: (t: type is reader, x: ptr t) -> (v: i32) = t.read(x, n: 1) end use
public main: () -> (code: i32) =
    x: i32 = 3
    r: any reader = any(addr x)
    code = r.read(n: 4) + use(addr r)
end main
"""),
        ("inst-unanswered", r"""reader: type = concept (t: type)
    read: (self: ptr t) -> (v: i32)
end reader
run: (x: any reader) -> (v: i32) = x.read() end run
"""),
        ("sh-swap", r"""pair: type = struct a: i32 b: i32 end pair
public main: () -> (code: i32) =
    mut p: pair = (b: 7, a: 2)
    p = (a: p.b, b: p.a)
    q: pair = p
    q.a * 10 + q.b
end main
"""),
        ("sh-index", r"""public main: () -> (code: i32) =
    mut a: [3]i32 = [2, of 5]
    i: usize = 1
    a[i] = a[0]
    a[i] += 3
    inc a[i]
    a = [a[2], a[1], a[0]]
    a[i]
end main
"""),
        ("sh-nested", r"""box: type = struct a: [2]i32 n: i32 end box
public main: () -> (code: i32) =
    mut x: [2]box = [of (a: [3, 5], n: 1)]
    i: usize = 1
    x[i].a[0] = x[0].a[1]
    inc x[i].n
    x[i].a[0] + x[1].n
end main
"""),
        ("sh-pointer", r"""public main: () -> (code: i32) =
    mut x: i32 = 3
    p: ptr mut i32 = addr x
    p.val += 4
    p.val
end main
"""),
        ("sh-slice", r"""public main: () -> (code: i32) =
    mut a: [4]i32 = [1, 2, 3, 4]
    s: []mut i32 = a[1..<4]
    t: []mut i32 = s[0..1]
    t[0] = 8
    t[0] + i32(lenof t)
end main
"""),
        ("sh-pair", r"""public main: () -> (code: i32) =
    x: u128 = 18446744073709551619
    mut y: u128 = x
    y = 7
    z: i128 = -5
    0
end main
"""),
        ("targets-atomic", r"""public main: () -> (code: i32) =
    mut cell: u32 = 0
    compiler.atomic_store(addr cell, 41, compiler.release)
    old := compiler.atomic_compare_exchange(addr cell, 41, 42, compiler.acq_rel, compiler.acquire)
    compiler.thread_fence(compiler.seq_cst)
    code = i32(compiler.atomic_load(addr cell, compiler.acquire))
end main
"""),
        ("targets-image", r"""public main: () -> (code: i32) =
    mut cell: u16 = 0
    compiler.register_write(addr cell, 42, compiler.normal_write, compiler.write_zero, 0xff)
    compiler.compiler_barrier()
    code = i32(compiler.register_read(addr cell, compiler.normal_read))
end main
"""),
        ("targets-float", r"""public main: () -> (code: i32) =
    x: f32 = 6.0
    y := compiler.fused_multiply_add(x, x, x)
    code = i32(compiler.widen_half(compiler.narrow_half(y)))
end main
"""),
        ("targets-assembly", r"""public main: () -> (code: i32) =
    code = assembler.block("movq {x}, {r} # {ignored}", in x: i32 at general = 42, out r: i32 at general)
end main
"""),
        ("targets-registers", r"""public main: () -> (code: i32) =
    (a, b) := assembler.block("movq {v}, %rax\nmovq {v}, %rdx", in v: i32 at rcx = 21, out a: i32 at rax, out b: i32 at rdx)
    code = a + b
end main
"""),
        ("wide-distinct-equality", r"""descriptor: type = distinct i128
public main: () -> (code: i32) =
    code = 1
    out: descriptor = descriptor(1)
    return when out == descriptor(2)
    code = 42
end main
"""),
        ("wide-distinct-order", r"""stamp: type = distinct u128
earlier: (a: stamp, b: stamp) -> (yes: bool) = a < b end earlier
public main: () -> (code: i32) =
    code = if earlier(stamp(1), stamp(18446744073709551616)) then 42 else 1 end if
end main
"""),
        ("wide-distinct-extract", r"""stamp: type = distinct u128
public main: () -> (code: i32) =
    a: stamp = stamp(41)
    code = i32(u128(a) + 1)
end main
"""),
        ("wide-module-conversion", r"""mut stored: u128 = 0
public main: () -> (code: i32) =
    a: u32 = 7
    stored = u128(a)
    code = 42
end main
"""),
        ("wide-distinct-flags", r"""flags: type = distinct u128
public main: () -> (code: i32) =
    mut a: flags = flags(1)
    b: flags = flags(8)
    a |= b
    c: flags = a & ~b
    code = i32(u128(c))
end main
"""),
        ("distinct-flag-update", r"""flags: type = distinct u16
public main: () -> (code: i32) =
    mut a: flags = flags(1)
    b: flags = flags(8)
    a |= b
    c: flags = a & ~b
    code = i32(u16(c))
end main
"""),
        ("distinct-indirect-update", r"""flags: type = distinct u16
bump: (inout a: flags) -> none =
    a |= flags(2)
end bump
public main: () -> (code: i32) =
    mut a: flags = flags(40)
    bump(a)
    code = i32(u16(a))
end main
"""),
        ("distinct-slice-update", r"""flags: type = distinct u16
flip: (r: []mut flags, i: usize) -> none =
    r[i] ^= flags(2)
end flip
public main: () -> (code: i32) =
    mut r: [2]flags = [flags(1), flags(40)]
    flip(r[0..2], 1)
    code = i32(u16(r[1]))
end main
"""),
        ("distinct-module-store", r"""flags: type = distinct u16
mut stored: flags = flags(0)
public main: () -> (code: i32) =
    a: u16 = 42
    stored = flags(a)
    code = i32(u16(stored))
end main
"""),
        ("wide-distinct-module", r"""stamp: type = distinct u128
mut saved: stamp = stamp(0)
mut bits: u128 = 0
public main: () -> (code: i32) =
    a: u32 = 41
    saved = stamp(u128(a))
    bits = u128(saved)
    saved = stamp(bits + 1)
    code = i32(u128(saved))
end main
"""),
        ("distinct-indexed-bits", r"""flags: type = distinct u16
mut words: [2]flags = [flags(0), flags(1)]
public main: () -> (code: i32) =
    mut i: usize = 0
    a: flags = flags(40)
    words[i] = a | flags(2)
    code = i32(u16(words[i]))
end main
"""),
        ("wide-distinct-indexed-bits", r"""stamp: type = distinct u128
replace: (a: []mut stamp, i: usize, bits: stamp) -> none =
    a[i] = ~bits & stamp(42)
end replace
public main: () -> (code: i32) =
    mut words: [2]stamp = [stamp(0), stamp(1)]
    replace(words[0..2], 1, stamp(1))
    code = i32(u128(words[1]))
end main
"""),
        ("wide-carry", r"""public main: () -> (code: i32) = mut a: u128 = 18446744073709551615
inc a
a -= 1
dec a
i32(a >> 60) end main
"""),
        ("wide-order", r"""public main: () -> (code: i32) = x: i128 = -18446744073709551617
y: i128 = -2
if x < y and y >= x and x <> y then i32(-y) else 0 end if end main
"""),
        ("wide-casts", r"""public main: () -> (code: i32) = x: i32 = -7
y: i128 = i128(x)
z: u128 = u128(-y)
i32(i128(z)) end main
"""),
        ("wide-product", r"""public main: () -> (code: i32) = x: i128 = -12
y: i128 = -3
i32(x * y +% (y *% y)) end main
"""),
        ("wide-mask", r"""public main: () -> (code: i32) = a: u128 = 18446744073709551616
b: u128 = ~a
i32(((a << 2) | ((b ^ a) & 7)) >> 64) end main
"""),
        ("wide-shift", r"""public main: () -> (code: i32) = x: i128 = -18446744073709551616
i32(-(x >> 64)) end main
"""),
        ("wide-unchecked", r"""public main: () -> (code: i32) = x: i32 = -1
unchecked begin
y: u128 = u128(x)
code = i32(y + 4)
end unchecked end main
"""),
        ("wide-div", r"""public main: () -> (code: i32) = x: i128 = -41
y: u128 = 18446744073709551616
i32(x / -5) - i32(x % 5) + i32(y / 9223372036854775808) end main
"""),
        ("wide-range", r"""public main: () -> (code: i32) = mut n: i32 = 0
for i in i128(-2)..i128(2) do
n += i32(i) + 2
end for
n end main
"""),
        ("wide-guards", r"""public main: () -> (code: i32) = x: i128 = -1
unchecked begin
code = i32(x >> x)
end unchecked end main
"""),
        ("text-char", r"""letter: u32 = '\u{1F642}'
public main: () -> (code: i32) = i32(letter - '🙂' + '\e') end main
"""),
        ("text-pool", r"""public main: () -> (code: i32) =
    a: []u8 = "\xC3\xA9"
    b: utf8 = "\u{E9}"
    c: cstring = "é"
    d: utf16 = "é"
    _ = c
    i32(lenof a + lenof b + lenof d)
end main
"""),
        ('text-raw', 'public main: () -> (code: i32) =\n    a: utf16 = """first\n    🙂\\n\n      \n    """\n    b: utf16 = "first\\n\\u{1F642}\\\\n\\n\\n"\n    i32(lenof a + lenof b)\nend main\n'),
        ("text-empty", r"""public main: () -> (code: i32) =
    a: []u8 = ""
    b: []u8 = "\x00"
    i32(lenof a + lenof b)
end main
"""),
        ("text-static", r"""a: utf16 = "😀"
b: cstring = "hey"
public main: () -> (code: i32) = _ = b
i32(lenof a) end main
"""),
        ("text-symbol", r"""extern(c) link(symbol: "p\x75ts") say: (s: cstring) -> (n: i32)
public main: () -> (code: i32) = say("hi") end main
"""),
        ("text-boundary", r"""public main: () -> (code: i32) =
    x: utf16 = "a😀z"
    y: utf16 = x[1..1]
    i32(lenof y)
end main
"""),
        ("text-unchecked", r"""public main: () -> (code: i32) =
    x: utf8 = "a😀z"
    unchecked begin
        y: utf8 = x[1..<5]
        code = i32(lenof y)
    end unchecked
end main
"""),
        ("text-index", r"""public main: () -> (code: i32) =
    x: utf8 = "a😀z"
    i32(x[1])
end main
"""),
        ("text-project", r"""public main: () -> (code: i32) =
    x: utf8 = "Hi"
    y: []u8 = []u8(x)
    i32(lenof y)
end main
"""),
        ("loop-array-index", r"""public main: () -> (code: i32) =
    mut a: [2]i32 = [1, 2]
    for x, i in a do
        inc x
        x += i32(i)
        continue when x == 2
        break
    end for
    a[1]
end main
"""),
        ("loop-slice", r"""bump: (s: []mut i32) -> none =
    for x in s do
        x = x + 3
    end for
end bump
public main: () -> (code: i32) =
    mut a: [2]i32 = [1, 2]
    bump(a[0..<2])
    code = 0
    for v, j in a[1..<2] do
        code = v + i32(j)
    end for
    for v in a[2..<2] do
        code = v
        break
    end for
end main
"""),
        ("loop-label", r"""clean: () -> none = end clean
public main: () -> (code: i32) =
    a: [2]i32 = [1, 2]
    b: [2]i32 = [3, 4]
    code = 0
    outer: for x in a do
        defer clean()
        for y in b do
            continue outer when x == 1
            code = x + y
            break outer
        end for
    end outer
end main
"""),
        ("loop-field", r"""pair: type = struct
    x: i32
    y: i32
end pair
public main: () -> (code: i32) =
    mut a: [2]pair = zeroed
    for p in a do
        p.x = p.y
        inc p.y
    end for
    a[0].y
end main
"""),
        ("loop-range-index", r"""public main: () -> (code: i32) =
    code = 0
    for x, i in 2..4 do
        code = code + x + i32(i)
        continue
    end for
end main
"""),
        ("loop-nested", r"""public main: () -> (code: i32) =
    mut a: [2][2]i32 = zeroed
    for row in a do
        for x in row do
            inc x
        end for
    end for
    a[0][1]
end main
"""),
        ("loop-inout", r"""bump: (inout v: i32) -> none = inc v end bump
public main: () -> (code: i32) =
mut a: [2]i32 = [1, 2]
for x in a do bump(x) end for
a[0]
end main
"""),
        ("multi", r"""f: () -> (a: i32, b: i32) = a = 1
b = a + 1 end f
public main: () -> (code: i32) = (a,b) := f()
a+b end main
"""),
        ("unpack", r"""box: type = struct x: i32 y: i32 end box
f: () -> (r: i32) =
    b: box = box(x: 1, y: 2)
    (x, y) := b
    r = x + y
end f
"""),
        ("layout", r"""box: type = struct x: u8 y: usize end box
public main: () -> (code: i32) = i32(sizeof box + alignof box + offsetof box.y) end main
"""),
        ("datum", r"""a: [2]i32 = [1,2]
public main: () -> (code: i32) = a[1] end main
"""),
        ("range", r"""public main: () -> (code: i32) = mut a: i32 = 0
for i in 1..4 do a += i end for
for i in 0..<4 do continue when i == 2
a += i end for
a end main
"""),
        ("array-call", r"""public main: () -> (code: i32) = x: [2]i32 = f()
x[1] end main
f: () -> (a: [2]i32) = [1,2] end f
"""),
        ("inout", r"""public main: () -> (code: i32) = mut x: i32 = 1
bump(x)
x end main
bump: (inout x: i32) -> none = inc x end bump
"""),
        ("by-value", r"""public main: () -> (code: i32) = a: [2]i32 = [1,2]
sum(a, a[1]) end main
sum: (x: [2]i32, k: i32) -> (r: i32) = x[0] + k end sum
"""),
        ("record-call", r"""pair: type = struct a: i32 b: i32 end pair
f: (x: pair) -> (y: pair) = x end f
public main: () -> (code: i32) = p: pair = (a: 1, b: 2)
q: pair = f(p)
q.a end main
"""),
        ("code-address", r"""handler: type = extern(c) (x: i32) -> (r: i32)
public main: () -> (code: i32) =
    unchecked begin
        f: handler = handler(usize(1))
        code = f(42)
    end unchecked
end main
"""),
        ("nested-layout", r"""inner: type = struct tag: u16 count: usize end inner
outer: type = struct byte: u8 node: inner end outer
public main: () -> (code: i32) = i32(sizeof outer + alignof inner + offsetof outer.node.count) end main
"""),
        ("array-layout", r"""public main: () -> (code: i32) = i32(sizeof [4]usize + alignof [2]u64) end main
"""),
        ("static-record", r"""box: type = struct x: i32 y: i32 end box
p: box = box(y: 2, x: -1)
public main: () -> (code: i32) = p.y end main
"""),
        ("static-repeat", r"""a: [4]i32 = [4 of 3]
public main: () -> (code: i32) = a[2] end main
"""),
        ("variant-local-tag", r"""choice: type = struct
    kind: variant
        leaf |
        pair: (first: u8, second: u8)
    end kind
end choice

public main: () -> (code: i32) =
    local: choice = (kind: pair(first: 20, second: 22))
    match local.kind
        leaf: code = 1
        pair: code = 42
    end match
end main
"""),
        ("variant-module-alias", r"""choice: type = struct
    kind: variant
        leaf |
        pair: (first: i32, second: i32)
    end kind
end choice

mut state: choice

public main: () -> (code: i32) =
    state.kind = pair(first: 20, second: 21)
    match state.kind
        leaf: code = 1
        pair(first, inout second): if true then
                                       second = second + 1
                                       code = first + second
                                   end if
    end match
end main
"""),
        ("variant-module-array-zero", r"""choice: type = struct
    kind: variant
        leaf |
        row: (values: [2]u16)
    end kind
end choice

mut state: choice

public main: () -> (code: i32) =
    state.kind = row(values: zeroed)
    match state.kind
        leaf: code = 1
        row: code = 42
    end match
end main
"""),
        ("packed-fields", r"""image: type = layout(packed) struct
    flag: bool at 0
    count: u4 at 4..7
end image
public main: () -> (code: i32) =
    mut x: image = zeroed
    x.flag = true
    x.count = 13
    code = 0
    if x.flag and x.count == 13 then
        code = 42
    end if
end main
"""),
        ("packed-construction", r"""a: atom
b: atom
mode: type = u4 (a = 0 | b = 4)
image: type = layout(packed, u16) struct
    state: mode at 0..3
    pins: [2]u2 at 4..7
    flag: bool at 15
end image
make: (n: u8) -> (result: image) =
    result = (state: b, pins: [2 of n], flag: true)
end make
public main: () -> (code: i32) =
    x: image = make(2)
    code = i32(x.pins[1])
    if x.state == b then
        code += 40
    end if
end main
"""),
        ("packed-width-in-unchecked", r"""image: type = layout(packed) struct
    field: u2 at 0..1
end image
amount: () -> (value: u8) = 4 end amount
public main: () -> (code: i32) =
    mut x: image = zeroed
    unchecked begin
        x.field = amount()
    end unchecked
    code = 99
end main
"""),
        ("packed-index-in-unchecked", r"""image: type = layout(packed) struct
    fields: [4]u2 at 0..7
end image
index: () -> (value: usize) = 4 end index
public main: () -> (code: i32) =
    mut x: image = zeroed
    unchecked begin
        x.fields[index()] = 1
    end unchecked
    code = 99
end main
"""),
        ("packed-array-snapshot", r"""image: type = layout(packed, u16) struct
    lo: [2]u2 at 0..3
    hi: [2]u2 at 8..11
end image
public main: () -> (code: i32) =
    mut x: image = zeroed
    x.lo = [1, 3]
    x.hi = x.lo
    values: [2]u8 = x.hi
    code = i32(values[1])
end main
"""),
        ("distinct-flags", r"""flags: type = distinct u32
public main: () -> (code: i32) =
    a: flags = flags(1)
    b: flags = a | flags(2)
    code = i32(u32(b))
end main
"""),
        ("distinct-call-image", r"""flags: type = distinct u32
mask: flags = flags(42)
identity: (x: flags) -> (y: flags) = x end identity
public main: () -> (code: i32) =
    a: flags = identity(flags(3))
    code = i32(u32(a) + u32(mask))
end main
"""),
        ("ordinary-enum-equality", r"""off: atom
on: atom
state: type = (off = 3 | on = 7)
public main: () -> (code: i32) =
    a: state = on
    code = 42
    if a == off then
        code = 1
    end if
end main
"""),
        ("lift-loop", r"""public main: () -> (code: i32) =
    a: [3]i32 = [39, 0, 0]
    b := a + 3
    code = b[0]
end main
"""),
        ("lift-update", r"""public main: () -> (code: i32) =
    mut a: [3]i32 = [39, 0, 0]
    a += 3
    code = a[0]
end main
"""),
        ("lift-snapshot", r"""row: type = [3]i32
mut a: row = [39, 0, 0]
right: () -> (r: i32) =
    a[0] = 1
    r = 3
end right
public main: () -> (code: i32) =
    a = a + right()
    code = a[0]
end main
"""),
        ("lift-broadcast", r"""public main: () -> (code: i32) =
    a: [4]f32 = [39.0, 0.0, 0.0, 0.0]
    b := a + 3.0
    code = i32(b[0])
end main
"""),
        ("lift-fma-vector", r"""public main: () -> (code: i32) =
    a: [2]f64 = [20.0, 0.0]
    b: [2]f64 = [2.0, 0.0]
    c: [2]f64 = [2.0, 0.0]
    d := compiler.fused_multiply_add(a, b, c)
    code = i32(d[0])
end main
"""),
        ("lift-fma-loop", r"""public main: () -> (code: i32) =
    a: [3]f64 = [20.0, 0.0, 0.0]
    b: [3]f64 = [2.0, 0.0, 0.0]
    c: [3]f64 = [2.0, 0.0, 0.0]
    d := compiler.fused_multiply_add(a, b, c)
    code = i32(d[0])
end main
"""),
        ("lift-wide", r"""public main: () -> (code: i32) =
    a: [2]i128 = [39, 0]
    b := a +% 3
    code = i32(b[0])
end main
"""),
        ("lift-array-comparison", r"""public main: () -> (code: i32) =
    a: [2]i32 = [1, 2]
    b: [2]i32 = [1, 2]
    if a == b then code = 1 else code = 42 end if
end main
"""),
        ("lift-mismatched-length", r"""public main: () -> (code: i32) =
    mut a: [2]i32 = [1, 2]
    b: [3]i32 = [3, 4, 5]
    a += b
    code = a[0]
end main
"""),
    ]:
        yield name, source, name in {"ops-code-guard", "lift-array-comparison", "lift-mismatched-length"}


# Both widths accept assembly with a register class. Only one accepts
# the named x86 registers and the requested atomic and floating features.
HOST_ONLY = {"targets-registers", "targets-atomic", "targets-float", "ops-sqrt",
             "lift-fma-vector", "lift-fma-loop"}


def projects(host):
    yield "import-record", host("""import pair
public main: () -> (code: i32) =
    a: pair.box = (x: 42, y: 1)
    code = pair.read(a)
end main
""", {"root/pair/lib.ldn": """public box: type = struct x: i32 y: usize end box
public read: (a: box) -> (n: i32) = a.x end read
"""}), False
    yield "import-instance", host("""import pair
public main: () -> (code: i32) =
    x: usize = 1
    code = i32(pair.same(x))
end main
""", {"root/pair/lib.ldn": """public same: (t: type, x: t) -> (r: t) = x end same
"""}), False
    yield "import-refusal", host("""import pair
public main: () -> (code: i32) =
    code = pair.read()
end main
""", {"root/pair/lib.ldn": """public bad: atom
public read: () -> (r: i32) ! bad = fail bad end read
"""}), True


def compare(reference, programs, output, host, frame, run, analysis=False, layout=False, refine=None, transport=False):
    stage = "liveness" if analysis else "lowering"
    tag64 = 65518 if analysis else 65520
    if layout:
        stage, tag64 = "layout", 65516
    if transport:
        stage, tag64 = "transport", 65512
    groups = [(name, host(source), negative) for name, source, negative in cases()]
    groups.extend(projects(host))
    empty = set()
    if stage == "lowering":
        # The type-only module has no IR records on either width. The
        # reader still has to verify the unit and return successfully.
        empty.add("array-type-is-declared")
        for name in ("array-type-is-declared", "declaration-text-operands",
                     "pointer-comparison-same-referent", "r440-optional-origin-edges",
                     "r720-discard-inferred-values", "variant-case-construction",
                     "variant-runtime-array-payload"):
            directory = Path("compiler/tests/fixtures/positive") / name
            source, = directory.glob("*.ldn")
            groups.append((name, host(source.read_text()), False))
    witnesses = {}
    if transport:
        groups[0:0] = [(name, host(text), False) for name, text in transport_cases.cases()]
    if layout or transport:
        witnesses = transport_cases.witnesses() if transport else layout_cases.witnesses()
        groups.extend((name, host(text), False) for name, (text, _) in witnesses.items())
    if len({name for name, *_ in groups}) != len(groups):
        raise ValueError("duplicate lowering case")

    def check(request):
        name, source, negative, width, tag = request
        key = f"{stage}-{name}-{width}"
        data = tag.to_bytes(2, "big") + frame(source)
        (output / f"{key}.in").write_bytes(data)
        ada = run([reference], output / f"{key}.ada", data)
        status, records = ada.split(b"\n", 1)
        refused = int(status) != 0
        if (not records) != (name in empty) or refused != (negative or (width == 32 and name in HOST_ONLY)):
            raise ValueError(f"{key}: unexpected Ada response")
        if refused and len(records.splitlines()) != int(status):
            raise ValueError(f"{key}: incomplete Ada refusal")
        expected = ada if refused else ada + records
        counts = Counter()
        if (layout or transport) and not refused:
            # One reader request rebuilds each objective with notes on
            # and off. Ada runs the isolated pass on fresh input each time.
            projections = []
            offsets = (0, -2, -4) if transport else (4, 0, -2)
            for objective, offset in zip(layout_cases.OBJECTIVES, offsets):
                reply = ada if not offset else run(
                    [reference], output / f"{key}.{objective}.ada",
                    (tag + offset).to_bytes(2, "big") + data[2:])
                if int(reply.splitlines()[0]) != 0:
                    raise ValueError(f"{key}: Ada refused {objective}")
                projections.append(reply.split(b"\n", 1)[1])
            expected = None
        for label, command in programs.items():
            path = output / f"{key}.{label}"
            actual = run(command, path, data)
            if (layout or transport) and not refused and expected is None:
                audit = transport_cases if transport else layout_cases
                report, counts, units = audit.reports(actual, projections, path)
                if name in witnesses:
                    layout_cases.behaviour(refine, output / key, width, units, counts,
                                           *witnesses[name])
                (output / f"{key}.json").write_text(report)
                expected = actual
            if actual != expected:
                line = next((i for i, (a, b) in enumerate(
                    zip(actual.splitlines(), expected.splitlines()), 1) if a != b),
                    1 + min(actual.count(b"\n"), expected.count(b"\n")))
                raise ValueError(f"{path} differs from {key} reference at line {line}")
        return refused, expected if layout or transport else ada, counts

    # Every request has its own files. Consume results in source order.
    requests = [(name, source, negative, width, tag)
                for name, source, negative in groups
                for width, tag in ((64, tag64), (32, tag64 - 1))]
    digest = hashlib.sha256()
    totals = Counter()
    refusals = differences = 0
    with ThreadPoolExecutor(max_workers=6) as pool:
        for i, (refused, response, counts) in enumerate(pool.map(check, requests)):
            totals.update(counts)
            digest.update(response)
            refusals += refused
            if i % 2:
                differences += previous != response
            else:
                previous = response
    print(stage, len(groups), "groups", len(requests) - refusals, "units",
          refusals, "refusals", differences, "target differences",
          digest.hexdigest(), flush=True)
    if layout:
        print("layout across objectives", dict(totals), flush=True)
        if not all(totals[k] for k in ("removed", "threaded", "rotated", "traps", "returns")):
            raise ValueError("missing layout transformation")
    if transport:
        print("transport across objectives", dict(totals), flush=True)
        if not all(totals[k] for k in (*transport_cases.REASONS, "pieces", "retained homes",
                                       "returns", "speed differences")):
            raise ValueError("missing distinct transport coverage")
