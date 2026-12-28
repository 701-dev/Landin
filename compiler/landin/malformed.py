"""Exercise the Landin IR verifier on mutations of real lowered units.

From the repository root in the pinned development environment, run:

    python3 compiler/trial/translate.py compiler/landin/compare x86_64 > reader.py
    python3 compiler/landin/malformed.py reader.py path/to/reference

Pass the Ada reference reader used by compare.py. The x86_64 translation
accepts both the 64-bit and the 32-bit lowering requests.
"""
import argparse
import io
from pathlib import Path
import subprocess

from compare import frame, host


CASES = {
    "branch": """choose: (yes: bool) -> (value: i32) =
    if yes then
        value = 40
    else
        value = 2
    end if
end choose
public main: () -> (code: i32) = choose(true) end main
""",
    "array-images": """bytes: [3]u8 = [1, 2, 255]
pattern: [500]i8 = [7, of -128]
words: [2]usize = [0, 4294967295]
public main: () -> (code: i32) =
    code = i32(bytes[2]) + i32(pattern[3]) + i32(words[1] >> 31)
end main
""",
    "recursive-images": """north: atom
south: atom
other: atom
direction: type = north | south
callback: type = (value: i32) -> (result: i32)
correct: (value: i32) -> (result: i32) = value end correct
wrong: (value: u32) -> (result: i32) = i32(value) end wrong
packet: type = struct
    bytes: [4]u8
    heading: direction
    action: callback
end packet
envelope: type = struct
    variant_part: variant
        empty |
        selected: (payload: packet)
    end variant_part
end envelope
handle: type = struct
    action: callback
end handle
wrapper: type = struct
    inner: handle
end wrapper
wrapped: wrapper = wrapper(inner: handle(action: correct))
packets: [2]packet = [of packet(bytes: [2, of 7], heading: south, action: correct)]
saved: envelope = envelope(variant_part: selected(payload: packet(bytes: [of 9], heading: north, action: correct)))
public main: () -> (code: i32) =
    code = 0
    match saved.variant_part
        empty: code = 1
        selected(payload): code = payload.action(i32(payload.bytes[0]))
    end match
    code = code + wrong(u32(packets[1].bytes[1])) + wrapped.inner.action(2)
end main
""",
    "slice-and-wide-images": """octets: [4]u8 = [1, 2, 3, 4]
window: []u8 = octets[1..<3]
label: []u8 = "word"
holder: type = struct
    text: []u8
    wide: u128
end holder
image: holder = (text: "field", wide: 18446744073709551619)
wide: u128 = 18446744073709551621
public main: () -> (code: i32) =
    code = i32(lenof window + lenof label + lenof image.text)
    if image.wide == wide then code = 1 end if
end main
""",
    "signed-literal-edges": """public main: () -> (code: i32) =
    a: i8 = -128
    b: u8 = 255
    code = i32(a) + i32(b)
end main
""",
    "unchecked-bounds-and-integer-operations": """public main: () -> (code: i32) =
    data: [4]i32 = [40, 2, 0, 0]
    start: usize = 0
    unchecked begin
        s: []i32 = data[start..<2]
        code = i32(i8(s[0])) + s[1]
    end unchecked
end main
""",
    "pointer-field-through-address": """box: type = struct value: i32 end box
public main: () -> (code: i32) =
    mut b: box = (value: 40)
    p: ptr mut box = addr b
    p.val.value += 2
    code = p.val.value
end main
""",
    "storage-array": """public main: () -> (code: i32) =
    mut values: [3]i32 = [2, of 5]
    i: usize = 1
    values[i] = values[0] + values[i]
    copy: [3]i32 = values
    code = copy[i]
end main
""",
    "storage-address": """public main: () -> (code: i32) =
    mut values: [3]i32 = [2, 20, 42]
    i: usize = 1
    p: ptr mut i32 = addr values[i]
    p.val = p.val + 22
    q: ptr i32 = addr values[1]
    code = q.val
end main
""",
    "storage-nested": """box: type = struct a: [2]i32 n: i32 end box
public main: () -> (code: i32) =
    mut x: [2]box = [of (a: [3, 5], n: 1)]
    i: usize = 1
    x[i].a[0] = x[0].a[1]
    inc x[i].n
    code = x[i].a[0] + x[1].n
end main
""",
    "storage-variant-array": """choice: type = struct
    kind: variant
        empty_case |
        row: (values: [2]i32)
    end kind
end choice

mut state: choice

public main: () -> (code: i32) =
    state.kind = row(values: zeroed)
    i: usize = 1
    match state.kind
        empty_case: code = 1
        row(inout values): if true then
                               values[i] = 42
                               code = values[i]
                           end if
    end match
end main
""",
    "err-guard-try": """bad: atom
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
""",
    "ops-callback": """handler: type = (x: i32, y: i32) -> (r: i32)
combine: (x: i32, y: i32) -> (r: i32) = x + y end combine
apply: (f: handler, x: i32) -> (r: i32) =
    r = f(x, if x == 40 then 2 else 1 end if)
end apply
public main: () -> (code: i32) = apply(combine, 40) end main
""",
    "generic-composed-evidence": """ordered: type = concept (t: type)
    less: (left: t, right: t) -> (yes: bool)
end ordered

sortable: type = concept (t: type) is ordered
end sortable

less_i32: (left: i32, right: i32) -> (yes: bool) =
    yes = left < right
end less_i32

i32 is ordered (less: less_i32)
i32 is sortable ()

is_less: (t: type is sortable, left: t, right: t) -> (yes: bool) =
    yes = t.less(left, right)
end is_less

public main: () -> (code: i32) =
    a: i32 = 1
    b: i32 = 2
    if is_less(a, b) then
        code = 42
    else
        code = 0
    end if
end main
""",
    "erased-named-recovery": """unavailable: atom
service: type = concept (item: type)
    read: (self: ptr mut item) -> (value: i32) ! unavailable
    touch: (self: ptr mut item) -> none ! unavailable
end service
state: type = struct
    value: i32
    calls: i32
end state
read_value: (self: ptr mut state) -> (answer: i32) ! unavailable =
    self.val.calls = self.val.calls + 1
    fail unavailable when self.val.value == 0
    answer = self.val.value
end read_value
touch_value: (self: ptr mut state) -> none ! unavailable =
    self.val.calls = self.val.calls + 1
    fail unavailable when self.val.value == 0
end touch_value
state is service (read: read_value, touch: touch_value)

typed: (value: any service) -> (answer: i32) =
    result: i32 = value.read() else (problem)
        answer = 10
        if problem <> unavailable then answer = 1 end if
        return
    end
    answer = result
end typed
inferred: (value: any service) -> (answer: i32) =
    result := value.read() else (problem)
        answer = 11
        if problem <> unavailable then answer = 1 end if
        return
    end
    answer = result
end inferred
statement: (value: any service) -> (answer: i32) =
    value.touch() else (problem)
        answer = 12
        if problem <> unavailable then answer = 1 end if
        return
    end
    answer = 13
end statement

rethrow: (value: any service) -> (answer: i32) ! ... =
    result: i32 = value.read() else (problem)
        fail problem
    end
    answer = result
end rethrow
propagate: (value: any service) -> (answer: i32) ! unavailable =
    answer = try value.read()
end propagate
outer: (value: any service) -> (answer: i32) =
    result: i32 = rethrow(value) else (problem)
        answer = 14
        if problem <> unavailable then answer = 1 end if
        return
    end
    answer = result
end outer
outer_try: (value: any service) -> (answer: i32) =
    result: i32 = propagate(value) else (problem)
        answer = 15
        if problem <> unavailable then answer = 1 end if
        return
    end
    answer = result
end outer_try

generic_read: (item: type is service, inout value: item)
              -> (answer: i32) ! unavailable =
    answer = try item.read(addr value)
end generic_read

public main: () -> (code: i32) =
    code = 1
    mut backing: state = (value: 0, calls: 0)
    value: any service = any(addr backing)
    if typed(value) <> 10 then return end if
    if inferred(value) <> 11 then return end if
    if statement(value) <> 12 then return end if
    if outer(value) <> 14 then return end if
    if outer_try(value) <> 15 then return end if
    if backing.calls <> 5 then return end if
    backing.value = 42
    if typed(value) <> 42 then return end if
    if inferred(value) <> 42 then return end if
    if statement(value) <> 13 then return end if
    if outer(value) <> 42 then return end if
    if outer_try(value) <> 42 then return end if
    if backing.calls <> 10 then return end if
    final: i32 = generic_read(backing) else (problem)
        _ = problem
        return
    end
    if final <> 42 or backing.calls <> 11 then return end if
    code = 42
end main
""",
}
