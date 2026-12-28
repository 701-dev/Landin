"""Assignment, cleanup and origin comparisons over in-memory projects."""
from pathlib import Path


def cases(host):
    for name in """
        assigned-on-one-path-only named-return-not-assigned multiple-return-unassigned
        compound-assignment-unassigned increment-unassigned-local-array-element
        array-argument-unassigned array-return-unassigned struct-argument-unassigned
        struct-return-unassigned local-array-copy-from-unassigned
        local-array-initializer-from-unassigned local-array-copy-not-assigned-on-every-path
        local-array-element-not-assigned-on-every-path struct-field-not-assigned-on-every-path
        nested-struct-scalar-field-unassigned deep-nested-leaf-unassigned
        defer-read-not-assigned-on-return undo-read-not-assigned-on-failure
        r480-recovery-assignment control-expression-early-return-needs-result
        frame-origin-return frame-origin-through-assigned-copy frame-origin-under-from
        frame-origin-loop-carried frame-origin-loop-carried-three-steps
        borrowed-source-inout borrow-read-above-inout-in-loop borrow-read-after-inout-loop
        borrow-survives-untaken-replacement r480-recovery-retains-borrow
        escaping-argument-frame-origin escaping-argument-in-defer
        escaping-argument-in-if-condition escaping-argument-in-while-condition
        escaping-argument-in-nested-argument inout-same-place-twice
        inout-pointer-is-exact inout-slice-is-exact inout-pointer-forwarded-is-exact
        sink-through-dereference sink-computed-index-names-the-local-copy
        sink-in-zero-or-more-loop sink-repeated-by-while sink-past-continue
        sunk-inout-not-restored sunk-inout-field-in-loop r491-sunk-inout-exit-edges
        aggregate-call-result-not-assigned-on-every-path deep-nested-child-copy-unassigned
        function-field-unassigned function-result-unassigned local-struct-inferred-source-unassigned
        local-struct-initializer-source-unassigned nested-storage-argument-unassigned
        nested-struct-argument-unassigned nested-struct-array-copy-unassigned
        nested-struct-array-element-unassigned nested-struct-child-copy-unassigned
        nested-struct-child-inference-unassigned nested-struct-child-initializer-unassigned
        r491-generic-array-field-unassigned struct-array-field-copy-source-unassigned
        struct-array-field-element-not-assigned-on-every-path struct-array-field-initializer-source-unassigned
        struct-array-field-local-computed-unassigned struct-array-field-local-unassigned-scalar
        struct-array-field-whole-copy-source-unassigned struct-array-field-whole-self-copy-unassigned
        struct-literal-array-field-source-unassigned trapping-arm-unassigned-return
        derived-address-live-view derived-address-wrong-from derived-array-slice-wrong-from
        escaping-into-target escaping-into-function-value escaping-into-later-local
        escaping-into-third-place escaping-frame-reference escaping-inout-is-spelled-for-an-inout-part
        generic-reference-result-frame generic-reference-result-wrong-from
        generic-explicit-reference-frame generic-slice-field-wrong-from
        generic-from-pointer-handle-beside-inout returned-reference-missing-from
        static-origin-writable-from written-type-origin-escape written-type-wrong-from
        r490-distinct-origin array-reference-zeroed reference-expression-body-permission
        r440-optional-origin-frame-join r440-optional-origin-missing-from
        r440-optional-origin-wrong-parameter r440-optional-origin-loop-frame
        r440-optional-origin-static-present r440-optional-origin-aliased-write
        r440-optional-origin-inout-write r440-optional-origin-module-write
        r491-sink-entry-overlap r491-sink-slice-storage
        control-expression-fallthrough-does-not-borrow-returned-facts
        control-expression-fallthrough-without-value control-expression-branch-type-mismatch
        control-expression-function-signature-mismatch r450-expression-body-unassigned-result
        borrow-read-through-view-address inout-field-beside-a-view-of-its-binding
        an-inout-argument-is-locked-whether-written-or-not
        inout-pointer-field-is-exact inout-pointer-through-function-value-is-exact
        local-shadowing-a-named-return-is-reported-there destructured-local-escape
    """.split():
        directory = Path("compiler/tests/fixtures/negative") / name
        yield name, host(next(directory.glob("*.ldn")).read_text())

    for name in """
        copy-before-sink-remains-live defer-at-return-edge defer-cleanups-follow-control-edges
        undo-cleanups-follow-failure-edges r490-generic-cleanup-recovery defer-call-shapes
        derived-storage-address-origin derived-array-slice-origin reference-expression-bodies
        reference-place-assignment-order reference-place-update-recovery reference-place-updates
        generic-reference-results generic-reference-fields generic-from-reference-free-source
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
