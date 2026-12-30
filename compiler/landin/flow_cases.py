"""Assignment, cleanup and origin comparisons over in-memory projects."""
from pathlib import Path


def cases(host):
    for name in """
        a-refused-write-still-assigns aggregate-call-result-missing-at-early-exit
        aggregate-call-result-not-assigned-on-every-path
        an-inout-argument-is-locked-whether-written-or-not any-frame-origin-escape
        any-inferred-result-frame-escape array-argument-unassigned array-field-inout-beside-its-view
        array-literal-assignment-reads-incoming-state array-literal-lent-escapes
        array-mixed-repetition-assignment-reads-incoming-state array-reference-frame-return
        array-reference-zeroed array-repetition-reads-incoming-state array-return-unassigned
        array-value-not-enabled assigned-on-one-path-only assignment-to-a-parameter
        assignment-to-an-immutable-binding borrow-read-above-inout-in-loop
        borrow-read-after-inout-loop borrow-read-through-view-address
        borrow-survives-untaken-replacement borrowed-source-inout caller-parameter-extra-field
        caller-parameter-field-order caller-parameter-field-width caller-parameter-needs-site
        caller-parameter-of-its-own-record caller-parameter-read-only compound-assignment-immutable
        compound-assignment-unassigned condition-is-not-believed
        control-expression-branch-type-mismatch control-expression-early-return-needs-result
        control-expression-fallthrough-does-not-borrow-returned-facts
        control-expression-fallthrough-without-value control-expression-function-signature-mismatch
        deep-nested-child-copy-unassigned deep-nested-leaf-unassigned
        defer-read-not-assigned-on-return derived-address-escaping derived-address-live-view
        derived-address-local-array derived-address-local-descriptor derived-address-local-slice
        derived-address-value-array derived-address-wrong-from derived-array-slice-by-value
        derived-array-slice-local derived-array-slice-local-field derived-array-slice-wrong-from
        destructured-local-escape erased-writable-view-under-from escaping-argument-frame-origin
        escaping-argument-in-defer escaping-argument-in-if-condition
        escaping-argument-in-nested-argument escaping-argument-in-while-condition
        escaping-frame-reference escaping-inout-is-spelled-for-an-inout-part
        escaping-into-function-value escaping-into-later-local
        escaping-into-node-declared-after-the-list escaping-into-target escaping-into-third-place
        for-any-element-read-only for-array-element-read-only for-collection-element-read-only
        frame-origin-loop-carried frame-origin-loop-carried-three-steps frame-origin-return
        frame-origin-through-assigned-copy frame-origin-under-from function-field-unassigned
        function-result-unassigned function-type-parameter-name-duplicate
        function-type-return-name-duplicate generic-any-carrier-frame-escape
        generic-explicit-reference-frame generic-from-pointer-handle-beside-inout
        generic-literal-lent-escapes generic-pointer-result-live-view
        generic-reference-carrier-live-view generic-reference-result-escaping
        generic-reference-result-frame generic-reference-result-immutable
        generic-reference-result-wrong-from generic-scalar-result-escaping
        generic-slice-field-wrong-from immutable-array-copy immutable-array-element
        immutable-array-inout-reports-once immutable-array-mixed-repetition-assignment
        immutable-scalar-zeroed-assignment immutable-struct-array-field-copy
        immutable-struct-array-field-literal immutable-struct-array-field-repetition
        immutable-struct-array-field-whole-copy immutable-struct-array-field-zeroed
        immutable-struct-construction-assignment immutable-struct-field
        immutable-struct-literal-assignment immutable-struct-zeroed-assignment
        immutable-variant-case-assignment immutable-variant-runtime-array-payload
        increment-unassigned-local-array-element inferred-array-repetition-reads-incoming-state
        inout-field-beside-a-view-of-its-binding inout-mut-slice-parameter-drops-inout
        inout-pointer-field-is-exact inout-pointer-forwarded-is-exact inout-pointer-is-exact
        inout-pointer-through-function-value-is-exact inout-same-place-twice inout-slice-is-exact
        line-leading-minus-continues-the-value local-array-computed-read-not-whole-assigned
        local-array-computed-write-establishes-no-fact local-array-copy-from-unassigned
        local-array-copy-not-assigned-on-every-path local-array-element-not-assigned
        local-array-element-not-assigned-on-every-path local-array-initializer-from-unassigned
        local-shadowing-a-named-return-is-reported-there local-struct-inferred-not-on-every-path
        local-struct-inferred-source-unassigned local-struct-initializer-not-on-every-path
        local-struct-initializer-source-unassigned loop-exit-skips-assignment
        multiple-return-unassigned named-return-not-assigned nested-storage-argument-unassigned
        nested-struct-argument-unassigned nested-struct-array-copy-unassigned
        nested-struct-array-element-unassigned nested-struct-child-copy-unassigned
        nested-struct-child-inference-unassigned nested-struct-child-initializer-unassigned
        nested-struct-scalar-field-unassigned noreturn-failure-escape
        packed-field-of-a-read-only-place r440-optional-origin-aliased-write
        r440-optional-origin-frame-join r440-optional-origin-inout-write
        r440-optional-origin-loop-frame r440-optional-origin-missing-from
        r440-optional-origin-module-write r440-optional-origin-recovery-source
        r440-optional-origin-static-present r440-optional-origin-wrong-parameter
        r440-origin-deferred-address-index r440-origin-deferred-pointer-conversion
        r440-origin-deferred-slice-bound r440-origin-elsif-false-mutation
        r440-origin-guarded-break-cleanup r440-origin-guarded-break-value
        r440-origin-guarded-continue-cleanup r440-origin-guarded-fail-cleanup
        r440-origin-guarded-fail-value r440-origin-guarded-return-cleanup
        r440-origin-if-false-mutation r440-origin-pointer-conversion-escaping-call
        r440-origin-short-circuit-empty-proof r440-origin-while-complete-mutation
        r440-origin-while-false-mutation r450-contextual-boundary-returned-assignment
        r450-expression-body-unassigned-result
        r450-review-frontend-uninitialized-arithmetic r470-scalar-reference-controls
        r480-callback-frame-escape r480-helper-frame-retention r480-recovery-assignment
        r480-recovery-exposed-storage r480-recovery-retains-borrow r490-distinct-origin
        r490-fill-frame-escape r490-fill-unassigned r490-inferred-recovery-immutable
        r491-consumed-subplace-reads r491-function-final-value-refusals
        r491-generic-array-field-unassigned r491-sink-entry-overlap r491-sink-slice-storage
        r491-sunk-inout-exit-edges r491-writable-return-hidden-storage r630-frame-dma
        r720-labelled-block-borrow-after-break r720-labelled-block-break-origin
        r720-labelled-block-partial-assignment range-selection-is-not-a-place
        read-before-it-is-assigned readonly-slice-write reference-expression-body-permission
        reference-traversal-value-live-view returned-reference-missing-from
        scalar-selection-derived-origins scalar-selection-operand-escaping
        scalar-traversal-source-escaping selected-pointer-live-view
        sink-computed-index-names-the-local-copy sink-in-zero-or-more-loop sink-past-continue
        sink-repeated-by-while sink-through-dereference static-origin-writable-from
        struct-argument-unassigned struct-array-field-clear-keeps-fields-separate
        struct-array-field-clear-not-on-every-path struct-array-field-copy-keeps-fields-separate
        struct-array-field-copy-not-on-every-path struct-array-field-copy-source-unassigned
        struct-array-field-element-not-assigned-on-every-path
        struct-array-field-element-zeroed-immutable
        struct-array-field-element-zeroed-keeps-facts-separate struct-array-field-immutable-element
        struct-array-field-initializer-not-on-every-path
        struct-array-field-initializer-source-unassigned
        struct-array-field-literal-not-on-every-path struct-array-field-literal-reads-incoming-state
        struct-array-field-local-computed-unassigned struct-array-field-local-selection-not-enabled
        struct-array-field-local-unassigned-scalar struct-array-field-repetition-not-on-every-path
        struct-array-field-repetition-reads-incoming-state
        struct-array-field-whole-copy-not-on-every-path
        struct-array-field-whole-copy-source-unassigned
        struct-array-field-whole-self-copy-unassigned struct-array-fields-keep-assignment-separate
        struct-field-not-assigned struct-field-not-assigned-on-every-path
        struct-literal-array-field-source-unassigned struct-literal-reads-incoming-state
        struct-return-unassigned struct-with-an-array-field
        struct-zeroed-assignment-not-on-every-path sunk-inout-field-in-loop sunk-inout-not-restored
        text-conversion-wrong-from text-slice-result-is-read-only text-slice-result-keeps-origin
        thread-storage-address-kept-in-module trapping-arm-unassigned-return
        unchecked-keeps-a-borrow unchecked-keeps-definite-assignment unchecked-keeps-permissions
        undo-read-not-assigned-on-failure use-after-sink use-after-sink-across-loop
        use-after-sink-scalar utf8-index-result-has-no-address utf8-index-result-is-not-a-place
        variant-return-unassigned variant-struct-argument-unassigned
        variant-whole-copy-source-unassigned view-taken-again-after-break
        writes-to-an-immutable-binding-report-once written-binding-is-offered-mut
        written-type-origin-escape written-type-text-permissions written-type-wrong-from
    """.split():
        directory = Path("compiler/tests/fixtures/negative") / name
        yield name, host(next(directory.glob("*.ldn")).read_text())

    for name in """
        aggregate-assignment-reads-old-value-through-aliases
        aggregate-assignment-reads-old-value-through-views any-parameterized-provider-assignment
        any-parameterized-provider-field-assignment any-return-origin any-untracked-pointer-origin
        array-field-passed-inout array-literal-assignment-reads-old-value
        array-zeroed-assignment-clears-storage compound-assignment
        compound-assignment-overflow-traps copy-before-sink-remains-live defer-at-return-edge
        defer-call-shapes defer-cleanups-follow-control-edges defer-does-not-unwind-traps
        deferred-call-drops-its-result derived-array-slice-origin derived-storage-address-origin
        fixed-array-reference-shapes generic-from-reference-free-handle-beside-inout
        generic-from-reference-free-source generic-reference-carriers generic-reference-fields
        generic-reference-results generic-scalar-result-origin inout-pointer-alias-is-unchecked
        mixed-array-repetition-assignment-reads-old-value r250-references r470-array-inout-parameter
        r470-scalar-operator-origins r490-generic-cleanup-recovery r491-cleanup-verifier-storage
        r491-loop-assignment reference-array-scalar-index reference-expression-bodies
        reference-place-assignment-order reference-place-bounds-before-rhs
        reference-place-update-recovery reference-place-updates
        scalar-subobject-zeroed-assignment-clears-values scalar-zeroed-assignment-clears-values
        struct-array-field-literal-assignment-order struct-array-field-repetition-assignment-order
        struct-zeroed-assignment-clears-storage unchecked-does-not-reach-an-outer-cleanup
        unchecked-reaches-a-cleanup-written-inside undo-call-shapes
        undo-cleanups-follow-failure-edges undo-does-not-unwind-traps view-taken-again-through-inout
        wide-integer-assigned-narrowing-traps wide-integer-assigned-negative-traps
        wide-integer-conversion-assignment
    """.split():
        directory = Path("compiler/tests/fixtures/runtime") / name
        yield name, host(next(directory.glob("*.ldn")).read_text())

    # Each nonempty union has exactly one accepting declaration.
    # No static or untracked alternatives can mask a missing source.
    for shape in ("ptr i32", "[]i32"):
        kind = shape.split()[0].replace("[]i32", "slice")
        for actual in range(1, 8):
            values = [name for i, name in enumerate("abc") if actual & (1 << i)]
            body = "r = " + values[0]
            for i, name in enumerate(values[1:]):
                body += f"\n    if flag{i} then r = {name} end if"
            for claimed in range(8):
                names = [name for i, name in enumerate("abc") if claimed & (1 << i)]
                clause = " from " + ", ".join(names) if names else ""
                yield f"set-{kind}-{actual}-{claimed}", host(f"""
pick: (a: {shape}, b: {shape}, c: {shape}, flag0: bool, flag1: bool) -> (r: {shape}{clause}) =
    {body}
end pick
""")

    for name, program in {
        "held": "f: (x: []ptr i32) -> (p: ptr i32 from held x) = x[0] end f",
        "held-view": "f: (x: []i32) -> (p: ptr i32 from held x) = addr x[0] end f",
        "held-call": """
get: (x: []ptr i32) -> (p: ptr i32 from held x) = x[0] end get
f: (x: []ptr i32) -> (p: ptr i32 from held x) = get(x) end f""",
        "duplicate": "f: (x: ptr i32) -> (p: ptr i32 from x, x) = x end f",
        "unknown": "f: (x: ptr i32) -> (p: ptr i32 from z) = x end f",
        "value-array": "f: (x: [2]i32) -> (p: []i32 from x) = x[0..<2] end f",
        "inout-array": "f: (inout x: [2]i32) -> (p: []i32 from x) = x[0..<2] end f",
        "alias-read": """
f: (x: ptr i32) -> (r: ptr i32 from x) =
    mut slot: ptr i32 = x
    a := addr slot
    r = a.val
end f""",
        "alias-store": """
f: (x: ptr i32) -> (r: ptr i32 from x) =
    mut slot: ptr i32 = x
    a := addr slot
    local: i32 = 1
    a.val = addr local
    r = slot
end f""",
        "caller-store": "f: (inout y: ptr i32, x: ptr i32) -> none = y = x end f",
        "caller-escape": "f: (inout y: ptr i32, escaping x: ptr i32) -> none = y = x end f",
        "into": "f: (inout y: ptr i32, escaping into y x: ptr i32) -> none = y = x end f",
        "into-wrong": "f: (inout y: ptr i32, inout z: ptr i32, escaping into y x: ptr i32) -> none = z = x end f",
        "readonly-pointer": "f: (x: ptr i32) -> none = x.val = 4 end f",
        "readonly-slice": "f: (x: []i32) -> none = x[0] = 4 end f",
        "write-slice": "f: (x: []mut i32) -> none = x[0] = 4 end f",
        "static": "v: i32 = 1\nf: (x: ptr i32) -> (p: ptr i32 from x) = addr v end f",
        "static-write": "mut v: i32 = 1\nf: (x: ptr mut i32) -> (p: ptr mut i32 from x) = addr v end f",
        "implicit": "f: (x: ptr i32) -> (p: ptr i32 from x) = local := x\n local end f",
        "dynamic-write": "f: (i: usize) -> (r: [1]i32) = r[i] = 1 end f",
        "all-elements": "f: (i: usize) -> (r: i32) = mut a: [2]i32 a[0] = 1 a[1] = 2 r = a[i] end f",
        "else-no-value": "f: (x: bool) -> (r: i32) = if x then 1 else _ = x end if end f",
        "trap": "f: () -> (r: i32) = compiler.unreachable() end f",
        "nested-write": """
inner: type = struct value: i32 end inner
outer: type = struct nested: inner end outer
f: () -> (r: outer) = r.nested.value = 42 end f""",
        "named-address": "f: () -> (r: i32) = r = 0 a := addr r a.val = 1 end f",
        "named-slice": "f: () -> (r: [2]i32) = r = [1, 2] s := r[0..1] s[0] = 3 end f",
        "named-argument": """
init: (p: ptr mut i32) -> none = p.val = 1 end init
f: () -> (r: i32) = r = 0 init(addr r) end f""",
        "module-address": "k: i32 = 1\nmut g: ptr i32 = addr k",
        "try-diverging-arm": """
bad: atom
die: () -> noreturn ! bad = fail bad end die
f: (c: bool) -> (r: i32) ! bad =
    if c then
        try die()
    else
        r = 1
    end if
end f""",
        "recovered-no-value": """
bad: atom
die: () -> noreturn ! bad = fail bad end die
f: (c: bool) -> (r: i32) =
    die() else (e)
        _ = e
        if c then r = 1 end if
    end
end f""",
        "try-parts": """
bad: atom
two: (p: ptr i32) -> (a: ptr i32 from p, b: i32) ! bad =
    a = p
    b = 1
end two
f: () -> (r: ptr i32) ! bad =
    local: i32 = 1
    (a, b) := try two(addr local)
    r = a
end f""",
        "try-diverging-elsif": """
bad: atom
die: () -> noreturn ! bad = fail bad end die
f: (c: bool, d: bool) -> (r: i32) ! bad =
    if c then
        r = 2
    elsif d then
        try die()
    else
        r = 1
    end if
end f""",
        "literal-escaping": """
store: (escaping values: []u32) -> none = end store
f: () -> none = store([1, 2, 3]) end f""",
        "literal-escaping-into": """
store: (inout d: []u32, escaping into d values: []u32) -> none = d = values end store
f: (inout d: []u32) -> none = store(d, [1, 2, 3]) end f""",
        "literal-field": """
box: type = struct v: []u32 end box
keep: (b: box) -> (view: []u32 from b) = view = b.v end keep
f: () -> (view: []u32) = view = keep((v: [1, 2, 3])) end f""",
        "matrix-rows": """
f: () -> (r: i32) =
    mut a: [2][2]i32
    a[0] = [1, 1]
    a[1] = [1, 2]
    b: [2][2]i32 = a
    r = b[0][0]
end f""",
        "matrix-computed-read": """
f: (i: usize) -> (r: i32) =
    mut a: [2][2]i32
    a[0][0] = 1
    a[0][1] = 1
    a[1] = [1, 2]
    r = a[i][0]
end f""",
        "array-field-elements": """
box: type = struct v: [2]i32 n: i32 end box
f: () -> (r: i32) =
    mut b: box
    b.v[0] = 1
    b.v[1] = 2
    c: [2]i32 = b.v
    r = c[0]
end f""",
        "matrix-result-elements": """
f: () -> (r: [2][2]i32) =
    r[0][0] = 1
    r[0][1] = 1
    r[1][0] = 1
    r[1][1] = 1
end f""",
        "matrix-element-read": """
f: () -> (r: i32) =
    mut a: [2][2]i32
    a[0][0] = 1
    r = a[0][0]
end f""",
        "array-struct-copy": """
pair: type = struct x: i32 y: i32 end pair
f: () -> (r: i32) =
    mut a: [2]pair
    a[0].x = 1
    a[0].y = 1
    p: pair = a[0]
    r = p.x
end f""",
        "recovered-no-value-arm": """
bad: atom
die: () -> noreturn ! bad = fail bad end die
f: (c: bool) -> (r: i32) =
    if c then
        die() else (e)
            _ = e
            r = 2
        end
    else
        r = 1
    end if
end f""",
        "recovered-extra-value": """
bad: atom
die: () -> noreturn ! bad = fail bad end die
f: () -> (r: i32) =
    die() else (e)
        _ = e
        7
    end
end f""",
        "recovered-block-value": """
bad: atom
die: () -> noreturn ! bad = fail bad end die
f: () -> (r: i32) = die() else begin 7 end end f""",
        "recovered-statement": """
bad: atom
die: () -> noreturn ! bad = fail bad end die
f: () -> (r: i32) = x: i32 = 1 die() else begin r = x end end f""",
        "try-none-arm": """
bad: atom
step: () -> none ! bad = end step
f: (c: bool) -> (r: i32) ! bad =
    if c then
        try step()
    else
        r = 1
    end if
end f""",
        "try-nested-arm": """
bad: atom
die: () -> noreturn ! bad = fail bad end die
f: (c: bool, d: bool) -> (r: i32) ! bad =
    if c then
        if d then
            try die()
        else
            r = 2
        end if
    else
        r = 1
    end if
end f""",
        "noreturn-call-body": """
stop: () -> noreturn = compiler.unreachable() end stop
f: (c: bool) -> (r: i32) =
    stop()
end f""",
        "array-struct-array-copy": """
box: type = struct v: [2]i32 end box
f: () -> (r: i32) =
    mut a: [2]box
    a[0].v[0] = 1
    r = a[0].v[0]
end f""",
        "nested-fields-read": """
pair: type = struct x: i32 y: i32 end pair
two: type = struct a: pair b: pair end two
f: () -> (r: i32) =
    mut t: two
    t.a.x = 1
    t.a.y = 2
    q: pair = t.a
    r = t.a.x + q.y
end f""",
        "matrix-sink-restored": """
consume: (sink v: i32) -> none = end consume
f: () -> (r: i32) =
    mut a: [2][2]i32 = [[1, 2], [3, 4]]
    consume(a[0][0])
    a[0][0] = 1
    r = a[0][0]
end f""",
        "matrix-consumed-row": """
consume: (sink v: [2]i32) -> none = end consume
f: () -> (r: i32) =
    mut a: [2][2]i32 = [[1, 2], [3, 4]]
    consume(a[0])
    a[0][0] = 1
    a[0][1] = 1
    r = a[0][0]
end f""",
        "literal-escaping-local": """
keep: (inout d: []u32, escaping into d values: []u32) -> none = d = values end keep
f: () -> (r: u32) =
    a: [1]u32 = [1]
    mut d: []u32 = a[0..<1]
    keep(d, [1, 2, 3])
    r = d[0]
end f""",
        "literal-nested-field": """
box: type = struct v: []u32 end box
outer: type = struct b: box n: i32 end outer
keep: (b: outer) -> none = end keep
f: () -> none = keep((b: (v: [1, 2, 3]), n: 1)) end f""",
        "literal-field-local": """
box: type = struct v: []u32 n: i32 end box
f: () -> (r: i32) =
    b: box = (v: [1, 2, 3], n: 1)
    r = b.n
end f""",
        "literal-field-result": """
box: type = struct v: []u32 end box
f: () -> (r: box) =
    r = (v: [1, 2, 3])
end f""",
        "try-nested-block": """
bad: atom
die: () -> noreturn ! bad = fail bad end die
f: (c: bool, d: bool) -> (r: i32) ! bad =
    if c then
        r = 1
    else
        if d then
            r = 2
        else
            try die()
        end if
    end if
end f""",
        "trap-nested-block": """
f: (c: bool, d: bool) -> (r: i32) =
    if c then
        r = 1
    else
        if d then
            r = 2
        else
            compiler.unreachable()
        end if
    end if
end f""",
        "array-struct-array-element": """
box: type = struct v: [2]i32 end box
f: () -> (r: i32) =
    mut a: [2]box
    a[0].v[0] = 1
    a[0].v[1] = 1
    b: [2]i32 = a[0].v
    r = b[0]
end f""",
        "empty-else-void": """
step: () -> none = end step
f: (c: bool, d: bool) -> (r: i32) =
    x: i32 = if c then 1 elsif d then step() else end if
    r = x
end f""",
        "failing-call-before-else": """
bad: atom
get: () -> (v: i32) ! bad = v = 1 end get
f: (c: bool) -> (r: i32) =
    x: i32 = if c then get() else 3 end if
    r = x
end f""",
        "failing-void-before-else": """
bad: atom
step: () -> none ! bad = end step
f: (c: bool) -> (r: i32) =
    r = 0
    if c then step() else step() end if
end f""",
        "empty-then": """
f: (c: bool) -> (r: i32) =
    x: i32 = if c then else 3 end if
    r = x
end f""",
        "statement-then": """
f: (c: bool) -> (r: i32) =
    x: i32 = if c then y: i32 = 1 else 3 end if
    r = x
end f""",
        "noreturn-deferred": """
stop: () -> noreturn = compiler.unreachable() end stop
g: () -> noreturn =
    defer stop()
    return
end g""",
        "deferred-before-result": """
stop: () -> noreturn = compiler.unreachable() end stop
g: (c: bool) -> (r: i32) =
    if c then
        defer stop()
        return
    end if
    r = 1
end g""",
        "return-before-defer": """
stop: () -> noreturn = compiler.unreachable() end stop
g: (c: bool) -> noreturn =
    return when c
    defer stop()
    return
end g""",
        "noreturn-two-returns": """
g: (c: bool) -> noreturn =
    if c then
        return
    end if
    return
end g""",
        "noreturn-loop-exits": """
g: (c: bool) -> noreturn =
    while c do
        return when c
    end while
end g""",
        "empty-else": """
f: (c: bool) -> (r: i32) = if c then 3 else end if end f""",
        "empty-then-missing-else": """
f: (c: bool) -> (r: i32) =
    x: i32 = if c then end if
    r = x
end f""",
        "generic-noreturn-two-instances": """
g: (t: type, c: bool, v: t) -> noreturn =
    return
end g
f: () -> none =
    a: i32 = 1
    b: u8 = 2
    g(true, a)
    g(true, b)
end f""",
        "generic-noreturn-two-exits": """
g: (t: type, c: bool, v: t) -> noreturn =
    return when c
    return
end g
f: () -> none =
    a: i32 = 1
    g(true, a)
end f""",
        "generic-noreturn-loop": """
g: (t: type, v: t) -> noreturn =
    while true do
    end while
end g
f: () -> none =
    a: i32 = 1
    g(a)
end f""",
        "generic-noreturn-through-try": """
bad: atom
die: (t: type, v: t) -> noreturn ! bad = fail bad end die
f: (c: bool) -> (r: i32) ! bad =
    if c then
        try die(c)
    else
        r = 1
    end if
end f""",
        "generic-noreturn-recovered": """
bad: atom
die: (t: type, v: t) -> noreturn ! bad = fail bad end die
f: (c: bool) -> (r: i32) =
    die(c) else (e)
        _ = e
        r = 2
    end
end f""",
        "generic-noreturn-recovered-write": """
bad: atom
die: (t: type, v: t) -> noreturn ! bad = fail bad end die
f: (c: bool) -> (r: i32) =
    die(c) else (e)
        _ = e
        r = 2
    end
    r = r + 1
end f""",
        "generic-noreturn-fail": """
bad: atom
g: (t: type, v: t) -> noreturn ! bad =
    fail bad
end g
f: () -> none ! bad =
    a: i32 = 1
    try g(a)
end f""",
        "generic-noreturn-fallthrough": """
bad: atom
g: (t: type, c: bool, v: t) -> noreturn ! bad =
    fail bad when c
end g
f: () -> none ! bad =
    a: i32 = 1
    try g(true, a)
end f""",
        "noreturn-generic-operand": """
die: (t: type, v: t) -> noreturn =
    compiler.unreachable()
end die
f: (c: bool) -> (r: i32) =
    r = 1 + die(c)
end f""",
        "noreturn-concept-tail": """
stopper: type = concept (t: type)
    stop: (self: t) -> noreturn
end stopper
halt: (value: i32) -> noreturn =
    compiler.unreachable()
end halt
i32 is stopper (stop: halt)
go: (t: type is stopper, c: bool, item: t) -> (result: i32) =
    if c then
        t.stop(self: item)
    else
        result = 1
    end if
end go
f: () -> (code: i32) = go(true, i32(42)) end f""",
        "noreturn-generic-control-value": """
die: (t: type, v: t) -> noreturn =
    compiler.unreachable()
end die
f: (c: bool) -> (r: i32) =
    r = if c then die(c) else 3 end if
end f""",
        "noreturn-generic-control-tail": """
die: (t: type, v: t) -> noreturn =
    compiler.unreachable()
end die
f: (c: bool) -> (r: i32) =
    if c then die(c) else 3 end if
end f""",
        "noreturn-initializer": """
die: (v: bool) -> noreturn =
    compiler.unreachable()
end die
f: (c: bool) -> (r: i32) =
    x: i32 = die(c)
    r = x
end f""",
        "noreturn-operand": """
die: (v: bool) -> noreturn =
    compiler.unreachable()
end die
f: (c: bool) -> (r: i32) =
    r = 1 + die(c)
end f""",
        "noreturn-concept-else": """
stopper: type = concept (t: type)
    stop: (self: t) -> noreturn
end stopper
halt: (value: i32) -> noreturn =
    compiler.unreachable()
end halt
i32 is stopper (stop: halt)
go: (t: type is stopper, c: bool, item: t) -> (result: i32) =
    if c then
        result = 1
    else
        t.stop(self: item)
    end if
end go
f: () -> (code: i32) = go(true, i32(42)) end f""",
        "noreturn-concept-value": """
stopper: type = concept (t: type)
    stop: (self: t) -> noreturn
end stopper
halt: (value: i32) -> noreturn =
    compiler.unreachable()
end halt
i32 is stopper (stop: halt)
go: (t: type is stopper, c: bool, item: t) -> (result: i32) =
    if c then t.stop(self: item) else 3 end if
end go
f: () -> (code: i32) = go(true, i32(42)) end f""",
        "noreturn-generic-try-initializer": """
bad: atom
die: (t: type, v: t) -> noreturn ! bad = fail bad end die
f: (c: bool) -> (r: i32) ! bad =
    x: i32 = try die(c)
    r = x
end f""",
        "noreturn-try-initializer": """
bad: atom
die: (v: bool) -> noreturn ! bad = fail bad end die
f: (c: bool) -> (r: i32) ! bad =
    x: i32 = try die(c)
    r = x
end f""",
        "noreturn-generic-argument": """
die: (t: type, v: t) -> noreturn =
    compiler.unreachable()
end die
use: (v: i32) -> none = _ = v end use
f: (c: bool) -> none =
    use(die(c))
end f""",
        "noreturn-argument": """
die: (v: bool) -> noreturn =
    compiler.unreachable()
end die
use: (v: i32) -> none = _ = v end use
f: (c: bool) -> none =
    use(die(c))
end f""",
        "noreturn-generic-assignment": """
die: (t: type, v: t) -> noreturn =
    compiler.unreachable()
end die
f: (c: bool) -> (r: i32) =
    r = die(c)
end f""",
        "noreturn-assignment": """
die: (v: bool) -> noreturn =
    compiler.unreachable()
end die
f: (c: bool) -> (r: i32) =
    r = die(c)
end f""",
        "noreturn-generic-inference": """
die: (t: type, v: t) -> noreturn =
    compiler.unreachable()
end die
f: (c: bool) -> none =
    x := die(c)
    _ = x
end f""",
        "noreturn-generic-condition": """
die: (t: type, v: t) -> noreturn =
    compiler.unreachable()
end die
f: (c: bool) -> (r: i32) =
    r = 1
    if die(c) then
        r = 2
    end if
end f""",
        "noreturn-conversion": """
die: (v: bool) -> noreturn = compiler.unreachable() end die
f: (c: bool) -> (r: i32) =
    r = i32(die(c))
end f""",
        "noreturn-nested-operator": """
die: (v: bool) -> noreturn = compiler.unreachable() end die
f: (c: bool) -> (r: i32) =
    r = die(c) + die(c) * 2
end f""",
        "noreturn-try-operator": """
bad: atom
die: (v: bool) -> noreturn ! bad = fail bad end die
f: (c: bool) -> (r: i32) ! bad =
    r = try die(c) + 1
end f""",
        "noreturn-negation": """
die: (v: bool) -> noreturn = compiler.unreachable() end die
f: (c: bool) -> (r: i32) =
    r = -die(c)
end f""",
        "operand-arity": """
die: (v: bool) -> noreturn = compiler.unreachable() end die
two: (a: i32, b: i32) -> (r: i32) = r = a + b end two
f: (c: bool) -> (r: i32) =
    r = die(c) + two(1)
end f""",
        "operand-void-use": """
nothing: (v: bool) -> none = _ = v end nothing
f: (c: bool) -> (r: i32) =
    x := nothing(c)
    _ = x
    r = 1
end f""",
        "operand-arity-first": """
die: (v: bool) -> noreturn = compiler.unreachable() end die
two: (a: i32, b: i32) -> (r: i32) = r = a + b end two
f: (c: bool) -> (r: i32) =
    r = two(1) + die(c)
end f""",
        "operand-generic-arity": """
die: (t: type, v: t) -> noreturn = compiler.unreachable() end die
two: (a: i32, b: i32) -> (r: i32) = r = a + b end two
f: (c: bool) -> (r: i32) =
    r = die(c) + two(1)
end f""",
        "operand-typed-argument": """
die: (v: bool) -> noreturn = compiler.unreachable() end die
two: (a: i32, b: i32) -> (r: i32) = r = a + b end two
f: (c: bool) -> (r: i32) =
    r = die(c) + two(c, 1)
end f""",
        "operand-bad-index": """
die: (v: bool) -> noreturn = compiler.unreachable() end die
f: (c: bool, a: []i32) -> (r: i32) =
    r = die(c) + a[c]
end f""",
        "operand-deferred-control": """
die: (v: bool) -> noreturn = compiler.unreachable() end die
f: (c: bool) -> (r: i32) =
    r = die(c) + (if c then 1 else c end if)
end f""",
        "operand-void-arity": """
nothing: (v: bool) -> none = _ = v end nothing
two: (a: i32, b: i32) -> (r: i32) = r = a + b end two
f: (c: bool) -> (r: i32) =
    r = nothing(c) + two(1)
end f""",
        "operand-valid-call": """
die: (v: bool) -> noreturn = compiler.unreachable() end die
two: (a: i32, b: i32) -> (r: i32) = r = a + b end two
f: (c: bool) -> (r: i32) =
    r = die(c) + two(1, 2)
end f""",
        "operand-try-arity": """
bad: atom
die: (v: bool) -> noreturn ! bad = fail bad end die
two: (a: i32, b: i32) -> (r: i32) = r = a + b end two
f: (c: bool) -> (r: i32) ! bad =
    r = try die(c) + two(1)
end f""",
        "operand-arity-comparison": """
die: (v: bool) -> noreturn = compiler.unreachable() end die
two: (a: i32, b: i32) -> (r: i32) = r = a + b end two
f: (c: bool) -> (r: i32) =
    b: bool = die(c) == two(1)
    r = 1
    _ = b
end f""",
        "operand-void-inference": """
nothing: (v: bool) -> none = _ = v end nothing
f: (c: bool) -> (r: i32) =
    x := nothing(c)
    r = x + 1
end f""",
        "operand-void-conversion": """
nothing: (v: bool) -> none = _ = v end nothing
f: (c: bool) -> (r: i32) =
    x: i32 = i32(nothing(c))
    r = x
end f""",
        "operand-contextual-control": """
f: (c: bool) -> (r: i32) =
    r = 1 + (if c then 1 else c end if)
end f""",
        "operand-failing-arity": """
bad: atom
die: (v: bool) -> noreturn = compiler.unreachable() end die
two: (a: i32, b: i32) -> (r: i32) ! bad = r = a + b end two
f: (c: bool) -> (r: i32) =
    r = die(c) + two(a: 1)
end f""",
        "operand-nested-control": """
die: (v: bool) -> noreturn = compiler.unreachable() end die
f: (c: bool) -> (r: i32) =
    r = (if c then 1 else c end if) * 1 + die(c)
end f""",
        "noreturn-literal": """
g: () -> noreturn = 5 end g""",
        "void-tail-arms": """
step: () -> none = end step
f: (c: bool) -> (r: i32) =
    r = 1
    if c then
        step()
    else
        step()
    end if
end f""",
        "try-tail-no-else": """
bad: atom
step: () -> none ! bad = end step
f: (c: bool) -> (r: i32) ! bad =
    r = 1
    if c then
        try step()
    end if
end f""",
        "void-tail-no-else": """
step: () -> none = end step
f: (c: bool) -> (r: i32) =
    r = 1
    if c then
        step()
    end if
end f""",
        "nested-try-tail": """
bad: atom
step: () -> none ! bad = end step
f: (c: bool, d: bool) -> (r: i32) ! bad =
    r = 1
    if c then
        if d then
            try step()
        else
            try step()
        end if
    else
        try step()
    end if
end f""",
        "try-tail-reassign": """
bad: atom
step: () -> none ! bad = end step
f: (c: bool) -> (r: i32) ! bad =
    r = 0
    if c then
        try step()
    else
        r = 1
    end if
end f""",
        "try-tail-trap": """
bad: atom
step: () -> none ! bad = end step
f: (c: bool) -> (r: i32) ! bad =
    r = 0
    if c then
        try step()
    else
        compiler.unreachable()
    end if
end f""",
        "void-tail-block": """
step: () -> none = end step
f: (c: bool) -> (r: i32) =
    r = 1
    begin
        step()
    end
end f""",
        "void-tail-binding": """
step: (n: i32) -> none = end step
f: (c: bool) -> (r: i32) =
    r = 1
    if c then
        y: i32 = 2
        step(y)
    end if
end f""",
        "void-tail-no-result": """
step: () -> none = end step
f: (c: bool) -> (r: i32) =
    if c then
        step()
    end if
end f""",
        "void-tail-inout": """
bump: (inout n: i32) -> none = n = n + 1 end bump
f: (c: bool) -> (r: i32) =
    r = 1
    if c then
        bump(r)
    end if
end f""",
        "nested-missing-value": """
step: () -> none = end step
f: (c: bool, d: bool) -> (r: i32) =
    r = 1
    if c then 1 else if d then step() else r = 2 end if end if
end f""",
        "shared-missing-value": """
step: () -> none = end step
f: (c: bool) -> (r: i32) = if c then r = 1 else step() end if end f""",
        "void-tail-owed": """
step: () -> none = end step
f: (c: bool) -> (r: i32) = x: i32 = 1 if c then step() end if end f""",
        "true": "f: () -> (r: i32) = if true then r = 1 end if end f",
        "false": "f: () -> (r: i32) = if false then r = 1 end if end f",
        "loop-break": "f: () -> (r: i32) = loop do r = 1 break end loop end f",
        "two-held": """
f: (inout x: i32, y: ptr i32) -> none = end f
g: (inout x: i32) -> none = f(x, addr x) end g""",
        "held-nested": """
change: (inout x: i32) -> (y: i32) = x end change
f: (p: ptr i32, y: i32) -> none = end f
g: (inout x: i32) -> none = f(addr x, change(x)) end g""",
        "switch": """
f: (save: ptr mut usize, resume: usize, x: []i32) -> (y: []i32 from x) =
    local := x[0..<1]
    compiler.stack_switch(save, resume)
    y = local
end f""",
        "switch-frame": """
f: (save: ptr mut usize, resume: usize) -> (y: ptr i32) =
    local: i32 = 7
    alias := addr local
    compiler.stack_switch(save, resume)
    y = alias
end f""",
        "switch-readonly": "f: (x: ptr usize) -> none = compiler.stack_switch(x, 0) end f",
        "switch-type": "f: (x: ptr mut u32) -> none = compiler.stack_switch(x, 0) end f",
        "switch-resume": "f: (x: ptr mut usize) -> none = compiler.stack_switch(x, true) end f",
        "switch-arity": "f: (x: ptr mut usize) -> none = compiler.stack_switch(x, 0, 0) end f",
        "effect": """
bad: atom
stop: () -> none ! ... = fail bad end stop
relay: () -> none ! ... = try stop() end relay""",
        "refail": """
bad: atom
stop: () -> none ! bad = fail bad end stop
relay: () -> none ! ... = stop() else (err) fail err end end relay""",
        "recovered": """
bad: atom
stop: () -> none ! bad = fail bad end stop
relay: () -> none = stop() else none end relay""",
        "try-before-write": """
bad: atom
use: (x: i32) -> none = end use
stop: () -> none ! bad = fail bad end stop
relay: () -> none ! bad =
    mut local: i32
    undo use(local)
    try stop()
    local = 1
end relay""",
    }.items():
        yield name, host(program + "\n")

    for pos in ("left", "right"):
        for result in ("left", "right"):
            a, b = ("addr local", "x") if pos == "left" else ("x", "addr local")
            yield f"parts-{pos}-{result}", host(f"""
two: (a: ptr i32, b: ptr i32) -> (left: ptr i32 from a, right: ptr i32 from b) =
    left = a
    right = b
end two
f: (x: ptr i32) -> (r: ptr i32 from x) =
    local: i32 = 1
    (right: second, left: first) := two({a}, {b})
    r = {"first" if result == "left" else "second"}
end f
""")

            for mode, body in {
                "array": f"q := [two({a}, {b}), two({a}, {b})]\n    r = q[0].{result}",
                "field": f"p := two({a}, {b})\n    r = p.{result}",
                "copy": f"p := two({a}, {b})\n    q := p\n    (left, right) := q\n    r = {result}",
                "join": f"p := if c then two({a}, {b}) else two(x, x) end if\n    r = p.{result}",
                "write": f"mut p := two({a}, {b})\n    p.left = x\n    r = p.{result}",
            }.items():
                yield f"parts-{mode}-{pos}-{result}", host(f"""
two: (a: ptr i32, b: ptr i32) -> (left: ptr i32 from a, right: ptr i32 from b) =
    left = a
    right = b
end two
f: (x: ptr i32, c: bool) -> (r: ptr i32 from x) =
    local: i32 = 1
    {body}
end f
""")

    yield "destructure-record", host("""
box: type = struct x: i32 y: i32 end box
f: () -> (r: i32) =
    b: box = box(x: 1, y: 2)
    (x, y) := b
    r = x + y
end f
""")

    # Keep errors from a call apart from the shape of its result.
    # An invalid call to a diverging routine can still end a path.
    for name, body in {
        "pair-right": "r = die(c) + pair(1)",
        "pair-left": "r = pair(1) + die(c)",
        "pair-void": "r = nothing(c) + pair(1)",
        "pair-compare": "b: bool = die(c) == pair(1)\n_ = b\nr = 1",
        "pair-negation": "r = -pair(1)",
        "pair-argument": "r = two(pair(1), 1)",
        "pair-convert": "r = i32(pair(1))",
        "pair-bind": "x: i32 = pair(1)\nr = x",
        "pair-condition": "if pair(1) then r = 1 end if",
        "pair-result": "r = pair(1)",
        "pair-inferred": "x := pair(1)\nr = x",
        "pair-second": "r = 1 + pair(1)",
        "pair-both": "r = pair(1) + pair(1)",
        "pair-unpack": "(x, y) := pair(1)\nr = x + y",
        "pair-unknown": "(x, y, z) := pair(1)\nr = x + y",
        "pair-unknown-used": "(x, y, z) := pair(1)\nr = x + y + z",
        "pair-unknown-bound": "p := pair(1)\n(w) := p\nr = 1",
        "pair-unknown-join": "(x, w) := if c then pair(1) else qair(2) end if\nr = x",
        "pair-unknown-rename": "(x, w: z) := pair(1)\nr = x",
        "pair-unknown-discard": "(x, w: _) := pair(1)\nr = x",
        "pair-scalar": "(x, y) := two(1, 2)\nr = x + y",
        "pair-array": "a := [pair(1)]\nr = a[0].x",
        "pair-array-bound": "p := pair(1)\na := [p]\nr = a[0].x",
        "pair-array-assign": "mut a := [pair(1), pair(2)]\na[0] = pair(3)\nr = a[1].y",
        "pair-array-mixed": "a := [pair(1), flip(2)]\nr = a[0].x",
        "pair-field": "p := pair(1)\nr = p.x",
        "pair-write": "mut p := pair(1)\np.x = 2\nr = p.x",
        "pair-field-type": "p := pair(1)\nq: i64 = p.y\n_ = q\nr = 1",
        "pair-copy": "mut p := pair(1)\nq := pair(2)\np = q\nr = p.y",
        "pair-shape": "mut p := pair(1)\np = qair(2)\nr = p.x",
        "pair-order": "mut p := pair(1)\np = flip(2)\nr = p.x",
        "pair-join": "p := if c then pair(1) else qair(2) end if\nr = p.x",
        "pair-bound": "p := pair(1)\n(x, y) := p\nr = x + y",
        "stop-inferred": "x := if c then die(c) else die(c) end if\nr = x",
        "void-inferred": "x := if c then nothing(c) else nothing(c) end if\nr = x",
        "stop-convert": "r = i32(if c then die(c) else die(c) end if)",
        "void-convert": "r = i32(if c then nothing(c) else nothing(c) end if)",
        "arity-before": "r = two(1) + (c + 1)",
        "arity-after": "r = (c + 1) + two(1)",
        "arity-negation": "r = two(1) + -c",
        "arity-aggregate": "r = two(1) + (1 + pair(1))",
        "arity-control": "r = die(c) + (if c then two(1) else 2 end if)",
        "arity-arms": "r = -(if c then two(1) else two(2) end if)",
        "stop-mixed": "r = die(c) + (1.5 + (if c then 1 else 2 end if))",
        "stop-not": "r = die(c) + (not 1)",
        "arity-left": "r = two(1) + c",
        "arity-right": "r = c + two(1)",
        "arity-stop": "if c then die(c, c) else r = 1 end if",
        "arity-both": "if c then die(c, c) else die() end if",
        "arity-infer": "x := die()\nr = x",
        "stop-control": "r = die(c) + (if c then die(c) else die(c) end if)",
        "control-stop": "r = (if c then die(c) else die(c) end if) + die(c)",
        "stop-arms": "r = 1 + (if c then die(c) else die(c) end if)",
        "stop-negation": "r = -(if c then die(c) else die(c) end if)",
        "stop-result": "r = if c then die(c) else die(c) end if",
        "stop-inner": "r = die(c) + (c + (if c then 1 else 2 end if))",
        "stop-product": "r = die(c) + (c * 1 + (if c then 1 else 2 end if))",
        "stop-arity": "r = die(c) + (two(1) + (if c then 1 else 2 end if))",
        "stop-unary": "r = die(c) + (-c + (if c then 1 else 2 end if))",
        "stop-void": "r = die(c) + (nothing(c) + (if c then 1 else 2 end if))",
        "stop-pending": "r = die(c) + -(if c then 1 else c end if)",
        "integer-control": "y: f64 = 1.5 + (if c then 1 else 2 end if)\n_ = y\nr = 1",
        "float-control": "r = 1 + (if c then 1.5 else 2.5 end if)",
        "compare-control": "b: bool = 1 == (if c then 3 else c end if)\n_ = b\nr = 1",
    }.items():
        indented = body.replace("\n", "\n    ")
        yield "result-" + name, host(f"""
die: (v: bool) -> noreturn = compiler.unreachable() end die
two: (a: i32, b: i32) -> (r: i32) = r = a + b end two
pair: (a: i32) -> (x: i32, y: i32) =
    x = a
    y = a
end pair
qair: (a: i32) -> (x: i32, y: i32) = x = a y = a end qair
flip: (a: i32) -> (y: i32, x: i32) = y = a x = a end flip
nothing: (v: bool) -> none = _ = v end nothing
f: (c: bool) -> (r: i32) =
    {indented}
end f
""")
