---
name: landin
description: Write, test and debug Landin programs (.ldn files) using refine and the batteries-included standard library. Use for Landin syntax, arenas, origin checks, declared failures, concepts, and choosing standard-library modules.
license: MIT OR Apache-2.0
---

# Writing Landin

Landin is a compiled, batteries-included systems language that runs from 32 KB
microcontrollers to hosted applications with one syntax and one standard
library. It is neither Python nor C, Zig, Rust or Ada — read the mental-model
table below before writing code so you do not fight the language.

## The loop

1. **One-file script or experiment:** save `main.ldn` and run `refine run main.ldn`.
2. **Project:** run `refine init owner/name` to create `landin.package`, a
   module, a `*_test.ldn` test file and a program.
3. **Fast feedback:** run `refine check main.ldn`, `refine test MODULE`
   (`--filter=TEXT` runs tests whose names contain `TEXT`), and `refine build`.
4. **Never guess a diagnostic:** run `refine explain L0301` for any error code,
   `refine explain '[1760]'` (quoted so the shell does not glob-expand it) for
   a cited rule, or `refine fmt FILE` / `refine fix FILE` to format or apply
   exact compiler fixes.
5. **Explore the library before writing your own:** check `docs/library.md` (or
   `README.md`'s subject table) first — Landin ships batteries-included modules
   under `core/`, `strings/`, `numeric/`, `hosted/` and `platform/`.

## Mental model by background

| If you come from | What changes in Landin |
| --- | --- |
| **Python** | Same batteries-included reach (JSON, CSV, TOML, YAML, XML, SQL, HTTP/1.1 & HTTP/2, regex, ZIP/PNG/JPEG, dataframes, plots, stats, ML, crypto, and `hosted/python` column exchange) and `refine run main.ldn` for one-command execution — but **no GC, no exceptions, no classes/methods, and no `async`/`await` coloring**. Pass an allocator or arena explicitly and reset it when done; declare failures after `!` and handle them at the call site with `try` or `else`; call module functions (e.g. `try vec.push(items, allocator, x)` in a routine that declares the failure); switch between blocking and fibre concurrency by passing `hosted/blocking` or `hosted/events`. |
| **C / Zig** | No macros, no preprocessor, no comptime, no `null` (use explicit variants or optional pointers), and no implicit numeric conversions (though a writable `mut` reference may satisfy a read-only one). Slices carry length, integer overflow traps by default (use `+%`, `-%`, `*%` to wrap), and local origin/escape checks reject returning a pointer to a local frame. |
| **Rust** | **No borrow checker, no lifetime annotations, no destructors (`Drop`), no traits-as-methods.** Generics use concepts with explicit conformances and the same evidence-table mechanism for static generics and `any C` runtime dispatch. Cleanup uses `defer` (on normal exit and failure, skipping traps and divergence) and `undo` (only when leaving by `fail` or a propagated `try` failure). |
| **Ada** | Similar clarity (`name: type = value`, `end name` blocks, explicit numeric conversions, range-checked distinct types), with local type inference (`x := ...`), `if`/`match`/`else` expressions, and a much smaller core language. |

## Batteries-included standard library (check here first)

- **`core/`** — allocators (`core/mem`, `core/arena`, `core/pool`), containers
  (`core/vec`, `core/map`, `core/tree`, `core/sort`), strided views
  (`core/view`), text & formatting (`core/text`), I/O (`core/io`), CLI args
  (`core/args`), structured logging (`core/log`), dates & time zones
  (`core/date`, `core/date/tz`), data formats (JSON, XML, TOML, CSV, CBOR,
  MessagePack, YAML, Protobuf), images (PNG, BMP, JPEG, QOI) & 2D graphics,
  compression (ZIP, DEFLATE, zlib, gzip), networking, and pure-Landin crypto
  (SHA-2/3, BLAKE3, HMAC, HKDF, ChaCha20-Poly1305, AES-GCM, X25519, Ed25519,
  TLS 1.3). The library documents in-memory and fake providers for testing
  (such as `io.memory` and failing allocators; see `docs/library.md`).
- **`strings/`** — Base64, hex, UUIDs, URLs, Unicode, line breaking, collation,
  encodings, CLDR locale formatting, regular expressions.
- **`numeric/`** — dense/sparse linear algebra, calculus, optimization,
  ODE/PDE, **dataframes, plots, statistics, ML**, FFT, digital filters,
  complex, `f16`/`bf16`, Q15/Q31, scaled decimal/binary.
- **`hosted/`** — `hosted/blocking` and `hosted/events` (stackful fibres),
  `hosted/app`, threads, HTTP/1.1, HTTPS, HTTP/2, RPC, WebSocket, SSE, SQL
  (SQLite, PostgreSQL, ODBC), MongoDB, CouchDB, Zstd/LZ4, terminal line
  editing, OpenTelemetry, and `hosted/python` for Python column exchange.
- **`platform/`** — target-specific modules with declared target scope.

## Starter skeletons

### Minimal hosted program (`main.ldn`)

```landin
import core/io
import hosted/blocking

public main: () -> (code: i32) =
    host := blocking.new()
    io.write(host, io.out(host), "Hello, world!\n") else none
    code = 0
end main
```

### Failing routine, `try`, `else`, `defer` and `compiler.summary`

```landin
import core/io
import core/text
import hosted/blocking

--- The percentage written in `given`, from 0 to 100.
percent: (given: utf8) -> (value: u8)
         ! text.invalid_number | text.number_overflow =
    value = try text.parse_u8(text.bytes(given))
    fail text.number_overflow when value > 100
end percent

public main: () -> (code: i32) =
    host := blocking.new()
    mut storage: [256]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none

    value := percent("75") else (problem)
        reason: utf8 = compiler.summary(problem)
        io.format(out, "bad input: {}\n", [any(addr reason)]) else none
        code = 1
        return
    end
    io.format(out, "{}%\n", [any(addr value)]) else none
    code = 0
end main
```

### Unit test (`*_test.ldn` beside the module)

```landin
import core/test

test_example: (inout each: test.case) -> none =
    test.equal_bytes(each, "hello", "hello")
end test_example
```

Run with `refine test MODULE` (or `refine test MODULE --filter=example`).

## Common traps

1. **Two places for `mut`:** `mut x` makes the *binding* re-assignable;
   `ptr mut T` / `[]mut T` makes the *pointee* writable. They are independent.
2. **`inout` parameters vs. capability handles:** Declare a mutated container
   parameter (`vec`, `map`, `buffered_writer`) as `inout` in the signature (do
   not write `inout` at the call site); ordinary read-only parameters,
   including small copyable capability handles (`host`, allocator, I/O
   provider), take no mode keyword (`in` is unwritten).
3. **Named results and bare `return`:** Assign to the named result (`code = 1`)
   and use bare `return`; `return 1` is invalid.
4. **Explicit `escaping` and `from`:** Landin does not infer across calls.
   Mark a parameter `escaping` if the callee retains it, and write a `from`
   clause when a returned reference borrows an input.
5. **Explicit numeric conversions and trapping overflow:** Convert numeric
   types explicitly (`f64(count)`). Overflow traps; use wrapping operators
   (`+%`, `-%`, `*%`) only when wraparound is intended.
6. **Formatting takes `any(addr value)`:** Pass format arguments as an inline
   list `[any(addr x), any(addr y)]`, and flush buffered writers (remembering
   that `defer io.flush(out) else none` drops flush errors unless you flush
   explicitly before returning).
7. **Blocks close by keyword; loops are statements:** Close with `end if`,
   `end for`, `end main`, or `end` for an `else` block; statements need no
   semicolon. `if` and `match` may be used as expressions or statements, an
   `else` recovery block may supply a fallback value or exit (such as `return`
   or `continue`), and loops are statements.
8. **Arenas and frame buffers:** Ordinary checked arenas reject frame backing
   because allocations carry no origin; use heap/retained backing or the
   explicitly named unchecked constructor when scoping an arena to a frame.
9. **Errors vs. foreseeable results:** Use declared `! atom` failures for
   external/environmental failures (I/O, OOM, parse failure) and ordinary
   return values/variants for expected domain states.
