# The library reference's documentation pass, 2026-12-19

*Placed under `roadmap/inputs/` by R32.22 as the pass's record, and for
`SR-4246`, which carries the findings this pass left open. The file is not
otherwise edited.*

The pass ran `landin-docs-rewrite`'s two-provider loop over
`docs/library.md` on base `97f8cef0398b`: its opening, its order of
sections, its long sections, and the prose and `---` comments of the
modules added since the last pass, `core/date`, `core/date/tz`,
`core/log`, `strings/base64`, `strings/hex`, `strings/uuid`,
`strings/url`, `core/data`, `core/data/xml`, `core/toml`, `core/csv`,
`core/json`, `core/cbor`, `core/msgpack`, the cryptography modules,
`hosted/http` and `hosted/workers`, with `core/math`'s `min` and `max`.

| step | provider | what it did |
|---|---|---|
| newcomer audit, before | Gemini | rubric A-F and fifteen ranked changes |
| accuracy audit, before | GPT | rubric G against the modules' sources, the fixtures, `spec.md` and `docs/capabilities.md`, thirty findings, a facts list, and each HTTP stream state from the source |
| rewrite | Claude | the structural moves, the prose, and the accuracy fixes verified against the sources |
| accuracy re-check, after | GPT | three reads: 14 findings repaired, then 2 repaired, then no lost meaning |

## What the pass measured and changed

- Finding a module: a table of modules by task opens the page and names
  each of the 106 modules, every one of them a link, so each module is
  two clicks from the README, which links the page. "Common tasks" gained
  rows for reading JSON, reading a CSV file, formatting a date, hashing,
  encrypting and making an HTTP request.
- Order: the sections stood in one list in which `strings`, `numeric` and
  `core/big` interleaved with `core`. They are now grouped by namespace,
  `core`, `numeric`, `strings`, `hosted` and `platform`, the site's order,
  each group under a heading, `## The core modules` and the rest, with a
  paragraph naming its subjects in order. The site's renderer takes that
  paragraph into the namespace's group of its index rather than into the
  module page before it. A script held the regrouping to every line of
  the base.
- Walls of text: the stated length is 60 lines. Before the pass 27
  module sections held a run of more than 60 lines without a `###`
  subhead, and "Common tasks" and "What the library does not cover yet"
  ran 161 and 104 lines; after it none does.
- Compiled examples: every module links a complete program, which the
  site's module page ends with, before and after the pass, 106 of 106.
  Modules whose section shows a compiled `landin` block on the page
  itself: 17 before, 20 after (`core/log`, `core/json` and
  `hosted/workers` added).
- `hosted/http` opens with one request and one response, a new blocking
  exchange in `runtime/http-events`, before its pipeline, with a table of
  `http.message`'s fields, a table of who owns the connection, the
  streams and the buffers, and a table of which events retire a stream.
- Each new module's section opens with what the module is, which the
  site's index shows as its summary.
- `core/math`'s section says that `math.min` and `math.max` drop a NaN
  and names the comparison that keeps one, and their doc comments say the
  same: `SR-1895`'s library half.

## Dispositions

Newcomer audit (A-F), by its ranked changes:

| finding | disposition |
|---|---|
| Common tasks missing JSON, CSV, crypto, HTTP, threads | fixed: five rows, and the table of modules by task |
| no linked module index at the top | fixed: the table of modules by task |
| README's namespace table names modules unlinked | declined here: `README.md` is R32.20's surface, running beside; every module is two clicks from it already |
| "What the library does not cover yet", 104 lines, heading against content | fixed: "What the library covers, and what it does not yet", three subheads, and the missing modules added to what it covers |
| `core/data`, `core/toml`, `hosted/http`, `core/math`, Common tasks without subheads | fixed |
| long paragraphs in `core/log`, `core/data/xml`, `core/csv`, `core/cbor`, `hosted/workers` | fixed |
| decision numbers in a learning page | declined: the page's opening explains them and 37 stand across its modules; left in `SR-4246` |
| `toml-test` commands, conversion costs, date oracles and fixture names in reader prose | kept under subheads of their own, as the page's other "Conformance and size" sections; left in `SR-4246` |
| `core/data`'s opening about specialization | fixed: moved to "What generic code costs" |
| `hosted/http` narrating its fixture | fixed: a self-contained exchange first, the pipeline under its own heading |
| 19 modules opening with a call rather than what they are | fixed, all of them |
| no single `hosted/http` request and response; stream retirement understated | fixed |
| `math.min` and `math.max` and NaN | fixed |
| `strings` row and "About this reference" missing namespaces | fixed |
| sections leaning on another module's page (`core/gcm`, the hashes, `strings/hex`, `core/msgpack`) | fixed: each names what it relies on |
| `core/hmac` naming no constant-time comparison | the section says `core/hmac` has no call that compares a received tag; the library offers none |
| doc comments of `http.stream`, `http.message`, `workers.team`, `toml.read` | fixed |
| "separate" and "disjoint" | declined: both are accurate, and the comments outside this surface keep theirs |
| "ambient global state", "erased" | fixed in the prose; `erased` stays the adapter's name |
| immediate and retained mode undefined | fixed in `core/data` |
| DOM, DTD, processing instructions, HMAC, HKDF, BSS spelled out | fixed; `dom.ldn`'s "QName" left, outside this surface |
| `retired` undefined | fixed: the retirement table and `http.stream`'s comment |
| JSON's objects and arrays as records and lists | fixed in `core/json`; `core/cbor` already named what it carries |

Accuracy audit (G), by number:

| finding | disposition |
|---|---|
| 1 where a decision is kept | fixed |
| 2 the blocking handle as every hosted call's | fixed in the row; the targets of sockets and threads are each namespace's and `docs/capabilities.md`'s |
| 3 `args.value_of` for an absent optional argument | fixed: `args.get` for one that may be absent |
| 4 "as a shell does" | fixed: removed |
| 5 a record in any format | fixed: "any format that can carry it" |
| 6 `parse_f64` reading back everything | fixed: everything `text.append_f64` writes |
| 7 the small tool's line limit and deferred cleanup | declined: the program and its text are right; the limits are `core/io`'s |
| 8 `io.argument` fails `mem.not_found` | fixed |
| 9 the signature table's type-parameter rule and `any` | left in `SR-4246` |
| 10 the module pages' namespaces | fixed |
| 11-18 `core/date` and `core/date/tz` statements | 18 fixed (a one-hour change); 11, 13, 15, 16 and 17 left in `SR-4246`; 12 and 14 declined as readings the text does not invite |
| 19 levels as an ordered set | fixed: the compare routines named |
| 20 `docs/capabilities.md` | outside this surface |
| 21-25 `core/data`, `core/data/xml`, `core/toml` details | left in `SR-4246` |
| 26 "five modules below" | fixed |
| 27 `min` and `max` with a NaN | fixed |
| 28 `core/math`'s error figures | the `f32` figure fixed (up to 3.2 ulp, `erfc` among the routines at that bound); no `f64` figure added; the distinction between distance from the reference and real error, and the MPFR/Arb reference, left in `SR-4246` |
| 29 the refused request in `runtime/http-events` | fixed |
| 30 the empty-backing run checks `f32` only | fixed; when `numeric/dense` runs a batch serially stays its section's |

## Re-check

The first read found fourteen places where the rewrite lost or changed
meaning, among them retirement after an informational response, the
ChaCha20-Poly1305 lengths, `min` and `max` with two NaNs, the namespace
headings promising the site's order, and the XML projection; all were
repaired. It confirmed the five HTTP stream-state predictions against
the sources: an informational response leaves the stream usable, a
closing message and an end of input inside a message retire it, an idle
end of input fails `invalid`, and a body larger than the buffer fails
`too_large`. No fixture reaches the idle end of input; that one was
confirmed by reading. The second read confirmed all fourteen repairs and
found two more: the message table described framing headers as body
bytes, and this record claimed an `f64` error figure the page does not
have. Both were repaired. The third read confirmed them and that
splitting the coverage list under subheads kept all 27 bullets, and
found no lost meaning.

## Findings left open

Recorded in `SR-4246`: accuracy findings 9, 11, 13, 15, 16, 17 and 21 to
25 above, the rest of 28, the page's decision numbers, and the contributor evidence the
pass kept under subheads.
