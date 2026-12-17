# Checking secret-dependent code

For each routine, write down which arguments and memory contents are
secret, which sizes and addresses are public, and where a result may be
revealed. Keep the public inputs fixed and vary the secrets. The sequence
of branches and memory addresses must stay the same. Neither operand of
division or remainder may depend on a secret. Include error paths, implicit
checks and calls in that review. A mask stays secret even when its only
possible values are zero and all ones.

For example, `bits.ct_select(bits.ct_lt(x, y), x, y)` returns the smaller
unsigned word. The comparison returns all ones when `x < y` and zero
otherwise. `bits.ct_eq` does the same for equality. The three operations in
`core/bits` work on `u32`. Selection takes each set bit from the first
choice and each clear bit from the second. Branching on the answer or
using it to pick a table entry can undo the protection.

Clear caller-owned scratch on every normal and error return with
`mem.zero_explicit(bytes)` from `core/mem`. The mutable slice must be
valid, its address and length public. A volatile store writes each byte
once, even if nothing reads it afterwards. A compiler barrier follows
the loop, including for an empty slice. This gives no device fence and
clears no other copy, register spill or saved context. A trap can prevent
cleanup.

## Inspect the compiler output

Run from the checkout in the development shell. Set `REFINE` to the
compiler being evaluated. Keep the commit, target, level, optimization
and specialization settings with the results.

```sh
python3 scripts/crypto/ct_test.py
python3 scripts/crypto/controls.py "$REFINE"
work=$(mktemp -d)
"$REFINE" compile --library=. --optimize=speed --emit=ir \
    scripts/crypto/control.ldn -o "$work/control.ir"
python3 scripts/crypto/ct.py "$work/control.ir" @ct_select mask yes no
```

The last command marks the three parameters secret in the compact IR
that the backend receives. Use a link name for an export or prefix a
unique internal routine name with `@`. An unlisted scalar argument is
public. The checker propagates secrets through values and local slots
until another pass adds nothing, including across loop edges. Once a slot
holds a secret, every read counts as secret. An indirect read returns
secret data even at a public address. This can reject safe code.

A secret branch condition, address, division operand or shift count
fails the check. Unsupported operations such as calls left after
inlining, assembly and indirect stores also stop the check. Run it on
scalar routines. Review the surrounding program separately, including
how it uses the result. The checker trusts the compiler's dump and
cannot detect a branch introduced later by instruction selection.

The controls compile at speed for each native target at its default
level. They require the three word routines to pass and deliberately
leaky branches, lookups and divisions to fail for the expected reason.
For the three leaf routines an instruction list flags new branches,
calls, division and unexpected address forms in assembly. The Xtensa
shift guard must compare the literal counts 31 and 32. This inspection
assumes the normal stack frame and does not track register contents.
The controls also check the volatile operation and barrier in IR and the zero
and byte store in assembly, including the caller when inlined. A change
in register allocation can require inspecting that sequence again.

For each shipping configuration, inspect the final machine code too.
Trace conditions, effective addresses and variable-latency instructions
back to their inputs. Check the actual processor's instruction timings.
Repeat after changing the compiler, options or target. Neither this
discipline nor a timing sample rules out speculative execution, power
or electromagnetic leakage.

## Check the test equipment

These commands exercise the adapters before there is a Landin hash to
compare. The separate wolfSSL pin supplies a test dependency outside
the compiler toolchain.

```sh
wolf=$(nix build --no-link --print-out-paths github:NixOS/nixpkgs/b6018f87da91d19d0ab4cf979885689b469cdd41#wolfssl.lib)
python3 scripts/crypto/reference.py --wolfssl "$wolf/lib/libwolfssl.so"
python3 scripts/crypto/vectors.py
python3 scripts/crypto/vectors_test.py
nix shell --inputs-from . nixpkgs#z3 --command python3 scripts/crypto/limb_math.py
```

The differential run compares SHA-256 with Python's hashlib and reports
median throughput including wrapper costs. To measure a candidate,
add `--candidate FILE` with a shared library exporting
`int candidate_sha256(const unsigned char *, uint32_t, unsigned char *)`.
It must write 32 bytes and return zero on success. Record the library
versions, hardware, input sizes and repetitions. Compare identical inputs
on an idle host.

The vector smoke uses embedded excerpts. Supply `--nist SHA256ShortMsg.rsp`
and `--wycheproof hmac_sha256_test.json` for full byte-oriented SHA-256
and HMACSHA256 files. Record their hashes and case counts. Use
`run_nist` with the candidate digest and `run_wycheproof` with its tag
verifier. Check rejection as well as acceptance. Passing examples gives
no certification.

The Z3 script models add with carry at 8, 16, 32 and 64 bits and a
widened modular addition with two reduced inputs. It checks bounds and
equivalence, requires satisfiable assumptions and demands counterexamples
to broken variants. For each new arithmetic routine, map every intermediate
to the model and justify its input bounds. The solver checks the stated
formulas only.

## Sample native timing

On Linux x86-64, use the same work directory and compiler as above.

```sh
"$REFINE" compile --library=. --optimize=speed --emit=asm \
    scripts/crypto/control.ldn -o "$work/control.s"
cc -c "$work/control.s" -o "$work/control.o"
scripts/crypto/timing.sh "$work/control.o"
```

The script verifies the pinned dudect header after download or reads
a local copy named by `DUDECT_HEADER`. It must detect a deliberately
delayed control. It then compares equal and unequal random pairs using
the linked Landin equality routine. Keep sample counts and the largest
absolute t statistic. Investigate any detection or inconclusive run
before relying on the result. A clean smoke only means this sample did
not distinguish those classes. Design new classes for each new routine.
