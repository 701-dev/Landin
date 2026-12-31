# Library reference

Landin's library is ordinary Landin source that ships with the compiler.
Find the module for a task in [Modules by task](#modules-by-task) and
the calls for a common task in [Common tasks](#common-tasks). Each
module's own section follows them, grouped by namespace.

## Modules by task

| Task | Modules |
|---|---|
| Start a hosted program, and reach its files, standard streams, arguments and environment | [hosted/blocking](../hosted/blocking), [core/io](../core/io) |
| Read the command line's options and arguments | [core/args](../core/args) |
| Run a command's work with the host and the heap, and report its failure in words | [hosted/app](../hosted/app) |
| Use what a hosted system offers that does not wait, or build a provider over it | [hosted/system](../hosted/system) |
| Serve several things at once on one thread, or wait for a signal | [hosted/events](../hosted/events), [core/fibre](../core/fibre), [core/io/signal](../core/io/signal), [core/fibre/stacks](../core/fibre/stacks) |
| Run work on several threads | [hosted/thread](../hosted/thread), [hosted/thread/lock](../hosted/thread/lock), [hosted/workers](../hosted/workers), [core/atomic](../core/atomic) |
| Allocate memory, from the process heap or from storage you give | [core/mem](../core/mem), [hosted/heap](../hosted/heap), [core/arena](../core/arena), [core/pool](../core/pool), [core/region](../core/region), [core/zone](../core/zone) |
| Crop, reverse or transpose a slice without copying | [core/view](../core/view) |
| Keep values in a list, a map or a tree | [core/vec](../core/vec), [core/spill](../core/spill), [core/map](../core/map), [core/tree](../core/tree) |
| Compare, hash, sort and walk values | [core/cmp](../core/cmp), [core/sort](../core/sort), [core/iter](../core/iter) |
| Escape text for HTML | [core/text/html](../core/text/html) |
| Join slash-separated paths without a filesystem | [core/text/paths](../core/text/paths) |
| Search, split, build and format text, and parse numbers from it | [core/text](../core/text) |
| Change the case of text, normalize it, or count characters as a reader does | [strings/unicode](../strings/unicode) |
| Convert text to and from another character encoding | [strings/encoding](../strings/encoding), [strings/encoding/chinese](../strings/encoding/chinese), [strings/encoding/japanese](../strings/encoding/japanese), [strings/encoding/korean](../strings/encoding/korean) |
| Find a pattern in text | [strings/regex](../strings/regex) |
| Write a number as a person's locale writes it | [strings/locale](../strings/locale) |
| Encode bytes as Base64 or hexadecimal, make a UUID, or take a URI apart | [strings/base64](../strings/base64), [strings/hex](../strings/hex), [strings/uuid](../strings/uuid), [strings/url](../strings/url) |
| Draw precomputed glyphs | [core/glyphs](../core/glyphs) |
| Exchange Classical CAN frames | [core/can](../core/can) |
| Update a small display in strips | [core/display](../core/display) |
| Present pixels and process input | [core/window](../core/window), [hosted/x11](../hosted/x11) |
| Draw paths, masks and images | [core/graphics](../core/graphics) |
| Read or write images | [core/png](../core/png), [core/bmp](../core/bmp), [core/jpeg](../core/jpeg), [core/qoi](../core/qoi) |
| Crop, resize or convert pixels | [core/pixels](../core/pixels) |
| Compress or expand a byte stream | [core/compress](../core/compress) or [hosted/frames](../hosted/frames) for Zstandard and LZ4 |
| Read or write a ZIP archive | [core/zip](../core/zip) |
| Read YAML block collections into a data writer | [core/yaml](../core/yaml) |
| Read, write or forward Protocol Buffers fields | [core/protobuf](../core/protobuf) |
| Read or write JSON, CSV, TOML, XML, CBOR or MessagePack | [core/data](../core/data), [core/json](../core/json), [core/csv](../core/csv), [core/toml](../core/toml), [core/data/xml](../core/data/xml), [core/cbor](../core/cbor), [core/msgpack](../core/msgpack) |
| Read a clock, measure a span of time, or sleep | [core/time](../core/time) |
| Work with dates, times of day and time zones | [core/date](../core/date), [core/date/tz](../core/date/tz) |
| Write a log, collect diagnostics, or name a panic | [core/log](../core/log), [core/diag](../core/diag), [core/panic](../core/panic) |
| Test a program: its test routines, fakes of the system, and allocation failures | [core/test](../core/test), [core/io/fake](../core/io/fake), [core/fault](../core/fault) |
| Open sockets and resolve names | [core/net](../core/net) |
| Save settings in one transaction | [core/io/kv](../core/io/kv) and [hosted/disk](../hosted/disk) |
| Read and write MongoDB documents | [hosted/mongodb](../hosted/mongodb) |
| Query a database | [hosted/sql](../hosted/sql) with [hosted/sqlite](../hosted/sqlite), [hosted/postgres](../hosted/postgres) or [hosted/odbc](../hosted/odbc) |
| Read and update CouchDB documents | [hosted/couchdb](../hosted/couchdb) |
| Edit a command line with history and Tab completion | [hosted/lineedit](../hosted/lineedit) |
| Make or serve an HTTP request | [hosted/http](../hosted/http) or, over TLS, [hosted/https](../hosted/https) and [hosted/http2](../hosted/http2) |
| Hash, authenticate and derive keys | [core/sha2](../core/sha2), [core/sha3](../core/sha3), [core/blake3](../core/blake3), [core/hmac](../core/hmac), [core/hkdf](../core/hkdf) |
| Connect or accept a TLS 1.3 stream | [core/tls](../core/tls) |
| Check an Ed25519 certificate chain | [core/x509](../core/x509), [hosted/trust](../hosted/trust) |
| Encrypt, and agree on a key | [core/chacha](../core/chacha), [core/gcm](../core/gcm), [core/curve25519](../core/curve25519) |
| Operate on bits, read integers in a byte order, or keep a set of flags | [core/bits](../core/bits) |
| Compute an elementary or a special function | [core/math](../core/math), [numeric/special](../numeric/special) |
| Compute with integers and rationals of any size | [core/big](../core/big), [core/big/limbs](../core/big/limbs) |
| Draw random numbers, from a seed or from a distribution | [core/random](../core/random), [numeric/distribution](../numeric/distribution) |
| Store binary16 or bfloat16 samples | [numeric/reduced](../numeric/reduced) |
| Count money or a calibrated reading at a fixed decimal or binary scale | [numeric/scaled](../numeric/scaled) |
| Compute with complex numbers, or with Q15 and Q31 fractions | [numeric/complex](../numeric/complex), [numeric/fractional](../numeric/fractional) |
| Solve linear systems, or work with vectors, matrices and rotations | [numeric/dense](../numeric/dense), [numeric/sparse](../numeric/sparse), [numeric/geometry](../numeric/geometry) |
| Find a root, a minimum, a derivative or an integral, or fit through points | [numeric/calculus](../numeric/calculus), [numeric/polynomial](../numeric/polynomial), [numeric/interpolation](../numeric/interpolation), [numeric/optimize](../numeric/optimize) |
| Plot a nullable series | [numeric/plots](../numeric/plots) |
| Exchange nullable dataframe columns with Python | [hosted/python](../hosted/python) |
| Join or describe data, test a hypothesis, or learn from data | [numeric/dataframe](../numeric/dataframe), [numeric/statistics](../numeric/statistics), [numeric/learn](../numeric/learn) |
| Solve a differential equation | [numeric/ode](../numeric/ode), [numeric/pde](../numeric/pde) |
| Stream and resample PCM WAV, mix voices and schedule MIDI | [numeric/audio](../numeric/audio) |
| Transform or filter a signal | [numeric/fourier](../numeric/fourier), [numeric/filter](../numeric/filter) |
| Call a system's own interface directly | [platform/posix](../platform/posix), [platform/linux](../platform/linux), [platform/linux/numbers](../platform/linux/numbers), [platform/linux/vdso](../platform/linux/vdso), [platform/kqueue](../platform/kqueue), [platform/libc](../platform/libc), [platform/libc/entry](../platform/libc/entry), [platform/windows](../platform/windows), [platform/windows/sockets](../platform/windows/sockets) |
| Run under a WebAssembly host | [platform/wasi](../platform/wasi), [platform/browser](../platform/browser) |
| Name C's scalar types for the target's C ABI | [platform/c](../platform/c) |
| Select board crypto engines | [core/cryptoport](../core/cryptoport), [platform/cortex_m/crypto](../platform/cortex_m/crypto), [platform/riscv/crypto](../platform/riscv/crypto), [platform/xtensa/crypto](../platform/xtensa/crypto) |
| Mask interrupts, wait and order memory on a microcontroller | [platform/cortex_m](../platform/cortex_m), [platform/riscv](../platform/riscv), [platform/riscv/hazard3](../platform/riscv/hazard3), [platform/xtensa](../platform/xtensa) |
| Hand a buffer between the CPU and a device, or set up a serial line | [core/cache](../core/cache), [platform/cortex_m/l1](../platform/cortex_m/l1), [core/line](../core/line) |
| Ask an x86-64 processor what it supports | [platform/x86_64](../platform/x86_64) |

A module is available where its namespace says, and a hosted target may
still lack a service: WASI has no sockets, threads or events provider,
and the browser's events provider serves byte streams and timers.
[What refine does today](capabilities.md) says what each target has.

## Namespaces and where a module is available

The library's modules are in five namespaces. The namespace says where a module
is available, and `numeric` and `strings` also say what they hold:

| Namespace | Available on |
|---|---|
| `core` | Every enabled target, firmware included. |
| `numeric` | Every enabled target, as `core` is. It holds the numerical methods and the complex and fixed-point numbers they use. |
| `strings` | Every enabled target, as `core` is. It holds Unicode, the character encodings, the locales and regular expressions, all written over `core/text`. It also holds Base64, hexadecimal, UUIDs and URI references. |
| `hosted` | A hosted system only. |
| `platform` | The narrower target scope each module declares. |

The library is broader than the usual C library, on purpose. It is meant
to be batteries included, as Python's is: text and Unicode, containers,
numerical methods, sockets and the rest arrive with the compiler, so a
program and the basic tooling around it do ordinary work without
gathering many small dependencies.

None of it is required. Every language feature works in a program that
imports nothing, and you or a third party may replace the library in part
or completely. The library guide lists
[the little the compiler expects of a replacement](../core/README.md#what-the-library-is-for-and-replacing-it).

Some `platform` modules serve the hosted POSIX systems, which are Linux,
macOS and FreeBSD. None of these modules is available on firmware:

- `platform/posix` serves all three systems.
- `platform/linux` and `platform/libc` are each system's own interface
  beneath it.
- `platform/kqueue` is the event interface of macOS and FreeBSD.

Being available does not promise that every composition fits a particular
firmware image. Every memory lifetime and every handle lifetime remains an
explicit obligation of the caller.

Two kinds of reference appear on this page. A number in brackets, such as
[1300], is a numbered paragraph of [the tour](../tour.md) or `spec.md`. A
name such as `D503` is one of `spec.md`'s decisions, each kept under
`docs/decisions/` and [indexed by subject](decisions.md). `refine explain`
prints either one, as in `refine explain D503`.

## Common tasks

Find the task in this table. Each row gives the calls to write and the
module whose page describes them. The program after the table does
several of the tasks together.

| Task | Calls | Module |
|---|---|---|
| Get the blocking provider most hosted calls take | `host := blocking.new()` | [hosted/blocking](../hosted/blocking) |
| Print a formatted line | `io.write_format(host, io.out(host), "{} lines\n", [any(addr count)])` | [core/io](../core/io) |
| Write a number as a person's locale writes it | `system.preferred_locale(system.new(), store)`, then `locale.choose(tag, locale.every(), locale.en)` and `locale.decimal(chosen, value)` in a `{}` | [strings/locale](../strings/locale) |
| Print many lines | `io.buffered_over(host, io.out(host), storage)` once, then `io.format(out, "{} lines\n", [any(addr count)])` for each line, and `io.flush(out)`, checked, before reporting success | [core/io](../core/io) |
| Read the command line's options and arguments | a table of `args.flag`, `args.option` and `args.positional` rows, `args.parse_process(memory, host, program, parsed)`; when it refuses, return the status `args.reply(memory, host, parsed)` gives; when it succeeds, `args.value_of(parsed, "name")` for an argument that is required or has a default, and `args.get(parsed, "name")` for one that may be absent; `args.release` gives the entries back | [core/args](../core/args) |
| Get a command-line argument as the system gave it | `io.argument(host, 0)`, and `io.arguments_length(host)` | [core/io](../core/io) |
| Get the name the program was run by, `argv[0]` | `io.program_name(host)` | [core/io](../core/io) |
| Find a program on the search path | `io.variable_named(host, text.os_string_over("PATH"))`, then `io.find_program(host, name, search, buffer)` | [core/io](../core/io) |
| Run a program in another directory | `io.spawn_in(host, directory, path, arguments, variables, io.inheriting)`, then `io.wait(host, child)` | [core/io](../core/io) |
| Keep a copy of bytes you were only lent | `mem.allocate_copy(memory, bytes)`, and `mem.release_copy(memory, copied)` when done | [core/mem](../core/mem) |
| Give a shorter lifetime inside a region its own memory | `zone.over(space, parent)` over the region's parent, and `zone.reset(scratch)` after each round | [core/zone](../core/zone) |
| Measure the program's own memory | `heap.in_use(memory)`, `heap.peak_in_use(memory)` and `heap.peak_resident(memory)` | [hosted/heap](../hosted/heap) |
| Read a file line by line | `io.open_read(host, path)`, `io.lines_over(host, file, buffer)`, then `io.read_line(lines)` until `item.at_end`, and `io.close(host, file)` | [core/io](../core/io) |
| Read a whole file or standard input into memory | `io.read_all(host, file, whole)` appends it to a builder, made with `text.growing(any(addr memory))` or `text.over(buffer)`. Call it after `io.open_read(host, path)` and before `io.close(host, file)`, or pass `io.input(host)` as the file. `text.used(whole)` lends the bytes. The two kinds of builder are compared after this table | [core/io](../core/io), [core/text](../core/text) |
| Work on input as text | `input := try text.from_bytes(bytes)` checks once that the bytes are UTF-8, and `text.lines`, `text.split`, `text.equal`, `text.append_replaced` and the rest take `input` | [core/text](../core/text) |
| Compare bytes that need not be text | `text.equal_bytes(left, right)`; `cmp.compare(left, right)` orders them | [core/text](../core/text) |
| Write the time now as RFC 3339 | `date.moment_of(time.wall_now(host), 0)`, then `date.append_rfc3339(into, now, 3)` into a `text.builder` | [core/date](../core/date) |
| Show a moment in a place's time | `tz.load(bytes)` over the zone's file read into storage, or `tz.posix(rule)`, then `tz.local_at(place, at)` | [core/date/tz](../core/date/tz) |
| Format a date as ISO 8601 writes it | `day := try date.of(2024, 2, 29)`, then `date.append_date(into, day)` into a `text.builder`; `append_time`, `append_date_time` and `append_moment` write the other forms | [core/date](../core/date) |
| Count things in a map | `slot := try map.at_or_insert(counts, memory, key, 0)`, then `slot.val += 1` | [core/map](../core/map) |
| Sort a map's entries, by count or anything else | `map.append_entries(counts, memory, list)` into a `vec.list(map.entry(key, item))`, then `sort.sort_by(vec.used(list), context, less)` | [core/map](../core/map), [core/sort](../core/sort) |
| Read or write a record in any format that can carry it | one function over `r: type is data.reader` or `w: type is data.writer`, called with the format's reader or writer, or with a `data.tree`'s | [core/data](../core/data) |
| Read a JSON document | `mut source := json.read(input, scratch)`, then `root := try data.read(addr source, addr tree)` into a tree that `data.over(nodes, store)` made, and `try json.finish(addr source)`; `data.member(addr tree, root, "name")` finds a member | [core/json](../core/json), [core/data](../core/data) |
| Read a CSV file | `io.read_all` the file into a builder, then `mut rows := csv.read(text.used(whole), scratch, u8(','))`; while `csv.has_row(addr rows)`, `mut frame := try csv.begin_row(addr rows)`, `csv.field(addr rows)` while `csv.more(addr rows, frame)`, and `csv.end_row(addr rows, frame)` | [core/csv](../core/csv) |
| Read or write XML 1.0 | `xml.parse` + `xml.next` to stream, `xml.document_over` + `xml.read_document` for a retained DOM, `xml.write_over` to write, or `xml.data_read_at` / `xml.data_write_over` for `core/data` | [core/data/xml](../core/data/xml) |
| Write a structured log record | `mut logger := log.stream_over(any(addr host), io.err(host), log.info, log.key_value)`, then `try log.emit(addr logger, log.info, "started", [log.int("port", 8080)])` | [core/log](../core/log) |
| Write straight to standard error | `io.write(host, io.err(host), bytes)` | [core/io](../core/io) |
| Write a failure's summary as text | `io.write_text(host, io.err(host), compiler.summary(problem))` | [core/io](../core/io) |
| Turn a failure into words for a person | `compiler.summary(problem)`, for the library's atoms, an errno from `platform/posix` and a program's own; `compiler` needs no import | [A failure in words](#a-failure-in-words) |
| Right-align a number in a column | `io.format(out, "{:8}\n", [any(addr value)])`: a number goes to the right of its width, text to the left, and `{:<8}`, `{:>8}` and `{:^8}` say otherwise | [core/text](../core/text) |
| Print a float with two decimals | `io.format(out, "{:.2}\n", [any(addr value)])`, or `text.append_f64_fixed(line, value, 2)`: the exact value rounded once, as C's `printf("%.2f")` writes it | [core/text](../core/text) |
| Read a float from text | `text.parse_f64(bytes)`, rounded once to the nearest `f64`; it reads back everything `text.append_f64` writes | [core/text](../core/text) |
| Change the case of text | `text.utf8_over(buffer)` makes a builder, `unicode.append_upper(into, source)`, `append_lower` or `append_title` writes the text, and `text.utf8_used(into)` lends it | [strings/unicode](../strings/unicode) |
| Count characters as a reader does | `for cluster in unicode.graphemes(source) do`, counting the items | [strings/unicode](../strings/unicode) |
| Compare text ignoring case | `unicode.append_folded(into, source)` for each text, `unicode.append_nfc` over each result where accents may be spelled apart, then `text.equal` | [strings/unicode](../strings/unicode) |
| Turn a point in space by a rotation | `q := geometry.quaternion_from_axis_angle(turn)` for an `axis_angle` `turn`, then `geometry.rotate(q, point)`; `geometry.matrix_from_quaternion(q)` and `geometry.multiply_vector3(m, point)` for many points | [numeric/geometry](../numeric/geometry) |
| Decode bytes in another encoding to text | `encoding.decoder_new(encoding.windows_1252, encoding.replacing)`, `text.utf8_over(buffer)` for a builder, `encoding.decode(decoding, into, bytes, true)`, and `text.utf8_used(into)` lends the text | [strings/encoding](../strings/encoding) |
| Encode text in another encoding | `encoding.encoder_new(japanese.shift_jis, encoding.refusing)`, `text.over(buffer)` for a builder, `encoding.encode(encoder, into, source, true)`, and `text.used(into)` lends the bytes | [strings/encoding](../strings/encoding) |
| Hash bytes with SHA-256 | `mut state := sha2.new_256()`, `sha2.update_256(state, bytes)` for each piece, then `sha2.finalize_256(state, digest)` into 32 bytes | [core/sha2](../core/sha2) |
| Encrypt and authenticate a message | `chacha.seal(key, nonce, aad, plain, sealed, tag)` with a 32-byte key, a 12-byte nonce never used before with that key, `sealed` as long as `plain` and a 16-byte `tag`; `chacha.open(key, nonce, aad, sealed, plain, tag)` answers `false`, leaving `plain` unchanged, when the tag does not match | [core/chacha](../core/chacha) |
| Make an HTTP GET request | `fd := try net.connect(host, peer)` and `defer net.close(host, fd) else none`, `http.send(out, host, fd, false, false, head, "")` with the request's whole head, then `http.receive(back, host, fd, true, false, head_room, body_room)`, again while the answer's `status` is below 200 | [hosted/http](../hosted/http) |

### Two ways to hold a whole file

A program that reads a whole file into memory chooses between two
builders:

- A builder that `text.over(storage)` makes fails with `mem.out_of_memory`
  once the file outgrows `storage`.
- A builder that `text.growing(any(addr heap))` makes grows from the
  allocator until `text.release` gives its storage back. It fails with
  `mem.out_of_memory` too, when the allocator refuses.

[This program](../compiler/tests/fixtures/runtime/library-read-whole-file/main.ldn)
reads a file both ways. Its runs over
[a file larger than 64 bytes](../compiler/tests/fixtures/runtime/library-read-whole-file/output.txt),
[a smaller one](../compiler/tests/fixtures/runtime/library-read-whole-file-fits/output.txt)
and
[a missing one](../compiler/tests/fixtures/runtime/library-read-whole-file-missing/output.txt)
are the compiler's own tests.
[Reverse-complement](../examples.md#benchmarks-game-reverse-complement)
reads its standard input with the same call.

### A complete small tool

The next program does the common tasks of a small tool in one place. It
numbers the lines of the file named on the command line, as `cat -n`
does. When it cannot read the file, it says why on standard error:

```landin
--  Number the lines of the file named on the command line, as `cat -n`
--  does, and say in words why when it cannot be read.
import core/io
import core/text
import hosted/blocking

--- Write each line of the file at `path` to `out` after its number.
numbered: (inout out: io.buffered_writer(blocking.host), host: blocking.host,
           path: text.os_string) -> none ! ... =
    file := try io.open_read(host, path)
    defer io.close(host, file) else none
    mut buffer: [4096]u8 = zeroed
    mut lines := io.lines_over(host, file, buffer)
    mut number: u64 = 0
    loop do
        item := try io.read_line(lines)
        break when item.at_end
        inc number
        try io.format(out, "{}: {}\n", [any(addr number), any(addr item.bytes)])
    end loop
end numbered

public main: () -> (code: i32) =
    host := blocking.new()
    mut storage: [256]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none
    code = 1
    path := io.argument(host, 0) else begin
        io.write(host, io.err(host), "usage: number FILE\n") else none
        return
    end
    numbered(out, host, path) else (problem)
        io.write(host, io.err(host), text.os_string_bytes(path)) else none
        io.write(host, io.err(host), ": ") else none
        io.write_text(host, io.err(host), compiler.summary(problem)) else none
        io.write(host, io.err(host), "\n") else none
        return
    end
    io.flush(out) else (problem)
        io.write(host, io.err(host), "standard output: ") else none
        io.write_text(host, io.err(host), compiler.summary(problem)) else none
        io.write(host, io.err(host), "\n") else none
        return
    end
    code = 0
end main
```

### What the program shows

Three points about it:

- `numbered` can fail, so its signature ends in `!`. Writing `! ...` asks
  the compiler to work out the set from the `try`s in the body. A function
  that is not `public` may do that [0960].
- `main` cannot fail, so it handles each failure with `else` [1030].
  `else (problem)` names the atom, and `compiler.summary(problem)` turns
  the atom into words for a person, such as `not found`.
- The output goes through a buffered writer over a buffer that `main`
  declares. The last of the output therefore reaches standard output only
  when the writer is flushed. `main` flushes the writer before it reports
  success, so a write that fails at that point is reported rather than
  lost. On the earlier ways out, the deferred `io.flush` still writes what
  is waiting. The deferred `io.close` closes the file however `numbered`
  ends.

### Running it

Compile the program and run it over a four-line file:

```sh
refine compile main.ldn -o number && ./number input.txt
```

```text
1: first line
2: second line
3: 
4: last, without a newline
```

When the file it is given is not there, the program says why on standard
error and exits with 1:

```sh
./number missing.conf
```

```text
missing.conf: not found
```

Both runs are the compiler's own tests:
[the program](../compiler/tests/fixtures/runtime/library-common-tasks/main.ldn)
and [its failing run](../compiler/tests/fixtures/runtime/library-common-tasks-missing/fixture.meta).

### A failure in words

An atom's words are the first paragraph of its doc comment, and
`compiler.summary(problem)` gives them as `utf8` text [1560]. Every
failure atom of the library begins its doc comment with its phrase, and
an errno's phrase is C's `strerror` wording. A phrase is lower case but
for a name's own capitals, has no final stop, and reads after a subject
and a colon: `settings: not found`.

`io.write_text` writes that `utf8` value directly to a stream. Use
`io.write` for a byte slice and `io.write_format` to combine the summary
with other values in a line.

`compiler.summary` takes any set of atoms: the library's, a program's
own, another package's, or a mix, with no `match`. A program gives its
own atom a phrase the same way, in a paragraph of its own:

```landin
--- not configured
---
--- The program was started without its settings.
unconfigured: atom
```

An atom with no doc comment gives its name. A routine that words any
failure is generic over the set, which each call deduces from `problem`:

```landin
report: (failure_type: type, inout out: io.buffered_writer(blocking.host),
         subject: []u8, problem: failure_type) -> none =
    reason: utf8 = compiler.summary(problem)
    io.format(out, "{}: {}\n", [any(addr subject), any(addr reason)])
        else none
end report
```

The two blocks are from
[a test of a program's own atoms](../compiler/tests/fixtures/runtime/failure-words-own-atom/main.ldn)
and from
[Reporting a failure in words](../compiler/tests/fixtures/runtime/example-failure-words/main.ldn),
which [the examples](../examples.md#reporting-a-failure-in-words) walk
through.

## Reading a signature

On the site, [the library reference](https://www.701.dev/library.html)
gives each module a page that shows the full signature of every call. The
signature of `io.argument`, for example, is
`(provider: type is process, host: provider, index: usize) -> (value: text.os_string from host) ! mem.not_found`.
A call writes far less: `io.argument(host, 0)`.

This table says what each part of a signature means:

| In a signature | What it means |
|---|---|
| `provider: type is process`, first | A type parameter. The compiler deduces it from the arguments, so a call usually leaves it out [1300]. A call may name it instead, and then it names every type parameter. `vec.new(item: i32)` must name its type parameter, because no argument has that type. |
| `provider: type` | A type parameter with no requirement: any type will do. |
| `is process` | The type must conform to the concept `process`. A concept is a named set of operations [1230] [1240]. |
| `host: provider` | The provider, which is the handle a call works through. Here it is the handle that `blocking.new()` made. An allocator is passed the same way, usually as `memory: provider` beside its own `provider: type is mem.allocator`. |
| evidence | The table that tells generic code how a type does a concept's operations [1240] [1310]. A conformance such as `u32 is formattable (...)` supplies it. |
| `world` | The concept `core/io` has for an ordinary program's provider: a `reader`, `writer`, `files` and `process` in one. The `host` that `blocking.new()` made is one. In `core/io`, `memory` is the memory world, a provider over the caller's storage. |
| `buffered_writer(provider)` | A generic type applied to a type: a buffered writer over whichever provider the call deduces [1250]. |
| `public builder: type = builder_value` | A public name for a type whose fields are the module's own. You hold a value of the type and pass it to the module's calls. Reading a field is refused. |
| `[]mut u8` | A slice the call may write through [0570]. The call only reads a plain `[]u8`. |
| `[]any text.formattable` | A slice of values of any type that conforms to `formattable` [1370]. A call writes it as an array literal, `[any(addr count), any(addr name)]`. |
| `-> none` | The call returns nothing. |
| `-> (lines: line_reader(provider) from buffer, host)` | A named result. `from buffer, host` says that the result borrows from both and must not outlive either [0790]. |
| `-> (name: []u8, value: []u8)` | Several named results. The caller reads them as fields of the call's result or takes them apart by name [0990]. |
| `! mem.not_found` | What the call can fail with [0940]. The caller passes the failure on with `try` or handles it with `else`. |
| `! ...` | A function that is not `public` may let the compiler work its set out from its body [0960]. The library's public calls always write theirs. |
| `inout` | The call may change the argument in place [0900]. |
| `sink` | The call consumes the argument [0910]. |

## About this reference

This page is the overview. For each module it has an introduction, the
main calls and an executable example. Other places hold the rest:

| To find | Read |
|---|---|
| Exact signatures, source links, module browsing and local search | The site's [module pages](https://www.701.dev/library.html) |
| The shared conventions and evidence | The [library guide](../core/README.md) |
| The language itself | The [tour](../tour.md) |

The module pages are generated from this page and from the public
declarations in `core`, `numeric`, `strings`, `hosted` and `platform`
with their `---` doc comments. An editor shows the same comments on hover.

Each module below opens with what it is for, then gives its main calls,
then says how it behaves. The module's page lists the items and ends with
a complete program that uses the module. The compiler's own tests run
that program. Where the program prints, the page also gives the command
and its output.

## What the library covers, and what it does not yet

This section first says what is covered. Then it lists what is missing,
with the route to take until then.

### What it covers

The library covers:

- memory, containers and text;
- files, directories, standard input and output, process arguments and
  the environment;
- running programs, clocks, sleeping, the system's entropy and a
  deterministic generator;
- dates, times and date-times on the civil calendar, their ISO 8601 and
  RFC 3339 text and calendar periods, `core/date`, and time zones from
  the IANA database's files or POSIX rules, `core/date/tz`;
- structured logging with levels, typed key-value fields, `key_value`
  and `json_lines` formatters and caller-supplied sinks, `core/log`;
- shared reader and writer concepts, generic conversion and a tree in the
  caller's storage, `core/data`, with JSON, CBOR and MessagePack in
  `core/json`, `core/cbor` and `core/msgpack`, a retained TOML cursor and
  record writer in `core/toml`, CSV rows in `core/csv`, and XML 1.0 streaming,
  retained DOM and `core/data` projection in `core/data/xml`;
- a command line parsed against the program's table of options and
  arguments, with its usage and help, `core/args`;
- blocking TCP and UDP sockets over IPv4 and IPv6, their options,
  resolving a host name, connecting by name and Unix-domain sockets;
- threads started as a group the function joins, `hosted/thread`, and
  teams of them for `numeric/dense`'s threaded operations,
  `hosted/workers`;
- HTTP/1.1 messages over a connection the program holds, for clients and
  servers, `hosted/http`;
- hashing, message authentication, key derivation, authenticated
  encryption, key agreement and signatures: SHA-2, SHA-3, BLAKE3, HMAC,
  HKDF, ChaCha20-Poly1305, AES-GCM, X25519 and Ed25519, in `core/sha2`,
  `core/sha3`, `core/blake3`, `core/hmac`, `core/hkdf`, `core/chacha`,
  `core/gcm` and `core/curve25519`;
- Base64, hexadecimal, UUIDs and URI references, `strings/base64`,
  `strings/hex`, `strings/uuid` and `strings/url`;
- the rest of the file system: opening with options, renaming, a file's
  status, read-only files, synchronizing, truncation, reading and writing
  at an offset, temporary files, the working directory's path and
  terminals.

### The text it covers

For text, the library covers:

- Unicode's properties, case mapping, normalization and the boundaries
  of characters, words and sentences, `strings/unicode`;
- text converted between UTF-8 and the encodings of the WHATWG Encoding
  Standard, UTF-16 and the legacy ones, `strings/encoding`;
- regular expressions over `utf8`, matched in linear time,
  `strings/regex`.

### The numbers it covers

For numbers, the library covers:

- bit operations, integers in a stated byte order and LEB128 over the
  caller's bytes, and sets of flags, `core/bits`;
- the elementary mathematical functions of `f32` and `f64`, `core/math`,
  and the special functions after them, `numeric/special`;
- complex numbers over `f32` and `f64`, `numeric/complex`;
- the discrete Fourier and cosine transforms, convolution and
  correlation, in floating point and in Q15 and Q31, `numeric/fourier`;
- the roots, minima, derivatives and integrals of a function of one
  variable, `numeric/calculus`; polynomials, their roots and Chebyshev series,
  `numeric/polynomial`; and interpolation by polynomials, splines and tables,
  `numeric/interpolation`;
- digital filters: window functions, FIR filters and IIR filters as
  cascades of second-order sections, their frequency responses, and the
  design of windowed-sinc and Butterworth filters, over `f32` and `f64`
  and, for the sections, Q15 and Q31, `numeric/filter`;
- minimizing a function of many variables, with or without bounds,
  nonlinear least squares, systems of nonlinear equations and linear
  programs, `numeric/optimize`;
- initial value problems of ordinary differential equations, stiff ones
  and events among them, `numeric/ode`;
- partial differential equations by finite differences on grids and
  finite volumes on meshes of polygons and polyhedra, `numeric/pde`;
- the common probability distributions, their densities, tails,
  quantiles and draws, `numeric/distribution`; and statistics of data, their
  moments, quantiles and histograms, the standard tests and linear
  regression, `numeric/statistics`;
- nullable columns, filters, joins and grouped summaries, `numeric/dataframe`;
- labelled line plots and histograms, `numeric/plots`;
- vectors and matrices of two to four elements, rotations as matrices,
  quaternions and an axis and angle, rigid and affine transforms and a
  perspective projection, `numeric/geometry`.

### POSIX's own facilities

`platform/posix` gives POSIX's own facilities in Landin types, in the same
way on Linux, Darwin and FreeBSD:

- files, directories and memory mappings;
- `poll`, pipes, children and waiting;
- clocks and random bytes;
- sockets, Unix-domain ones among them;
- links, permission bits, owners, file times and locks;
- terminals and their raw mode, and pseudo-terminals;
- the user and group databases.

`platform/posix` also loads shared objects with the system's own loader,
wherever a C runtime started the program. That is the case on Darwin and
FreeBSD, and on Linux under `--link=libc`.

### Where the library stops

A program that needs something neither of the two covers yet reaches the
operating system itself. The route differs between Linux and the C
library's systems:

| Need | Planned | Route until then |
|---|---|---|
| Changing the working directory | Not offered. The working directory is the whole process's, and beside threads a change would move every relative path at once. | Use a path built from `io.current_directory`, or a call relative to a directory open as `at` in `platform/posix`; `chdir` by its number through `linux.system_call` on Linux, or declared `extern(c)` on Darwin and FreeBSD, where a program must. |
| Extended attributes, access control lists, file flags | not yet planned | On Linux, pass the call's number from `platform/linux/numbers` to `linux.system_call`. On Darwin and FreeBSD, declare the C function as `extern(c)`. |
| Accounts kept outside /etc/passwd and /etc/group on Linux, those of a directory service or of the Name Service Switch (NSS) | `--link=libc` | A static Linux program reads the two files itself. In a program linked with `--link=libc`, `platform/posix` asks the C library, which asks NSS. |

Every Linux system call is reachable through `linux.system_call`:

- `platform/linux/numbers` names each call's number. The module is
  generated from a pinned kernel release.
- `linux.system_call` makes the call with six integer arguments. It
  returns the kernel's result, which on a failure is the errno negated.

Nothing checks those arguments. A pointer goes as `i64(usize(p))`, and
getting a flag or a record right for each architecture is the program's
work. Prefer a typed wrapper where `platform/linux` has one, and prefer
`platform/posix` where it gives the call.

## The core modules

Memory and allocators; lists, maps and sorting; text; the command line and the system's files and processes; time, dates and the network; diagnostics, logging and tests; the data formats; cryptography; bits and numbers; atomics, fibres and hardware.

## core/mem

Memory providers and typed storage: the foundation for allocation, initialized prefixes and caller-owned backing.

| Call | What it does |
|---|---|
| `mem.allocate`, `mem.release` | Take a block from a provider, and give it back through the same provider with the same extent. |
| `mem.allocate_copy`, `mem.release_copy` | Copy lent bytes into a block from a provider, returning the copy as a `[]mut u8` that outlives its source, and give that copy back. |
| `mem.resize` | Give a block a new extent, larger or smaller, in place or by moving it. |
| `mem.storage_over` | Make typed storage over the caller's bytes. |
| `mem.overlaps(a, b)` | Test whether two slices share at least one byte. An empty slice overlaps nothing. |
| `mem.equal_constant_time(a, b)` | Compare every byte when the public lengths agree. Different lengths return false. |
| `mem.copy`, `mem.fill`, `mem.find` | Copy, set and search byte blocks. |
| `mem.load_each`, `mem.store_each` | Read `n` elements of a slice from an index as one `[n]item` array, and write one back. |
| `mem.load_masked`, `mem.store_masked` | Read or write just the lanes selected by an `[n]bool` mask. |
| `mem.reduce_each` | Combine a seed with each lane in order. |
| `mem.vector_bytes` | How many bytes of an array one vector register holds at the level the program is built for. |

Supply storage explicitly, through `allocator` evidence. A provider is a
handle passed by value, named `memory` in every signature, so several
containers share one provider without locking it. Two things live in
other modules: the arena is in `core/arena`, and `core/fault` injects
deterministic failures over any provider.

`resize` keeps the bytes that the two extents share. When a resize is
refused, the block stays as it was. A provider that cannot resize in
place answers with `relocate`, which allocates, copies and frees. A bump
provider of your own needs the arithmetic in `aligned_offset`.

`storage_over` does not establish ownership or prove alias lifetimes.

`allocate_copy` is how a program keeps bytes past their lender when it
was only lent them, such as a line a reader refills or an argument. The
copy borrows nothing. An empty copy asks the provider for nothing, and a
refusal is `out_of_memory` with nothing taken. `allocate_bytes` is
different: its `byte_buffer`'s view is lent from the binding, so it is
for bytes used where they were made.

### Copying and searching byte blocks

Byte blocks are slices, with their lengths checked:

- `copy` puts every byte of a source at the start of a destination. It
  follows the rule of `memmove`, so the two may overlap in either
  direction. When the destination is shorter, it reports `out_of_bounds`
  before it writes anything.
- `fill` sets every byte.
- `find` gives the index of a byte's first occurrence, or the slice's
  length when there is none. So `source[0..<find(source, v)]` is always
  the part before the byte.
- To compare two byte strings, use `cmp.compare`.

On hosted targets `copy`, `fill` and `find` move a `usize` word at a
time. How they do it depends on the target and the direction:

| Where | How the words move |
|---|---|
| x86-64 and arm64 | Copying up and searching load and store words at any address, from the first byte, and move bytes only in the tail. |
| Other hosted targets, and copying down or filling anywhere | Words move only at a multiple of the word. A head before them and a tail after them move a byte at a time. |
| Firmware | Plain byte loops, whose code is smaller. |

Fixed arrays are Landin's vector type ([0590]). Where the level holds an
`[n]item` in one vector register, 16 bytes on x86-64 and arm64 and 32 at
`x86-64-v3` (`vector_bytes`), refine keeps it there and gives its
element-wise arithmetic as vector instructions; `load_each` and
`store_each` move such an array between a slice and a register whole,
after one check that the slice holds all `n` elements. On every other
target they are the loops they mean. `--option=library_kernels=false`
builds them, and every kernel the library writes for the level, such as
`numeric/dense`'s product, from their element-by-element Landin form, with
the same results.

For the last two samples of a four-lane block, pass
`[true, true, false, false]` to `load_masked`. The first two lanes
come from `source[at]` and `source[at + 1]`. The others are zero, even
if the slice ends there. The element type must be `zeroable`. A store
with the same mask leaves the last two positions untouched. Both calls
need only element alignment and report `mem.out_of_bounds` if any
selected index lies outside the slice. The store checks them all before
writing. An all-false mask accesses nothing, even on an empty slice.
When all lanes are active and the whole block lies inside the slice,
both take a single range check and a plain whole-block transfer.

`reduce_each` visits **every** lane, including any zeros from a masked
load. It calls `combine(seed, value[0])`, then combines that result with
`value[1]`, and so on. This preserves intermediate integer checks and
floating-point rounding. The [image and audio example](../compiler/tests/fixtures/runtime/vector-masked/main.ldn)
compares masked tails with scalar loops and shows why the seed goes first.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-mem/main.ldn)

## core/arena

A monotonic allocator over caller-supplied bytes.

| Call | What it does |
|---|---|
| `arena.over` | Fill the caller's `arena.space`, declared `zeroed` beside the backing, and return the handle, an `arena.arena`, `from` it. |
| `arena.over_unchecked` | The same over local backing, with an explicit lifetime opt-out. |
| `arena.release` | Give every allocation back at once. |
| `arena.length` | Count the bytes handed out, padding included. |

With `over_unchecked`, the caller ends every allocation before that
backing ends.

An individual free reclaims nothing. The arena resizes its latest block
in place and moves any other. It allocates no backing of its own.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-arena/main.ldn)

## core/pool

A reclaiming allocator over fixed-size slots and caller-supplied bookkeeping.

`over` fills the caller's `pool.space` and returns the pool's handle. The
pool allocates no backing storage of its own. Keep both payload backing
and metadata alive while allocations exist.

- Its first allocations take slots 0, 1, 2 and on; after a free it
  reuses the most recently freed slot first.
- It rejects malformed frees without reclaiming a slot.
- A zero-byte allocation still occupies one slot.
- A growth and a resize keep the block in its slot, to any extent the
  slot holds, and refuse a larger one, since no slot is larger. So a list
  over a pool grows in place until its slot is full.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-pool/main.ldn)

## core/region

An allocator scope that records allocations through a parent and releases them together.

`over` makes a region's handle over the caller's ledger,
`space(capacity)`, and a copy of the parent's handle:

| Capacity | Ledger |
|---|---|
| zero | grows through the parent; `growing_space` names it |
| positive | a fixed caller ledger |

Individual frees do nothing, and nothing says so at the call. Every
allocation consumes a ledger entry until release, whether or not its
payload is still live. So:

- Code moved from the heap onto a region runs unchanged, but keeps every
  temporary it frees until the region ends. What a `vec.release` frees is
  one, and a list made afresh each round of a loop is another.
- A region over a region reclaims nothing before the outer one is
  released.

For a shorter lifetime inside a region, make a [zone](../core/zone) over
the region's parent instead, and reset it at the end of each round.

A resize of the newest allocation goes to the parent, and its entry
follows the block. A resize of any other block moves it into a new entry,
and the old one is freed at release.

`release` takes the ledger and the same parent and frees payloads in
reverse order. It is refused while the region's handle is still used.
End all payload uses before releasing the region.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-region/main.ldn)

## core/zone

A bump allocator that grows by taking blocks from a parent allocator.

| Call | What it does |
|---|---|
| `zone.over` | Fill the caller's `zone.space`, declared `zeroed`, and return the handle, a `zone.zone(provider)`, `from` it. The handle holds a copy of the parent's handle. Nothing is allocated. |
| `zone.reset` | Give every allocation back at once, through the handle. Every block except the newest goes back to the parent. |
| `zone.release` | Take the space and the same parent and return every block. It is refused while the handle is still used. |

The zone hands out the newest block's bytes in address order. When they
run out, it takes a new block from the parent, twice as large as the
last. A request too large for that block, or a parent that refuses it,
gets a block just large enough. If the parent refuses that too, the
allocation fails with `out_of_memory` and the zone is unchanged.

An individual free reclaims nothing. Only the latest allocation grows
in place or gives back its tail; growing any other moves it.

The newest block is the largest, and `reset` keeps it. So a loop that
resets the zone after each round settles on one block that holds a
whole round.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-zone/main.ldn)

## core/fault

Deterministic allocation-failure injection over any allocator, with cumulative counters.

`over` wraps a copy of a provider's handle in an `injector` over the
caller's `space`. `permit` replaces the budget without resetting
evidence.

The budget counts delegated attempts, including attempts the inner
provider refuses. So wrapping an arena counts both injected failures and
the arena's own.

- Free calls delegate to the parent.
- An allocation, a resize and a growth in place are each an attempt: each
  spends the budget, and once it is spent the injector refuses without
  asking the parent.
- A refused growth, the injector's or the parent's, leaves the block as it
  was, and the container moves it instead. So a container tested through
  an injector takes the in-place path its provider offers.
- `successes` counts the blocks a delegated allocation or resize gave. A
  growth in place gives none and is counted by `growths`.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-fault/main.ldn)

## core/view

Read a slice as a grid with `view.over`. Give it the backing slice, the
index of the first element, and two arrays of the same fixed length.
The shape gives each axis's extent in `usize`. The strides give the
distance in elements for a step along each axis in `isize`. For two rows
of three elements, use base 0, shape `[2, 3]` and strides `[3, 1]`.
To walk the same rows backwards, start at 2 and use `[3, -1]`.

`view.get` checks each coordinate before reading. `view.transpose` swaps
two axes numbered from zero. `view.crop` takes the first coordinates and
the new shape. Both share the original storage. For writable storage use
`view.writable_over`, `view.transpose_writable` and `view.crop_writable`.
Write through the pointer returned by `view.at`. Keep the backing slice
alive. Different coordinates can name the same element, as they do with
a zero stride. Use independent destinations for bulk writes.

To walk elements without rechecking coordinates or multiplying strides
on each step, use `view.rows` and `view.next_row` on a two-dimensional
view (or `view.axis_cursor` along any axis of any rank) to obtain a
`view.cursor`, then advance it with `view.next` (for value elements) or
`view.next_item` (which preserves the cursor's origin for reference-bearing
elements). When a cursor is contiguous (`view.is_contiguous`),
`view.as_slice` returns its remaining elements as a plain slice; when it
steps backwards by one element (`view.is_reversed_contiguous`),
`view.as_reversed_slice` returns them in ascending memory order. Writable
views have the matching `view.writable_rows`, `view.next_writable_row`,
`view.writable_axis_cursor`, `view.put`, `view.next_at`,
`view.is_writable_contiguous` and `view.as_writable_slice`.

Each operation reports `view.invalid` for invalid geometry or indices.
All reachable indices must fit in `isize` and lie inside the slice.
If any extent is zero, the base must still fit in `isize` and may be one
past the end. No address is formed. An empty crop keeps the parent base.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-view/main.ldn)

## core/vec

A growable contiguous list with explicit allocation and rollback on failed growth.

| Call | What it does |
|---|---|
| `vec.new` | Start an empty list; nothing is allocated. |
| `vec.reserve`, `vec.push` | Grow the list, through the provider's handle. |
| `vec.push_copies` | Append many copies of one value, making the room for all of them at once. |
| `vec.get`, `vec.last`, `vec.pop` | Copy an item out; what it refers to is what the list held, not a view of the list. |
| `vec.at` | Lend a writable pointer to an item. |
| `vec.used` | Lend the initialized slice. |

End views before relocation or release. Clearing or releasing a container
never frees the resources that its items refer to. So an item copied out
of a list is no view of it: a pointer read with `vec.last` goes back in
with `vec.push` while nothing else views the list (D1369).

A list of bytes is the growable byte container:

- `append_bytes` copies a slice in after the list's bytes. The slice may
  be the list's own bytes, `vec.used(list)` or a part of it: what is
  appended is what it held when the call began, though the list moved.
- `spare_bytes` lends the spare capacity, which a read fills.
- `extend_bytes` counts what was written there.

They move a word at a time where `mem.copy` moves words. A list's items
move the same way when the list grows into a new block.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-vec/main.ldn)

## core/spill

A list that keeps an inline prefix and spills into allocated storage when it fills.

Queries use a pointer, so they do not copy the inline array.

Popping from spilled storage keeps that allocation. `release` returns the
list to an empty inline representation.

Items need no zero image: the list stores pointers and atom-bearing
records like any other item.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-spill/main.ldn)

## core/map

An insertion-ordered hash map with explicit entry walks. A map holds at
most 2^32 entries. Memory can run out sooner. Reserving more or adding a
new key at the limit fails with `mem.out_of_memory` and leaves the map
unchanged. You can still update an existing key.

| Call | What it does |
|---|---|
| `map.new` | Start an empty map that hashes its keys under a seed. |
| `map.insert` | Add a key and its item, through the provider's handle. |
| `map.get`, `map.at`, `map.contains` | Copy an item, lend a pointer to it, or ask whether a key is there. |
| `map.at_or_insert` | Lend a pointer to a key's item. When the key is absent, first insert it with an item you give. |
| `map.remove` | Remove a key. |
| `map.entries`, `map.next_entry` | Walk the entries in insertion order. |
| `for each in m` | The same walk through `core/iter`'s `iterable`, each entry a copy of its key and item. |
| `map.append_entries` | Append a copy of every entry, in insertion order, to a list, to sort or index. |

Keys are constrained on the `hashable` concept of `core/cmp`, whose table
lists the types `hashable` ships for. An alternative policy uses a
`distinct` wrapper. Floating-point keys need an explicit equality and hashing
policy.

Keep keys and their backing stable while the map stores them, and
restart positions after any mutation.

### Seeds and hashing

A map hashes every key under the seed `map.new` is given, and keeps it
through `release` and `clear`. A seed the key's chooser does not know
keeps keys from being chosen to share one probe chain, where each
insertion and lookup would take time in proportion to the map's size:

- a hosted program keyed by outside data draws its seed with
  `random.hash_seed` from its entropy provider;
- firmware without entropy builds one with `cmp.seed_from` from two words
  of its own: a hardware random number or a unique device ID where it has
  one, and otherwise a constant chosen for the build, which protects the
  map only while the image stays secret;
- a test uses a constant, so that every run probes alike.

The seed changes nothing a lookup finds and not the order of a walk. It
changes which slots the keys take, and so the number of probes. After
removals it also decides whether a new key reuses a removed entry's slot
or rebuilds the table, which `slots`, `removed` and `capacity` report.
A constant seed makes all of this the same on every run.

[Keys chosen against a known seed](../compiler/tests/fixtures/runtime/map-seed-spreads-chosen-keys/main.ldn)
share one probe chain and spread under another seed;
[a hosted map](../compiler/tests/fixtures/runtime/map-seeded-from-entropy/main.ldn)
draws its seed from the system's entropy, and
[a firmware map](../compiler/tests/fixtures/runtime/map-firmware-seed/main.ldn)
is given two words.

### Counting and ranking entries

Counting each key takes one call per key: `map.at_or_insert(counts, memory,
key, 0)` lends the key's count, first inserting the key with 0 when it is
absent, and `slot.val += 1` counts it. The pointer borrows the map until
its last use, as `map.at`'s does.

The only order a map has is insertion order. To rank its entries,
`map.append_entries` appends them to a `vec.list(map.entry(key, item))`,
and `vec.used` lends them as a slice for `sort.sort_by`. The comparison
may ignore its context:

```text
more_often: (by: u8, left: map.entry(u64, u32),
             right: map.entry(u64, u32)) -> (yes: bool) =
    _ = by
    yes = left.item > right.item
end more_often

    try map.append_entries(counts, memory, ranked)
    sort.sort_by(vec.used(ranked), u8(0), more_often)
```

A program may instead give its entry type an order of its own,
`map.entry(u64, u32) is cmp.ordered (less: before)`, and call `sort.sort`.
[This program](../compiler/tests/fixtures/runtime/core-map-at-or-insert/main.ldn)
counts keys and ranks them.

### Walking a map and its counts

There are two ways to walk a map. One starts at `map.entries()` and
asks `map.at_end` before each `map.next_entry`, which never fails;
the executable example below walks this way. The other is a `for` loop
over the map,
[as this program does](../compiler/tests/fixtures/runtime/for-over-map-and-tree/main.ldn). The
[derived container program](../examples/derived_containers/workload/workload.ldn)
also walks after removing keys.

Three counts describe the table:

| Call | What it counts |
|---|---|
| `capacity` | How many entries fit before the next new key rebuilds the table. Removed entries count against the capacity until a rebuild. |
| `slots` | The table's size. |
| `removed` | The dead entries, which hold their slots until a rebuild. |

The representation is the module's own. Hashes are spread before they
choose a slot, so keys that share a stride do not share a probe chain.

A complete map workload can exceed the Cortex-M0 test profile of 32 KiB
flash. The
[Cortex-M0 example](../compiler/tests/fixtures/runtime/library-shared-map/main.ldn)
therefore checks only the empty-map surface. It does not show that a
populated map fits that profile.

[Executable example](../compiler/tests/fixtures/runtime/library-builtin-keys/main.ldn)

The program keeps three maps over one arena, keyed by `i32`, `[]u8` and
`utf8`. It inserts keys, replaces one key's item and reads each item
back. It finds a `[]u8` key through equal bytes at another address. It
walks the `utf8` map's entries in insertion order until
`map.at_end`, and it releases every map.

## core/tree

An append-only store of named leaves and branches addressed by node identifiers.

- A branch names a contiguous range of previously published nodes.
- Leaf totals are precomputed, so queries use constant stack and time.
- Shared children count once for each incoming path.
- Names borrow their UTF-8 backing; releasing the tree frees node
  storage, not names.
- `for id in t` walks every node's identifier in the order the nodes were
  added, so each branch comes after its children.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-tree/main.ldn)

## core/cmp

Equality, hashing and ordering evidence, apart from the containers and algorithms that consume it.

The three concepts ship for these types:

| Type | `equatable` | `hashable` | `ordered` |
|---|---|---|---|
| the ten integer scalars | yes | yes | yes |
| `bool` | yes | yes | no |
| `[]u8` | yes | yes | yes, by `compare` |
| `utf8`, from `core/text` | yes | yes | yes |
| `time.duration` and `time.instant`, from `core/time` | yes | yes | yes, by their counts |
| `net.address`, from `core/net` | yes, as `same_address`, zone included | yes | no |
| `f32` and `f64` | no | no | yes, by IEEE 754's totalOrder |

Every hash is keyed by a `cmp.hash_seed`, made by `cmp.seed_from` from
two `u64` words:

| Call | What it does |
|---|---|
| `cmp.seed_from` | Make a seed from two words, SipHash's k0 and k1. |
| `cmp.hash_bytes` | SipHash-1-3 of a byte slice under a seed. |
| `cmp.hash_word` | The same of a `u64`'s eight bytes, least significant first. |

The shipped hashes are these two. An integer hashes as `hash_word` of its
bits widened to 64, a `bool` as the word 0 or 1, and `[]u8`, `utf8` and
`net.address` as `hash_bytes` of the bytes their equality compares. They
give the same result for a seed on every target, Cortex-M0 included.
Whoever does not know the seed cannot tell which keys will collide. A key
type of your own builds its hash from these with the seed it is given.
SipHash is a keyed hash, not a cryptographic digest.

`compare` orders two byte strings as `less`, `equal` or `greater`. The
first differing byte decides, and a proper prefix comes first. This is
C's `memcmp` with the lengths taken into account, and it is the order
`ls` gives names in the C locale. The `ordered` evidence of `[]u8` is the
`less` of this order.

The `ordered` evidence of `f32` and `f64` is IEEE 754's totalOrder:
negative numbers from negative infinity up, then -0.0, +0.0 and the
positive numbers up to infinity. It agrees with `<` on every pair of
numbers except the two zeros, so `sort.sort` sorts floats as it sorts
integers. A NaN sorts to an end by its sign: the negative ones before
negative infinity, larger payload first, and the positive ones after
infinity, larger payload last. Floats have no `equatable` or `hashable`
evidence.

There is one register and no override. To read a shipped type another
way, put it in a `distinct` wrapper that has its own evidence. A
`hashable` key declares its `equatable` conformance as well.

The compiler does not prove the laws:

- equality must be an equivalence;
- equal keys must hash alike under one seed;
- `less` must be a strict weak ordering.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-cmp/main.ldn)

## core/iter

The concept a `for` loop walks a value through.

`for x in s` over a struct or an `any C` uses `s`'s conformance to
`iter.iterable`. A concept named `iterable` declared anywhere else is not
used. A conformance names a
cursor type and an item type and supplies `first`, `at_end`, `item` and
`next`, each given a read-only pointer to the loop's own copy of the
source; `item` hands out a value of its own, never a view of the source.
`core/map` and `core/tree` conform.

[Executable example](../compiler/tests/fixtures/runtime/for-over-map-and-tree/main.ldn)

## core/sort

Allocation-free in-place introsort and selection sort using ordering evidence, and introsort by a comparison given a context. Firmware sorts by heapsort instead, which is smaller; both take O(n log n) comparisons at worst.

| Call | What it does |
|---|---|
| `sort.sort` | Introsort by the items' `ordered` evidence. |
| `sort.sort_selection` | Selection sort by the same evidence. |
| `sort.sort_by` | Introsort by a comparison you pass, with a context. |

None of the three allocates, and none promises stability.

Items are constrained on the `ordered` concept of `core/cmp`, whose table
lists the types `ordered` ships for. Custom `ordered` evidence must obey a
strict weak ordering.

`sort_by` takes the order as a comparison, `less(by, left, right)`. On
every call it passes the comparison the context `by` that the caller
gave, unchanged. Records that refer into shared storage, such as offsets
into one pool of names, are therefore ordered by what they refer to. The
context may also be a pointer that the comparison counts through. The
comparison must be a strict weak ordering while it runs.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-sort/main.ldn)

## core/text

Byte cursors, validated UTF-8 views, positions and searches inside them, trimming and taking text apart, a scalar encoder, two text builders, formatting and parsing numbers.

| Call | What it does |
|---|---|
| `text.from_bytes`, `text.valid` | Check that bytes are UTF-8, as a view or as a yes or no. |
| `text.start`, `text.step`, `text.utf8_at_end`, `text.scalar_length` | Walk text a scalar at a time, keeping each scalar's byte position. |
| `text.find`, `text.find_scalar` and their `_from` forms | Find where text or a scalar first occurs. |
| `text.find_last`, `text.find_last_scalar` | Find where text or a scalar last occurs. |
| `text.starts_with`, `text.ends_with`, `text.occurrences` | Test a prefix or a suffix, and count how many times text occurs. |
| `text.trim` and its kin | Take White_Space, or a scalar you name, off either end. |
| `text.split`, `text.split_scalar`, `text.fields`, `text.lines` | Walk the parts between separators, the fields between spaces, or the lines, in a `for` loop. |
| `text.find_byte`, `text.find_bytes` and their kin | Search bytes that need not be text. |
| `text.equal`, `text.equal_bytes` | Say whether two texts, or two byte strings that need not be text, are the same bytes. |
| `text.ascii_folded` | Map one byte from A through Z to its lowercase form and leave every other byte unchanged. |
| `text.equal_ascii_caseless` and its kin | Compare with only A to Z folded, for an image that cannot carry `strings/unicode`. |
| `text.encode` | Write a scalar's UTF-8 bytes into your buffer. |
| `text.utf8_over`, `text.utf8_growing` | Make a builder that only ever holds UTF-8, over your buffer or growing from an allocator. |
| `text.over`, `text.growing` | Make a builder over your buffer, or one that grows from an allocator. |
| `text.append_text`, `text.append_u32` and the rest | Append a piece to a builder. |
| `text.append_joined`, `text.append_replaced`, `text.append_repeated` | Append parts with a separator between them, a text with each occurrence replaced, or a text repeated. |
| `text.append_quoted` | Append a text as a Landin literal spells it, escapes and quotes included. |
| `text.format` | Append a template with each `{}` filled in. |
| `text.format_onto` | Format a template through a buffer, handing the text to an `outlet` as the buffer fills. |
| `text.parse_u32` and the rest, `text.parse_radix_u32` and its kin, `text.parse_bool` | Read a number in decimal or another radix, or a `bool`, from bytes. |
| `text.os_string_over`, `text.from_os_string` | Make an OS string, and check that one is UTF-8. |

### Views and cursors

Cursors advance by bytes. Views borrow their input.

Three things check that bytes are UTF-8:

- `from_bytes` validates the bytes and reports `invalid_text` when they
  are not UTF-8.
- `valid` answers the same question without a view.
- The `utf8(bytes)` conversion validates too, but it traps on malformed
  input.

A `text.position` indexes `utf8` by byte offset, while a `usize` index
into `utf8` counts scalars. So do not index with `offset(position)`.
`text.from_offset` makes a position at any offset you give it and checks
nothing. The positions below are always on a scalar's start.

UTF-8 equality, hashing and ordering use the encoded bytes. `core/text`
never normalizes and never collates by locale; a program that needs two
spellings of one text to compare equal normalizes them first with
[strings/unicode](../strings/unicode).

### Positions and searches in text

The byte cursors step one byte over `[]u8`. Over `utf8`, positions step a
whole scalar, so each position is where a scalar starts, or the end:

| Call | What it does |
|---|---|
| `start(source)` | The first scalar's position, offset zero. |
| `utf8_at_end(source, at)` | Whether `at` is at the end. |
| `scalar_length(source, at)` | How many bytes, one to four, the scalar at `at` takes. |
| `step(source, at)` | The position after the scalar at `at`. |
| `find(source, sought)` | Where `sought` first begins, or `mem.not_found`. |
| `find_from(source, sought, at)` | The same, searching from `at`. |
| `find_scalar(source, scalar)`, `find_scalar_from` | Where a scalar first is, or `mem.not_found`. |
| `find_last(source, sought)`, `find_last_scalar` | Where `sought` or a scalar last begins, or `mem.not_found`. |
| `starts_with(source, prefix)`, `ends_with(source, suffix)` | Whether `source` begins or ends with the other text. |
| `occurrences(source, sought)` | How many times `sought` occurs, counted from the left without overlapping. |

Read the scalar at a position as `source[at]`. Walk the text by stepping
until `utf8_at_end`. This function walks a key that way, and checks each scalar
and where it begins:

```landin
--  The key's scalars and where each begins, read by stepping.
key_steps: (key: utf8) -> (yes: bool) =
    scalars: [5]u32 = ['n', 'a', '\u{ef}', 'v', 'e']
    offsets: [5]usize = [0, 1, 2, 4, 5]
    widths: [5]usize = [1, 1, 2, 1, 1]
    yes = false
    mut at := text.start(key)
    mut index: usize = 0
    while not text.utf8_at_end(key, at) do
        return when index >= 5 or key[at] <> scalars[index]
          or text.offset(at) <> offsets[index]
          or text.scalar_length(key, at) <> widths[index]
        at = text.step(key, at)
        inc index
    end while
    yes = index == 5 and text.offset(at) == lenof key
end key_steps
```

`step` and `scalar_length` read the scalar at the position, so they trap where
`source[at]` traps: at the end and inside a scalar. A search from a
position inside a scalar traps too.

### Matches as ranges of the source

A match begins and ends where scalars do. The text before the match, the
match and the text after it are therefore each a range of the source:
`utf8` with the source's origin, and nothing copied. This function splits
a record at its first `=`:

```landin
--  The key before the first `=` and the value after it.
split: (record: utf8) -> (result: entry from record) ! mem.not_found =
    equals := try text.find_scalar(record, '=')
    value_at: usize = text.offset(text.step(record, equals))
    result = (key: record[0..<text.offset(equals)],
              value: record[value_at..<lenof record])
end split
```

[The splitter](../compiler/tests/fixtures/runtime/core-text-utf8-split/main.ldn)
goes on to take each field between arrows with `find_from`.

Four more facts about searches:

- Empty sought text is found where the search begins, as `contains` finds
  it, and `find_last` finds it at the end.
- A surrogate is in no text, so `find_scalar` reports `mem.not_found` for one.
- `occurrences` counts as Go's `strings.Count` does: "aaaa" holds "aa"
  twice, and the empty text occurs once more than the source has scalars.
- The forward searches are the Two-Way search that `contains` uses. It is
  linear in the two lengths and allocates nothing: a 32-byte set of the
  sought bytes on the stack lets it step past a start where no match can
  begin. `find_last` compares each candidate from the right, which a
  periodic sought text makes slower.

### Trimming and taking text apart

`trim(source)` gives `source` without the White_Space at either end;
`trim_start` and `trim_end` take it off one end. `trim_scalar(source,
scalar)` and its `_start` and `_end` forms take off a scalar you name
instead, so trimming `'/'` from "//a/b//" gives "a/b". Each gives a view
of `source`, with nothing copied.

White_Space is Unicode's property: 25 scalars, U+00A0 no-break space and
U+3000 ideographic space among them. `core/text` holds the list without a
table, and a check holds it to the Unicode Character Database.

Four walks give a text's parts to a `for` loop:

| Walk | Gives |
|---|---|
| `split(source, separator)` | the parts between the occurrences of `separator`, found as `find_from` finds them: "a,b,,c" gives "a", "b", "" and "c" |
| `split_scalar(source, scalar)` | the parts between a scalar |
| `fields(source)` | the runs between runs of White_Space: " a  b\t" gives "a" and "b" |
| `lines(source)` | the lines, each without its line feed or a carriage return before it |

Each item is a `text.span`: two positions, as `regex.span` and
`unicode.segment` are. `text.part(source, piece)` is its text:

```landin
--  Whether every field of a record such as "a, b, c" holds something
--  once the spaces around it are trimmed.
filled: (record: utf8) -> (yes: bool) =
    yes = true
    for piece in text.split(record, ",") do
        field: utf8 = text.trim(text.part(record, piece))
        if lenof field == 0 then
            yes = false
            return
        end if
    end for
end filled
```

[The parts](../compiler/tests/fixtures/runtime/core-text-parts/main.ldn)
walks each kind at its edges.

The edges:

- A separator at either end gives an empty part there, and an empty
  `source` is one empty part.
- An empty `separator` gives each scalar as a part, and an empty source
  then has none.
- `fields` gives no part for text that is empty or only White_Space.
- `lines` begins no line after a final line feed, so "a\nb\n" is two
  lines, and an empty text has none. It keeps a carriage return anywhere
  but before a line feed.

### Bytes that are not text

`find_byte(source, value)` and `find_bytes(source, sought)` search a
`[]u8`, which need not be UTF-8, as C's `memchr` and `memmem` do. Each has
a `_from` form, and `find_last_byte` and `find_last_bytes` search from the
end. A position over bytes is a byte offset, so every offset is a
position. `equal_bytes(left, right)` says whether two `[]u8` are the same
bytes, as `equal` does for text.

Bytes read from a file or standard input are text once `from_bytes` has
checked them: `input := try text.from_bytes(text.used(whole))` lends them
as `utf8`, copying nothing, and every call for text then takes `input`.
[Correcting a misspelling](../examples.md#correcting-a-misspelling) reads
its input this way.

### Comparing without case over ASCII

`equal_ascii_caseless`, `starts_with_ascii_caseless` and
`ends_with_ascii_caseless` fold A to Z to a to z and nothing else, so
"Content-Type" begins with "content-" but "Straße" does not equal
"STRASSE". They are for an image that cannot carry `strings/unicode`'s case
tables, and for protocols whose names are ASCII. Compare text a person
wrote with `unicode.equal_caseless`.

### Encoding a scalar

`encode(scalar, into)` writes the scalar's UTF-8 bytes at the front of
`into` and returns how many it wrote, one to four. To write at an offset,
pass what follows the offset, `buffer[at..<lenof buffer]`.

`encode` refuses in two cases, and either refusal writes nothing:

- A surrogate, U+D800 to U+DFFF, or a value above U+10FFFF is
  `invalid_scalar`. This refusal comes first, whatever the room.
- A scalar that does not fit is `mem.out_of_memory`.

### OS strings

An OS string, `os_string`, is a path, a process argument or a
directory entry's name, in the representation its system gives and
takes. On Linux, Darwin and FreeBSD that representation is bytes, which
need not be UTF-8. An OS string is never converted on the way through,
so an argument passed on as a path reaches the system as it was given.

| Call | What it does |
|---|---|
| `from_os_string` | The checked conversion to `utf8`, reporting `invalid_text` as `from_bytes` does. |
| `os_string_bytes` | Lend its bytes. |
| `os_string_equal` | Compare it with a literal. |
| `os_string_over` | Make one over the caller's bytes: `text.os_string_over("input.txt")` for a literal path. |

An OS string lends what it was made from. The NUL a C call needs is
never the caller's: `platform/posix` adds it beneath the provider, and
refuses a path that holds one.

### The builder

A `builder` writes text into bytes a piece at a time. It is a value the
caller passes `inout`.

| Call | What it does |
|---|---|
| `over` | Make a builder over the caller's buffer, which never grows. |
| `growing` | Make a builder that takes its storage from an erased allocator, `text.growing(any(addr heap))`. It doubles what it holds, and `release` gives the storage back. |
| `used` | Lend what the builder holds, until the builder next changes. |
| `length` | The offset the next piece begins at. |
| `clear`, `truncate` | Empty the builder, or cut it back. |
| `spare_bytes`, `extend_bytes` | Lend the room past what the builder holds, making room as an append does, for a read to fill; then count what was written there as appended. |

An append, and `format`, may be given the builder's own bytes,
`text.used(line)` or a part of it. What is written is what they held when
the call began, though the builder grew and moved while it wrote. The
view is still not to be used after the call.

Each append writes its whole piece, or reports `mem.out_of_memory` and leaves the
builder as it was:

| Append | Writes |
|---|---|
| `append` | bytes as they are |
| `append_byte` | one byte |
| `append_text` | a `utf8` |
| `append_scalar` | a scalar's UTF-8 bytes, as `encode` writes them, or `invalid_scalar` |
| `append_os_string` | an OS string's bytes |
| `append_u32`, `append_u64`, `append_usize` | decimal |
| `append_u8`, `append_u16` | decimal |
| `append_i8`, `append_i16`, `append_i32`, `append_i64`, `append_isize` | decimal, with a `-` before a negative value |
| `append_hex_u32`, `append_hex_u64`, `append_hex_usize` | lower-case hexadecimal with no `0x` |

Each append takes exactly its own type, and nothing widens at the call:
passing a `u8` to `append_u32` is refused, and `append_u8` takes it.

### Appending text made of other texts

Four appends write a text made of others, each whole or not at all:

| Append | Writes |
|---|---|
| `append_joined(into, parts, separator)` | each of the `[]utf8` `parts` with `separator` between each two |
| `append_replaced(into, source, sought, replacement)` | `source` with each occurrence of `sought`, as `occurrences` counts them, replaced |
| `append_repeated(into, source, times)` | `source` `times` times over |
| `append_quoted(into, source)` | `source` between double quotes as a Landin literal spells it |

`append_quoted` writes `\n`, `\r`, `\t`, `\e`, `\\` and `\"` for those
scalars. It writes `\u{...}` for any other control, and for each scalar
that is not seen but changes how the text around it reads: the
bidirectional controls, U+2028, U+2029 and the byte order mark. It writes
every other scalar as itself. What it writes reads back as the text, so a
program can print a value a person must see exactly, as Go's
`strconv.Quote` and Rust's `{:?}` do.

Width and padding apply to whatever was written since an earlier
`length`:

- `align_right` puts a fill byte before the piece until the piece is as
  wide as the field.
- `align_left` puts the fill byte after the piece.

The fill goes before a sign too, so a zero fill suits an unsigned value.

To right-align a number in a column, note where it starts, append it and
align what was appended. The fill is a byte, so a space is `u8(' ')`:

```landin
--- Append `value` to `line` in decimal, right-aligned in a field `width`
--- bytes wide.
append_right: (inout line: text.builder, value: u64, width: usize)
              -> none ! mem.out_of_memory =
    start: usize = text.length(line)
    try text.append_u64(line, value)
    try text.align_right(line, start, width, u8(' '))
end append_right
```

A builder over `mut buffer: [64]u8 = zeroed` is `text.over(buffer)`, and
`io.put(out, text.used(line))` prints what the builder holds.

### The UTF-8 builder

A `builder` holds bytes, which need not be UTF-8, because `append` takes
any bytes. A `utf8_builder` holds only UTF-8, because it takes only text,
scalars and numbers. `utf8_over(buffer)` makes one over your buffer, and
`utf8_growing(memory)` one that grows from an allocator until
`utf8_release` gives its storage back.

| Call | What it does |
|---|---|
| `utf8_append_text`, `utf8_append_scalar` | Append text or a scalar. |
| `utf8_append_u32` and the other number appends | Append a number, as the builder's call without `utf8_` does. |
| `utf8_used` | Lend the text written as one `utf8`, until it next changes; nothing is scanned. |
| `utf8_bytes` | Lend the same as bytes. |
| `utf8_length`, `utf8_capacity`, `utf8_clear` | As the builder's. |
| `utf8_truncate` | Cut back to a length, never inside a scalar. |

Each append writes its whole piece, or reports `mem.out_of_memory` and leaves the
builder as it was. A cut inside a scalar keeps only the scalars before
the cut. A `utf8_builder` has no byte append, no alignment and no
`format` into it, since each of those can write any bytes.

### Formatting

`format` appends a template to a builder. Each placeholder is replaced by
the next of an array of `any formattable` values, and `{{` and `}}` are
written as braces.

The values are an array literal written at the call, which lends the
array as a slice:
`text.format(line, "{} {}\n", [any(addr count), any(addr name)])`.

A placeholder is `{}`, or `{:` and a specification as Rust spells it:
`[[fill]align][+][#][0][width][.precision][kind]`, every part optional.

| Part | Means |
|---|---|
| `8`, the width | At least eight scalars: a number goes to the right, anything else to the left |
| `<`, `>`, `^` | Left, right or centred in the width; a scalar before it is the fill, `{:*^8}` |
| `+` | A `+` before a number that is not negative |
| `#` | `0x`, `0o` or `0b` before a number in that radix |
| `0` | Zeros between a number's sign or prefix and its digits, `-0042` |
| `.3`, the precision | A float to three places after the point; text to three scalars |
| `x`, `X`, `o`, `b` | An integer in hexadecimal, upper-case hexadecimal, octal or binary; a negative one as its two's complement at its width, `-1i8` as `ff` |
| `e`, `E` | A float with one digit before the point and an exponent, `6.02e23` |

A part a value does not read changes nothing: `{:.2}` of an integer is
the integer. There are no positional or named arguments, and no width or
precision taken from an argument.

`formattable` has one entry, `append`, which writes a value into a
builder through a pointer to the value. The library supplies it for
these types, and a program declares it for a type of its own:

- the ten integer types, in decimal unless the placeholder names a radix;
- `f32` and `f64`, as `append_f64` writes them unless it names a precision
  or `e`;
- `bool`, as `true` or `false`;
- `utf8`, `[]u8` and OS strings.

The template applies the width, fill and alignment to whatever a
conformance wrote, so a type of the program's own is padded without
reading anything. One that wants the precision or the radix reads the
placeholder with `text.placeholder(into)`, a `text.format_spec`, whose
`kind` is the letter or zero. Outside a format, and inside a nested
format's own placeholders, it is `text.plain`.

Nothing runs at compile time, so the template is checked against the
values when `format` runs:

- A different number of placeholders, a specification that does not
  parse, or a brace that is neither part of a placeholder nor doubled, is
  `invalid_format`, and nothing is written.
- A builder that fills partway is put back before `mem.out_of_memory` is reported.

### Floating-point values

A float has three forms, each also a typed call:

| Call | Placeholder | Writes |
|---|---|---|
| `append_f64(line, value)` | `{}` | The shortest text that reads back as the same value, as a Landin literal is written: `1.0`, `0.1`, `123.456`, and below 0.0001 or from 10^16 up `1.0e16`, `2.5e-7` |
| `append_f64_fixed(line, value, 3)` | `{:.3}` | Three places after the point, the exact value rounded once with ties to even, as C's `printf("%.3f")` writes it: `3.142`, and `-0.000` for a small negative |
| `append_f64_exponent(line, value, 3)` | `{:.3e}` | One digit before the point and three after, then the exponent, rounded as `fixed` is: `6.022e23` |

`{:e}` is the shortest digits in the exponent form, `1.0e0`. The
infinities are `inf` and `-inf`, and a NaN is `NaN`. Each has an `f32`
call, `append_f32` and the rest, which writes the `f32`'s own shortest
text, `0.1` for the `f32` nearest a tenth.

`format_onto` formats text that may be longer than its buffer. It formats
through a buffer of the caller's, and hands the text to an `outlet` each
time the buffer fills and once at the end. `io.write_format` is
`format_onto` over a file. An `outlet` has one entry, `take`, which takes
the bytes whole or reports `mem.out_of_memory`.

How a value passes through the buffer:

- A value that fits the buffer is formatted and padded whole in it, so a
  conformance's `length` and alignments see its own piece.
- A library value longer than the whole buffer is handed on in pieces as
  it is written; a width can then pad it only after it.
- The buffer must still hold the largest piece a value asks room for at
  once. Twenty bytes hold every integer the library formats, and a float
  writes its digits a run at a time. A conformance of the program's own
  that asks for more than the buffer has fails with `mem.out_of_memory`.

A conformance of the program's own may be writing a value longer than the
whole buffer, a row with a long name in it. Its offsets still hold:

- `length` counts the bytes already handed on, so an offset taken before
  a piece was handed on names the same byte after.
- `align_left` fills after its piece wherever the piece began.
- `align_right` needs the whole piece still in the buffer, and room there
  for the fill. When some of the piece has been handed on, nothing can go
  before it, and the call fails with `mem.out_of_memory`. Through
  `io.write_format` that is `io_failed`, after the text before it was
  written. A column that must hold a long value right-aligned is built in
  a builder of the program's own that is long enough, and written whole.
- `truncate` cuts what the buffer still holds. What was handed on stays
  written.

No locale is consulted anywhere. The same values give the same bytes
everywhere, on Cortex-M0 as on a hosted system.

### Parsing numbers

Parsing is the mirror of the appends. It reads a byte slice, which need
not be UTF-8:

| Parse | Reads |
|---|---|
| `parse_u8` to `parse_u64`, `parse_usize` | nonempty ASCII digits |
| `parse_i8` to `parse_i64`, `parse_isize` | an optional `-` before them, never a `+`, since no append writes one |
| `parse_hex_u32`, `parse_hex_u64`, `parse_hex_usize` | hexadecimal digits of either case, with no `0x` |
| `parse_radix_u8` to `parse_radix_u64`, `parse_radix_usize`, `parse_radix_i8` to `parse_radix_isize`, each `(source, radix)` | digits in a radix from 2 to 36, with `a` to `z` in either case for ten and up; before them the `-` of a signed value, then an optional prefix in either case, `0x` in radix 16, `0o` in 8 or `0b` in 2; no other radix has a prefix, so "0b1" in radix 16 is 0xb1 |
| `parse_bool` | `true` or `false`, exactly, or `invalid_bool` |
| `parse_f64`, `parse_f32` | an optional `-`, digits with an optional point and a digit beside it, `2.` and `.25` too, and an optional exponent, `e` or `E` with an optional sign; or `inf`, `infinity` or `nan` in any case |
| `to_u32` | `parse_u32` over a `utf8` view |

A parse fails in two ways. The scan goes from the left and reports
whichever it meets first:

- Any input other than what the table allows, a space included, is
  `invalid_number`. So is every input to a radix parse whose radix is
  outside 2 to 36.
- A value outside the type, above its maximum or below a signed minimum,
  is `number_overflow`. A float's is a finite decimal whose nearest float
  is beyond the greatest; one too small for the least subnormal is zero.

A float is read with any number of digits and rounded once to the
nearest float of its width, ties to even; an `f32` is never rounded
through an `f64`.

`usize` and `isize` are the target's, 32 bits on Cortex-M.

The builder's appends are the library's one decimal writer, and these
parses are its one parser: `core/net` reads the numbers of its addresses
through them.

[Executable example](../compiler/tests/fixtures/runtime/library-text-columns/main.ldn)

The program prints a price list: each item's name aligned left, its
count right-aligned under its heading, and its price, an `f64`, with two
decimals.

## core/text/html

Use `n := try html.escape(source, buffer)` for HTML text and double-quoted
attributes. The call writes `&amp;`, `&lt;`, `&gt;` and `&quot;` for `&`, `<`,
`>` and `"`. It copies every other byte unchanged. Supply a separate
buffer and use `buffer[0..<n]`. On `mem.out_of_memory`, discard the
partial output.

[Executable example](../compiler/tests/fixtures/runtime/core-text-html/main.ldn)

## core/text/locations

To look up many offsets in the same file, import `core/text/locations`.
Call `count := try locations.index_lines(source, starts)` once. The bytes
can include malformed UTF-8. Supply one mutable `usize` slot for the start
of the file and one after each LF, CR LF or lone CR. A short buffer gives
`locations.exhausted`. Discard its partial contents.

Keep the bytes and the filled slots unchanged. Call
`place := try locations.locate(source, starts[0..<count], offset)` for
each zero-based offset. Both bytes of CR LF belong to the preceding
line. For example, in `"a\r\n"`, offset 2 is line 1, column 3, and
offset 3 is line 2, column 1. Both coordinates count from one and the
column counts bytes. The view `source[place.first..<place.limit]` leaves
out the line ending. An offset beyond EOF gives `locations.outside`.

[Executable example](../compiler/tests/fixtures/runtime/core-text-locations/main.ldn)

The example checks every byte offset through EOF in three inputs,
including invalid UTF-8 and consecutive line endings. It also tests
what happens when the workspace is too small.

## core/text/paths

Import `core/text/paths` and call `n := try paths.join(base, child, buffer)`.
The result occupies `buffer[0..<n]`. Give the call a separate buffer large
enough for the longest intermediate path. On `mem.out_of_memory`, discard
the partial result.

For example, joining `app/cmd` and `../lib` gives `app/lib`. A leading
slash on the child leaves the base in place. The join skips empty and
`.` segments and cancels `..` against a preceding name. It preserves
leading parents on a relative path, stops at the root on an absolute
path and writes `.` for an empty result. It never follows links.

To keep the spelling, call `n := try paths.child(base, name, buffer)`.
It inserts a slash unless the base ends in one and copies the name as
given. For example, `a/` and `../b` give `a/../b`. This preserves the
route through a symbolic link. Use a separate buffer as for `join`.

`paths.parent(path)` returns the part before the last slash, `/` for a
name directly under the root and `.` for a bare name. A final slash ends
an empty name, so the parent of `a/b/` is `a/b`. For display,
`paths.trimmed(path)` removes trailing slashes and then leading `./`
pairs. It leaves `/` and `.` intact. Neither operation needs a buffer.

[Executable example](../compiler/tests/fixtures/runtime/core-text-join-path/main.ldn)

The example checks relative and absolute paths, spelling, directory
parts, exact fits and short buffers.

## core/text/scanning

Use `scanning.width(source, offset)` on untrusted bytes. A zero result
means the offset is out of range or no UTF-8 scalar starts there. A
scanner can report the byte, advance one and keep looking for delimiters.

To give equal byte strings the same id, lend `scanning.table` a slice of
`scanning.entry` slots, byte storage and a zeroed index of at least two
words. Each new spelling consumes one slot and its own length in bytes.
The index needs one count word and one word per bucket. Use roughly as
many buckets as distinct spellings to keep chains short.

`scanning.intern` copies each new spelling and numbers it from one in
arrival order. If it reports `scanning.full`, earlier ids still work.
Release borrowed spellings before moving storage. Copy the populated
slots and bytes to larger buffers and call `scanning.reindex` with the
old count to rebuild the index. Read ids from one through
`scanning.count` with `scanning.spelling` to reproduce insertion order.

Use `scanning.alignment_distance(left, right, rows)` to compare two
spellings by byte. Inserting, deleting or replacing one byte costs one
edit, as does swapping adjacent bytes. Optimal string alignment allows
each substring to be edited only once. For example, changing `ca` to
`abc` costs three edits because you cannot swap the two letters and
then insert a letter between them. Supply three rows in a single
`[]mut usize` slice, each one word longer than `right` in bytes.
Short storage reports `scanning.full`.

[Executable example](../compiler/tests/fixtures/runtime/core-text-scanning/main.ldn)

The example forces two spellings into one bucket, fills the byte
storage and recovers both ids after rebuilding a larger index.

## core/args

A program's command line read against a table the program declares, as
Rust's `clap`, Go's `flag` and Swift's argument parser read one: short and
long options, `--name=value` and `--name value`, clustered short flags,
`--` ending the options, counted flags, values read as numbers or text or
kept as the host string a path wants, required arguments and defaults,
arguments that must appear together or apart, positional arguments with
one trailing list, and commands that nest. It
writes the usage line and the help, and says of a refused argument which
it was and what was expected.

| Call | What it does |
|---|---|
| `args.flag`, `args.counted`, `args.option`, `args.positional` | Make a row of a table: a flag given at most once, one given any number of times, an option that takes a value, a positional argument. |
| `args.required`, `args.optional`, `args.repeated`, `args.typed`, `args.with_default` | Change a row: whether it must be given, whether it may be given again, what its value reads as, its value when it is not given. |
| `args.requires`, `args.conflicts` | Name the rows that must also be given or must be absent when this row is given. |
| `args.as_host_string`, `args.as_text`, `args.as_unsigned`, `args.as_signed`, `args.as_float` | What a value reads as, for `typed`. |
| `args.command_of`, `args.with_commands` | Make the program, or a command, from its name, a line about it and its table, and give it commands. |
| `args.new`, `args.parse`, `args.parse_process`, `args.release` | Parse a list of words, or the process's arguments, into a record `new` makes, and give its storage back. |
| `args.count`, `args.get`, `args.get_at`, `args.value_of`, `args.text_of`, `args.chosen` | Read what was found: how many times an argument was given, its value, its value each time, the command chosen at each depth. |
| `args.reply` | Answer a refusal as a hosted program does: help on standard output, or the refusal and the usage line on standard error, and the status to exit with. |
| `args.explain`, `args.usage`, `args.usage_for`, `args.help`, `args.help_for`, `args.problem` | Write a refusal, the usage line or the help into a builder, and give the failure a parse ended with. |

### Declaring a table

There is no compile-time execution, so a table is an array of rows the
program makes when it runs, and the program names each argument by its
long name or a positional argument's name when it reads it back:

```text
table: [3]args.argument = [
    args.counted('v', "verbose", "say more"),
    args.with_default(args.typed(args.option('n', "lines", "N",
                                             "how many lines"),
                                 args.as_unsigned), "10"),
    args.positional("FILE", "the file to read")
]
program := args.command_of("head", "Print a file's first lines.",
                           table[0..<3])
mut parsed := args.new()
defer args.release(parsed, memory)
args.parse_process(memory, host, program, parsed) else begin
    code = args.reply(memory, host, parsed)
    return
end
lines := args.value_of(parsed, "lines")
```

`lines.unsigned` is then 10 or the number given, and `--lines=x` was
refused as `option --lines expects an unsigned number, given "x"`.

- An option's value is always the next word, even one that begins with
  `-`, as `-n -5` gives `-5`. A positional argument that begins with `-`
  follows `--`; a `-` alone is positional.
- A flag or an option that is not `repeated` or `counted` given twice is
  refused. `get` gives the last value, `get_at` each.
- `args.requires(row, ["name"])` says that giving `row` also requires
  `name`. To require two flags together, put a requirement on both rows.
  `args.conflicts(row, ["name"])` refuses the pair whichever comes first.
  Use long names without dashes or positional names from the same
  command. Only arguments the user gives count. Both refusals name the
  two arguments.
- `-h` and `--help` ask for help, unless the table takes the letter or
  the name for itself. `parse` then fails with `args.help_asked`, which is
  no mistake: `reply` writes the help and gives 0, as Go's `flag.ErrHelp`
  is answered.
- A command that has commands takes options only: its first positional
  word names the command below it, whose arguments follow, and the
  options before that word are the parent's. A name is looked up from
  the innermost command chosen outwards.
- A table `parse` cannot follow, a row with no long name, two rows with
  one name, a default its type does not read, is `args.invalid_table`, and
  `explain` says what is wrong with it. A name the commands followed do
  not declare, given to `count` or `get`, stops the program as a failed
  check does: both are the program's defects, not its user's.
- `parse` reads any list of byte slices, so a test, or a firmware console
  that splits its line into words, uses it as a process does. What it
  records is allocated from the caller's allocator and nothing else is.
- A value type is a reader, so an image links only the readers its table
  names: a table with no `as_float` links no float parsing.

### Size and what is not covered

On Cortex-M0, parsing a counted flag, an option and a positional argument
into an arena is a 21.9 KB image at `size/auto`. Putting a refusal in
words with `explain` and writing the usage line take it to 36.4 KB, past
the 32 KiB profile, so a firmware program says a refusal with the words
`compiler.summary(problem)` gives. At `none/off` the parser alone is
35.7 KB, so the freestanding lane runs the module's probe on the
Cortex-M7's map (D3097).

Values from environment variables or configuration files, and shell
completions, are not covered.

[Executable example](../compiler/tests/fixtures/runtime/args-forms/main.ldn)

`runtime/args-refusals` shows each refusal, `runtime/args-help` the help
pinned byte for byte, and `runtime/args-commands` commands read from the
process's arguments.

## core/io

Concepts for reading, writing, files and the process, and `world`, which composes them; beside them directories, running programs, entropy, terminals and the rest of the file system; the memory world, a formatted write, a buffered writer and a line reader. Time is `core/time`, the network `core/net`, and fakes of a system's providers `core/io/fake`.

The capabilities are concepts, and a program names only the ones it uses:

| Concept | What it gives | Part of `world` |
|---|---|---|
| `reader`, `writer` | `read`, `write`, `write_some` | yes |
| `files` | `open_read`, `open_write`, `same_file`, `close` | yes |
| `process` | the standard streams `input`, `out` and `err`, the arguments and the program's name | yes |
| `directories` | listing, making and removing directories | no |
| `environment` | the process's variables | no |
| `programs` | running other programs | no |
| `file_system` | opening with options, renaming, status, temporary files and the rest | no |
| `terminals` | asking whether a stream is a terminal, and its size | no |
| `entropy` | `fill_random` | no |

The table below shows typical use, as in the tour's first program:

- Every call takes `host`, the handle `blocking.new()` makes in
  [hosted/blocking](../hosted/blocking). A hosted program imports that
  module beside `core/io`.
- A call written with `try` is in a function that can fail. `main` cannot
  fail, so it handles each failure with `else` instead, as the program at
  the end of the page does.

| Task | Calls |
|---|---|
| Print a formatted line | `try io.write_format(host, io.out(host), "{} of {}\n", [any(addr done), any(addr total)])` fills each `{}` with a value and writes the line. |
| Print many lines | `mut out := io.buffered_over(host, io.out(host), storage)` makes a buffered writer over your buffer, an array such as `mut storage: [4096]u8 = zeroed`. `defer io.flush(out) else none` writes what waits on the way out. `try io.format(out, "{} of {}\n", [any(addr done), any(addr total)])` fills each `{}` with a value. |
| Print bytes as they are | `try io.put(out, "done\n")`, through the same writer. |
| Write straight to a stream | `io.write(host, io.err(host), bytes)` writes all the bytes, or fails with `io_failed`. |
| Write UTF-8 text to a stream | `io.write_text(host, io.err(host), compiler.summary(problem))` writes the text's bytes with no copy or added newline, or fails with `io_failed` as `write` does. |
| Get an argument | `path := try io.argument(host, 0)` lends the first argument after the program's name as an OS string, or fails with `mem.not_found`. `io.arguments_length(host)` counts the arguments. |
| Read a file line by line | `file := try io.open_read(host, path)` opens it. `mut lines := io.lines_over(host, file, buffer)` makes a line reader over your buffer. `item := try io.read_line(lines)` gives each line in `item.bytes` until `item.at_end`. `try io.close(host, file)` closes the file. |
| Read a whole file or standard input | `try io.read_all(host, io.input(host), whole)` appends everything left to read to the builder `whole`; `text.used(whole)` lends it. A growing builder grows as the input arrives; one over your buffer reports `mem.out_of_memory` when the input does not fit, holding what did. |

### Providers

Use the smallest concept a consumer needs.

A provider is a handle passed by value, `host` in every signature. Using
a handle locks nothing, so a program and its logger write through one
handle, and two lent arguments and a query are live at once.

An erased capability is built from the address of a handle binding:
`any(addr host)`.

- It is itself a provider of its concept and of every concept that
  concept builds on (D492). So an `any io.world` or an `any net.network`
  goes as it is, with no adapter, to `io.buffered_over`, `io.lines_over`
  or any function generic over a writer or a reader.
- It converts to an `any` of each concept its own builds on (D1949), so
  an `any io.world` is passed where an `any io.writer` is wanted. It
  converts to no other `any`.

Providers retain authority over files and arguments.

`process` lends the three standard streams, `input`, `out` and `err`, and
the argument table, as in `io.out(host)`. `io.program_name(host)` lends
the name the program was run by, C's `argv[0]`, which no argument index
reaches. It is often the path the program was started by, but it is
whatever the parent chose. So it is the name for a usage line, or for
starting the program again through `find_program`, and not proof of
where its file is. Standard input is read through
`reader` like any file, and a read of zero bytes into a nonempty buffer
is its end.

A path and an argument are both OS strings, `text.os_string`, so an
argument passed on as a path is never converted.

### The memory world

`memory_over` makes the memory world, firmware's own:

- It takes each argument as its bytes and lends it back as an OS string,
  so an argument table can be static data.
- It fills the caller's `memory_space`, whose limits and counters stay
  readable and settable.
- All storage stays with the caller, the bytes its standard input reads
  among them.

Its directories are its slots' names before a `/`, so it lists them and
reports their sizes but changes nothing.

It behaves so that a test gets the same answer every run:

- Files must already be in its table. Opening one for writing truncates
  it, and reads stop at a file's initialized length.
- `write` and `write_some` keep the blocking provider's contract, which
  [hosted/blocking](../hosted/blocking) describes.
- The read and write limits cut each transfer into chunks.
- `fail_read_at`, `fail_write_at` and `fail_close_at` fail the call with
  that one-based count: 1 is the first read, and 0 never fails. Together
  with the limits, they make short reads, partial writes and failed
  cleanup reproducible.
- A zero read limit with data still unread is an error, not the end of
  the input.
- `written` and `written_errors` lend what was written to standard output
  and standard error.
- Its arguments, like the system provider's, never include the program's
  own name, `argv[0]`. It has no name unless `memory_named(world, name)`
  gives it one, which `program_name` then lends.

### Directories

`directories` is a fifth concept beside the four, and not part of
`world`: a program that lists, makes or removes directories names it as
well.

`open_directory` takes a buffer from the caller and returns an open
`directory`. The caller passes that value `inout` to `read_entry`, which
refills the buffer as entries are read.

- Each entry's name is an OS string that need not be UTF-8, lent from
  the directory until the next read. The compiler refuses a name kept
  past that read [0800], so a program copies the names it keeps.
- The entry read after the last one has `at_end` true, and its name is
  empty.
- `.` and `..` are never listed, and the order is the system's.
- `entry_size` asks the open directory for an entry's size by name, as a
  `u64`. It does not follow a symbolic link.

`make_directory`, `remove_file` and `remove_directory` change the tree:

- A missing path is `mem.not_found`, and so is a path through or to something
  that is not a directory.
- A name already taken is `already_exists`.

Close a directory through the provider that opened it. A directory
dropped unclosed keeps what its provider holds for it until the process
ends.

### The environment

The environment is a concept of its own, `environment`, outside `world`.
So a provider without an environment carries none of it, and neither does
a firmware image that never asks for one.

- `variables_length` counts its variables.
- `variable` lends the one at an index, a `text.os_variable` of a name and
  a value.
- `variable_named` lends the value of the first variable with a name,
  compared as bytes, or reports `mem.not_found`.

Names and values are OS strings that need not be UTF-8, lent from the
provider for as long as the process lives.

The environment is read-only. A process does not change its own
environment, which is not safe beside threads. It gives a child the
environment it builds instead.

`variables_over` makes a `memory_variables`: an environment provider over
a table of `NAME=value` byte strings, which firmware can declare as data.

### Running programs

`programs` is a seventh concept, outside `world`, for running other
programs.

`spawn` starts the program at a path, an OS string:

- The path is never looked up on a search path or handed to a shell.
  `find_program`, below, looks a name up.
- The program sees the arguments after its own name, and gets exactly the
  variables the caller builds.
- A missing program is `mem.not_found`, and one the caller may not run is
  `no_access`. On any failure no child exists.

Each of the program's three standard streams is connected as
`child_streams` says:

| Choice | The child's stream is |
|---|---|
| `inherited` | the parent's own, and closed when the parent has it closed |
| `discarded` | connected to nothing |
| `piped` | a pipe whose other end the parent holds |

`inheriting`, `capturing` and `discarding` are the common three
combinations.

`spawn_in` is `spawn` with one more argument before the path, a working
directory for the child:

- The child changes to the directory before its program runs, so a
  relative path is found from there, as `env -C` finds one.
- The parent's own directory never changes.
- A missing directory is `mem.not_found`. So is an empty one, which names
  none. One the caller may not enter is `no_access`.

`find_program(host, name, search, buffer)` finds a program by name as a
shell does, without starting it, and puts its path in the buffer for
`spawn`:

- `search` is a `PATH` value, which `variable_named` reads. Its entries
  divide at `:`, or `;` on Windows.
- The first entry holding an executable regular file of that name wins.
  `executable` is the `status` flag below.
- An empty entry is passed over, never read as the current directory.
- A name holding a `/`, or on Windows a `\` or a drive, is checked where
  it is, not searched for.
- On Windows a name whose last part has no extension is looked for with
  `.exe` after it, as `CreateProcessW` looks for it.
- Nothing found is `mem.not_found`; a path too long for the buffer is
  `io_failed`.

It works over `file_system`, so the volume fake's executable nodes are
what it finds in a test.

### Children and their pipes

`spawn` returns a `child`: a value the caller keeps, whose fields are the
provider's. These calls take it:

- `write_child` writes to its piped input, and `close_input` closes that
  input, so that the child reads to its end.
- `read_child` reads its piped output and errors together. It waits until
  either has something and says which it read, so a child that writes
  more than a pipe holds to both never waits on a full one.
- `wait` closes every pipe the child still has, waits for the child, and
  reports how it ended. The `ending`'s variant part is `exited` with a
  code, or `signalled`, ended from outside, whose detail is the
  provider's. `wait` consumes the child.

A child never waited for keeps what its provider holds for it until the
process ends. Close a child's pipes only through `close_input` and
`wait`, never through `files`.

`write_child`, `read_child` and `wait` wait, while `spawn` and
`close_input` do not. So, like reading and writing, `programs` comes from
a provider that waits: `hosted/blocking` or `hosted/events`, not
`hosted/system`.

Such a provider's pipes are its own files, which its `reader` and
`writer` also take, a line reader over a child's output among them. The
memory world's are not.

`scripted_over` makes `scripted_programs`: a programs provider beside a
memory world, over the caller's `scripted_program` records. It is a
provider of its own, so a world that runs no program carries none of its
code. A scripted program at a given path and in a given directory, which
is its record's `directory` and is empty for the parent's own:

- writes the given output and errors when it starts, as each stream
  says, an inherited one into the world's own standard output or error;
- keeps what its parent writes to its piped input with `write_child`;
- records how many arguments and variables it was given and how often it
  started;
- ends as it is told.

### The rest of the file system

The rest of the file system is `file_system`, a concept of its own beside
`files` and `directories` and outside `world`, so an image that never
renames or truncates carries none of it.

`open_file` opens a path as an `open_options` record says:

| Option | Meaning |
|---|---|
| `read`, `write` | open to read, to write, or both |
| `append` | every write goes at the end |
| `create` | create the file when it is missing |
| `exclusive` | with `create`, refuse a name that is taken, with `already_exists` |
| `truncate` | cut the file to nothing |

`updating`, `appending` and `creating` are the common three.
`valid_options` says whether an open can have the options at all, and
`io_failed` answers one that cannot.

The concept's other calls:

| Call | What it does |
|---|---|
| `rename` | Give a file a new name in one step, replacing a file already called that. |
| `status_of`, `status_of_file` | A path's or an open file's `status`. |
| `set_read_only` | Make a file read-only, or writable by its owner again. |
| `synchronize` | Have what the provider holds of a file written where it lasts, its data alone when asked. |
| `truncate` | Give a file a size, cutting it or extending it with zeros. |
| `read_at`, `write_at` | Read and write at an offset. |
| `make_temporary` | Make and open a new file under a fresh name. |
| `current_directory` | Put the working directory's path in the caller's buffer. |

`rename` is how a whole file is replaced: write a `make_temporary` file
beside it, `synchronize` it, close it and rename it onto the old one.

- A missing name is `mem.not_found`.
- A rename across file systems is `io_failed`, and so is a rename of a
  directory onto a file or of a file onto a directory.

### Status, positions and temporary files

A `status` holds the size, its `entry_kind`, the last modification as a
`wall_time`, whether it is `read_only`, and whether it is `executable`.
An executable entry is a regular file that some permission bit lets
someone run. Windows has no such bit, so there it is a regular file
whose name ends in `.exe` or `.com`. `status_of` follows a final
symbolic link or not, as asked.

`platform/posix` uses the name differently: its `status_of` takes an open
descriptor, as `status_of_file` does here, and its call for a path is
`status_at`.

A read-only file refuses an open for writing with `no_access`. The
exception is a process the system lets past every permission, as POSIX's
root.

`read_at` and `write_at` do not move the position `read` and `write` use.

- A read at or past the end reads nothing.
- A write past the end leaves zeros between, a hole a file system may
  keep without storing it.
- Never write at an offset to a file opened to append.

`make_temporary` creates the file in a directory under a name no other
file has: `.tmp-` and sixteen hexadecimal digits, drawn from an `entropy`
the caller passes. In an ordinary program that is the hosted provider
itself: `io.make_temporary(host, host, directory, buffer)`.

- The file is created exclusively, readable and writable by its owner
  alone.
- A name already taken is tried again with fresh bytes, up to
  `temporary_tries` times.
- Nothing removes it: rename it into place or remove it.
- `temporary_path` is the name it tries, for a provider in another
  module.

Nothing here changes the working directory, since it is the whole
process's.

### Terminals

Terminals are `terminals`, one more concept outside `world`.

- `is_terminal` says whether a stream is one.
- `window_size` gives its `window`, rows and columns, or
  `not_a_terminal`.

### Entropy

`entropy` is another concept outside `world`, with one entry:
`fill_random` fills all of a buffer with unpredictable bytes or fails
`io_failed`.

Its fake is `fake.entropy`, made by `entropy_over` over the caller's
bytes. It gives those bytes in order, and a request for more than is left
fails, so a program that seeds itself from entropy runs the same in every
test. It runs on Cortex-M0.

### A formatted write

`write_format` writes a template and its values to a file in one call:

`io.write_format(host, io.out(host), "{} of {}\n", [any(addr done), any(addr total)])`

- Each `{}` takes the next value, as `text.format`'s does.
- The template is checked against the values before anything is written,
  so a mismatch is `text.invalid_format` and writes nothing.
- The text is formatted into `format_store` bytes on the stack, 128, and
  written whenever they fill and at the end. A line that fits is one
  write, and a value of any length goes out in pieces, so it never
  reports `mem.out_of_memory`.
- A failed write is `io_failed` and may follow partial output, as
  `write`'s may.
- It needs no buffer or flush of the caller's, and works on every target
  that has a writer.

### The buffered writer

A program that writes many pieces to one file gathers them in a buffered
writer, which makes fewer, larger writes. A `buffered_writer` gathers the
writes to one file in a buffer the caller supplies, and hands them to a
writer when the buffer fills or the program flushes it.

| Call | What it does |
|---|---|
| `buffered_over` | Make one from a writer's handle, the file and the buffer. |
| `put` | Write bytes through it, flushing first when they do not fit. Bytes as large as the buffer go straight to the writer. |
| `format` | Format a template straight into its buffer, flushing first when the text does not fit after what waits. |
| `flush` | Write what waits. |
| `buffered_length` | Say how many bytes wait. |

A failed flush reports the writer's `io_failed` and keeps every byte the
writer did not take, so the next flush writes each byte once.

`format` refuses a text larger than the whole buffer with
`mem.out_of_memory`. Its values are `text.formattable`'s types, as
`text.format`'s are: integers, floats, `bool`, `utf8`, `[]u8` and OS
strings, and its placeholders take `text.format`'s specifications.

There are no destructors: bytes still waiting when the program ends are
never written. So flush in two places:

- before every way out, `defer io.flush(out) else ...` being the idiom;
- where the bytes must be out before something else happens.

### The line reader

A `line_reader` reads a file through a buffer the caller supplies and
lends it back a line at a time, as a directory lends its names.

- `lines_over` makes one from a reader's handle, the file and the buffer.
- `read_line` gives the next `line`, its bytes lent from the reader until
  the next read.

What counts as a line:

- A line ends at `\n`, and a `\r` just before it is part of the ending,
  so text written with `\r\n` reads as text written with `\n`.
- A lone `\r` is an ordinary byte, and the last line need not end.
- The end of input is a line that has `at_end`, every time it is asked
  again; an empty line has not.
- A line that does not fit the buffer with its ending is
  `mem.out_of_memory`, and the rest of it is skipped, so the next read gives
  the line after it.

[Executable example](../compiler/tests/fixtures/runtime/library-common-tasks/main.ldn)

The program numbers the lines of the file named on the command line,
reading it through a line reader and printing through a buffered writer.
When the file cannot be read it says why on standard error, in the
phrase `compiler.summary` gives, and exits with 1.

## core/io/fake

Fakes of a system's providers for tests that must give the same answer every run and on every target: a file system, a network, a clock, entropy, terminals and signals, each over the caller's records.

Each fake is named one way:

| Part | Name | Example |
|---|---|---|
| its provider type, for what it fakes | the name | `fake.volume` |
| its caller-owned state, declared `zeroed` | the name with `_space` | `fake.volume_space` |
| its constructor, which fills the state and returns the handle | the name with `_over` | `fake.volume_over` |

The fakes are `fake.volume`, `fake.network`, `fake.clock`, `fake.entropy`,
`fake.terminals` and `fake.signals`. `fake.terminals` is the one without a
`_space`: its state is the caller's `screen` records, which
`terminals_over` takes directly. Four of the fakes are described
elsewhere:

| Fake | Described with |
|---|---|
| the clock | `core/time` |
| entropy | `core/io` |
| the network | `core/net` |
| the signals | `core/io/signal` |

The memory world is firmware's own world rather than a fake of a
system's, so it stays in `core/io` as `io.memory`.

### The volume

`volume_over` makes a `fake.volume`: the fake of `file_system`, and of
`reader`, `writer`, `files` and `directories` over the same files. It is
a file system in memory over two things the caller supplies:

- `volume_node` records, each a path, a kind, room for a file's bytes or
  a link's target, and whether a regular file is `executable`;
- a `volume_space` the caller declares `zeroed`.

How it behaves:

- The space time-stamps each change.
- Its `fail_at` fails a chosen call, counting every call of the volume,
  each `read_entry`, `entry_size` and `same_file` among them.
- A node with no path is free for a new file.
- A file grows only into its node's room, and a write that finds none is
  `io_failed`, as a full device is.
- A symbolic link is a node the caller makes, followed where a path is
  followed.
- A node a file is open on cannot be removed or renamed over, where POSIX
  would keep the open file without its name.

The whole volume, which links every entry of its conformances, does not
fit a Cortex-M0 image. Its temporary names and the memory terminals run
there.

### Terminals

`terminals_over` makes `fake.terminals` over the caller's `screen`
records, each a file of a size. Every other file is no terminal.

[Executable example](../compiler/tests/fixtures/runtime/volume-memory/main.ldn)

## core/io/kv

Keep a small dictionary of binary keys and values across restarts.
Start with seven zero-filled 4096-byte blocks and a zeroed `kv.store`.
Give one caller exclusive access to both. Call `kv.open(dev, db)`,
then `kv.put(db, key, value)` or `kv.remove(db, key)` for each change.
`kv.get(db, key, into)` copies the current value, including staged edits.
Empty keys and values work. A missing key reports `kv.missing`.

Call `kv.commit(dev, db)` to save the group and begin the next one.
Open again to discard edits. After a device error during commit, reopen
before doing anything else. The whole group may have reached disk even
when the call failed. Check the recovered values before retrying.

The store holds four blocks and a readiness flag. Lookup scans the records.
The snapshot starts with its two-byte length, including that field. Each
record stores two two-byte lengths followed by the key and value. Counts
are little-endian. Records together can occupy 12286 bytes. If a replacement
would exceed that, `kv.full` leaves the previous value intact.

### What survives a crash

A successful flush must make all earlier writes durable. An interrupted
write or flush may leave any mix of old and new bytes, each byte intact.
A write must leave other blocks alone. This model excludes media corruption.

Block zero starts with a selector. Zero means empty, one selects blocks
1 through 3 and two selects blocks 4 through 6. Commit writes the inactive
snapshot and flushes before changing the selector. A torn selector block
therefore picks either the previous snapshot or a complete new one.
The second flush makes the choice durable before commit returns. Open
flushes first so even an uncertain choice is stable before the next reuse.

[Executable example](../compiler/tests/fixtures/runtime/kv-recovery/main.ldn)

### Settings on NOR flash

Give `kv.flash` exclusive use of two equally sized banks, initially
erased. Set `chip` to an `any kv.nor` over your driver, `counts` to the
address of a zeroed `kv.wear`, and `sectors_per_bank` to 1 through 8.
Keep the geometry and reserved region fixed across reopens. Pass this
device to the same `kv.open` and `kv.commit` calls. An erased region
reads as seven zero blocks.

Each 4096-byte sector holds sixteen 256-byte pages. Eight sectors per
bank fit all seven blocks. One sector per bank fits small settings if
the seven blocks together use at most fifteen pages after dropping
whole trailing zero pages from each block. Budget for both snapshots
and the selector, including intermediate block replacements. An
oversized replacement fails with `kv.device_error` before erasing.
Reopen after an error as on disk.

Each block write erases the older bank, copies the updated image
through one page of scratch space and writes the first page last.
That page pairs the generation modulo four and seven page counts with
their complements. An interrupted program can only clear intended
bits. An interrupted erase can only set bits. Either leaves each pair
unchanged, incomplete or fully written. A surviving stale header loses
to its successor, even if its data was partly erased. The driver must
finish each operation durably before returning success and confine
failures to the addressed sector or page. Flush has no pending work.

Each successful transaction issues four block writes, hence two
erases per sector. `counts.val.attempts` counts calls by sector,
including attempts that fail. A counter at its maximum stops further
erases of that sector. Keep the counters across reopens and save them
separately if needed across power loss. They measure requested erases
during observation, not physical endurance.

[Executable example](../compiler/tests/fixtures/runtime/flash-recovery/main.ldn)

## core/io/signal

Signals as events: the concept a provider that takes turns supplies when it delivers the system's signals to a fibre that waits for them.

| Call | What it does |
|---|---|
| `signal.watch(host, which)` | Take a signal from the system's default disposition and deliver it as an event from then on. |
| `signal.next_signal(host)` | Wait, taking turns, for the next arrival of a watched signal: a `signal.event`. |
| `signal.stop_watching(host)` | Give every watched signal back to its default disposition, and wake every waiting fibre, whose wait fails `io_failed`. |

A `signal.kind` names a signal portably. An arrival says which kind came
and the number the system gave it:

| Kind | Signal |
|---|---|
| `signal.interrupt` | SIGINT, the terminal's Ctrl-C |
| `signal.terminate` | SIGTERM, a request to end |
| `signal.hangup` | SIGHUP, the terminal gone, or a daemon's cue to reload |
| `signal.child` | SIGCHLD, a child ended, stopped or went on |
| `signal.user1`, `signal.user2` | SIGUSR1 and SIGUSR2 |

How signals are delivered:

- A signal never runs a handler of Landin code. The provider reads it as
  it reads any other event, through signalfd on Linux and kqueue's
  signal filter on Darwin and FreeBSD, and wakes the fibre that waits.
- On Windows `hosted/events` reads the console's control events: Ctrl+C
  and Ctrl+Break are `signal.interrupt`, the console closing is
  `signal.hangup`, and logging off and system shutdown are
  `signal.terminate`. `child`, `user1` and `user2` name nothing Windows
  sends, and watching one fails with `io_failed`.
- `signals` refines `fibre.turns`: only a provider whose fibres take
  turns supplies it, so a fibre waiting for a signal lets the others run.
  `hosted/events` supplies it. Over `hosted/blocking` a program cannot
  ask for it, and a signal there keeps the system's default disposition:
  SIGTERM ends the process.
- Each arrival is read once, by one waiter. Two arrivals of one signal
  before it is read may be one event, as the systems keep them.
- A fibre waiting for a signal is stopped as any waiting fibre is, by
  failing its wait: `stop_watching` does that.
- On Linux, watch in the process's first thread. `hosted/events` takes a
  signal there by blocking it in the calling thread, and the first thread
  of a program whose event loop runs on a `hosted/thread` thread would
  still be given the signal and ended by it. `watch` in any other thread
  fails with `io_failed`, and `events.last_errno` reads `EPERM`. On Darwin
  and FreeBSD a watch is the process's, and any thread may make it.

### The fake

`signals_over` makes a `fake.signals` over the caller's `signals_space`
and a `fibre.turns` it waits on. It passes on that provider's `start`,
`finished`, `wait` and `yield`, so it is a provider of turns as the
concept asks.

A test raises a signal into it with `fake.raise(host, which)`, and the
fibre waiting in `next_signal` receives it after its next turn.

- A raised signal nobody watches is counted in `ignored` and dropped,
  where a system would act on it.
- A signal raised again while it waits to be read is one event.
- The fake numbers each signal as Linux does on x86-64 and arm64.
- `raised`, `delivered` and `turns`, the turns its waits took, count the
  rest.

The fake runs on Cortex-M0, over a round of turns.

[Executable example](../compiler/tests/fixtures/runtime/signals-fake-firmware/main.ldn)

## core/time

Spans and instants of time counted in nanoseconds, the wall clock's time, and the monotonic and wall clock concepts.

| Call | What it does |
|---|---|
| `time.now(host)` | Read the monotonic clock: an `instant`. |
| `time.elapsed(earlier, later)` | The span between two readings taken in order. |
| `time.sleep(host, span)` | Sleep for at least a span. |
| `time.milliseconds(n)` | Make a span; `nanoseconds`, `microseconds` and `seconds` too. |
| `time.wall_now(host)` | Read the wall clock: a `wall_time`. |

### Clocks

Time is two concepts outside `world`, so an image that never asks the time
carries neither.

| Concept | Call | Reads |
|---|---|---|
| `clock` | `now`, `sleep` | a monotonic clock, which never goes back |
| `wall_clock` | `wall_now` | the system's UTC time, a `wall_time` of seconds since 1970 and the nanoseconds after them |

`sleep` returns once at least the span asked has passed on that clock,
never sooner.

The system may set the wall clock, so it may go back. Time a task with
`clock`.

### Spans and instants

A reading is an `instant` and a span is a `duration`. Each is a distinct
`u64` of nanoseconds, which holds 584 years.

- `u64(at)` is the count.
- Two of a kind compare with `==`, `<>`, `<`, `<=`, `>` and `>=`, as
  their counts do. Each is `cmp.equatable`, `cmp.hashable` and
  `cmp.ordered` the same way, so a sort orders spans and a map keys by
  instants with no evidence of the program's.
- Neither has arithmetic of its own. `elapsed` is the span between two
  readings taken in order, trapping if the second is the earlier, and
  `later` gives a deadline.
- `nanoseconds`, `microseconds`, `milliseconds` and `seconds` make a span,
  trapping past 584 years, and `in_milliseconds` rounds one down.

There is no floating point, and the arithmetic is the same on every
target. Calendars, time zones and formatting a date are `core/date`'s.

### The fake clock

`fake.clock` is made by `clock_over`, over the caller's `clock_space`, or
by `clock_over_beside`, beside a fake network.

- It moves only when a test says: `advance` moves both its clocks, and a
  `sleep` advances them by exactly what it asks and returns at once.
- Made by `clock_over_beside` beside a network that takes turns, a
  `sleep` takes turns instead and the clock moves only while every other
  fibre waits.
- The test may set either reading through the state, and the state
  counts readings, sleeps and the time slept.

It runs on Cortex-M0.

[Executable example](../compiler/tests/fixtures/runtime/clock-manual/main.ldn)

## core/date

Dates, times of day and date-times on the civil calendar, their
arithmetic, and their text as ISO 8601 and RFC 3339 write it. It is
integer arithmetic over `core/time`'s wall clock, the same on every
target, with no table, no allocation and no time zone; `core/date/tz`
adds the zones.

| Call | What it does |
|---|---|
| `date.of(2024, 2, 29)` | Make a checked `date`; `date.time_of(h, m, s, ns)` makes a `time_of_day`. |
| `date.moment_of(time.wall_now(host), offset)` | The wall clock's reading as a date-time at an offset from UTC, a `moment`; `date.wall_of(moment)` turns it back. |
| `date.weekday(day)`, `date.day_of_year(day)`, `date.iso_week(day)` | ISO's weekday, Monday 1 to Sunday 7, the day of the year, and the ISO week. |
| `date.add_days(day, n)`, `date.add_months(day, n)`, `date.add_years(day, n)` | Move a date; a month after January 31st is February's last day. |
| `date.day_number(day)`, `date.days_between(a, b)` | Count days from 1970-01-01, and between two dates. |
| `date.parse_rfc3339(bytes)`, `date.append_rfc3339(into, moment, places)` | Read and write an RFC 3339 timestamp. |
| `date.parse_date`, `parse_time`, `parse_date_time`, `parse_moment` | Read ISO 8601's forms; `append_date`, `append_time`, `append_date_time` and `append_moment` write them. |
| `date.parse_period(bytes)`, `date.add_period(at, span)` | Read an ISO 8601 duration, `P1Y2M10DT2H30M`, as a `period`, and add it. |

### The calendar and its types

The calendar is ISO 8601's proleptic Gregorian one: carried back before
1582, with a year zero and negative years. A date's year runs from
`date.first_year`, -999,999, to `date.last_year`, 999,999.

| Type | Holds |
|---|---|
| `date` | `year`, `month` 1 to 12, `day` |
| `time_of_day` | `hour`, `minute`, `second`, `nanosecond`; no leap second |
| `date_time` | a `date` and a `time` with no place |
| `moment` | a `local` date-time and its `offset` from UTC in seconds, east positive |
| `week_date` | an ISO week's `year`, `week` and `weekday` |
| `period` | `months`, `days`, and a time of `seconds` and `nanoseconds` |

- `date.of` and `date.time_of` check their fields and fail `invalid_date`
  and `invalid_time`. A call that cannot fail traps on a date
  `date.is_valid` refuses.
- A result past the first or last year fails `invalid_date`.
- Dates, times of day and date-times compare with `date.compare`,
  `compare_times` and `compare_date_times`. They are `cmp.equatable`,
  `cmp.hashable` and `cmp.ordered` in calendar order, so they sort and
  key a map.
- `add_duration` and `subtract_duration` add a `time.duration` to a
  date-time on its own clock. `wall_after`, `wall_before` and
  `wall_elapsed` do the same on wall-clock readings.

### Periods

A `period` keeps months, days and an exact time apart, because a month is
28 to 31 days and, where clocks change, a day is not always 24 hours.

- `add_period` adds the months first, by `add_months`, then the days, then
  the time on the clock.
- `parse_period` reads `P`, years, months, weeks and days, then `T` and
  hours, minutes and seconds. Only the seconds take a fraction. Each part
  may take a sign, `P1M-3D`, and a sign before the `P` changes every
  part's. The months and the days are each an `i32`'s range, and the
  seconds about 292 billion years either way.
- `append_period` writes the same form, `PT0S` for the empty period.

### Text

| Call | Reads |
|---|---|
| `parse_date` | `2024-02-29`, `20240229`, `2024-060`, `2024-W09-4`, `2024-W09`, and a year outside 0 to 9999 as a sign and six digits, `+012024-02-29` |
| `parse_time` | `14`, `14:05`, `14:05:09`, `14:05:09.25` or `14:05:09,25`, and each without colons |
| `parse_date_time` | a date, `T`, `t` or a space, and a time, or the date alone; no offset |
| `parse_moment` | a date-time and `Z`, `+05:30`, `+0530`, `+05` or `-00:25:21` |
| `parse_rfc3339` | RFC 3339 alone: four-digit years, every field's two digits, `.` before a fraction, `Z` or `+hh:mm` |

- The text is read whole before its fields are checked: a form not read
  is `invalid_text`, then a date not in the calendar `invalid_date`, then
  a time past its range `invalid_time`, then an offset `invalid_offset`.
- 24:00 and a leap second are `invalid_time`. A fraction keeps nine
  digits and drops the rest. `-00:00` is read as UTC.
- `append_time` writes a fraction in the fewest of three, six or nine
  digits that write it exactly. `append_moment` writes `Z` for UTC.
- `append_rfc3339` writes exactly the places it is asked, 0 to 9, the
  rest dropped. A year outside 0 to 9999 is `invalid_date`, and an offset
  with seconds `invalid_offset`, since RFC 3339 has neither.

Where Python's `fromisoformat` reads a text differently, as it does with
any character between the date and the time, digits of a time not in
pairs, 24:00 and an offset of 60 minutes, `scripts/date_oracle.py` names
the rule core/date keeps, and stops on any other difference.

### Conformance and size

- Every day of years 1 to 9999 agrees with Python's `datetime`: its
  fields, weekday, day of the year and ISO week, months added, ISO week
  dates, and the weeks of each year. So do the leap years of every year
  core/date holds: `runtime/date-calendar-oracle`. Firmware checks every
  day of 1900 to 2100 and the leap years to 9999 either side.
- 402 texts are read as Python reads them, or as the rules above say:
  `runtime/date-text-oracle`.
- `runtime/library-shared-date` makes a date and reads, moves and writes
  an RFC 3339 timestamp on Cortex-M0, in under 31 KB of flash at every
  profile, unoptimized included.

[Executable example](../compiler/tests/fixtures/runtime/date-arithmetic/main.ldn)

## core/date/tz

Time zones: the offset from UTC a place's clocks keep at each moment, from
the IANA time zone database's compiled files, TZif, or from a POSIX TZ
rule. Nothing is read from the system. The program reads a zone's file
into its own storage, or names a rule, and passes the zone to each call.

| Call | What it does |
|---|---|
| `tz.load(bytes)` | A zone from a TZif file's bytes, which it reads in place and lives as long as. |
| `tz.posix("CET-1CEST,M3.5.0,M10.5.0/3")` | A zone of a rule alone, which a firmware image can hold. |
| `tz.fixed_offset(seconds, name)`, `tz.utc()` | A zone that never changes. |
| `tz.local_at(place, at)` | A wall-clock reading as the zone's clocks show it, a `date.moment`. |
| `tz.info_at(place, at)` | The offset, whether it is daylight saving time, and the name, `CEST`. |
| `tz.wall_of(place, local, tz.earlier)` | The wall-clock reading of a local date-time. |
| `tz.resolve(place, local)` | Whether the zone shows a local date-time once, twice or never. |
| `tz.next_change(place, after)` | The next change of offset, daylight saving time or name. |
| `tz.is_zone_name(name)` | Whether a name may be read from the database's directory. |

### Reading a zone

`tz.load` reads RFC 8536's versions 1 to 4, whole or slim, as `zic`
writes them. It checks every count against the file's length and refuses
anything else with `invalid_zone`.

- It copies nothing and allocates nothing. The zone reads the bytes on
  each call, so keep them while the zone is used.
- Most hosted systems keep the database in `/usr/share/zoneinfo`; NixOS
  keeps it where `TZDIR` says. The program chooses where to look.
- Check a name a person gave with `tz.is_zone_name` before reading it. It
  refuses `..`, a leading `/` and anything else that could lead out of
  the directory.
- A name for a time is at most `tz.name_room`, 15 bytes. An offset is
  less than a day either way. Leap seconds are not counted.

```landin
    name: []u8 = "Asia/Kolkata"
    if not tz.is_zone_name(name) then compiler.unreachable() end if
    mut room: [96]u8 = zeroed
    mut path := text.over(room)
    try text.append(path, "zoneinfo/")
    try text.append(path, name)
    file := try io.open_read(volume, text.os_string_over(text.used(path)))
    mut storage: [512]u8 = zeroed
    mut bytes := text.over(storage)
    io.read_all(volume, file, bytes) else (problem)
        io.close(volume, file) else none
        fail problem
    end
    try io.close(volume, file)
    place := try tz.load(text.used(bytes))
```

### Times shown twice or never

When clocks go back, a local time is shown twice; when they go forward,
some are never shown. `tz.resolve` says which, `unique`, `repeated` or
`skipped`, and `tz.wall_of` takes a choice:

| Choice | Takes the offset | 01:30 shown twice | 02:30 never shown, New York |
|---|---|---|---|
| `tz.earlier` | kept before the change | the first showing | 03:30 EDT |
| `tz.later` | kept after the change | the second showing | 01:30 EST |

This is Python's `fold`: `fold=0` is `earlier` and `fold=1` is `later`.

A daily meeting at nine in the morning is one calendar day later each
time: add a day with `date.add_days` to the local date, then take
`tz.wall_of`. Across a change of one hour, as New York's, that is 23 or
25 hours.

### POSIX rules

A rule is standard time's name and its offset west of UTC, then daylight
saving time's name, its offset if not an hour ahead, and when it starts
and ends: `Jn`, `n` or `Mm.w.d`, at `/time`, 02:00 when left out.
`<+0530>-5:30` quotes a name of digits. Daylight saving time without its
changes is `invalid_zone`.

### Conformance and size

- Eleven zones of the IANA database 2026c, one whole and ten slim, one
  read as a version-1 file, one change behind 65 transitions that change
  nothing, and nine rules alone agree with Python's
  `zoneinfo` from 1800 to 2100. Each zone's every change, what it keeps
  at and between them, and how it shows the local times about them agree:
  `runtime/date-zone-oracle`. Firmware checks four of them from 1970 to
  2040 in about 29 KB of flash at the size and speed profiles.
- Eighteen files with one fault each are refused.
- `runtime/date-zones` checks a rule in the first and last years core/date
  holds, where Python cannot.
- Python reads a zero-based `n` day a day early, and `J59` in a leap year
  as February 29th. Those forms are checked against POSIX by hand in
  `runtime/date-zones`.

[Executable example](../compiler/tests/fixtures/runtime/date-zones/main.ldn)

## core/net/ethernet

Use an `ethernet.channel` for two stations on one link. Set each
station's MAC and IPv4 bytes in wire order and its port as a number.
The caller supplies the link and all storage. No address discovery,
routing, fragmentation or retransmission runs in the background.

Give `ethernet.send` a payload of up to 1472 bytes and a separate output
buffer. Send the returned number of bytes through the device, which
supplies the preamble and frame check sequence. A 1514-byte buffer fits
every frame. Short frames include zero padding to 60 bytes.

Give `ethernet.receive` one such frame, padding included, and a payload
buffer. It checks both stations, lengths, the IPv4 header checksum and
any nonzero UDP checksum before copying. Use only the returned payload
length, which can be zero. Drop a frame on `discard`. On `full` the
output is untouched, so the caller can retry with more space.

For DHCPv4, zero a `lease`, choose a fresh `transaction` and call
`solicit` with the station MAC and 342 bytes of frame space. Pass the
server's broadcast OFFER to `configure`, then repeat the pair for
REQUEST and ACK. Retry `solicit` on timeout. A NAK clears the offer.
This client accepts up to 548 bytes of DHCP payload from a server on
this link. It uses no relay or option overload. While `lifetime` is
positive, use `address` as the local IP. Call `tick` with elapsed
seconds. On expiry drop the associated connections and start discovery
again. There is no automatic renewal.

Set the peer IP and call `arp` with `false` to send a 60-byte query.
Pass the reply to `learn` to fill the peer MAC. If `learn` returns
true, the peer asked about our address. Answer with `arp` and `true`.

For a TCP active open, call `dial` with the channel and a fresh initial
sequence number. Call `transmit` for the SYN and again for the ACK after
`accept_segment` processes the SYN-ACK. Supply 310 bytes for outbound
frames and 256 bytes for received data, separate from the input frame.
Queue one chunk of 1 to 256 bytes within the peer window with `queue`,
then `transmit`. Each retry sends only the prefix that fits the current
window. At zero window, `transmit` sends a pure ACK and holds the data
and FIN until the peer advertises space. The caller handles timeouts,
backoff and a retry limit. If a window update is lost, the caller may
reach that limit and have to abandon the connection.

Pass incoming segments to `accept_segment`. Consume exactly the returned
bytes. On an overlapping retransmission the result contains just the
new suffix. A stale ACK leaves the send queue and window unchanged
while new data and FIN still advance the receive sequence.
Send a response to data, duplicates and FIN, even when no new
bytes arrived. An ordinary pure ACK needs no reply. Wait for `pending`
to reach zero before queuing more. This small client expects a peer
that closes first. After `eof`, finish outstanding data and transmit the
FIN until `closed`. A reset also sets `closed`. Use a fresh port for a
new connection. The client has no listener, reassembly queue, window
scaling or congestion window growth.

The [hosted peer](../compiler/tests/stream/peer.py) drives the same
[handler](../compiler/tests/fixtures/runtime/ethernet-stream/root/linktest/linktest.ldn)
as the [Pico size probe](../compiler/tests/stream/pico.ldn). From the
repository root, run the exchange and measure the linked image with

```sh
f=compiler/tests/fixtures/runtime/ethernet-stream
refine compile --library=. --root="$f/root" "$f/main.ldn" -o /tmp/stream-host
python3 compiler/tests/stream/peer.py /tmp/stream-host
refine compile --library=. --root="$f/root" --root=devices --target=cortex-m0 --firmware-entry=start compiler/tests/stream/pico.ldn -o /tmp/stream-pico
arm-eabi-size /tmp/stream-pico
```

The measured RP2040 build used 11,756 bytes of flash and 2,212 bytes of
static RAM, including the 1,514-byte input and 342-byte output buffers.
The RAM figure excludes the stack and device drivers. A separate
Armv6-M emulator run with the 78 exchanges embedded in the image
used 2,872 bytes of stack at the size/auto profile. That observation
includes the replay harness and gives no upper bound for a board driver.

[Executable example](../compiler/tests/fixtures/runtime/ethernet/main.ldn)

## core/net

The network concept, whose connections are readers and writers, and internet addresses with their text.

| Call | What it does |
|---|---|
| `net.connect`, `net.connect_within` | Connect to an address, the second within a limit. |
| `net.listen`, `net.accept` | Listen at an address and take the next connection. |
| `net.send`, `net.receive` | Send and receive on a connection. |
| `net.open_datagram`, `net.send_to`, `net.receive_from` | A UDP socket and its datagrams. |
| `net.parse_address`, `net.append_address` | Read and write `192.0.2.1:80`, `[2001:db8::1]:80` and `[fe80::1%eth0]:80`. |
| `net.resolve`, `net.connect_by_name` | Give a host name's addresses, and connect to the first of them that answers. |
| `net.hosts_lookup`, `net.name_service_of`, `net.ask` | Read a hosts file and a resolver's settings, and ask name servers. |
| `net.set_flag`, `net.set_number`, `net.set_span`, `net.set_linger` | Set a socket's options; `flag`, `number`, `span` and `linger` read them back. |
| `net.join_group`, `net.leave_group`, `net.set_multicast_interface` | Take what is sent to a multicast group, and choose the interface a socket sends to groups through. |
| `net.connect_local`, `net.listen_local` | Unix-domain connections at a path. |
| `net.open_local_datagram`, `net.send_to_local`, `net.receive_from_local` | Unix-domain datagrams. |
| `net.close` | Close a socket. |

### Sockets

The network is one more concept outside `world`, `network`, so an image
that never connects carries none of it.

It is a reader and a writer of its own sockets as well:

- A connection is read and written through `read` and `write`, a line
  reader and a buffered writer among them, whose failures are
  `io_failed`.
- `send` and `receive` say more: `timed_out` when a limit has passed and
  `disconnected` when the peer has gone.
- A `receive` or `read` of zero is the end of what the peer sends.

| Call | Behaviour |
|---|---|
| `listen` | Takes an address and returns a listener. Port 0 asks for a free port, which `local_address` then gives. It may take an address its own closed connections still hold, never one another socket listens at, which is `address_in_use`. |
| `accept` | Takes the next connection. |
| `connect` | Makes one: `refused` where nothing listens and `unreachable` where no route leads. |
| `connect_within` | Makes one as `connect` does, or fails `timed_out` once its limit has passed with no answer, as from a peer that never answers; zero is no limit. |
| `open_datagram` | Binds a UDP socket. |
| `send_to` | Sends a datagram whole. |
| `receive_from` | Gives the next datagram with its `sender`, cutting one longer than the buffer. |
| `shutdown` | Stops `receiving`, `sending` or `both_directions`. |
| `peer_address` | Names a connection's other end. |
| `set_timeouts` | Limits how long a receive, an accept and a send wait; zero for no limit. |
| `set_no_delay` | Turns Nagle's algorithm off. |
| `close` | Closes a socket. |

An address the system does not have, a zone that names none of its
interfaces, or a family it lacks, is `address_unavailable`.

Every call waits as a blocking socket does. `connect` waits as long as
the system does, which is over a minute on Linux; `connect_within` gives
a connection a limit of its own.

One thread can connect to its own listener and send before it accepts,
since the system completes the handshake, but a receive waits for its
peer.

### Addresses

An `address` is a family, `ipv4` or `ipv6`, sixteen bytes, a port and an
IPv6 address's zone.

- `loopback`, `unspecified`, `ipv4_address`, `ipv6_address` and
  `with_port` make one, and `with_zone` gives an IPv6 one a zone.
- `same_address` and `is_unspecified` compare. An address is
  `cmp.equatable` as `same_address` compares, zone included, and
  `cmp.hashable`, so a map keys by addresses.
- `parse_ip` reads `192.0.2.1`, `2001:db8::1` or `fe80::1%eth0`, and
  `parse_address` reads `192.0.2.1:80`, `[2001:db8::1]:80` or
  `[fe80::1%eth0]:80`. Both refuse a leading zero, an empty zone, one
  longer than `zone_room`'s 15 bytes, a zone after an IPv4 address and
  anything else with `invalid_address`.
- `append_ip` and `append_address` write them back as RFC 5952 does: lower
  case, the longest run of zero groups shortened, and an IPv4-mapped
  address in dotted decimal, with the zone as it was written.
- An address is `text.formattable`.

A zone names the interface a link-local address is reached through: its
name, `eth0`, or its number in decimal, `2`.

- The address keeps the zone as text, `zone`'s bytes before the first
  zero, `zone_length` of them, so reading and writing an address needs no
  system.
- The hosted provider looks a name up when the address is used. It names
  the interface again in an address it reads back, a peer's among them.

Nothing here asks a system for a name's address; [Names](#names) does.

### Names

`resolve` writes the addresses a host name has into the caller's slice,
each with the port it was given, and returns how many: as many as the
slice holds, in the resolver's order (D3075).

- A name that is an address's own text, `127.0.0.1` or `::1`, is that
  address. It is read as `parse_ip` reads one, and no one is asked.
- A name no source knows is `unknown_name`. So is one that cannot be a
  host's name: empty, longer than 253 bytes, or with an empty label or
  one longer than 63.
- It waits as a receive does while name servers are asked, which may take
  seconds. Name servers that do not answer are `timed_out`.
- A slice without room holds none, and the count is zero.

Whose resolver answers depends on the system:

| System | Who answers |
|---|---|
| Darwin, FreeBSD, and Linux under `--link=libc` | The C library's `getaddrinfo`. |
| Windows | Windows' own resolver. |
| Linux, linked statically | The provider itself. It reads `/etc/hosts` and, for a name the file lacks, asks the name servers `/etc/resolv.conf` names. |

A static Linux program has no C library, so it asks DNS itself, over the
provider's own network:

- It reads at most three `nameserver` lines, and `timeout:` and
  `attempts:` from an `options` line. Without a server it asks 127.0.0.1;
  without options it waits five seconds and asks twice.
- `search` and `domain` lines are ignored, so a name is asked for as it
  is written.
- It asks for IPv4 addresses and then IPv6 ones, over UDP, and again over
  TCP after a truncated answer.

Under `hosted/events` that program's fibre waits for the name servers as
for any socket, and other fibres run. The C library's resolver and
Windows' hold the thread until they answer: nothing lets the loop wait for
them.

### Connecting by name

`connect_by_name` connects to a host and port (D3076):

- It resolves the name as `resolve` does, to at most sixteen addresses.
- It tries each in the resolver's order until one connects. Each attempt
  has the limit it was given, as `connect_within` limits one; zero is no
  limit.
- When none connects it fails as the last attempt did.

So a listener on 127.0.0.1 alone is reached by `localhost` even where the
resolver gives `::1` first.

The parts a static Linux program resolves with are public, for a program
that reads a hosts file of its own or asks a name server it chooses:

| Call | Behaviour |
|---|---|
| `hosts_lookup` | Adds to a slice the address of each line of a hosts file's text that names a host, as many as fit, each once, in the file's order. Names match in either case, a `#` begins a comment, and a line whose address cannot be read is passed over. |
| `name_service_of` | Reads a `name_service` from `resolv.conf`'s text: the servers at port 53, how long to wait for each answer, at most 30 seconds, and how many times to ask, at most 5. |
| `is_host_name` | Says whether a name can be a host's name in DNS. |
| `ask` | Asks the servers of a `name_service` for a name's addresses over any network. The caller gives the number of its questions, drawn from its entropy. A name a server says does not exist, or one with no address, is `unknown_name`; servers that never answer are `timed_out`. |

[Executable example](../compiler/tests/fixtures/runtime/network-resolver/main.ldn)

### Options

A socket's options are entries by the kind of value an option holds, and
each option is an atom (D3074). `set_flag`, `set_number` and `set_span`
set one, and `flag`, `number` and `span` read it back.

| Option | Set by | What it does |
|---|---|---|
| `reuse_address` | `set_flag` | Lets a socket bind an address and port that earlier connections still hold while they close. Set it before the socket is bound. Every listener of a hosted provider has it already. |
| `reuse_port` | `set_flag` | Lets several sockets bind one address and port, the system sharing what arrives among them. Each sets it before it is bound. |
| `keep_alive` | `set_flag` | Probes an idle connection now and then, and ends it once its peer stops answering. |
| `broadcast` | `set_flag` | Lets a datagram socket send to a broadcast address. |
| `ipv6_only` | `set_flag` | Lets an IPv6 socket take IPv6 alone, never IPv4 through mapped addresses. Every IPv6 socket of a hosted provider is made with it on. |
| `receive_buffer`, `send_buffer` | `set_number` | How many bytes the system keeps for what arrives and for what is sent. |
| `unicast_hops` | `set_number` | How many routers what a socket sends to one address may cross: 1 to 255. |
| `multicast_hops` | `set_number` | How many routers a datagram sent to a group may cross: 0 to 255, and 1, this network alone, until it is set. |
| `keep_alive_idle` | `set_span` | How long a connection with `keep_alive` is idle before its first probe. |
| `keep_alive_interval` | `set_span` | How long such a connection waits between probes. |

- A number is a `u32`. The two hop counts are IPv4's or IPv6's option by
  the socket's family, so a program names one option for both.
- A span is a `time.duration` kept in whole seconds. A part of a second
  is rounded up, and zero is `io_failed`.
- The system rounds a buffer's size, and Linux doubles it, so read it
  back; it is at least what was set.
- An option a system does not have is `unsupported`. Windows has no
  `reuse_port`.
- `ipv6_only` on an IPv4 socket is `io_failed`.

`set_linger` says what a close does with what the socket has sent and the
peer has not yet taken, and `linger` reads it back:

- With `on`, the close waits up to its limit, kept in whole seconds, for
  that to be delivered. A limit of zero resets the connection at the
  close.
- Without, the close returns at once and the system delivers what is left
  on its own.

A datagram socket takes what is sent to a multicast group once it has
joined it:

| Call | Behaviour |
|---|---|
| `join_group` | Joins a group through an interface: for IPv4 the interface's address, for IPv6 the interface its zone names. An unspecified address without a zone lets the system choose. An address that is no group is `address_unavailable`. |
| `leave_group` | Stops taking what is sent to a group `join_group` joined. |
| `set_multicast_interface` | Sends what the socket sends to groups out through the interface named, as `join_group` reads it. An unspecified address gives the choice back to the system; an interface the system does not have is `address_unavailable`. |
| `multicast_interface` | Gives that interface back: unspecified for the system's choice, and an IPv6 one as the address `::` with its zone. |

Two sockets on one host exchange a group's datagrams by sending through
the loopback interface.

`set_no_delay` and `set_timeouts` stay as [Sockets](#sockets) gives them.

[Executable example](../compiler/tests/fixtures/runtime/network-options/main.ldn)

[Executable example](../compiler/tests/fixtures/runtime/network-multicast/main.ldn)

### Unix-domain sockets

A Unix-domain socket is named by a path, a `text.os_string`, where an
internet socket is named by an address (D3077). Accepting, sending,
receiving, shutting and closing are the calls every socket has.

| Call | Behaviour |
|---|---|
| `listen_local` | Listens at a path, which the listener makes. A path that already exists is `address_in_use`. |
| `connect_local` | Connects to the listener at a path. A path nothing listens at is `refused`, whether it is missing or the file of a socket that has closed. |
| `open_local_datagram` | Opens a datagram socket bound to a path, as `listen_local` binds one. |
| `send_to_local` | Sends a datagram whole to the socket at a path. A path no socket is bound to is `refused`. |
| `receive_from_local` | Gives the next datagram and its sender's path, written into room the caller lends. The path is empty for a sender bound to none. |

- A path that is empty, holds a NUL or is longer than the system takes is
  `invalid_address`.
- A listener's path stays after it closes, as the system leaves it. The
  program removes it.
- Windows makes Unix-domain streams and no datagram sockets, so
  `open_local_datagram` is `unsupported` there.

[Executable example](../compiler/tests/fixtures/runtime/network-local-stream/main.ldn)

[Executable example](../compiler/tests/fixtures/runtime/network-local-datagram/main.ldn)

### The fake network

`network_over` makes a `fake.network` over two things the caller
supplies:

- `network_socket` records, each made by `socket_over` from a buffer that
  is its receive buffer;
- a `network_space` whose counters a test reads.

It is a machine of loopback addresses:

- a connection and a datagram arrive at once, whole and in order;
- a datagram no socket takes is lost and counted;
- a call that would wait answers `timed_out` at once, since in one thread
  with no scheduler nothing else runs that could end the wait.

`network_over_turns` makes the same network over a `fibre.turns` the
caller gives it, for a test whose client and server are fibres:

- a call that would wait takes a turn instead, so the other fibres run,
  and looks again;
- it answers `timed_out` only after a whole round in which nothing moved
  anywhere in the network, so nothing it waits for arrived, and never
  while a fibre sleeps on a clock `clock_over_beside` made beside it;
- a call whose socket another fibre closed, or shut for what it waits
  for, while it waited fails `io_failed` when it wakes.

### Which calls may wait

`accept`, `send`, `receive`, `receive_from`, `read`, `write` and
`write_some` are its calls that may wait, and so switch; the others never
do.

`moves` counts what changed something a call may wait for, `turns` the
turns its calls took and `sleepers` the fibres sleeping beside it.

`clock_over_beside` makes a `fake.clock` whose `sleep`, beside a network
that takes turns, takes the network's turns. The clock moves only after a
whole round in which nothing in the network moved, a millisecond at a
time, so sleepers wake in the order of their deadlines while the other
fibres run first (D493).

A test may take IPv6 away with `without_ipv6` and fail a call with
`fail_at`.

It has each addition of the concept, kept in its records (D3078):

- `with_names` gives a network the text of a hosts file, read as
  `hosts_lookup` reads one, and `resolve` answers from it without
  waiting. A network made without names knows none, so every name is
  `unknown_name` to it.
- It keeps every option a socket is given and reads it back as it was
  set, a span in whole seconds. None of them changes what the network
  does.
- A Unix-domain socket keeps its path in its record, so a path is shorter
  than `fake.path_room`, 32 bytes. The network has no files, so a path is
  in use while a socket bound to it is open.
- A datagram socket joins one group at a time, through the unspecified
  address or a loopback one. A datagram to a group goes to every socket
  that joined it at the port.
- A datagram from a socket bound to the unspecified address arrives from
  the loopback address of its family, as a system fills in the address a
  datagram leaves by. An answer to it therefore finds its way back.

[Executable example](../compiler/tests/fixtures/runtime/network-fake-names/main.ldn)

[Executable example](../compiler/tests/fixtures/runtime/network-fake-turns-exchange/main.ldn)

Addresses are read and written on Cortex-M0 as on a hosted system.

[Executable example](../compiler/tests/fixtures/runtime/network-addresses/main.ldn)

## core/diag

Bounded diagnostic storage and streaming diagnostics through a writer capability.

Severity is the atom set `warning | error`, so a `match` over it is
checked for both.

| Log | Made by | Behaviour |
|---|---|---|
| bounded | `diag.new` | Stores at most its fixed number of entries, and drops messages exceeding 256 bytes. It counts dropped entries and remembers error diagnostics even when they are dropped. |
| streaming | `diag.stream` | Holds a copy of an erased writer and a file. Writes each note as `W:` or `E:`, the decimal byte offset, `:` and the message, and propagates I/O failure. |

[Executable example](../compiler/tests/fixtures/runtime/library-shared-diag/main.ldn)

## core/log

Structured logging: each record has a level, a message and typed
key-value fields, and goes to a handler the caller passes. Nothing is
kept in global state (D6484). `core/diag` is different: it collects the
parser's and checker's notes at their source positions.

A stream sink formats each record it accepts and writes it as one line:

```landin
    out_writer: any io.writer = any(addr host)
    mut kv_stream := log.stream_over(out_writer, io.out(host), log.info,
                                     log.key_value)
    try log.emit(addr kv_stream, log.debug, "filtered out", [])
    name_utf8 := try text.from_bytes("alice smith")
    try log.emit(addr kv_stream, log.info, "user login",
                 [log.utf8_str("user", name_utf8), log.int("id", -42),
                  log.uint("tries", 3), log.hex("flags", 0xdead),
                  log.flag("admin", false), log.float("ms", 1.5),
                  log.str("empty", ""), log.str("note", "a=b\"c\nd")])
```

The sink's minimum threshold is `log.info`, so it drops the `debug` record
and writes the `info` one:

```text
level=info msg="user login" user="alice smith" id=-42 tries=3 flags=0xdead admin=false ms=1.5 empty="" note="a=b\"c\nd"
```

### Levels, fields and time

- The levels, in order, are the atoms `trace | debug | info | warn |
  error`; `log.allows`, `log.level_rank` and `log.threshold_rank` compare
  them. A `threshold` adds `off`, which silences a sink. `parse_level`
  and `parse_threshold` read level names in any ASCII case.
- A field, `log.field`, borrows its key bytes and holds a typed payload.
  `log.str`, `log.utf8_str`, `log.int`, `log.uint`, `log.hex`, `log.flag`
  and `log.float` make one.
- `log.emit_now` reads a `time.wall_clock` only when the sink is enabled
  at the record's level.
- A timestamp is written as UTC RFC 3339 truncated to milliseconds for
  the years 0000 to 9999, as an ISO 8601 expanded-year moment outside
  them within `core/date`'s range, and as decimal Unix seconds beyond it.

### The two formats

`key_value` writes logfmt and `json_lines` writes RFC 8259 JSON, one
record a line. Both keep valid UTF-8 and replace malformed or truncated
UTF-8 bytes with the escape `\ufffd`. `json_lines` writes the non-finite floats as
quoted strings: `NaN`, `inf` and `-inf`.

### Sinks and adapters

A sink is any `log.handler`. Code takes one statically, as `target: type
is log.handler`, or dynamically, as `any log.handler` through
`log.erased_over`.

| Sink or adapter | Made by | Behaviour |
|---|---|---|
| stream | `log.stream_over` | Formats each accepted record in `key_value` or `json_lines` into a stack buffer of `stream_line_capacity`, 512 bytes including the `\n`, and writes it in one call to an `any io.writer` and `io.file`. A longer record fails with `io.io_failed` without calling `write`. |
| buffer | `log.buffer_over` | Formats into a caller-supplied `[]mut u8` with no allocation. A record that does not fit is rolled back and counted in `buffer_dropped`; `buffer_written` and `buffer_dropped` both saturate at the `usize` maximum. |
| memory | `log.memory_new` | Keeps up to a fixed `capacity` of structured records without allocating, for a test or firmware to inspect by level, message and field key. It truncates messages at 128 bytes, keys at 32 and text values at 64, and keeps at most 8 fields per record; `memory_dropped` saturates at the `usize` maximum. |
| discard | `log.discard_sink` | Rejects every level and does no work. |
| filtered | `log.filter_over` | Forwards to an inner handler only the records at or above a minimum `threshold`, which `log.set_threshold` changes. |
| scoped | `log.scope_over` | Puts caller-owned prefix fields before every record it forwards, on the stack, up to `scoped_field_limit`, 32 fields. |
| tee | `log.tee_over` | Forwards each record to `first` and then `second`, checking each handler's `enabled`. When `first` returns `io.io_failed` it fails at once, without calling `second`. |
| erased | `log.erased_over` | Adapts an `any log.handler`, so generic helpers and adapters compose over sinks chosen at run time. |

[Executable example](../compiler/tests/fixtures/runtime/library-shared-log/main.ldn)
and [hosted example](../compiler/tests/fixtures/runtime/log-structured/main.ldn).

## core/test

The capability `refine test` hands each test routine, and the report lines
it writes for the runner.

A test is `test_NAME: (inout each: test.case) -> none` in a `*_test.ldn`
file of the module it tests (spec.md, "Tests"). A failed check records the
call site through `caller` and the test goes on, so one run reports every
check that did not hold.

- `check`, `failure`, `equal_u64`, `equal_i64` and `equal_bytes` fail the
  test at the line that called them; the equalities report both values.
- `failed` says whether a check of the running test has failed, so a test
  can stop before a step that needs the earlier ones.
- `start`, `begin_test`, `end_test`, `returned` and `close` drive a run.
  `refine test` calls them from the harness it generates; a program that
  drives tests itself supplies its own `line_writer`.
- With `stop_at_failure`, for firmware with nowhere to write, the first
  failed check stops the program at its call site, as `panic.require` does.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-test/main.ldn)

## core/panic

The compiler's five panic atoms and their shared panic-kind domain.

Checked range, arithmetic and conversion faults, and an unreachable path,
use these atoms.

An entry-module panic handler has the language-specified nonreturning
signature. A panic is distinct from a recoverable allocator or I/O error.

`panic.require(holds)` is C's `assert`: when `holds` is false it stops
the program as a failed check does, and the stop is reported at the line
that called `require`. The compiler fills its `caller` parameter, a
`panic.call_site`, with the place of the call. A check of your own takes
a `caller` parameter of that type too and passes it on,
`panic.require(holds, where: where)`.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-panic/main.ldn)

## core/data

The shape every serialization format's reader and writer has, code
written once over it for any format, and a tree of values in storage the
caller gives (D6505). A format conforms to `data.reader` and
`data.writer` with its own functions; each format's section says how.

### Reading a record

Reading a record names the keys it wants and skips the rest, in whatever
order they come:

```landin
read_settings: (r: type is data.reader, escaping into v source: ptr mut r,
                inout v: settings) -> none ! data.refused =
    mut opened := try r.begin_record(source)
    loop do
        another := try r.more(source, opened)
        break when not another
        name := try r.key(source)
        if data.named(name, "name") then
            v.name = try r.text(source)
        elsif data.named(name, "rate") then
            rate := try r.unsigned(source)
            fail data.refused when rate > 0xffff
            v.rate = u32(rate)
        elsif data.named(name, "offset") then
            v.offset = try r.integer(source)
        elsif data.named(name, "on") then
            v.enabled = try r.boolean(source)
        else
            try r.skip(source)
        end if
    end loop
    try r.end_record(source, opened)
end read_settings
```

The bytes `key`, `text` and `bytes` give are valid until the reader's
next call unless the format lends its input, as the small MessagePack this
example reads does; to keep text from any other reader, copy it or read
into a tree. Text a reader gives is lent from the reader, so the reader is
declared before the value that keeps it. Writing gives each record's or list's
count first, `w.begin_record(target, 4)`, then `w.key(target, "rate")` and
the value before each member, and `w.end_record(target)`.

### The concepts

| Concept entry | Reads or writes |
|---|---|
| `peek` | the kind of the next value: `data.record`, `list`, `text`, `bytes`, `integer` (negative), `unsigned` (non-negative), `float`, `boolean` or `nothing` |
| `begin_record`, `begin_list` | a reader's return a `data.frame`, whose `count` is the members or items that follow, or `data.unknown`; a writer's take that count |
| `more`, `end_record`, `end_list` | whether another member or item follows; leaving, past whatever was not read |
| `key` | a member's key, before its value |
| `text`, `bytes`, `integer`, `unsigned`, `float`, `boolean`, `nothing` | one value; a non-negative integer reads as `integer` too while it fits an `i64` |
| `skip` | passes one value and everything inside it |
| `position` | where a reader is: `offset` in bytes, and `line` and `column` from 1 for a format with lines, 0 for one without (D6507) |

A reader fails `data.refused` and stays at the byte it refused, or at the
end of an input cut short, where `position` points; a writer fails `data.refused` for a value its format
cannot carry and `data.full` when its output has no room.

`data.copy` makes a recursive call for each nested record or list.
`data.read` uses the same traversal to fill a tree. Budget call stack for
the deepest input you accept, even when you supply all the node storage.
A small firmware or fibre stack can run out before the reader reaches its
nesting limit.

### A tree in your storage

Reading value by value from the input, as the example above does, is
immediate mode. Retained mode (D6506) reads into a `data.tree` over a slice of
`data.node` and a slice of bytes the caller gives, `data.over(nodes,
store)`, and allocates nothing; storage for nodes may be `zeroed`.

| Call | What it does |
|---|---|
| `data.read(source, addr tree)` | reads the next value of any reader into the tree and returns its node |
| `data.write(addr tree, at, target)` | writes the value at node `at` to any writer |
| `data.copy(source, target)` | copies one value from any reader to any writer with no tree; a writer that must know a count refuses a reader's `unknown`, which goes through a tree instead |
| `data.member(addr tree, at, "key")`, `data.item(addr tree, at, i)` | the member with a key, wherever it was written, or the item at a place; `data.missing` when there is none |
| `data.kind_of`, `count_of`, `key_of`, `text_of`, `integer_of`, `unsigned_of`, `float_of`, `boolean_of` | a node's kind, count, key and value |
| `data.first(addr tree, at)`, `data.after(addr tree, at)` | a record's or list's first member or item, and the node after a value |
| `data.read_at(addr tree, at)` | a `data.cursor`, a `data.reader` over one value, so code that reads a format reads the tree |
| `data.nodes_used`, `data.bytes_used`, `data.clear` | the storage the tree holds, and emptying it |

A tree is itself a `data.writer`, so the code that writes a format writes
into one. It copies each key and text, so it outlives the reader that
filled it, and it fails `data.full` when its nodes or bytes run out.

To require distinct keys as you write a record, call
`mut names := data.begin_names(addr tree)` just after `begin_record`.
Before each key, call `data.index_name(addr tree, names, key)`. If it
returns false, the key has already appeared in this record. Call
`data.finish_names(addr tree, names)` before `end_record`. Each open
record needs its own index. The index borrows fields of completed
members, so only append to the tree until you finish the index. Discard
the partial tree on a duplicate or a write failure.

### What generic code costs

Because a format conforms with its own functions, a function written against the
concepts compiles, for each format, to the calls it would make if it
named the format wherever `--specialize` specializes its instance: under
`all` when the tables are proven, and under `auto`, the default, when the
instance is also the only one or worth its growth. The build report's
`left_indirect` names each call still made through a table, as
`any data.reader` makes them.

A tree filled and read on firmware is in
[the tree example](../compiler/tests/fixtures/runtime/library-shared-data-tree/main.ldn).

[Executable example](../compiler/tests/fixtures/runtime/library-shared-data/main.ldn)
and [hosted example](../compiler/tests/fixtures/runtime/data-serdes/main.ldn),
whose JSON and MessagePack readers and writers show a format's side.

## core/data/xml

XML 1.0 (Fifth Edition) and Namespaces in XML 1.0, with no heap
allocation (D6565): a streaming pull-parser and writer, a document tree
in storage the caller gives, and an optional projection into
`core/data`'s `data.reader` and `data.writer` for data-oriented XML.

| Call | What it does |
|---|---|
| `xml.parse(source, stack, bindings, attrs, scratch)` | makes an immediate pull-parser over `source` using caller-provided slices (`xml.frame`, `xml.binding`, `xml.attr_slot`, `[]mut u8`) |
| `xml.parse_raw_utf8(source, stack, bindings, attrs, scratch)` | reads UTF-8 XML without namespace processing. Colons belong to names, `local` holds the entire name and `xmlns` declarations are ordinary attributes. The bindings slice may be empty |
| `xml.next(addr p)` | pulls the next event (`start_element`, `end_element`, `text`, `cdata`, `comment`, `processing_instruction`, `end_document`); empty elements yield `start_element` followed by `end_element` |
| `xml.attribute_at`, `attribute_named`, `attribute_ns`, `namespace_at` | inspects attributes and `xmlns` declarations on the current `start_element` |
| `xml.depth`, `xml.position`, `xml.skip_element` | current nesting depth, byte/line/column position, and skipping to the matching `end_element` |
| `xml.write_over(out, stack)`, `write_declaration`, `start_tag`, `write_attribute`, `write_namespace`, `write_text`, `write_cdata`, `write_comment`, `write_pi`, `end_tag`, `finish` | immediate streaming XML 1.0 writer over caller storage, escaping values and refusing malformed or unbound-prefix XML |
| `xml.copy_events(addr p, addr w)` | streams an entire document from a parser to a writer with no document tree |
| `xml.document_over(nodes, attrs, namespaces, store)`, `read_document`, `write_document`, `clear_document` | a retained document tree, a Document Object Model (DOM), in caller storage, cleared on failure, preserving namespaces, attributes, mixed content, CDATA, comments, processing instructions and ordered duplicate children |
| `xml.child_named`, `child_ns`, `next_child_named`, `node_attr`, `node_attr_ns`, `element_text` | queries retained DOM elements, attributes and ordered duplicate children |
| `xml.data_read_at(addr doc, at)`, `xml.data_write_over(addr w, root, item)` | `xml.data_cursor` (`data.reader`) and `xml.data_writer` (`data.writer`) projecting data-oriented XML (`@name` attributes, `#text` for attribute-bearing text, child elements and leaf scalars) into `core/data` |

### Failures, positions and what is refused

- Errors use `data.refused`, `data.full` and `data.missing`.
- `xml.position` gives the parser cursor as a `data.position`, with a
  zero-based byte offset and line and column from 1.
- When `xml.next` returns `data.refused`, `xml.fault(addr p)` gives the
  reason in `why` and the diagnostic position in `at`. For an unsupported
  encoding this points at `encoding` while the cursor is past the quoted
  value. The `detail` field borrows the offending name or declaration
  value when available. For `xml.invalid_name_start` and
  `xml.invalid_name_char`, `scalar` identifies the offending code point.
  For `xml.wrong_close`, `detail` names the end tag and `element` and
  `opening` identify the start tag.
- With `xml.parse_raw_utf8`, the first call to `xml.next` checks the whole
  input for UTF-8 and XML character errors before checking the structure.
  The namespace-aware `xml.parse` checks characters as it reads events.
- The data cursor caps attribute keys at 64 bytes including `@`. It
  refuses non-whitespace text alongside child elements. The data writer
  caps every key at 64 bytes. It can write both `#text` and child
  elements. Write attributes before either.
- `<!DOCTYPE>` and custom entities of a document type definition (DTD)
  are refused.
- The XML declaration is consumed during parsing. `copy_events` does not
  emit it and the DOM does not store it, so call `write_declaration`
  before them when it is wanted.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-xml/main.ldn)
and [hosted example](../compiler/tests/fixtures/runtime/data-xml/main.ldn).

## core/json

JSON as RFC 8259 defines it: a validator, a reader and a compact writer
over slices the caller gives, the reader and writer conforming to
`core/data`'s concepts.

Use `json.validate(input)` to check a whole RFC 8259 document without
converting its numbers or saving its strings. To read values, start with
`json.read(input, scratch)`, read one value through `data.reader` and call
`json.finish` to reject any extra input beyond trailing whitespace. When
a reader call fails with `data.refused`, `json.fault(addr source)` gives
the `reason` and zero-based byte `offset` of the fault. The reason is empty
before the first refusal. An unclosed string points to its opening quote,
even when the reader reached the end of the input. Use `json.position` for
the current cursor, with a zero-based byte offset and one-based line and
byte column. CRLF counts as one line break.

The executable example reads a document twice, once copying it straight
to a writer and once into a tree:

```landin
    mut scratch: [32]u8 = zeroed
    mut out: [256]u8 = zeroed
    mut source := json.read(input, scratch)
    mut target := json.write(out)
    try data.copy(addr source, addr target)
    try json.finish(addr source)
    ok = data.named(out[0..<json.written(addr target)], expected)
    return when not ok

    mut nodes: [16]data.node = zeroed
    mut store: [64]u8 = zeroed
    mut tree := data.over(nodes, store)
    mut again := json.read(input, scratch)
    root := try data.read(addr again, addr tree)
    try json.finish(addr again)
```

- An object reads as a `data.record` and an array as a `data.list`.
- Strings must be UTF-8. A string without escapes borrows the input. An
  escaped key or value, including a surrogate pair written as two
  Unicode escapes, decodes into the scratch bytes you supplied. Give it
  room for the longest decoded string and copy it before the next reader
  call.
- Unpaired surrogates are refused. The streaming reader and writer allow
  repeated names and up to 128 open containers.
- `json.write(output)` starts a compact document. For one member or element
  per line, use `json.write_indented(output, width)` with a positive `u8`
  number of spaces per level. Zero keeps the compact form. Neither writer
  adds a final newline. Take the first
  `json.written(addr writer)` bytes on success.
- Use `json.write_text(addr writer, value)` for UTF-8. Like `json.write_key`,
  it refuses malformed UTF-8 and writes control bytes as six-byte Unicode
  escapes. For display text such as a file name that may contain invalid
  bytes, use `json.write_text_lossy(addr writer, value)`. It preserves valid
  UTF-8 and emits `\ufffd` for each invalid byte. It uses `\b`, `\f`, `\n`,
  `\r` and `\t` where possible. Keep the original bytes separately if you
  need them back.
- For ASCII output, `json.write_text_ascii(addr writer, value)` refuses
  malformed UTF-8 and uses the same short control escapes. Each non-ASCII
  scalar becomes a lowercase `\uXXXX` escape or a pair of escapes for
  UTF-16 surrogates above U+FFFF. Use `json.write_key_ascii` for the
  same escapes in member names. All writers report `data.full` if the
  output is too small.
- A fraction or exponent selects a float in `data.copy`. Other numbers
  must fit `i64` for negatives or `u64` for nonnegative integers. The
  float reader and writer use `core/text` for binary64 round trips.
- JSON has no representation for infinities, NaNs or byte strings.

For a protocol that requires unique names and exact number spellings,
use `root := try json.read_document(addr source, addr tree, maximum)`.
It checks trailing input itself and refuses a repeated name in the same
object after decoding escapes. The last argument limits open containers
to the smaller of `maximum` and 2,000, counting containers already open
at the reader's current depth. For example, with one array open, a
`maximum` of 2 allows one more container. Zero permits a scalar root
only. Each level uses a recursive call, so choose a limit that fits the
available stack.
On failure discard the partial tree.

In this mode every number occupies a `data.bytes` node, a kind JSON
otherwise never uses. Read its decimal token with `data.text_of`.
For example, `-0` keeps its sign and `1e400` needs no conversion to
binary64. A quoted number remains `data.text`. Use
`json.safe_integer(addr tree, at)` for a field that requires an integer
token between −9,007,199,254,740,991 and 9,007,199,254,740,991 inclusive.
It returns `data.refused` for other values, including fractions and
exponents. Choose the ordinary reader for conversion to a JSON writer,
which cannot write byte strings.

[Executable example](../compiler/tests/fixtures/runtime/codec-json/main.ldn)
shows both immediate and retained use.

## core/csv

Rows of RFC 4180 CSV, read and written over slices the caller gives. A
row is a `core/data` list of UTF-8 text fields.

Use `csv.read(input, scratch, delimiter)` and `csv.write(output, delimiter)`
for RFC 4180 rows. Pass `u8(',')` for comma. For another separator,
pass a printable ASCII byte other than double quote, such as `u8(';')`,
or use `u8('\t')` for tab. While `csv.has_row` holds, `data.copy`
streams one row. Use `data.read` and `data.write` to keep a row in a
caller-supplied tree. The caller interprets headers and checks column
counts.

### Reading field by field

For individual fields, call `csv.begin_row`, then `csv.field` while
`csv.more` holds and finally `csv.end_row`.

- A doubled quote decodes into scratch, which must fit that entire
  decoded field. Other fields borrow the input.
- The reader accepts CRLF and a final row without a terminator. Bare LF
  and bare CR are refused as row endings. Quoted fields may include
  either.
- Both reader and writer refuse DEL and other ASCII controls, including
  tab even in quotes unless tab is the delimiter.
- A malformed row or short scratch reports `data.refused`. Inspect
  `csv.position` on error. It scans the consumed prefix, so calling it
  for every field can take quadratic time.

### Writing

Call `csv.start_row` with a positive count or `data.unknown`, then
`csv.write_field` for each field. `csv.finish_row` emits CRLF. Use the
first `csv.written` bytes on success and discard partial output on
failure.

[Executable example](../compiler/tests/fixtures/runtime/codec-csv/main.ldn)

## core/toml

TOML 1.0, in storage the caller gives: a reader that pulls one event at
a time or keeps the whole document for lookup, a writer, and conversion
through `core/data`.

### Reading

Read TOML 1.0 with `toml.read(input, nodes, store, keep)`. The reader
borrows the UTF-8 input and two separate writable slices.

- With `keep` false, pull one event at a time with `toml.next`. It
  returns an index and a closing flag. Zero ends the document. A header
  selects a table, a scalar supplies a value and an array or inline table
  gives both an opening and a closing event. Inspect each event before
  advancing. Use `toml.finish` to check the rest of the input.
- With `keep` true, call `toml.finish` before looking up values in any
  order. Start at index zero, the root table. `toml.member` looks up a
  decoded key, returning zero if absent. To visit a container's children
  in order, scan indices from one up to but excluding `toml.count` and
  select those whose `toml.parent` is the container.

In either mode, `toml.key` gives the decoded name. `toml.value` gives the
kind tag and the decoded `i64`, `f64` or boolean. `toml.content` gives
decoded string bytes or the source spelling of a bare value, preserving
time offsets and fractional digits.

- Offset date-times with second 60 must match a UTC leap second in the
  [IERS table](https://hpiers.obspm.fr/iers/bul/bulc/Leap_Second.dat)
  through Bulletin C 72. Later insertions need a table update.
- Local times and local date-times have no offset, so seconds from 0 to
  60 are accepted.
- The reader refuses a leading UTF-8 byte order mark.

### Storage and failures

Both modes index names to detect redefinitions.

- Allow one node for the root, one per named value or implicit parent and
  one per array element.
- Immediate mode reuses ordinary array item storage and the children of
  closed inline tables. It keeps entries for each `[[table]]` element and
  its named members.
- Lookup scans siblings, so checking distinct keys in one wide table can
  take quadratic time.
- Keep room in the byte store for decoded names and retained strings plus
  the longest bare token or temporary decoded string.
- A shortage reports `data.full`. Syntax and range errors report
  `data.refused`. Stop on failure.
- `toml.position` gives the reader's byte, line and byte column by
  scanning the consumed prefix. The initial UTF-8 check happens at byte
  zero.

### Writing

Start a writer with `toml.write(output)`. Append individual assignments
with `toml.write_string` and `toml.write_scalar`, or use `toml.copy` on
a fresh reader to preserve comments and layout while rewriting scalar
values. `toml.write_document` emits a retained document as root
assignments with quoted keys, nested inline tables and arrays. Only
`toml.copy` reproduces headers. Take the first `toml.written` bytes only
on success.

### Converting through core/data

For [cross-format conversion](../compiler/tests/fixtures/runtime/codec-toml-cross/main.ldn),
`toml.data_read(addr doc)` finishes a retaining reader and returns a
`data.reader` cursor. Keep the document and its storage intact while
using the cursor. Tables become records and arrays of tables become
lists of records. Dates and times become text with the original spelling.
Copying that text back produces a string. Use the native writer to keep
temporal types.

To write a nested document with `data.copy`, start with an empty TOML
writer and call `toml.data_write_over(addr out, frames, keys)`. Supply
one `toml.write_frame` per open container and one `toml.key_span` per
key already written in all open records. A short workspace reports
`data.full`. The writer requires one root record. It refuses duplicate
keys, byte strings, null and unsigned values above the `i64` maximum.

### Conformance

To reproduce the TOML 1.0 checks, run the following from the repository
root in the development shell, with a built compiler.

```sh
git clone https://github.com/toml-lang/toml-test.git /tmp/toml-test
git -C /tmp/toml-test checkout 96fd088448ec0f4d9f061c730ed7854399c46faf
scripts/toml/check.sh "compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine" /tmp/toml-test
```

The check compares each mode's output with the typed JSON expectations
and requires a syntax refusal for every invalid input. It also runs a
[one-program adapter](../scripts/toml/manifest.ldn) that reads TOML
`owner` and `program` strings. Each must start with a lowercase ASCII
letter and contain 1 to 64 lowercase ASCII letters or digits. The adapter
accepts up to 4,095 input bytes. The driver checks reserved names.
It writes a [native manifest](refine.md) for `refine build`. The driver
continues to read the keyword syntax of `landin.package`.

[Executable example](../compiler/tests/fixtures/runtime/codec-toml/main.ldn)

## core/glyphs

For a small panel, call `g := glyphs.lookup5x7(scalar)` and then
`glyphs.draw(g.entry, g.mask, pixels, dest, x, y, scale, colour)`.
The pen marks the top left. At scale 1, advance six pixels per character
and eight per line for 21 columns and eight lines on a 128 by 64 panel.
The extra column and row stay untouched. Clear the cell before replacing
text on an opaque background.

The bundled alphabet covers printable ASCII (32 through 126). All other
inputs, including invalid scalars, select the U+FFFD diamond. Read
`g.entry.scalar` to see which character you got. The 480-byte table
stores five one-bit columns per character. Lookup expands one character
into 35 coverage bytes in the returned value without allocating.
[The panel fixture](../compiler/tests/fixtures/runtime/library-shared-glyphs-bitmap/main.ldn)
draws every character into a monochrome cell.

For a custom set, keep two arrays alive. Store one
`glyphs.glyph` per Unicode scalar in strictly increasing scalar order.
Each `offset` indexes the second array, a pool of coverage bytes. Starting
there, store `height` rows of `width` bytes from top left, without padding.
Zero leaves a pixel alone and 255 applies the full ink opacity. A space
can have zero width and a nonzero advance.

Call `glyphs.lookup(table, scalar)` to get an entry by binary search.
An absent or invalid scalar gives `glyphs.missing`. The caller decides
what to draw in its place. With the pen at `(x, y)`, call
`glyphs.draw(entry, masks, pixels, dest, x, y, scale, colour)`.
The mask starts at `(x + left × scale, y + top × scale)`, with positive
y down. Each sample covers a square of side `scale`. For the next glyph,
move the pen right by `advance × scale` pixels.

Set `dest.width` and `dest.height` to the supplied buffer's dimensions in
pixels, `stride` to the byte distance between row starts and `first` to
the global y of its first row. Use zero for a full image. Keep the same
pen coordinates for every strip. Keep the masks separate from the output.
The renderer clips to the supplied rectangle and composites straight
`0xRRGGBBAA` ink over destination pixels using `graphics.over`.

- `glyphs.rgba8` stores straight red, green, blue and alpha bytes.
- `glyphs.rgb565` stores little-endian words with red in the high five
  bits. It expands channels to the nearest byte value before blending
  and takes the high 5, 6 and 5 bits of the result.
- `glyphs.mono` stores the leftmost pixel in the high bit of each row's
  first byte. A set bit means white. The blended pixel becomes white
  when 299R + 587G + 114B reaches 128000.

A zero scale, short mask, unknown format, empty or undersized destination,
short stride or a width, height or first row above 100000000 gives
`glyphs.invalid` before any write.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-glyphs/main.ldn)

The example compares whole images and one-row strips at two scales.

## core/can

Implement `can.controller` on a device handle. The driver owns the queues,
bit timing, error confinement and restart sequence. Call `can.send` with
an 11-bit identifier or set `extended` for 29 bits. Set `length` to the
number of data bytes, zero through eight. For a remote frame set `remote`
and give the requested length. Ignore the data bytes on a remote frame.

A successful send queues a copy. Arbitration can delay delivery.
`can.wins` compares the leading eleven bits first. On equal prefixes
the standard frame wins, even a standard remote request. Within a format,
a data frame wins over a remote request with the same identifier.
Neither wins a tie. Avoid concurrent sends with identical arbitration
fields and different data.

Pass `can.configure` a slice of filters. Each compares only the bits
set in its mask and requires the same identifier format. Either data or
remote frames can match. Any matching filter admits the frame. An empty
list accepts everything. Filtering affects delivery to `can.receive`,
which reports `can.empty` when the queue is empty.

Check `can.state` after `can.offline`. Request `can.restart` from
`can.bus_off` and wait for the device to report participation again.
A passive controller can still send. The example uses eight transmit
slots, sixteen receive slots and four filters per node. It injects
bus-off, retains pending frames and models restart by counting groups
of eleven recessive bits. A hardware provider must specify its own
queue retention and overflow behaviour.

The simulated logger expects these transfers in order. The identifiers
and bytes are hexadecimal. Check both the bus trace and the logger's
receive queue, since an observer on the wire sees even a rejected frame.

| Sender | Identifier | Byte | Receiver observation |
| --- | --- | --- | --- |
| B | 123 | AA | A accepts the arbitration winner |
| A | 321 | 55 | B accepts the retry |
| B | 321 | 55 | A filters out the standard frame |
| B | 00000321 (extended) | 55 | A accepts the extended frame |
| B | 123 | AA | A receives the pending frame only after B recovers |

[Executable example](../compiler/tests/fixtures/runtime/library-shared-can/main.ldn)

## core/display

Use a zeroed `display.cursor` and a byte buffer large enough for at
least one row of your widest update. Implement `display.source` on your
scene. Its `pixel` operation returns opaque RGB at absolute panel
coordinates. The renderer packs each pixel directly into the buffer.

Keep a bounded array of `display.rect` in your application. Pass only
the populated prefix. If another change would overflow the array, replace
the list with one full-panel rectangle. Supply nonempty rectangles within
the panel. Overlaps are sent twice. Keep the scene, format and list fixed
during the update, separate from the cursor and pixel storage.

Call `display.render(picture, format, dirty, state, bytes)` until
`used` is zero. Each call handles one rectangle or as many of its
remaining rows as fit. The rows are tightly packed from the top left of
`area`. Send just `bytes[0..<used]` to that window. A device provider
can poll or start DMA. It handles cache maintenance, barriers and device
errors. Keep the buffer alive and unchanged until the provider confirms
completion, then call `display.complete(state)`. Rendering again first
returns `display.busy`. This check depends on using the same cursor.
Retry a failed transfer from the pending bytes before releasing them.

Choose `display.rgb565` for two bytes per pixel, most significant byte
first. For `display.gray`, the renderer rounds the weighted sum of red,
green and blue with weights 0.299, 0.587 and 0.114 to a byte.
`display.mono` sets a bit for gray values of 128 or more. Each row
starts at the high bit of a new byte. Ignore padding at the right edge.

For a monochrome panel, you can draw directly into a zeroed strip
without a pixel callback. Call `display.mono_rect(strip, area, ink, bytes)`
once per rectangle in drawing order. Both rectangles are nonempty
`display.rect` values in panel coordinates. Use an area of height one
for a horizontal span. The call sets bits for true and clears them for
false, preserving everything outside the intersection, including padding.
An empty rectangle, an unrepresentable last coordinate or a short
buffer returns `display.invalid` before any write. Keep padding zero and
finish drawing before starting the transfer.

Before submitting a strip, call
`display.paint(engine, format, area.width, area.height, rgb, opacity, bytes)`
to fill it or blend a solid colour over it. Use `0x00RRGGBB` and an
opacity from 0 (leave unchanged) to 255 (fill). Never paint while a
transfer is reading this buffer. The operation checks that the strip
fits and passes only its bytes to the device.

Implement `display.painter` on the device. Its `paint` method returns
true when the result is ready for use, including any cache maintenance.
To decline an operation, leave the bytes untouched and return false.
Software then performs the operation. Both paths must round
`(old * (255 - opacity) + new * opacity) / 255` to the nearest integer
per channel. For RGB565, truncate the source to 5, 6 and 5 bits before
mixing. For gray and monochrome, use the luminance above. Expand
monochrome destination bits to 0 or 255, threshold the result at 128
and preserve row padding.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-display/main.ldn)

The example updates two rectangles on a simulated panel. A gray device
accepts fills and one blend weight. The example checks those results
against software and exercises fallback for both other formats.

Two standalone programs check every output byte against a reference.
These measurements include the checker on
the Cortex-M0 reference at none/off. Total RAM counts static bytes plus
observed stack use. The linker reserves 4,096 stack bytes in each image.

| Program | Pixel storage | Static RAM | Observed stack | Total RAM | Flash | Pixel bytes sent to checker |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [320 by 240 RGB565 in eight-row strips](../compiler/tests/display/rgb.ldn) | 5,120 | 5,140 | 1,000 | 6,140 | 5,828 | 153,600 |
| [128 by 64 monochrome in one frame](../compiler/tests/display/mono.ldn) | 1,024 | 1,044 | 912 | 1,956 | 5,220 | 1,024 |

To reproduce the comparisons from the repository root, set `REFINE` to
the compiler and `TOOLS` to the installed embedded tool directory.
Each program should return 42 on each target.

```sh
out=$(mktemp -d)
set -- --refine "$REFINE" --tools "$TOOLS" --root . --profile none-off \
    --program compiler/tests/display/rgb.ldn --program compiler/tests/display/mono.ldn
python3 environments/cortex-m/backend_corpus.py "$@" --output "$out/arm-rv" \
    --level armv6-m --level rv32imac
python3 environments/xtensa/corpus.py "$@" --output "$out/xtensa" --chip esp32
```

## core/window

Keep your scene independent of the window system. Pass it a
`window.event` for each input, then draw into your own contiguous
straight RGBA8 bytes. Rows start at the top. On `window.resize`, call
`window.fit(event, lenof pixels)` before drawing. It returns the backing
width and height in pixels and the scale in units of 1/256 pixel per
logical point. An empty extent, nonpositive scale or short buffer fails
with `window.invalid`. Skip presentation until a resize fits.
Use `window.pixel(view, position, delta)` to add a scroll delta to a pointer
coordinate and round down to the containing pixel, including negative positions.

The event's `kind` determines its three signed words `a`, `b` and `c`.
Unused words are zero.

| Kind | Payload in order |
| --- | --- |
| `resize` | backing width, height, scale |
| `pointer` | x and y from top left in 1/256 points, primary button down (1 or 0) |
| `key` | provider key code, down (1 or 0), modifiers |
| `text` | one committed Unicode scalar |
| `focus` | gained (1) or lost (0) |
| `scroll` | horizontal and vertical deltas in 1/256 points, positive right and down |
| `redraw` | none |
| `button` | button identity, down (1 or 0), modifiers |
| `message` | none, inspect the native message |
| `wake` | none, the requested time has arrived |
| `close` | none, the user asked to close the window |

Combine `window.shift`, `ctrl`, `alt` and `meta` as bits 1, 2, 4 and 8.
A button transition follows a pointer sample. Read `button.a` for
`primary` (1), `middle` (2), `secondary` (3) or a provider-specific number.
The pointer's third word still describes only the primary button.
Older adapters can leave modifiers zero and send just the pointer sample.

Implement `window.client` to let a platform loop call your `frame` once
per event. The callback receives your state, a `window.native` value,
the event, monotonic milliseconds, an inout timer and your pixel slice.
Return `paint` to present the pixels and `stop` to leave the loop after
any requested presentation. You can decline a close request.
Call `window.wake_at(alarm, now + 16)` to request a frame in 16 ms.
It replaces the previous request. Assign `zeroed` to cancel.
A loop uses `timeout` for a signed millisecond wait and `due` to consume
the request before delivering `wake`, so the callback can rearm it.

The display, window handle and view are borrowed for the run. Zero means
absent. Inspect `host.raw` synchronously, including on translated events.
This gives a platform service access to the original message for input
methods and other native processing. Never retain the pointer.

[The clipped tile](../examples/window/README.md) shows how to adopt a
window or canvas, wake its loop and compare captures without a display.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-window/main.ldn)

The fixture replays input at two densities and checks a fake platform loop.

## core/graphics

To draw into a PNG's four-channel buffer, start with an array of
`graphics.command` and a `usize` count of zero. Set the fields of a
zeroed command and call `graphics.record(list, used, command)` for each
step. On `graphics.full` the count and previous commands stay intact.
Only replay a list you finished recording.

Call `graphics.replay(list[0..<used], data, pixels, width, height, stride, first)`.
The top left pixel in this buffer is at column zero and global row
`first`. For strips, pass the same list and source bytes each time,
advancing `first` by the previous strip's height. Supply separate storage
for the commands, source bytes and destination. Rows run downwards.
Both images and destinations use straight RGBA8 in byte order. Strides
include any padding and count bytes. Start with zero pixels for a
transparent background.

Set `op` to one of the following constants. Positions count quarter
pixels, so `x = -2` starts half a pixel left of the buffer. A colour
is a `u32` written as `0xRRGGBBAA`.

- Three or more `graphics.vertex` commands give successive `x`, `y`
  pairs. Follow with `graphics.fill` to close the polygon and paint
  its even-odd interior with `colour`.
- `graphics.clip` replaces the initially unrestricted clip. Include
  samples from `x`, `y` up to but excluding `right`, `bottom`. A reversed
  or empty interval hides all samples.
- `graphics.layer` starts a transparent group. `graphics.merge` applies
  the low byte of `colour` as opacity to the whole group and paints it
  over the saved background. Finish one group before starting another.
  Clips affect each draw and persist across both commands.
- `graphics.image`, `graphics.mask` and `graphics.bits` draw from
  `data` at byte `offset`, with pixel dimensions `width`, `height` and
  byte `stride`, placing the top left corner at `x`, `y`. Masks multiply
  the alpha of `colour` by coverage. Supply a byte per pixel from 0 to
  255 or, for `bits`, pack each row most significant bit first.

Replay checks the whole list and buffer extents before drawing.
`graphics.invalid` leaves the destination intact. Dimensions must be
positive. Destination width and the exclusive global end row may reach
25 million pixels. Source dimensions and the magnitude of `x` and `y`
may reach 100 million in their respective units.

Each pixel uses a four by four grid of sample centres. Each sample
reads the source pixel containing it and composites in list order
with source-over in the supplied colour space. The result averages
premultiplied samples before returning to straight alpha. Replay uses
constant scratch space and walks the list for every sample.

For whole-pixel rectangles, draw directly on the same straight RGBA8
buffer. Call `graphics.fill_rect(pixels, width, height, stride, area, cut, colour)`
or `graphics.stroke_rect(pixels, width, height, stride, area, cut, thickness, colour)`.
Use a `graphics.box` for both `area` and `cut`. Its signed `x`, `y`,
`right` and `bottom` count **whole pixels** from the buffer's top left.
Right and bottom are exclusive. Empty or reversed boxes draw nothing.
The same destination limits and stride checks apply as for replay with
`first = 0`.

The stroke extends inward by `thickness` pixels. Zero draws nothing.
If no interior remains, the stroke fills the box. Clipping to `cut`
and the buffer never adds a border along a clipped edge. Each covered
pixel receives the colour once, even at corners. These calls composite
immediately. Keep fractional edges and isolated groups in the replay list.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-graphics/main.ldn)

The example draws a clipped triangle. See also [strip replay](../compiler/tests/fixtures/runtime/graphics/main.ldn).

## core/pixels

Describe each buffer with a `pixels.layout`. Its `width` and `height` are
positive pixel counts up to 4294967295. Set `channels` to 1 for gray, 2
for gray with alpha, 3 for RGB or 4 for RGBA. Each sample is one byte.
Rows run from top to bottom. The `stride` counts bytes between row starts.
A two-by-two RGB image with stride eight needs fourteen bytes. The two
padding bytes between rows stay untouched.

Supply disjoint input and output buffers. All three operations check
both layouts and buffer lengths before writing and fail with
`pixels.invalid` on a mismatch.

- `pixels.crop(src, input, x, y, dst, output)` copies a rectangle from
  zero-based coordinates in the source. Its size comes from `dst` and it
  must fit entirely inside `src`. Keep the channel counts equal.
- `pixels.resize(src, input, dst, output)` keeps the channel count and
  samples the nearest pixel to each output pixel's center. Ties go right
  or down, so reducing a two-by-two image to one pixel picks the bottom
  right pixel.
- `pixels.convert(src, input, dst, output)` keeps the dimensions. It
  repeats gray across RGB or rounds 0.299 R + 0.587 G + 0.114 B to the
  nearest byte, rounding halves up. Alpha is straight. Conversion
  preserves it, adds opaque alpha or drops it without blending.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-pixels/main.ldn)

## core/bmp

Read uncompressed 24-bit Windows bitmaps with a 40-byte information
header. `bmp.header(data)` reports a `bmp.image` with `width`, `height`
and three `channels`. `bmp.decode(data, pixels, stride)` converts BGR
triples in either row order to top-down RGB bytes. The byte stride you
choose for memory is independent of the four-byte alignment on disk.

Use `bmp.encoded_size(info)` to size the output, then
`bmp.encode(info, pixels, stride, output)` to write a bottom-up bitmap
with zero padding. It returns the number of bytes written. Use separate
buffers. See the [two row orders](../compiler/tests/fixtures/runtime/codec-bmp/main.ldn).

[Executable example](../compiler/tests/fixtures/runtime/library-shared-bmp/main.ldn)

## core/jpeg

`jpeg.header(data)` reads through the baseline frame header. Use the
returned `jpeg.image` to size your pixel buffer. Each row needs `width`
bytes for grayscale or three times that for RGB. Pass the distance in
bytes between row starts to `jpeg.decode(data, pixels, stride)`.
It accepts one 8-bit baseline scan, including restart markers. Color
components use JFIF identifiers 1, 2 and 3. Chroma can have full or half
resolution in either direction. The decoder expands it by nearest
neighbor. Progressive JPEG is unsupported.

`jpeg.encode(info, pixels, stride, output)` writes grayscale or 4:4:4
JFIF and returns its length. Set `width` and `height` from 1 to 65535
and `channels` to 1 or 3. Encoding is lossy with a fixed quantization
step of two. Use separate buffers and discard partial output on failure.
See the [decoder comparisons](../compiler/tests/fixtures/runtime/codec-jpeg/main.ldn).

[Executable example](../compiler/tests/fixtures/runtime/library-shared-jpeg/main.ldn)

## core/qoi

`qoi.header(data)` reads the first fourteen bytes. The returned
`qoi.image` gives the `width`, `height`, `channels` (3 for RGB or 4 for
RGBA) and `colorspace` (0 for sRGB with linear alpha or 1 for linear
samples). The codec preserves the tag and sample values.

`qoi.decode(data, pixels, stride)` reads a complete image including the
end marker. `qoi.encode(info, pixels, stride, output)` returns the number
of bytes written. Allow up to one more byte per pixel than the channel
count, plus 22 bytes for the header and end marker. Use separate buffers
and a stride in bytes between row starts. Discard partial output on
failure. See the [six chunk types](../compiler/tests/fixtures/runtime/codec-qoi/main.ldn).

[Executable example](../compiler/tests/fixtures/runtime/library-shared-qoi/main.ldn)

## core/png

Call `png.header(data)` to read the dimensions and channel count from
the first 33 bytes. Each sample occupies one byte. One or two channels
mean gray or gray followed by alpha. Three or four mean RGB or RGBA.
Alpha is straight. The codec preserves sample values without applying
color profiles. It refuses interlacing, indexed color, other bit depths
and transparency keys (`tRNS`).

Choose a stride in bytes from the start of one row to the start of the
next. For example, two RGBA pixels need eight bytes per row. With a
stride of ten, five rows fit in 48 bytes. Neither operation touches the
two padding bytes between rows. Rows run from top to bottom.

- `png.decode(data, pixels, stride, compressed, rows, history)` checks
  chunk CRCs and order, joins consecutive IDAT chunks, inflates exactly
  the required scanlines and reverses filters 0 through 4. Supply as
  many bytes in `compressed` as the combined IDAT payloads (the file
  length always suffices) and at least 32768 bytes in `history`.
- `png.encode(info, pixels, stride, rows, data)` returns the number of
  bytes written to `data`. Set `info.width`, `info.height` and
  `info.channels` in a `png.image`. The encoder uses filter zero and one
  IDAT chunk, at most 2147483647 compressed bytes.

Use separate buffers. Both calls need `png.filtered_size(info)` bytes
in `rows`. This includes the filter byte on every row. Discard partial
output on failure. `png.limit` covers size overflow, short buffers and
short strides. `png.invalid` covers malformed image data and
`png.unsupported` covers unsupported formats and unknown critical chunks.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-png/main.ldn)

The example sizes a grayscale image from its header. See also the
[round trip with padding](../compiler/tests/fixtures/runtime/codec-png/main.ldn).

## core/compress

Pass the reader and writer, the format, the input and output files,
and the most bytes the writer may receive. Choose `compress.raw` for
DEFLATE, `compress.zlib` for the zlib wrapper with Adler-32, or
`compress.gzip` for gzip with CRC-32 and an uncompressed size modulo
2³². Both calls run through EOF and leave the files open. Give the
reader just the compressed input when it sits inside a larger message.

`compress.encode` finds repeated strings within each chunk and writes
one fixed Huffman block. Chunks hold 1 KiB on freestanding targets and
32 KiB elsewhere. Its limit includes the header and trailer.
Incompressible input can grow. `compress.decode` also accepts stored
blocks and dynamic Huffman trees. Before the limit argument, supply a
separate mutable history slice. Raw DEFLATE and gzip need at least
32768 bytes. For zlib the header sets the minimum, from 256 to 32768
bytes. A shorter slice gives `short_history` after the header check. Each gzip member starts
with empty history and uses what remains of the same limit. The decoder
rejects trailing data and zlib preset dictionaries.

For a log capped at 1 MiB, pass 1048576 to the decoder. A limit of zero
still allows an empty result. The limit bounds output only. Bound the
reader separately to cap work on long headers and empty blocks. Treat
output as provisional until success. A corrupt trailer can be detected
after earlier bytes have reached the writer, and raw DEFLATE carries
no checksum.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-compress/main.ldn)

The example sends twelve bytes through one-byte transfers and checks
the five encoded bytes. The [decoder tests](../compiler/tests/fixtures/runtime/codec-compress/main.ldn)
also exercise truncation, checksums and cumulative limits.

## core/zip

`zip.write(files, archive)` takes a slice of `zip.file` values, each with
a UTF-8 byte name and a data slice. It returns the number of bytes used.
Budget 22 bytes for the archive plus 76 bytes, twice the name length and
the data length for each file. The writer stores the data uncompressed.

`zip.read(archive, entries, data, history)` returns the entry count.
Pass only the used archive bytes. Give each buffer separate storage.
The length of `data` caps the sum of all expanded sizes. Supply 32768
bytes of scratch history for DEFLATE or an empty slice for stored files.
A short buffer gives `zip.limit`. Discard partial results on failure.

For each returned `zip.entry` read the name from
`archive[e.name_start..<e.name_end]` and the contents from
`data[e.start..<e.stop]`. Empty entries have equal start and stop offsets.
Duplicates keep their directory order. Entry names must be valid UTF-8
even when the UTF-8 flag is clear. Treat names as untrusted bytes
when choosing where to save files.

Use single-disk ZIP32 archives with sizes and CRCs in the local headers.
The reader checks those fields against the directory and verifies the
expanded size and CRC of each file. It rejects encrypted entries, data
descriptors, archive comments and ZIP64 archives.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-zip/main.ldn)

The [reader test](../compiler/tests/fixtures/runtime/codec-zip/main.ldn)
uses Python's `zipfile` output for stored and deflated entries.

## core/yaml

`yaml.copy(input, addr writer, pos)` reads one nonempty YAML block
mapping or sequence. It sends keys and text values in source order to
a `core/data` writer that accepts unknown counts, such as a JSON or CBOR
writer. For example, this input gives the JSON value
`{"players":["Ada","Jo"],"round":"2"}`.

```yaml
players:
  - Ada
  - Jo
round: 2
```

- Start at the left margin. Each level adds two spaces, up to 32
  collections including the root. Use LF or CRLF. Blank lines and
  trailing spaces are ignored. The last line may end at EOF.
- Write a key followed immediately by a colon, or a dash for a sequence
  item. Follow either with one or more spaces and a plain scalar, or
  start a nested collection on the next nonblank line.
- Keys and scalars start with an ASCII letter, digit or underscore.
  Later bytes may also be dots or hyphens, and values may contain
  spaces. Keys have at most 1024 bytes. Ensure unique keys yourself.
  All values are text, including numbers, booleans and null.
- Other syntax, including comments, quotes, tags, anchors, aliases,
  block scalars, document markers and flow collections, gives
  `data.refused`. Inspect `pos` for the byte offset and one-based line
  and byte column of the offending token, indentation's first content
  byte or missing value at EOF. Writer errors propagate. Discard partial
  output on either error.

[Executable example](../compiler/tests/fixtures/runtime/codec-yaml/main.ldn)
checks YAML Test Suite events and refusal locations.

## core/protobuf

Start a `usize` cursor at zero. While it is below the message length,
`protobuf.next(input, at)` returns one field and advances the cursor.
Match both `number` and `wire` against your schema. A relay can change
a known field and call `protobuf.put(output, used, item)`, or pass
`item.raw` to `protobuf.append(output, used, item.raw)` for every field
it does not recognise. This preserves even repeated fields and redundant
varint bytes. Start `used` at zero and keep input and output separate.

| Wire type | Field contents |
|---|---|
| 0, 1, 5 | `value` holds the unsigned varint, fixed64 or fixed32 bits. |
| 2 | `payload` borrows the bytes after the length. The schema distinguishes strings, nested messages, packed values and arbitrary bytes. |
| 3 | `payload` borrows the fields inside a group. The reader checks matching type 4 ends, up to 32 groups deep. |

The reader refuses truncated fields, bad tags, overflowing integers,
lengths above 2147483647 and tags or lengths longer than five bytes.
Field numbers range from 1 through 536870911. The writer emits minimal
varints and little-endian fixed words. Supply valid group contents and
apply schema rules such as ZigZag conversion yourself. On `data.refused`
or `data.full` the cursor stays put. Only the output prefix before it
is valid.

[Executable example](../compiler/tests/fixtures/runtime/codec-protobuf/main.ldn)
updates a known field while retaining fields from a newer schema.

## core/cbor

CBOR as RFC 8949 defines it: a reader of a sequence of items, a skipper
and a writer, over slices the caller gives, the reader and writer
conforming to `core/data`'s concepts.

### Reading and skipping

`cbor.read(input, scratch)` reads a sequence of RFC 8949 items.

- Definite byte and text strings borrow the input. An indefinite string
  joins its chunks in scratch and lasts until the next call. Text chunks
  must each be valid UTF-8.
- `cbor.skip` also handles tags, simple values, non-text keys and
  negative integers outside `i64`. It checks structure, leaving tag
  semantics and key uniqueness to the application.
- Nesting, including tags, is bounded at 32.
- After malformed input, use the position for diagnostics and start a
  fresh reader at a known item boundary. A failed skip can leave nested
  containers open.
- When you expect exactly one item, compare the offset from
  `cbor.position` after reading it with the input length.

### Writing

`cbor.write(output)` takes definite counts or `data.unknown`. The latter
writes indefinite arrays and maps. Lengths and integers use the shortest
head, floats use binary64 and keys stay in the order you supply.
`cbor.written` gives the byte count. The common `core/data` interface
represents text-keyed maps, lists, bytes, text, numbers, booleans and
null.

[Executable example](../compiler/tests/fixtures/runtime/codec-cbor/main.ldn)
contrasts skipping and converting the Appendix A examples.

## core/msgpack

MessagePack: a reader, a skipper and a writer over slices the caller
gives, keeping extensions, the reader and writer conforming to
`core/data`'s concepts.

`msgpack.read(input)` borrows UTF-8 strings and binary payloads directly
from the input. A map read as a `data.record` needs string keys.
Extensions have a signed type code and an opaque payload. Use
`msgpack.has_extension`, `msgpack.read_extension` and
`msgpack.write_extension` to preserve them, including timestamp payloads.

- A reader can have up to 128 maps and arrays open at once. Opening a
  129th returns `data.refused` and leaves `msgpack.position` at its
  header.
- `msgpack.skip` consumes one value iteratively, including extensions and
  deeper containers, without changing the open count.
- Compare the offset from `msgpack.position` with the input length to
  detect a trailing value.

`msgpack.write(output)` needs the item or pair count before the first
entry. Supply exactly that many entries and alternate keys and values
in maps. The writer emits the count in the header and does not check it
or key placement when you close the container. Integers use the shortest
representation and floats are written as binary64. `msgpack.written`
counts output bytes. A short output buffer gives `data.full`. Discard
partial output on error, as with the JSON and CBOR writers.

[Executable example](../compiler/tests/fixtures/runtime/codec-msgpack/main.ldn)

To go from JSON to MessagePack, read into a `data.tree` so the writer
gets the counts that JSON omits. [The conversion example](../compiler/tests/fixtures/runtime/codec-cross/main.ldn)
does this for definite-length CBOR, then uses `data.copy` directly
from CBOR to MessagePack and from MessagePack to JSON.

### What the conversion example costs

One round converts a map with a five-element list through all three
formats, checking the bytes after each conversion. On Linux x86-64
(EPYC 7302), the median process CPU time of five runs of a million rounds
each gave these figures. The sizes are the executable's text, data and
zero-initialized data (BSS) in bytes as reported by GNU `size`, including the checks and the tree.

| Optimization | Text | Data | BSS | CPU time per round |
| --- | ---: | ---: | ---: | ---: |
| `size` | 134585 | 1176 | 128 | 4.451 µs |
| `speed` | 159498 | 1176 | 128 | 2.241 µs |

From the repository root, run
`refine compile --optimize=size --option=bench=true compiler/tests/fixtures/runtime/codec-cross/main.ldn -o convert`.
Use `size convert` for the image and `time ./convert` for the run, adding
user and system time. Exit status 42 means all checks passed. Repeat with
`--optimize=speed` for the second row.

On the emulated Cortex-M7 (MPS2 AN500), the single-round fixture at
`size` with automatic specialization used 71,612 bytes of flash and
2,420 observed stack bytes. This includes the floating-point conversions
reachable through the generic readers and writers.

## core/sha2

The hash functions SHA-256 and SHA-512, over state and output the caller
owns.

Start SHA-256 with `sha2.new_256()`. Pass its state and a slice of bytes to
`sha2.update_256` as often as needed, including for an empty slice.
`sha2.finalize_256` takes the state and a mutable slice of exactly 32 bytes.
For SHA-512 use the suffix `_512` throughout and supply 64 bytes.
A message must be shorter than 2^61 bytes for SHA-256 or 2^125 for SHA-512.

These rules hold for all five hash and key derivation modules,
`core/sha2`, `core/sha3`, `core/blake3`, `core/hmac` and `core/hkdf`.
Each uses caller-owned memory.
Keep inputs, state and output separate. A successful finalization
consumes the state. Updating or finalizing a zeroed or consumed state
traps. Start a fresh computation before adding more bytes. A state you
abandon before finalization still holds secret chaining words and
buffered input: clear it with the module's wipe, as `sha2.wipe_256` or
`sha2.wipe_512` for `core/sha2`, which consumes it as finalization does.
Addresses, lengths
and the algorithm choice are public. Read the
[verification limits](crypto-verification.md) before using secret data.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-sha2/main.ldn)

## core/sha3

The SHA-3 hash functions of 224 to 512 bits and the extendable-output
functions SHAKE128 and SHAKE256.

Choose `sha3.new_224()`, `new_256()`, `new_384()` or `new_512()` for a
fixed digest of 28, 32, 48 or 64 bytes. Use `sha3.shake_128()` or
`sha3.shake_256()` for extendable output. All six take input through
`sha3.update`. Pass the entire destination to `sha3.finalize` once.
For SHAKE its length determines how many bytes to squeeze.
`sha3.wipe` clears a state you abandon before finalizing it.

The rules [core/sha2](../core/sha2) gives for caller-owned memory,
finalization and secret data hold here too.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-sha3/main.ldn)

## core/blake3

The hash function BLAKE3, unkeyed, with a digest of 32 bytes or output of
any length.

For unkeyed BLAKE3, reserve a zeroed `blake3.state` and call
`blake3.init` on it. Its tree stack alone takes 1,728 bytes. On a
microcontroller with a small call stack, reserve the state in static
storage as in the example and give each concurrent computation its own.
Use `blake3.update` for each input slice and `blake3.finalize` once
with a destination of 32 bytes for a digest or any length for extended
output. Keep the total input below 2^64 bytes. `blake3.wipe` clears
a state you abandon before finalizing it, its tree stack included.

The rules [core/sha2](../core/sha2) gives for caller-owned memory,
finalization and secret data hold here too.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-blake3/main.ldn)

## core/hmac

HMAC, a message authentication code keyed by a secret, over SHA-256 or
SHA-512.

Start with a zeroed `hmac.state_256`. Call `hmac.init_256(s, key)`,
append message bytes with
`hmac.update_256` and write the full 32-byte tag with `hmac.finalize_256`.
Use the suffix `_512` for HMAC-SHA-512 and a 64-byte tag. Keep the state
as private as the key. To check a received tag, call `hmac.verify_256(s, tag)`
or `hmac.verify_512(s, tag)` in place of finalization. Each consumes
the state even on failure. A wrong length returns false. For a full
tag the comparison reads every byte before reporting a match.
`hmac.wipe_256` and `hmac.wipe_512` clear both keyed states of a MAC you
abandon.

The rules [core/sha2](../core/sha2) gives for caller-owned memory,
finalization and secret data hold here too.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-hmac/main.ldn)

## core/hkdf

HKDF, RFC 5869's derivation of keys from key material by HMAC, over
SHA-256 or SHA-512.

Start with a zeroed `hmac.state_256`. Pass it and the salt to `hkdf.init_256`
and input key material in chunks to
`hkdf.update_256`. An empty salt selects the RFC 5869 default.
`hkdf.finalize_256` finishes extraction and expands with the supplied
context bytes into a destination of up to 8,160 bytes. The state must be
separate from each input, and the destination from the state and
context. Overlap traps. Use the suffix
`_512` for SHA-512 and up to 16,320 bytes. A longer request fails with
`hkdf.too_long` and leaves the state and output intact for a retry.
If you give up instead, clear the state with `hkdf.wipe_256` or
`hkdf.wipe_512`.

The rules [core/sha2](../core/sha2) gives for caller-owned memory and
secret data hold here too. A finalization that succeeds consumes the
state; `hkdf.too_long` keeps it, as said above.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-hkdf/main.ldn)

## core/chacha

ChaCha20-Poly1305: authenticated encryption and decryption over buffers
the caller owns.

Use `chacha.seal(key, nonce, aad, input, output, tag)` for ChaCha20-Poly1305.
Choose a secret 32-byte key and a 12-byte nonce. Never reuse a nonce
with the same key. For example, allocate a distinct counter value for
each message and keep it across restarts. The associated data `aad` is
authenticated and stays in the clear. It can be empty.

Both sealing and opening trap if a writable slice overlaps any other
argument. Supply writable space for exactly as many
bytes as the input and another 16 bytes for the tag. The input may
contain at most 274,877,906,880 bytes. Invalid lengths trap.

To decrypt, call `chacha.open` with the same arguments, passing the
ciphertext as input and the received tag last. Check its boolean result.
Only `true` means the output holds authenticated plaintext. A mismatch
leaves the entire output unchanged, including any previous message there.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-chacha/main.ldn)

## core/gcm

AES-GCM: authenticated encryption and decryption with a 16-, 24- or
32-byte key, over buffers the caller owns.

`gcm.seal(key, nonce, aad, input, output, tag)` encrypts and
`gcm.open(key, nonce, aad, input, output, tag)` decrypts, with the same
argument order and buffer rules as `core/chacha`'s: as many bytes
of output as of input, and 16 bytes of tag. Use a fresh 12-byte nonce for every
encryption under a key and the full 16-byte tag. Reusing a nonce can
expose plaintext and allow forgery.

The input limit is 2^36 − 32 bytes and the associated data limit is
2^61 − 1 bytes. Invalid lengths trap. A failed authentication returns
`false` and leaves the output unchanged. `core/gcm` and `core/chacha`
both clear their working buffers. Clear your own key with `mem.zero_explicit` when you
finish using it. See the [verification limits](crypto-verification.md#authenticated-encryption).

[Executable example](../compiler/tests/fixtures/runtime/library-shared-gcm/main.ldn)

The underlying `gcm.encrypt_block(key, input, output)` encrypts one
16-byte block with a 16-, 24- or 32-byte key. Invalid lengths trap.
It supplies no authentication. Use `seal` for messages.

## core/cryptoport

Pass a provider first to every operation. Use `cryptoport.portable`
where no device is available. The [board constructors and physical
checks](crypto-verification.md#board-peripherals) show which operations
use each engine. A result of `cryptoport.hardware` or
`cryptoport.software` says which implementation completed. On
`cryptoport.refused` or `cryptoport.timeout`, discard the result.
After a timeout the provider clears its own scratch storage and tries
to reset the stalled engine, but that reset can itself time out, so a
timeout does not confirm recovery. Reinitialize the device with its
board constructor before using the provider again. A reset that does
not complete after an otherwise successful operation also gives
`timeout`. Keep output separate from the inputs and clear your
own keys when finished.

A provider holds plain register base addresses rather than typed
register capabilities. Passing it to an operation passes the authority
over those blocks, so only their owner should build one. The RP2350
constructors return `cryptoport.portable` when the engine's reset
release times out. Test `p.sha <> 0` to see whether you got the engine.

- `sha256(p, data, digest)` writes 32 bytes.
- `encrypt(p, key, input, output)` uses the same sizes as
  `gcm.encrypt_block`. Use a message protocol for encryption.
- `mac(p, key, data, tag)` writes a 32-byte HMAC-SHA-256 tag.
  Keys or messages over 64 bytes use the streaming software path.
- `slot_mac(p, engine, efuse, slot, data, tag)` takes an enabled
  ESP upstream HMAC engine and eFuse controller base. The owner must
  supply the SHA, DS and HMAC clocks and select eFuse keys in the C5
  Key Manager. Only slots 0 through 5 with upstream purpose and messages
  through 55 bytes are supported. The tag must not overlap the data.
  There is no software fallback for a device key. The [board checks](crypto-verification.md#board-peripherals)
  show a public test key in slot 5.
- `multiply(p, x, y, output)` multiplies two public 16-word integers
  into 32 words. `point(p, x, y)` checks whether two public eight-word
  coordinates form an affine P-256 point, returning `refused` for
  invalid input. Both use least significant 32-bit word first.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-cryptoport/main.ldn)

## core/curve25519

Key agreement by X25519 and signatures by pure Ed25519, over buffers
the caller owns.

For X25519 key exchange, call
`curve25519.x25519(scalar, peer, output)` with three separate 32-byte
buffers. Choose a uniformly random secret scalar. To derive your public
key, use a peer buffer whose first byte is 9 and whose remaining bytes
are zero. To agree on a secret, supply the other party's public key
instead. Abort if the call returns false: the result was all zero.
On success pass the result to your protocol's key derivation step.
X25519 alone does not authenticate either party. Wrong lengths and
any overlap between the output and either input trap.

For pure Ed25519 signatures, choose an independent random 32-byte seed.
`curve25519.ed_public(seed, key)` writes the 32-byte public key.
`curve25519.ed_sign(seed, message, signature)` writes a deterministic
64-byte signature. Both calls trap on wrong buffer lengths or when
the output overlaps an input. Keep the inputs stable. Signing reads the message
twice. Erase secret buffers you own with `mem.zero_explicit` after use.

`curve25519.ed_verify(key, message, signature)` returns false for a
wrong key or signature length, a noncanonical encoding, a small-order
public key or commitment, or a failed signature equation. The
equation is cofactorless with the challenge reduced modulo the group
order, [S]B = R + [k mod L]A, so a key with a small-order component
accepts exactly the signatures that equation accepts. Verification runs
in variable time on its public inputs. Use an authenticated public key. These calls implement the pure variant only,
without a context or prehash. See the [verification limits](crypto-verification.md#curve25519).

[Executable example](../compiler/tests/fixtures/runtime/library-shared-curve25519/main.ldn)
· [Signing](../compiler/tests/fixtures/runtime/crypto-ed25519-sign/main.ldn)
· [Verification](../compiler/tests/fixtures/runtime/crypto-ed25519-verify/main.ldn)
· [Mixed-order key](../compiler/tests/fixtures/runtime/crypto-ed25519-mixed-order/main.ldn)

## core/tls

Use one zeroed `tls.stream` and one `tls.transport` per connection.
The transport pairs an `any io.reader` and its input handle with an
`any io.writer` and its output handle. Keep both alive, use the same
transport throughout and serialize calls. The provider handles waiting
and timeouts. Never copy a live stream. Register `defer tls.wipe(s)`
before negotiating to clear keys and buffered plaintext on every exit.

Supply **64 fresh cryptographically random bytes** for each handshake.
The first half supplies the X25519 scalar and the rest the hello random.
Keep the input private, clear it after use and never reuse it. Supply the
same application protocol at both ends, for example `"http/1.1"`. The
peer must agree by ALPN. The server can select its configured protocol
from a longer list.

- Call `tls.connect(s, link, entropy, protocol, root, now, name)` with a
  trusted DER anchor, UTC seconds since 1970 and the intended server DNS
  name. The client sends that name in SNI and applies the
  [certificate rules](../core/x509) before accepting the server's proof.
- Call `tls.accept(s, link, entropy, protocol, chain, seed)` with one
  server identity. Pass the leaf and up to two intermediates in issuer
  order, omitting the root, and the leaf's private 32-byte Ed25519 seed.
  Protect that seed separately. The server authenticates no clients.

`tls.write(s, link, bytes)` sends all bytes in records of up to 16 KiB.
`tls.read(s, link, dst)` returns a count. With a nonempty destination,
zero means the peer sent an authenticated close alert. `tls.close(s, link)`
closes the sending direction. Continue reading until peer closure when
the application requires complete input. Close the underlying handles
yourself. Discard the connection on any failure, including
`tls.truncated` for unexpected EOF, `io.io_failed`, a certificate refusal
or `tls.invalid` for other profile, framing and authentication failures.
A failed write may have sent a prefix.

This bounded [TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) profile
requires X25519 in the initial hello and Ed25519 signatures. The client
offers `TLS_CHACHA20_POLY1305_SHA256` before `TLS_AES_128_GCM_SHA256`.
The server selects ChaCha20-Poly1305 whenever offered, even when the
peer lists AES first. The stream responds to peer `KeyUpdate` requests
but never initiates one. AES-128-GCM stops after 2^24 sent records under
one key. The same limit applies independently to received records.
Reconnect before either limit unless a peer update has refreshed that key.

The profile accepts at most 64 hello extensions, 64 key shares and eight
consecutive compatibility ChangeCipherSpec records during negotiation.
There is no retry, PSK offer, early data, resumption or client certificate
exchange. Clients validate session tickets before discarding them. This
profile requires a nonempty ticket nonce even though RFC 8446 allows an
empty one. The stream occupies about 49 KiB including
two record buffers and send scratch. Negotiation uses a further 32 KiB
message buffer on the stack plus cryptographic working storage. Check
the target's stack budget before use. The primitive checks do not
establish constant-time execution or stack erasure for the whole stream.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-tls/main.ldn)
· [Duplex peer](../scripts/crypto/tls.ldn)

## core/x509

Call `x509.verify(chain, root, now, role, peer)` with a leaf and up to
two intermediates, in issuer order, and a separately trusted CA. Each
certificate is at most 8192 DER bytes. The verifier borrows the input.
Keep the leaf alive and unchanged while using the returned Ed25519
public key to verify the peer's proof of possession. For several roots,
try each authorized root separately. Never trust a certificate simply
because the peer sent it.

Supply UTC seconds since 1970 from a trusted clock. Both endpoints
of each validity interval count, including the anchor's. Use
`x509.server` with an ASCII DNS name. Matching ignores ASCII case and
uses only exact DNS subject alternative names. With `x509.client`,
an empty name requests path validation alone. Decide separately which
clients to authorize.

This narrow v3 profile requires Ed25519 keys and signatures throughout.
It checks each child signature against its issuer, compares names by
DER bytes and requires critical CA constraints. It counts every
intermediate against path length limits. Key usage and extended key
usage restrict the role when present. Names require nonempty sequences
of single-valued sets. Country requires two PrintableString characters
and serial number requires one to 64. Common name, organization,
organizational unit and title allow up to 64 characters. Locality,
state or province and pseudonym allow up to 128. These directory strings
may be PrintableString or UTF8String. Empty values and other attribute
types are refused.
Wildcards, IP addresses, name constraints, policy processing and unknown
extensions are outside this profile. It performs no revocation checks.
The root is a trust input and its own signature is never evidence.

Handle `expired`, `premature`, `mismatch`, `forbidden`, `untrusted`,
`bad_signature`, `unsupported` and `malformed` as refusals. An error
describes the first failed check. It says nothing about checks still
to come.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-x509/main.ldn)
uses the published rustls WebPKI Ed25519 client chain.
[Server and refusal cases](../compiler/tests/fixtures/runtime/x509-trust/main.ldn)
include NIST PKITS 4.1.1 and 4.1.3, both refused at the RSA algorithm.

## core/bits

The bit operations of the unsigned integers, integers read from and
written to the caller's bytes in a stated byte order, and the operations
of a set of flags. Nothing allocates.

| Call | What it does |
|---|---|
| `bits.ones`, `bits.leading_zeros`, `bits.trailing_zeros`, `bits.bit_length` | How many bits are set, how many zero bits stand above the highest set bit or below the lowest, and how many bits the value needs. The zero counts are the width for zero, and `bit_length` is 0. |
| `bits.rotate_left`, `bits.rotate_right` | The value rotated by a count of bits, which is taken modulo the width. |
| `bits.reverse_bytes`, `bits.reverse_bits` | The bytes or the bits in the opposite order. |
| `bits.multiply_wide` | The full product of two values as its `high` and `low` halves. |
| `bits.add_carry`, `bits.subtract_borrow` | A sum with a carry in and out, and a difference with a borrow in and out, each a `bool`. |
| `bits.read_u8`, `bits.read_i8` | The next byte, as it is or as two's complement. |
| `bits.read_u16`, `bits.read_i16`, `bits.read_u32`, `bits.read_i32`, `bits.read_u64`, `bits.read_i64` | The next two, four or eight bytes as an integer in a `bits.byte_order`, which is `bits.little` or `bits.big`. |
| `bits.write_u8`, `bits.write_i8`, `bits.write_u16`, `bits.write_i16`, `bits.write_u32`, `bits.write_i32`, `bits.write_u64`, `bits.write_i64` | The same integers written into a `[]mut u8`. |
| `bits.skip`, `bits.take` | Pass over a count of bytes, or take them as a view of the bytes. |
| `bits.read_uleb128`, `bits.read_sleb128`, `bits.write_uleb128`, `bits.write_sleb128` | An unsigned or signed LEB128 integer of up to 64 bits, as DWARF, WebAssembly and protocol buffers write them. A write uses the fewest bytes, from one to ten. |
| `bits.union`, `bits.intersection`, `bits.difference`, `bits.is_empty` | Two whole sets combined, and whether a set has no member. |

The bit operations are generic over the concept `bits.unsigned`, which
`u8`, `u16`, `u32` and `u64` meet. A count is a `u32`. Each operation is
written from shifts and masks, so it gives the same answer on every
target, Cortex-M0 included.

A read or a write takes the caller's bytes and `at`, the offset of the
next byte, and moves `at` past what it read or wrote. Only `at` is passed
`inout`, so a view from `bits.take` is of the bytes themselves and lasts
while reading goes on.

A read with too few bytes left fails `mem.out_of_bounds`, and a write
with too little room left fails `mem.out_of_memory`. A LEB128 integer
with an eleventh byte, or with bits past the 64th, fails
`bits.invalid_varint`; padding up to ten bytes is accepted. A call that
fails moves nothing, so a program may try another reading of the same
bytes.

A set is a packed struct of `bool` [0730], and its type says so with
`is bits.flags ()`. `bits.is_empty` counts the bits no field claims too,
so an image read from a device with a reserved bit set is not empty.

[Executable example](../compiler/tests/fixtures/runtime/bits-byte-order/main.ldn)

## core/math

The functions of C's `<math.h>` that most programs use, over `f32` and
`f64`, written in Landin so that a result is the same on every target,
Cortex-M0's soft float included: the same bits, save which NaN a NaN
result is, which is the target's own.

| Call | What it does |
|---|---|
| `math.sqrt`, `math.cbrt`, `math.hypot` | Square and cube roots, and the hypotenuse without overflow on the way. |
| `math.fma` | `x * y + z` rounded once. |
| `math.fma_each` | `fma` on each element of three `[n]` arrays. |
| `math.exp`, `math.exp2`, `math.expm1` | e or 2 to a power; `expm1` is `exp(x) - 1`, accurate near zero. |
| `math.log`, `math.log2`, `math.log10`, `math.log1p` | Logarithms; `log1p` is `log(1 + x)`, accurate near zero. |
| `math.pow` | A power, with C's special cases. |
| `math.sin`, `math.cos`, `math.tan` | The trigonometric functions of radians, accurate for every argument. |
| `math.asin`, `math.acos`, `math.atan`, `math.atan2` | Their inverses; `atan2(y, x)` is the angle of the point (x, y). |
| `math.sinh`, `math.cosh`, `math.tanh`, `math.asinh`, `math.acosh`, `math.atanh` | The hyperbolic functions and their inverses. |
| `math.erf`, `math.erfc`, `math.gamma`, `math.log_gamma` | The error function and its complement, the gamma function, and the logarithm of its magnitude. |
| `math.floor`, `math.ceil`, `math.trunc`, `math.round`, `math.round_even` | Rounding to an integer; `round` takes a half away from zero, `round_even` to the even neighbour. |
| `math.remainder`, `math.remainder_nearest` | `x - n * y` for `n` the quotient truncated, as integer `%` does, or rounded to nearest, IEEE's remainder. |
| `math.classify`, `math.is_nan`, `math.is_infinite`, `math.is_finite`, `math.is_normal`, `math.is_negative` | What kind of value a float holds, and its sign bit. |
| `math.abs`, `math.copy_sign`, `math.next_after`, `math.scale`, `math.split`, `math.whole_and_fraction`, `math.min`, `math.max` | The representation: magnitude, sign, the next float, a power of two, the fraction and exponent, the whole and fractional parts, and the lesser or greater; `min` and `max` drop a NaN, as the paragraph after this table says. |
| `math.pi`, `math.tau`, `math.e`, `math.ln_2`, `math.ln_10`, `math.log2_e`, `math.log10_e`, `math.sqrt_2`, `math.sqrt_half` | The constants, as `f64`. |
| `math.largest`, `math.least_normal`, `math.least_subnormal`, `math.epsilon`, `math.precision`, `math.least_exponent`, `math.greatest_exponent`, `math.infinity`, `math.nan` | The width's facts, for generic code: `math.epsilon(item: item)`; its positive infinity, and a positive quiet NaN with no payload. |
| `math.to_f64`, `math.from_f64` | A value widened to `f64` exactly, and an `f64` rounded once to the width, an infinity where it overflows: a constant written once for both widths. |

`math.min` and `math.max` drop a NaN: when exactly one operand is NaN
they return the other, as C's `fmin` and `fmax` do, and when both are,
a NaN. A clamp written with them turns a
NaN into the bound, so `math.min(1.0, 2.0 * tail)` turns a NaN `tail`,
from invalid input, into 1.0. A comparison keeps the NaN instead, since
an ordered comparison with a NaN is false: after
`if p > 1.0 then p = 1.0 end if`, a NaN `p` is still NaN. Test
`math.is_nan` first where a NaN must be reported.

Every call takes either width: `math.sin(x)` is the `f32` sine when `x`
is an `f32`. A float literal alone is an `f32` [0210], so `math.sqrt(2.0)`
is the `f32` root; write `math.sqrt(f64(2.0))` or pass a typed value for
the `f64` one. A constant converts with `f32()` to the `f32` nearest the
real number.

### Accuracy and rounding

Each routine's error is stated in its doc comment in units in the last
place of the exact result: zero for the exact routines, the square root
and `fma`, which are correctly rounded; below one for most of the others;
and up to 3.2 for the hyperbolic functions, `erfc`, `atan2` and `hypot`
at `f32`, whose methods are msun's and carry its error.
`log_gamma` is the `f64` routine rounded once at `f32`. The `math-*`
fixtures check each bound on every target against MPFR's correctly
rounded values, and
[the measurements](../compiler/tests/math/README.md) give each routine's
largest error.

The square root and `fma` are the float unit's own instructions where the
target has one, and are computed from the bits where it has none, with the
same results. Results are rounded to nearest; the float unit's other
rounding modes and exception flags are neither read nor set. Nothing keeps
state, and nothing allocates.

On Cortex-M0, a program takes only the routines it calls, beside libgcc's
soft float, which every float program there takes. A routine at both widths
takes from 2.5 KiB at `size/auto` for a root to 13 KiB for a hyperbolic or
error function with the exponentials it calls, and 15 KiB for a
trigonometric function, whose argument reduction is exact for every
argument; [the measurements](../compiler/tests/math/README.md#size-on-cortex-m0)
give each fixture's figures.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-math/main.ldn)

## core/big

Integers and rationals of any size, for a number no machine integer
holds. A `big.integer` is a signed integer, a handle to limbs taken from
the caller's allocator; a `big.rational` is a numerator over a positive
denominator, always in lowest terms. Both are written in Landin over
`core/big/limbs`, whose limb is one target word. The same integer can
take twice as many limbs on Cortex-M0 as on a 64-bit host.

A routine that builds an integer or rational takes its destination first
as `inout`, then the allocator and the operands, as in
`try big.multiply(product, memory, left, right)`. It fails only
`mem.out_of_memory` unless the table names another failure.

| Call | What it does |
|---|---|
| `big.new`, `big.release` | Zero, which allocates nothing, and giving a value's block back to `memory`. |
| `big.set`, `big.set_i64`, `big.set_u64`, `big.set_limbs`, `big.limbs_of` | A copy of another integer, a machine integer, or a magnitude in limbs with a sign; `limbs_of` is a `[]limbs.limb` view of the magnitude, for `core/big/limbs`. |
| `big.signed_byte_length(value)` | Minimum two's complement width in bytes. Zero takes one byte. For example, −128 fits in one byte and +128 needs two. |
| `big.write_signed_bytes(buffer, value, order)` | Fills the slice in `bits.big` or `bits.little` order, extending the sign to the chosen width. A short buffer stays unchanged and the call fails with `mem.out_of_memory`. |
| `big.set_signed_bytes(value, memory, bytes, order)` | Reads the entire slice in the same order, accepting extra sign bytes. An empty slice gives zero. |
| `big.to_i64`, `big.to_u64` | The machine integer, failing `text.number_overflow` when the value is outside the type. |
| `big.to_f64`, `big.to_f32`, `big.set_f64`, `big.set_f32` | The nearest float, ties to even, rounded once, and infinity beyond the float's range; `set_f64` and `set_f32` take a float's integer part, rounded toward zero, and fail `big.not_finite`. |
| `big.sign`, `big.compare`, `big.negate`, `big.absolute` | The sign as -1, 0 or 1, the order as a `cmp.order`, and the negation and magnitude in place. |
| `big.add`, `big.subtract`, `big.multiply` | The sum, difference and product. |
| `big.quotient_truncating(quotient, memory, numerator, divisor)` | Just the quotient rounded toward zero. Either operand may be the destination. A zero divisor stops the program. |
| `big.divide_truncating`, `big.divide_floor` | A quotient and a remainder: rounded toward zero, the remainder with the numerator's sign, as `/` and `%` do, or rounded down, the remainder with the divisor's sign. The remainder's destination follows `memory`: `big.divide_floor(quotient, memory, remainder, numerator, divisor)`. |
| `big.power`, `big.root` | A power by a `u64` exponent, and the root of a `u32` degree, rounded toward zero. |
| `big.gcd`, `big.inverse_modulo`, `big.power_modulo` | The greatest common divisor, never negative; the inverse for a modulus, failing `big.not_invertible`; and a power for a modulus, from 0 to the modulus less one. |
| `big.and_bits`, `big.or_bits`, `big.xor_bits`, `big.complement`, `big.shift_left`, `big.shift_right`, `big.bit`, `big.bit_length` | The bits of the two's complement form, its sign repeated without end, as Python and GMP read it: `complement` is `-x - 1`, and `shift_right` rounds down. `and` and `or` are keywords, hence the names. |
| `big.append_decimal`, `big.append_hex`, `big.parse_decimal`, `big.parse_hex` | Text appended to a `text.builder`, and read from bytes: `-` before a negative value, lower-case hex digits with no `0x`. Parsing takes an optional `-` and no `+`, fails `text.invalid_number`, and then leaves its destination as it was. |
| `big.read_decimal`, `big.read_hex` | Nonempty digits, with no sign, read into limbs of `core/big/limbs` the caller supplies, at least `limbs.decimal_limbs` or `limbs.hex_limbs` of the digits' count, returning the limb count without high zeros; anything else fails `text.invalid_number`. Nothing allocates, so a firmware program reads a number into its own storage. |
| `big.rational_new`, `big.rational_release` | Zero, and giving a rational's blocks back. |
| `big.rational_set_ratio`, `big.rational_set_integer`, `big.rational_set` | A rational from a numerator and a denominator, from an integer, or a copy of another. |
| `big.rational_numerator`, `big.rational_denominator` | Copies of the two parts, as integers. |
| `big.rational_sign`, `big.rational_negate`, `big.rational_compare` | The sign, the negation in place, and the order, which needs `memory`: `big.rational_compare(left, memory, right)`. |
| `big.rational_add`, `big.rational_subtract`, `big.rational_multiply`, `big.rational_divide`, `big.rational_power` | The arithmetic, each result in lowest terms; the power takes an `i64` exponent, and a negative one raises the reciprocal. |
| `big.rational_floor`, `big.rational_truncate` | The integer below, or the integer toward zero. |
| `big.rational_to_f64`, `big.rational_to_f32`, `big.rational_set_f64`, `big.rational_set_f32` | The nearest float, ties to even, rounded once from the exact quotient, subnormals included; `rational_set_f64` and `rational_set_f32` take exactly the float's value, and fail `big.not_finite`. |
| `big.rational_append`, `big.rational_parse` | The text `-3/4`, or `7` for a whole number, and reading it back, failing `text.invalid_number`; a zero or signed denominator is refused. |

A destination may be one of the operands: `big.add(x, memory, x, y)`.
Assigning an integer copies its handle, not its number, so two bindings
would share one block; `big.set` makes a copy. The routines that loop,
`power`, `root`, `gcd`, `inverse_modulo` and `power_modulo`, keep their
temporaries from step to step, so an arena, which frees nothing, holds a
call however many steps it takes. A result of at most 64 limbs written
over one of its operands is worked out on the stack. The rational
routines carry the prefix `rational_` because the module's principal type
is the integer, as `text.utf8_*` do.

### Failures, algorithms and size

What a caller can foresee is a failure: no memory, a value outside `i64`,
text that is not a number, a float that is not finite, a value with no
inverse. A mistake in the program stops it, as `/` by zero does: a zero
divisor or denominator, an even root of a negative value, a root of degree
0, a modulus that is not positive, a negative exponent for a modulus. A
float is rounded once: `to_f32` never goes through an `f64`.

Multiplication is schoolbook, Karatsuba and Toom-3 by size; division is
Algorithm D for short numbers and Burnikel and Ziegler's recursion over
the multiplication for long ones, and decimal text of a long number is
written by halves over that division (D4400); the greatest common divisor
takes Lehmer's steps, a limb's worth of Euclid's algorithm decided from
the numbers' top bits and applied at once. On firmware every product is
schoolbook, every division Algorithm D, every decimal text written nine
digits a pass, and a greatest common divisor is Euclid's by division,
which keeps the code small and gives the same results (D4152). See the
[timings for large integers](../compiler/tests/big/README.md#timing)
for multiplication, division and decimal conversion. The
module has no floating point of any precision, which the layers leave
room for, no FFT or Toom variant above three, no primality test or
factoring, and no constant-time arithmetic guarantee.

On Cortex-M0's 32 KiB reference, a program that adds and compares
integers fits with room, and so does one that multiplies and divides, as
roots, the modular inverse and power and the rationals do: their
fixtures take 26 to 32 KiB at `size/auto`. A program takes only the
routines it calls, so one that writes decimal text links no hexadecimal
(D4153). Converting rationals to and from floats as well takes 36 KiB
and needs a larger part.

The `big-*` fixtures check every routine against Python's integers and
fractions on every target;
[their description](../compiler/tests/big/README.md#the-fixtures) says how they are
written.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-big/main.ldn)

## core/big/limbs

Natural numbers in slices of `limbs.limb` the caller supplies, least
significant limb first, as GMP's `mpn` layer has them. Nothing allocates,
and nothing is kept between calls. `core/big` is built on it, and
`big.limbs_of` and `big.set_limbs` pass between the two. A limb is a
`u64` on a 64-bit target and a `u32` on a 32-bit target. Use
`limbs.limb_bits` for its width.

| Call | What it does |
|---|---|
| `limbs.significant`, `limbs.compare` | The count of limbs without the high zero ones, and the order of two numbers by value, whatever their lengths. |
| `limbs.clear`, `limbs.copy` | Zero, and a copy. |
| `limbs.add`, `limbs.add_limb`, `limbs.subtract`, `limbs.subtract_limb` | The sum or difference with a number or one limb, returning the carry or the borrow; the left operand is at least as long as the right. |
| `limbs.multiply_limb`, `limbs.add_multiply_limb`, `limbs.subtract_multiply_limb` | A number times one limb, written, added to or subtracted from the destination, returning the high limb; the last two are GMP's `addmul_1` and `submul_1`. |
| `limbs.shift_left`, `limbs.shift_right` | A shift by a count below `limbs.limb_bits`, returning the bits shifted out. |
| `limbs.divide_limb`, `limbs.remainder_limb` | Division by one limb, returning the remainder, with or without the quotient. |
| `limbs.multiply`, `limbs.multiply_scratch` | The product, of `lenof left + lenof right` limbs: on hosted targets Karatsuba starts at 40 limbs of 64 bits or 48 limbs of 32 bits, and Toom-3 at 150. Shorter products and all firmware products use schoolbook multiplication. `multiply_scratch` is the scratch length it needs, 0 on firmware. |
| `limbs.divide`, `limbs.divide_scratch` | The quotient and remainder, for a divisor whose top limb is not zero and which is no longer than the numerator: by Knuth's Algorithm D, and where the divisor and the quotient both reach 48 limbs of 64 bits or 16 limbs of 32 bits on a hosted target by Burnikel and Ziegler's recursion. `divide_scratch` is the scratch length it needs. |
| `limbs.write_decimal`, `limbs.decimal_length`, `limbs.decimal_scratch`, `limbs.write_hex`, `limbs.hex_length` | Digits written to bytes, returning their count; the hex is lower case, with no leading zero, and `0` for zero. Allow one extra byte plus 20 decimal or 16 hex digits per 64-bit limb, 10 or 8 per 32-bit limb. Hosted decimal output splits the digits by shifting and dividing by powers of five from 30 limbs on x86-64 and 20 on other hosts. |
| `limbs.decimal_limbs`, `limbs.hex_limbs` | The limbs digits read into need, which `big.read_decimal` and `big.read_hex` take: one plus the number of complete groups of 19 decimal or 16 hex digits for 64-bit limbs, nine or eight for 32-bit limbs. The readers are in `core/big`, since they fail `text.invalid_number` and `core/text` imports this module (D5061). |

Each routine says how long its destination must be. `limbs.multiply`
writes `lenof left + lenof right` limbs; `limbs.divide` writes a quotient
of `lenof numerator - lenof divisor + 1` limbs and a remainder as long as
the divisor, with scratch of the two lengths and one more, and more where
the recursion runs; `limbs.write_decimal` takes scratch as long as the
value on firmware and below 20 limbs. Use `limbs.decimal_scratch` for
the length to allocate. When reusing scratch across several operations,
take the largest requirement over the lengths you will actually use.
A shorter division can need more scratch than a longer one. An unmet
requirement stops the program, as `panic.require` does.

A destination may be an operand's own slice for `add`, `add_limb`,
`subtract`, `subtract_limb`, `multiply_limb`, `shift_left`, `shift_right`
and `divide_limb`. For every other routine it must not overlap an
operand. Reading digits is the layer's only failure.

On Cortex-M0, a program takes only the routines it calls. The whole layer
is 10,992 bytes at `size/auto`: multiplication, schoolbook on firmware,
is 858 of it, division 1,930 and text both ways 2,894.

The `big-limbs` fixtures check the routines against Python's integers on
every target; [their description](../compiler/tests/big/README.md#the-fixtures) says
how they are written.

[Executable example](../compiler/tests/fixtures/runtime/big-limbs/main.ldn)

## core/random

A deterministic generator of pseudorandom numbers. A seed gives the same sequence on every target.

| Call | What it does |
|---|---|
| `random.new` | Seed a generator from a `u64`, through splitmix64, as its authors suggest. |
| `random.from_entropy` | Seed one from 32 bytes of any `io.entropy` provider, the hosted system's or a test's scripted bytes. |
| `random.hash_seed` | Draw a map's `cmp.hash_seed` from 16 bytes of an `io.entropy` provider, with no generator involved. |
| `random.next` | Draw 64 bits. |
| `random.next_u32` | Draw 32 bits, the upper half of one draw. |
| `random.below` | Draw a value under a bound, each equally likely. |
| `random.shuffle` | Put a slice in a uniformly drawn order. |
| `random.unit_f64`, `random.unit_f32` | Draw a float from 0 up to 1, 1 excluded, from the upper 53 or 24 bits of one draw. |
| `random.between_u64`, `random.between_i64` | Draw an integer from `low` to `high`, both included, each equally likely. |
| `random.pick` | Draw one element of a slice, each equally likely. |
| `random.sample` | Fill a slice with distinct elements of another, in the source's order, every choice equally likely. |
| `random.weighted` | Draw a position in a slice of `u64` weights. A position's chance is its weight's share of their sum. |
| `random.fill` | Fill a byte slice from the generator. Never use it for a key. |
| `random.normal` | Draw from the standard normal distribution. |
| `random.exponential` | Draw from the exponential distribution of rate 1. |
| `random.jump` | Advance the generator by 2^128 draws, so copies give separate streams. |

`generator` is xoshiro256** 1.0, by Blackman and Vigna. It holds 256
bits of state, and each draw advances it. It is a value the caller keeps
and passes `inout`.

`below` masks a draw to the bound's width and draws again when the value
is too large, so it divides nothing and favours no value. A bound of
zero traps. The ranges, picks, samples and weights draw through `below`,
and trap the same way when there is nothing to draw: a `low` above
`high`, an empty slice, weights that sum to zero, or a sample larger
than its source.

`sample` is Knuth's selection sampling. It draws at most once for each
element and needs no storage of its own. The result keeps the source's
order, so `shuffle` it when the order should be random too.

`normal` is Marsaglia's polar method and `exponential` is `-log(1 - u)`.
Both are computed with `core/math`, which gives the same bits on every
target. Scale them yourself: `mean + deviation * random.normal(source)`,
or `random.exponential(source) / rate`.

To give threads or fibres their own streams from one seed, copy the
generator and `jump` each copy once more than the one before. The
streams then start 2^128 draws apart.

The generator's step uses shifts, exclusive ors and additions on `u64`, so
a Cortex-M0 draws what a 64-bit host draws. On every target its
sequences are the reference implementation's.

The generator is not cryptographic: its outputs reveal its state. Take a
key, a token or a password from `io.fill_random` directly.

[How the draws are checked](../compiler/tests/random/README.md) names
the reference each one is compared with and the tests of their
distributions.

[Executable example](../compiler/tests/fixtures/runtime/random-draws/main.ldn)

## core/atomic

A cell holding one `u8`, `u16`, `u32` or `u64`, read and written only
atomically, its operations' orderings in their names.

| Call | What it does |
|---|---|
| `atomic.new` | Make a cell holding a value, for a local or a field; module storage starts one `zeroed`. |
| `atomic.load`, `atomic.store` | Read with acquire ordering, write with release ordering. |
| `atomic.load_relaxed`, `atomic.store_relaxed` | The same, ordering nothing else: for a cache or a count. |
| `atomic.sole_add` | Add as the cell's one writer, wrapping, and return what it held: a relaxed load and a release store. |
| `atomic.exchange` | Store a value and return what the cell held, in one step that acquires and releases. |
| `atomic.add`, `atomic.add_relaxed` | Add, wrapping, and return what the cell held, in one step; the relaxed form orders nothing else. |
| `atomic.compare_exchange` | Store a value if the cell holds the one expected, and return what it held: equal to the expected exactly when it stored. |

Every operation takes the cell's address, `addr cell`. So a cell lives in
module storage or a field others reach by pointer, and is never copied
while another context uses it.

Sequential consistency is not offered; the compiler's builtins have it
([1620]).

`sole_add` is correct only while one context alone writes the cell, an
interrupt handler or one thread, since a second writer's store between
its load and its store is lost. It needs no read-modify-write, so every target has
it. Prototype 5's tick is one: the handler counts with it and any reader
loads.

```landin
mut ticks: atomic.cell(u32) = zeroed

count_tick: () -> none =
    _ = atomic.sole_add(addr ticks, 1)
end count_tick

now_ticks: () -> (count: u32) =
    count = atomic.load(addr ticks)
end now_ticks
```

Cortex-M0 has no atomic read-modify-write and no eight-byte atomic
access. There a `u64` cell, `exchange`, `add`, `add_relaxed` and
`compare_exchange` are refused with L0344 where the program writes them.
The error names what to use instead:

- `sole_add`;
- for state several contexts write, `platform/cortex_m`'s critical
  section, `disable_interrupts` to `restore_interrupts`.

A cell of any other type is refused on every target.

[Executable example](../compiler/tests/fixtures/runtime/atomic-tick-firmware/main.ldn)

## core/fibre

Fibres: tasks a function starts as a group and waits for before it goes on.

| Call | What it does |
|---|---|
| `fibre.group(failure_type)` | The group's type, for tasks that fail with `failure_type`. |
| `fibre.group_over(..., ..., ..., failure_type: ...)` | Cut a backing the caller lends into `count` equal stacks, run by any `fibre.scheduler`, and return the group `from` both. Its tasks fail with `failure_type`. |
| `fibre.turns_over` | The same over a `fibre.turns`, for tasks that must take turns. |
| `fibre.admit` | Wait for a free stack, copy a state onto it and start a task that calls a function with the copy. |
| `fibre.join` | Wait until every task has ended, and fail with the first failure any had, an atom of the group's `failure_type`. |
| `fibre.yield` | Let the provider's other fibres run, through `turns` evidence. |

A task is an ordinary function, `(inout state: T) -> none !
failure_type`. A group is generic over that set, the one its tasks fail
with (D4279):

- `failure_type` is the first formal of `group_over` and `turns_over`.
  Name it after the positional arguments, as in
  `fibre.group_over(runs, stacks, 2, failure_type: failures)`.
- `admit` and `join` deduce it from the group. A task's function fails
  with exactly that set, and `join` fails with it.
- The set may hold the program's own atoms. Nothing is mapped onto the
  library's.

A task's state is a value copied onto its own stack, so one
group holds tasks of different state types. `admit` wraps the function
and the state in a `fibre.bridge`. That bridge is a `fibre.task`, which
is what a provider starts; `hosted/thread`'s groups run the same task.

The state is kept until the task ends, `escaping into` the group: what it
refers to must outlive the group, as the function's own parameters and the
locals declared before the group do.

Two concepts say what runs the tasks:

| Concept | What it promises | Providers |
|---|---|---|
| `scheduler` | `start`, `finished` and `wait`; it may run each task to its end as it is admitted | `fibre.whole`, `blocking.host`, and every provider of `turns` |
| `turns` | a `scheduler` with `yield`: a task that yields lets every other unfinished one run first | `stacks.round`, `events.host`, `fake.signals` |

- A program written against `scheduler` must be right when every task
  runs to its end. One that needs turns asks `turns_over`, and is
  refused there for a provider of `scheduler` alone.
- Fibres are cooperative: a fibre gives the core away only inside a call
  to its provider, and the fibres of one provider are one execution
  context.
- The first failure is kept and the rest are dropped. Nothing cancels a
  fibre, so `join` returns only once every task has ended.
- A group must be joined before its backing goes. Nothing but the
  program's `defer fibre.join(group) else none` makes sure it is.
- Each stack is at least 512 bytes after its record; a smaller backing
  fails `mem.out_of_memory`.

### Which calls may switch

A fibre loses the core only inside a call to an entry of the provider
that runs it, and a provider says which of its entries may switch. A
program reads the first table below to know where another fibre may have
run; between two calls that may switch, nothing else of the provider's
has.

A provider of `turns`, the event-driven host among them, may switch in
the entries that wait, and only in those:

| Concept | May switch | Never switch |
|---|---|---|
| `fibre.scheduler`, `fibre.turns` | `wait`, `yield`, and `start` where the provider runs a new fibre at once | `finished` |
| `io.reader`, `io.writer` | `read`, `write`, `write_some`, which wait for input or for room | none |
| `io.programs` | `wait`, for a child to end, and the child's `read_child` and `write_child` | `spawn`, `close_input` |
| `time.clock` | `sleep` | `now` |
| `net.network` | `connect`, `connect_within`, `accept`, `send`, `receive`, `send_to`, `receive_from` | `listen`, `open_datagram`, `shutdown`, `local_address`, `peer_address`, `set_timeouts`, `set_no_delay`, `close` |
| `signal.signals` | `next_signal` | `watch`, `stop_watching` |

Every other entry of `core/io`, `core/time` and `core/net` never
switches:

- `files`, `process`, `environment`, `directories`, `file_system`,
  `terminals`, `entropy` and `wall_clock`, whose calls do not wait for
  another fibre;
- a provider's own queries, its last errno among them.

Shutting or closing a socket wakes the fibres waiting on it, whose calls
fail `io_failed`, and does not itself switch.

The library's own providers of turns switch in fewer:

| Provider | Switches in |
|---|---|
| `stacks.round` | `yield` and `wait`; its `start` prepares the fibre and returns |
| `fake.network` over turns | `accept`, `send`, `receive`, `receive_from`, `read`, `write` and `write_some`, and only where the call would wait |
| `fake.signals` | `next_signal` when nothing waits to be read, and its round's `yield` and `wait` |
| `events.host` | `yield` and `wait`; `read`, `write` and `write_some` when the file is not ready; `read_child` and `write_child` when the pipe is not; the programs' `wait`, for the child's end; `sleep` until its deadline; `accept`, `connect`, `connect_within`, `send`, `receive`, `send_to` and `receive_from` where the socket would wait; and `next_signal` when no arrival waits to be read. Its `start` prepares the fibre and returns, and `close`, of a file or a socket, `shutdown`, `close_input` and `stop_watching` wake the fibres waiting on what they end without switching |

Where a fake clock switches depends on how it was made:

- A `fake.clock` made by `clock_over` advances the clock in its `sleep`
  and returns, and switches nowhere.
- One `clock_over_beside` made beside a network that takes turns switches
  in `sleep`, taking the network's turns until the clock reaches its
  deadline.

A test with no fake network gives its fibres a clock that yields, as the
example below does.

[Executable example](../compiler/tests/fixtures/runtime/fibre-same-source-any-provider/main.ldn)

## core/fibre/stacks

The switch between stacks, and a round of fixed turns built on it.

| Call | What it does |
|---|---|
| `stacks.round_over` | Fill the caller's `stacks.round_space` and return a `stacks.round`, a provider of `fibre.turns` over the caller's table of records. |
| `stacks.prepare` | Lay out a fibre's first frame on a stack, for a provider of its own. |
| `stacks.switch` | Save the leaving fibre's registers and resume another's. |

How a round runs:

- Its entry 0 is the stack it was made on. Its other entries are the
  fibres it started, in the order they were started.
- `start` prepares and returns, and the fibre runs at its first turn.
- The table holds one entry more than the fibres that may be unfinished
  at once. It needs no initial value: the round reads only the entries it
  has written, and a `start` it refuses writes none.
- A fibre that ends hands its turn to the entry after it, so a fibre that
  yields resumes only when every other unfinished one has run, whichever
  of them ended meanwhile.
- When every unfinished fibre has yielded since anything last started or
  ended, the round calls its `stacks.idler` before it goes on: a device
  waits for an interrupt there, and `stacks.spin` returns at once.

### Stack limits and margins

In a program that prepares a stack, every function checks its frame
against the stack it runs on before it reserves the frame. It traps
`stack_exhausted` at its own site when the frame would go below the
stack's limit. So a task that goes too deep stops at the call that would
have overflowed, between switches as at them.

The limit stands a margin above the stack's lowest byte, room for a
failed check's handler. `--stack-report` gives the margin as
`margin_bytes`:

| Target | Margin in bytes |
|---|---|
| x86-64 and arm64 | 640 |
| RV64 and RV32 | 768 |
| Xtensa | 1024 |
| Cortex-M | 384, and 528 with a float unit |
| `wasm32-browser` | 0, with a separate panic reserve |

On the browser target, allow for the starting object that `stacks.prepare`
places at the top, then round the remaining top down to 16-byte alignment.
Allow another 16 bytes for the prepared context above the entry's frame
depth. The report's `prepared_bytes` and `entry_bytes` describe this same
reservation. Count it once.

A switch carries each stack's limit with the registers it saves.

A prepared stack is at least 128 words, or 176 with a Cortex-M float unit,
beside the few words its first frame keeps at its top.

Size a stack from two figures of `--stack-report`: the margin, and the
`depth_bytes` of the `routines` row named
`core.fibre.stacks.first_frame`. That routine is the first frame every
fibre starts in, and it calls the task, so its depth is what a stack must
hold below its top. No task has a row of its own. The depth is a bound
over every task the program can start, with the deepest provider of each
concept counted, and not the depth of the one task a group admits.

Every target with a native backend admits this module, and synthetic-32
does not. A program over `fibre.whole` or the blocking host does not
import it, and runs on every target.

[Executable example](../compiler/tests/fixtures/runtime/fibre-turns-interleave/main.ldn)

## core/cache

Cache maintenance for memory a device reads or writes behind the CPU's
caches: handing a DMA buffer between CPU and device as one concept,
`maintenance`, over ranges of whole lines (D227).

| Call | What it does |
|---|---|
| `cache.line` | The bytes in one of the provider's lines. |
| `cache.clean` | Write the range's dirty lines to memory and keep them: before a device reads what the CPU wrote, as a transmit does. |
| `cache.invalidate` | Discard the range's lines, so the next read is memory's: once a device has written it, as a receive completes. |
| `cache.clean_invalidate` | Both: before a device writes the range, as a receive is armed. |
| `cache.lines` | How many lines a range is, refusing one that is not whole lines. |
| `cache.cacheless` | The provider for memory no cache stands in front of: the barriers alone, on every target. |

A range must begin on a line and be a whole number of lines. One that is
not is refused with `cache.misaligned`, and nothing is maintained.

A range is never rounded out, because a rounded line can hold bytes the
caller does not own: an invalidate would lose their dirty copy, and a
clean would write their stale copy over what a device wrote. Align a DMA
buffer to the line and size it in lines, `link(align: 32)` on the
STM32H753, and no line it occupies holds anything else.

Every operation ends with the completion barrier, so it has reached the
point a device observes when it returns.

The order is the driver's, as D227 states it:

- clean and invalidate the receive buffer before the stream is armed;
- invalidate it once a count or completion says the bytes are written and
  before reading them;
- clean a transmit buffer before the stream is enabled.

The device barrier before each enable stays the driver's own.

`cache.cacheless(line)` takes the line a cached provider would have and
refuses the same ranges. So a driver tested on a cacheless core, or a
hosted one, takes the refusals it would take on a cached profile. A line
that is not a nonzero power of two is `cache.bad_line`.

The Cortex-M7's provider is `platform/cortex_m/l1`, on a cached profile
alone.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-cache/main.ldn)

## core/ble

To monitor a Bluetooth LE peripheral, start a scan with your controller.
Pass each legacy HCI LE Advertising Report event to `ble.scan` with the
16-bit service UUID. For malformed events or no match, `ble.scan` returns
zero. Otherwise the offset points to the address type and the next six
bytes hold the address in controller order. If the controller already
separates reports, use
`ble.advertises` on the advertising data and check connectability yourself.
A 16-bit UUID list must contain at least one UUID. A zero length ends
the advertising data. The parser ignores any bytes after it as padding.

Connect through the controller. Give each connection a separate
`ble.client` and call `ble.discover` with the service and characteristic
UUIDs. Send the first `count` bytes of `request` on the ATT bearer.
Feed complete responses and notifications to `ble.receive` in order.
Handle server-initiated ATT requests such as Exchange MTU in the caller.
Keep them out of `ble.receive`, which expects a response or notification.

* On `ble.send`, send the new request. Discovery walks characteristic
  declarations and descriptors, then writes the client configuration.
* On `ble.ready`, the peer has acknowledged the subscription.
* On `ble.changed`, read the value from byte offset three to the end of
  the incoming packet. Copy it before releasing the controller buffer.
* On `ble.ignore`, keep waiting. On `ble.failed`, close the connection.

Use one outstanding request per bearer and an ATT MTU of at most 247.
The controller owns scanning, connections, security and packet assembly.
The caller owns timeouts, peer selection and any queue. On timeout or
disconnect, discard pending packets for that connection, call
`ble.disconnect` and start discovery afresh after connecting. Handles
can change even for the same peer. The [BlueZ test](../compiler/tests/ble/README.md)
shows this with the Heart Rate service.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-ble/main.ldn)

## core/cdc

Use `cdc.device` for a full-speed USB serial console. The controller
owns endpoint buffers. The caller supplies one device with a 64-byte
control packet. Call `cdc.reset` on bus reset. On SETUP, cancel any
previous control transfer and pass the two little-endian words to
`cdc.setup`. Its result selects the next endpoint-zero operation.

* For `cdc.send`, send `count` bytes of `packet` with DATA1. Call
  `cdc.more` after completion. If it returns true, send the remaining
  bytes with DATA0. Finish with an empty OUT status packet.
* For `cdc.receive`, receive the line coding into `packet` and pass
  the actual length to `cdc.line_data`. Follow its result.
* For `cdc.acknowledge`, quiesce any affected endpoints, call
  `cdc.complete` and apply the changes before arming the empty IN
  packet. Only SET_ADDRESS (`pending == 5`) waits until the handshake
  completes. Call `cdc.complete` and set the address then.
* For `cdc.stall`, stall until the next SETUP.

Configuration 1 advertises interrupt IN 1 and bulk IN and OUT 2.
For each endpoint number n, bit 2n identifies IN and bit 2n+1 identifies
OUT in `halted` and `data1`. Toggle the corresponding `data1` bit on
successful transfer. On a completed halt request, stop the selected
direction. Clearing halt resets that direction to DATA0. Reconfiguration
clears both masks and discards completions from the previous configuration.

The [Pico console](../environments/boards/rp2040/README.md#usb-console)
echoes one packet at a time. Line coding and DTR/RTS are stored for the
application. The example drives no UART. It sends an initial SERIAL_STATE notification
with all modem bits clear.
The descriptor uses a bench identity. Supply your own assigned identifiers
before distributing hardware.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-cdc/main.ldn)

## core/line

Serial line settings: a UART's rate and frame, the divisor its baud-rate generator is set to, and the refusals every driver shares.

| Call | What it does |
|---|---|
| `line.settings` | A line: its `rate` in bits per second, `data_bits`, `parity` and `stop_bits`. |
| `line.default_settings` | 115,200 bits per second, 8N1. |
| `line.check` | Refuse a rate of zero and data bits outside 5 to 9. |
| `line.divisor` | The divisor nearest a rate, as a register holds it, or a refusal. |
| `line.frame_bits` | The bits of one frame, start and stop bits included. |
| `line.data_mask` | The bits of a received byte that hold the frame's data. |

`parity` is `no_parity`, `even_parity` or `odd_parity`, and `stop_bits`
is `one_stop_bit` or `two_stop_bits`.

Nothing in the module reads or writes a register, so it serves every
target. A driver computes each register image with it and encodes its
device's own bits, refuses what its peripheral cannot carry, and only
then writes. A refusal leaves the line as it was.

`divisor(clock, rate, oversampling, fraction_bits, least, most)` gives the
integer nearest `clock * 2^fraction_bits / (oversampling * rate)`, halves
up. It refuses two results with `line.unsupported_rate`:

- a value outside `least` to `most`, the register's range;
- a value whose rate misses by more than `line.tolerance`, two percent.
  That is half of what a receiver sampling 16 times a bit allows over an
  eleven-bit frame, leaving the rest to the other end.

Three peripherals as examples:

- An Arm PL011 is oversampling 16 with 6 fraction bits, its IBRD
  `value >> 6` and FBRD `value & 63`.
- An STM32 USART's BRR is oversampling 16 with 4.
- An Espressif UART's CLKDIV is oversampling 1 with 4, FRAG the low four
  bits.

The arithmetic is integer only, on `u64`, which a Cortex-M0 links
libgcc's helpers for: the derived driver's image grew by about 3.8 KB at
size/auto.

`line.unsupported_format` is a frame the peripheral cannot carry. `check`
gives it for data bits outside 5 to 9, and each driver gives it for what
its own peripheral lacks, nine data bits on every port in this
repository. Both atoms have their words from `compiler.summary`.

A UART may leave other bits above the data bits it receives: an STM32
USART keeps the parity bit at the word's top, bit 7 of seven data bits.
Every port's `read` returns a byte ANDed with `data_mask`, so a byte read
is its frame's data and nothing else.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-line/main.ldn)

## The numeric modules

Special functions; complex numbers; calculus, polynomials and interpolation; optimization; probability, statistics and learning; differential equations; fixed-point numbers and signal processing; linear algebra and geometry.

## numeric/special

The special functions statistics, physics and engineering reach for after
`core/math`'s, over `f32` and `f64`, a module of their own so that a
program of the elementary functions alone does not carry them, and the
same bits on every target as `core/math`'s are.

| Call | What it does |
|---|---|
| `special.inverse_erf`, `special.inverse_erfc`, `special.digamma`, `special.log_beta` | The inverses of `erf` and `erfc`, the derivative of `log_gamma`, and the logarithm of the beta function. |
| `special.gamma_lower`, `special.gamma_upper`, `special.gamma_lower_inverse`, `special.gamma_upper_inverse` | The regularized incomplete gamma functions P(a, x) and Q(a, x) = 1 - P(a, x), and the `x` each reaches a given value at: the chi-squared and Poisson distributions' tails. |
| `special.beta_lower`, `special.beta_upper`, `special.beta_lower_inverse`, `special.beta_upper_inverse` | The regularized incomplete beta function I_x(a, b) and its complement, and their inverses in `x`: the binomial, F and Student's t distributions' tails. |
| `special.exponential_integral` | Ei(x), the principal value of the integral of e^t / t up to `x`; E1(x) is `-exponential_integral(-x)`. |
| `special.bessel_j`, `special.bessel_y`, `special.bessel_i`, `special.bessel_k` | The Bessel functions of the first and second kind and their modified forms, of any real order. |

Every call takes either width, as `core/math`'s do, and computes at
`f64`, so each `f32` result is the `f64` one rounded once, correctly
rounded but for the rare result within a sliver of a midpoint. The `f64`
errors are a few ulp where the function is well conditioned and grow with
a large parameter, `a` for the incomplete gamma and beta functions and
the order for the Bessel functions, as each doc comment states with its
domain. Near the zeros of J, Y and digamma the error is counted in units
of the function's envelope rather than of its value. The `special-*`
fixtures check each bound on every target against the correctly rounded
values of Arb, or of MPFR for `digamma` and `exponential_integral`, and
[the measurements](../compiler/tests/math/README.md#the-special-functions-against-arb)
give each routine's largest error and its fixture's size. Most of them
exceed Cortex-M0's 32 KiB of flash with the soft double they need; the
inverse error functions, digamma and the exponential integral fit.

The routines port Boost.Math, under its licence, which asks only that the
notice stay with the source, in `numeric/special/LICENSE.boost`.

[Executable example](../compiler/tests/fixtures/runtime/special-digamma/main.ldn)

## numeric/complex

Complex numbers over `f32` and `f64`: a number with a real and an
imaginary part, its arithmetic and its elementary functions, built on
`core/math`. Landin has no operator overloading, so the arithmetic is
named routines.

| Call | What it does |
|---|---|
| `complex.add`, `complex.subtract`, `complex.multiply`, `complex.divide`, `complex.negate` | The arithmetic. |
| `complex.conjugate`, `complex.project` | The conjugate, C's `conj`, and the projection onto the Riemann sphere, C's `cproj`: every infinity becomes +∞ with a signed imaginary zero. |
| `complex.abs`, `complex.arg`, `complex.polar` | The magnitude, by `math.hypot`; the angle in [-π, π], by `math.atan2`; and both together. |
| `complex.from_polar` | The number with a given magnitude and angle. |
| `complex.exp`, `complex.log` | The exponential and the principal logarithm, cut along the negative real axis. |
| `complex.pow` | `pow(z, w)` is exp(w·log z), and 1 when `w` is 0. |
| `complex.sqrt` | The principal square root, whose real part is not negative. |
| `complex.sin`, `complex.cos`, `complex.tan` | The trigonometric functions. |
| `complex.sinh`, `complex.cosh`, `complex.tanh` | The hyperbolic functions. |
| `complex.asin`, `complex.acos`, `complex.atan`, `complex.asinh`, `complex.acosh`, `complex.atanh` | Their inverses. |

A `complex.number(f32)` or `complex.number(f64)` is a struct with the
fields `real` and `imaginary`, made with a struct literal:
`z: complex.number(f64) = (real: 1.0, imaginary: -2.0)`. Every routine
takes either width, as `core/math`'s do. A float literal alone is an `f32`
[0210], so pass a typed value for the `f64` routine. A name is C's where
it is the mathematics' own, and a word for the rest.

Infinities, NaN, signed zeros and branch cuts follow C's Annex G. An
infinite operand of `multiply` gives an infinity where plain IEEE
arithmetic would give NaN. Dividing a nonzero number by zero gives an
infinity. On a branch cut, the sign of a zero picks the side. Where
Annex G leaves a sign unspecified, nearly always that of a zero or an
infinity beside a NaN part, a routine gives whatever its arithmetic gives.

### Accuracy, sources and size

Each routine's error is stated in its doc comment for each part, in units
in the last place of that part of the exact result: zero for `add` and
`subtract`, which round each part once, and for the exact `negate`,
`conjugate` and `project`; about 1 for `multiply`; 1.5 or less for `abs`,
`arg`, `log` and `from_polar`; 2 for `exp` and `sqrt`; up to 3.6 for
`divide`, `sin`, `cos`, `sinh`, `cosh` and the inverse functions; and
2.3 for `tan` and `tanh` at `f64`. `pow` takes `log z` to twice the
precision, so its error does not grow with |w·log z|: it is within 3.5
units of the larger part. At `f32`, `tan`, `tanh` and `pow` round the
`f64` result once. The `complex-*` fixtures check each bound against MPC's
correctly rounded values on every target the gate runs, and
[the measurements](../compiler/tests/math/README.md) give the figures.

Nothing is ported. Every routine is written from the mathematics and from
published methods: Kahan's square root and inverse hyperbolic tangent,
and Hull, Fairgrieve and Tang's arcsine and arccosine.
msun's complex code is under a licence whose notice a program would have
to carry. Results are rounded to nearest. Nothing keeps state, and nothing
allocates.

Cortex-M0 has 32 KiB of flash and soft float. At `f32`, `add`, `subtract`,
`multiply`, `divide`, `sqrt`, `atan` and `atanh` fit there with room for a
program, and so do `add`, `subtract` and `sqrt` at `f64`. One elementary
function at `f64`, or a trigonometric or hyperbolic one at either width,
takes a program past 32 KiB with the `core/math` routines it calls and
libgcc's soft float. Those fixtures run on the Cortex-M7 emulator lane
instead, and on the hosted targets.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-complex/main.ldn)

## numeric/calculus

What is done to a function of one variable that the program computes:
its roots, its minima, its derivative and its integral, over `f32` and
`f64`. The function is a function value given a context, as
`sort.sort_by`'s comparison is: `f(by, x)` returns the function at `x`,
and `by` carries whatever data it needs.

| Call | What it does |
|---|---|
| `calculus.root` | A root in a bracket, an interval over whose ends `f` changes sign, by Brent's method: inverse quadratic interpolation where it makes progress and bisection where it does not. The one to reach for. |
| `calculus.bisection` | A root in a bracket by halving it, one bit an evaluation. |
| `calculus.newton` | A root in a bracket by Newton's method, where `f` gives its derivative too, falling back to bisection wherever a step would leave the bracket. |
| `calculus.minimum` | A minimum in an interval by Brent's method: parabolic interpolation, and golden section where that does not make progress. |
| `calculus.golden_section` | A minimum in an interval by golden section search alone. |
| `calculus.derivative` | The derivative at a point by Ridders' extrapolation of central differences, with an estimate of its error. |
| `calculus.gauss_legendre`, `calculus.gauss` | The nodes and weights of the Gauss–Legendre rule of any order, and the integral by a rule. |
| `calculus.integrate`, `calculus.integrate_scratch` | The integral over a finite, half-infinite or infinite interval by adaptive Gauss–Kronrod quadrature to an absolute or relative tolerance, in the intervals of the caller's scratch. |
| `calculus.point`, `calculus.estimate`, `calculus.integral` | What the routines return: the place and value found, an estimate with its error, and an integral with its error and whether it met the tolerance, each with the number of times `f` was evaluated. |
| `calculus.not_bracketed` | The failure of a root finder whose interval does not change sign. |

```landin
import numeric/calculus

--  numeric/calculus at f32 with no function of core/math's: Brent's root of
--  x² - 2 within its stopping width, a bracket without a sign change
--  refused, and the 15-point Kronrod rule integrating x⁴ exactly on one
--  interval.
square_less_two: (by: f32, x: f32) -> (value: f32) =
    value = x * x - by
end square_less_two

fourth: (by: f32, x: f32) -> (value: f32) =
    value = x * x * x * x
end fourth

exercise: () -> (ok: bool) =
    ok = false
    found := calculus.root(f: square_less_two, by: f32(2.0), lower: f32(1.0), upper: f32(2.0),
                           tolerance: f32(0.0)) else begin
                               return
                           end
    error := found.at - f32(1.4142135)
    return when error > f32(0.000001) or error < f32(-0.000001)
```

### Accuracy and stopping

A root is located to the routine's stopping width: twice the caller's
`tolerance` and four floats of the root, or wherever `f` is exactly zero.
How close that is to the true root depends on how accurately `f` is
computed where it crosses zero. A minimum's place is good only to about
the square root of the width's precision, where a smooth function is
flat; its value is good to the width. Every result says how many times
`f` was evaluated, which is what a method costs when `f` is dear. The
`calculus-*` fixtures hold each method to its stated tolerance on test
problems with known answers on every target, and
[the measurements](../compiler/tests/calculus/README.md) record the
evaluations each spent.

`integrate` returns its estimate with `converged` false, rather than
failing, when the scratch runs out of intervals or an interval cannot be
halved further. Its error bound is QUADPACK's estimate, which holds for a
function smooth on the scale of the intervals; an integrable singularity
at an end still converges, more slowly, and the whole line is integrated
by substitution, so `f` must fall faster than 1/x.

Nothing is ported: each routine is written from the published method its
doc comment names. Nothing allocates, and nothing keeps state.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-calculus/main.ldn)

## numeric/polynomial

Polynomials in one variable over `f32` and `f64`, each the caller's slice
of coefficients, lowest power first: `[c0, c1, c2]` is c0 + c1·x + c2·x².
Their values, arithmetic, derivatives, integrals and complex roots, and
Chebyshev series, which approximate a function on an interval.

| Call | What it does |
|---|---|
| `polynomial.evaluate`, `polynomial.evaluate_with_slope`, `polynomial.degree` | The value at a point by Horner's rule, the value and the derivative, and the index of the last coefficient that is not zero. |
| `polynomial.add`, `polynomial.subtract`, `polynomial.multiply`, `polynomial.divide` | The arithmetic, each into a slice of the caller's of the length the routine states; `divide` gives the quotient and the remainder. |
| `polynomial.derivative`, `polynomial.integral` | The derivative, one coefficient shorter, and the antiderivative with a given constant, one longer. |
| `polynomial.roots`, `polynomial.found` | Every root, as `numeric/complex`'s numbers, by the Aberth–Ehrlich iteration, and how many it found, with the evaluations it spent and whether it converged. |
| `polynomial.chebyshev_fit` | The Chebyshev series of n terms interpolating a function, given as `calculus`'s routines take it, at the Chebyshev points of an interval. |
| `polynomial.chebyshev_evaluate`, `polynomial.chebyshev_derivative`, `polynomial.chebyshev_integral` | The series' value by Clenshaw's recurrence, and the series of its derivative and of its integral. |

A slice of the wrong length is a mistake in the calling program and stops
it, reported at the call. `roots` finds each root as accurately as its
condition allows: a simple, well-separated root to a few floats, a root
of multiplicity m to about the m-th root of the width's precision, and
Wilkinson's ill-conditioned roots of degree 10 to about 10^-10 at `f64`.
A real polynomial's complex roots come in conjugate pairs to that
accuracy. A Chebyshev series fitted to a smooth function converges as
fast as the function is smooth, and of all polynomials of its degree it
is within a small factor of the best approximation. The
`polynomial-*` fixtures hold each routine to its stated bound on every
target.

[Executable example](../compiler/tests/fixtures/runtime/polynomial-roots/main.ldn)

## numeric/interpolation

A function known by its values at nodes, evaluated between them, over
`f32` and `f64`. The nodes are the caller's ascending slice `x`, the
values `y`.

| Call | What it does |
|---|---|
| `interpolation.linear`, `interpolation.linear_even`, `interpolation.locate` | A table, linear between its nodes: over any ascending nodes, found by bisection, or over evenly spaced ones, found by division; and the interval that holds a point. |
| `interpolation.barycentric_weights`, `interpolation.chebyshev_points`, `interpolation.barycentric` | The polynomial through every node, in barycentric form: the weights of any nodes, the Chebyshev points of an interval with their weights, and the value at a point. |
| `interpolation.natural_spline`, `interpolation.clamped_spline`, `interpolation.not_a_knot_spline` | The cubic spline through the data, with its second derivative zero at the ends, with given end slopes, or with no end condition. |
| `interpolation.monotone` | The monotone cubic, which rises, falls or stays flat wherever the data do and never overshoots them. |
| `interpolation.cubic` | The piecewise cubic with given values and slopes at the nodes, which evaluates any of the four above. |

Each spline routine and `monotone` writes the slope at every node into
the caller's slice, so one routine, `cubic`, evaluates them all. Past
either end, a table and a cubic continue their end interval. At evenly
spaced nodes a polynomial through many points oscillates without bound;
at Chebyshev points it converges for any smooth function, and the
barycentric form evaluates it stably. The `interpolation-*` fixtures
hold each routine to its stated bound on every target.

[Executable example](../compiler/tests/fixtures/runtime/interpolation-splines/main.ldn)

## numeric/optimize

What is done to a function of many variables: its least value, with or
without bounds on the variables, the least sum of squares of many
functions, the zeros of a system of equations and the optimum of a
linear program, over `f32` and `f64`. The function is a function value
given a context, as `calculus`'s routines take one: `f(by, x, gradient)`
returns the function's value at `x` and, when `gradient` is not empty,
writes its gradient there too, NLopt's convention. `derivatives` says
where the gradient comes from: `given`, and the routine asks `f` for it;
or `forward` or `central`, and the routine computes it by differences
and always passes `f` an empty `gradient`, so a function that has no
gradient ignores the argument. Many functions whose sum of squares is
sought, or a system of equations, are `f(by, x, residuals, jacobian)`:
it writes its values into `residuals` and, when `jacobian` has rows,
their derivatives there, row `i` those of value `i`.

### The methods

| Call | What it does |
|---|---|
| `optimize.bfgs`, `optimize.bfgs_scratch` | The least value near a point by the BFGS method, which keeps the whole inverse Hessian, n² of scratch for n variables, with a line search for the strong Wolfe conditions. |
| `optimize.limited_memory_bfgs`, `optimize.limited_memory_scratch`, `optimize.limited_memory_indices` | The least value with every variable within its bounds, by the limited-memory BFGS method of Byrd, Lu, Nocedal and Zhu, which keeps the last `history` pairs of steps and gradient changes. Empty `lower` and `upper` are no bounds. |
| `optimize.inequalities`, `optimize.inequalities_scratch` | A local search under smooth nonlinear inequalities by the augmented Lagrangian method. Supply the objective gradient and constraint Jacobian. |
| `optimize.conjugate_gradients`, `optimize.conjugate_scratch` | The least value by nonlinear conjugate gradients, which keep six vectors, with the `method`'s β. |
| `optimize.conjugate_kind`, `optimize.fletcher_reeves`, `optimize.polak_ribiere`, `optimize.hager_zhang` | How conjugate gradients make their next direction: Fletcher and Reeves's β, Polak and Ribière's kept at least 0, the one to reach for, or Hager and Zhang's, which descends whatever the line search does. |
| `optimize.nelder_mead`, `optimize.nelder_mead_scratch` | The least value by Nelder and Mead's simplex search with Gao and Han's coefficients, which compares values and needs no derivatives. The first simplex is `x` and `x` moved along each axis by `step` times the larger of 1 and that element's magnitude. |
| `optimize.gauss_newton`, `optimize.gauss_newton_scratch`, `optimize.gauss_newton_indices` | The least sum of squares of `residuals` functions by Gauss–Newton's method with a line search, each step a least squares solution, of least norm where the Jacobian is rank deficient. It can converge slowly or not at all where the least sum is not near 0. |
| `optimize.levenberg_marquardt`, `optimize.levenberg_marquardt_scratch` | The least sum of squares by Levenberg and Marquardt's method with Nielsen's update of its damping and Moré's scaling, each step a least squares problem solved by QR. |
| `optimize.newton`, `optimize.hybrid`, `optimize.equations_scratch`, `optimize.equations_indices` | A zero of n functions of n variables: by Newton's method with a line search, taking the steepest descent of the sum of squares where the Jacobian is singular; or by Powell's hybrid method, a dogleg within a trust region with Broyden's updates between evaluations of the Jacobian, which spends few evaluations when the Jacobian is differenced. |
| `optimize.linear_program`, `optimize.linear_program_scratch`, `optimize.linear_program_indices` | The optimum of a linear program by the simplex method in two phases on a dense tableau, with Bland's rule after a pivot that did not move, so it does not cycle. |
| `optimize.relation`, `optimize.at_most`, `optimize.equal`, `optimize.at_least` | How a row of a linear program stands to its bound. |
| `optimize.derivative_source`, `optimize.given`, `optimize.forward`, `optimize.central` | Where the gradient or the Jacobian comes from: the function writes it, or the routine differences it, forward at one evaluation more for each variable or centrally at two, about twice as accurate. |
| `optimize.outcome`, `optimize.converged`, `optimize.stalled`, `optimize.limit_reached` | How a minimization, a fit or a solve ended. |
| `optimize.result` | What a method returns: `value`, the function at the point left in `x`, or for least squares and systems the sum of the squares of the residuals there; `evaluations`; `iterations`; and the `outcome`. |
| `optimize.program_outcome`, `optimize.optimal`, `optimize.infeasible`, `optimize.unbounded`, `optimize.program_result` | How a linear program ended, and what `linear_program` returns: `value`, the objective at the point left in `x`, `iterations`, its pivots, and the `outcome`. |

```landin
import numeric/dense
import numeric/optimize

--  numeric/optimize at f32: Nelder and Mead's simplex search finds the
--  least of a quadratic of two variables, and the simplex method the
--  optimum of a linear program of two rows, (x, y) = (2, 6) for the
--  Wyndor glass problem's last two rows.
--  Nelder–Mead never asks for the gradient, so `bowl` writes none.
bowl: (by: f32, x: []f32, gradient: []mut f32) -> (value: f32) =
    a := x[0] - f32(1.0)
    b := x[1] + f32(0.5)
    value = a * a + by * b * b
end bowl

near: (a: f32, b: f32) -> (yes: bool) =
    yes = a - b < f32(0.0001) and b - a < f32(0.0001)
end near

exercise: () -> (ok: bool) =
    ok = false
    mut scratch: [15]f32 = zeroed
    mut x: [2]f32 = [f32(-1.0), f32(2.0)]
    found := optimize.nelder_mead(f: bowl, by: f32(4.0), x: x, step: f32(0.5),
                                  tolerance: f32(0.00001), limit: 400, scratch: scratch)
    return when found.outcome <> optimize.converged
    return when not (near(x[0], f32(1.0)) and near(x[1], f32(-0.5)))
```

An unconstrained or bound-constrained method starts at `x` and leaves the best
point it found there. How it ended is reported, never a failure:
`converged` when its stopping test held, `stalled` when no step could
make progress at the arithmetic's precision, which is how a method ends
when its tolerance cannot be met, and `limit_reached` when it spent its
`limit` of evaluations first. Every result counts the calls of `f`, the
ones the differences made included, which is what a method costs when
`f` is dear. Scratch too short, shapes that disagree or a negative
tolerance are mistakes in the calling program and stop it, reported at
the call.

### Smooth inequalities

For a curved boundary such as an ellipse, write each constraint as
cᵢ(x) ≤ 0. For example, 4x² + y² ≤ 25 gives the value 4x² + y² − 25
and Jacobian row (8x, 2y). On every call `f(by, x, gradient, c, jacobian)`
returns the objective and fills all three output arguments. The
[starting points and callbacks](../compiler/tests/fixtures/runtime/optimize-inequalities/main.ldn)
include a point outside the feasible region.

Give `inequalities` one multiplier per constraint and a positive finite
penalty. Start with 1 for constraints on similar scales. With n variables
and m constraints, scratch takes nm + 3n + 2m elements. This method
leaves the last iterate in `x` and `multipliers`. Its limit counts steps
and updates between inner solves, so a line search may evaluate the
callback several times per iteration.

On convergence, the multipliers λ are nonnegative. Each constraint is at
most the tolerance, and each component of ∇f + Jᵀλ and each product λᵢcᵢ
is within that tolerance of zero. These tests establish approximate
stationarity, feasibility and complementarity. A stationary point can be
a saddle point. A limit or stall leaves feasibility undecided.

### Linear programs and choosing a method

A linear program is the least of cᵀx over x ≥ 0, with each row of the
constraints `at_most`, `equal` to or `at_least` its bound; it ends
`optimal`, `infeasible`, when no point meets its rows, `unbounded`, when
the objective decreases without bound over the points that do, or
`limit_reached`, when its `limit` of pivots ran out. Work space is the
caller's: `scratch` of items and, for some routines, `indices`, of the
lengths the function beside each routine gives. Nothing allocates,
nothing keeps state between calls, and nothing is ported: each routine
is written from the published method its doc comment names. The
`optimize-*` fixtures hold the methods on the 35 test problems of Moré,
Garbow and Hillstrom and on small linear programs on every target, and
[the measurements](../compiler/tests/optimize/README.md) record each
run's evaluations and the minimum it reached.

Reach for `limited_memory_bfgs` for most smooth problems, and wherever
the variables have bounds; `bfgs` where the variables are few;
`levenberg_marquardt` for least squares; `hybrid` for a system of
equations; and `nelder_mead` where there are no derivatives and the
variables are few.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-optimize/main.ldn)

## numeric/distribution

What a family of probability distributions determines once its parameters
are given: its density or mass, the probability of each tail, the
quantiles of both tails, and draws from `core/random`'s generator. A
family's routines share its name as a prefix and take its parameters in
one order, after the point or the probability:
`normal_below(x, mean, deviation)`. What is computed from data is
`numeric/statistics`'.

### Every family's routines

| Call | What it does |
|---|---|
| any family's `_density`, `_log_density` | The density at `x` and its logarithm, which stays finite where the density underflows: what a likelihood sums. Outside the support they are 0 and -infinity. |
| any family's `_below`, `_above` | P(X <= x) and P(X > x), each computed directly, so that a small upper tail, a p-value, keeps its digits. |
| any family's `_quantile`, `_quantile_above` | The `x` with P(X <= x) = p, and the `x` with P(X > x) = q, accurate for a small `q`. They reach the ends of the support at 0 and 1. |
| any family's `_draw` | One value from the generator, passed `inout`. The same seed gives the same values on every target. |
| `distribution.uniform` with `_density`, `_log_density`, `_below`, `_above`, `_quantile`, `_quantile_above`, `_draw` | Uniform on [`low`, `high`]. |
| `distribution.normal` with `_density`, `_log_density`, `_below`, `_above`, `_quantile`, `_quantile_above`, `_draw` | The normal of a `mean` and a `deviation`. Drawn by `random.normal`. |
| `distribution.log_normal` with `_density`, `_log_density`, `_below`, `_above`, `_quantile`, `_quantile_above`, `_draw` | The distribution of a value whose logarithm is normal with that `mean` and `deviation`; x > 0. |
| `distribution.exponential` with `_density`, `_log_density`, `_below`, `_above`, `_quantile`, `_quantile_above`, `_draw` | The exponential of a `rate`; x >= 0. |
| `distribution.gamma` with `_density`, `_log_density`, `_below`, `_above`, `_quantile`, `_quantile_above`, `_draw` | The gamma of a `shape` and a `scale`; x >= 0. Drawn by Marsaglia and Tsang's method. |
| `distribution.chi_squared` with `_density`, `_log_density`, `_below`, `_above`, `_quantile`, `_quantile_above`, `_draw` | Chi-squared of `degrees` of freedom, which need not be whole. |
| `distribution.beta` with `_density`, `_log_density`, `_below`, `_above`, `_quantile`, `_quantile_above`, `_draw` | The beta of shapes `a` and `b` on [0, 1]. |
| `distribution.student_t` with `_density`, `_log_density`, `_below`, `_above`, `_quantile`, `_quantile_above`, `_draw` | Student's t of `degrees` of freedom; infinite degrees give the normal. |
| `distribution.f` with `_density`, `_log_density`, `_below`, `_above`, `_quantile`, `_quantile_above`, `_draw` | Snedecor's F of `numerator` and `denominator` degrees, both finite. |
| `distribution.weibull` with `_density`, `_log_density`, `_below`, `_above`, `_quantile`, `_quantile_above`, `_draw` | The Weibull of a `shape` and a `scale`; x >= 0. |
| `distribution.binomial` with `_mass`, `_log_mass`, `_below`, `_above`, `_quantile`, `_quantile_above`, `_draw` | The successes in `trials` of a given `chance`. Counts are `u64`; `_quantile` is the least count whose `_below` reaches p, `_quantile_above` the least whose `_above` is at most q. |
| `distribution.poisson` with `_mass`, `_log_mass`, `_below`, `_above`, `_quantile`, `_quantile_above`, `_draw` | The Poisson count of a `mean`. |
| `distribution.geometric` with `_mass`, `_log_mass`, `_below`, `_above`, `_quantile`, `_quantile_above`, `_draw` | The failures before the first success of a given `chance`. |
| `distribution.negative_binomial` with `_mass`, `_log_mass`, `_below`, `_above`, `_quantile`, `_quantile_above`, `_draw` | The failures before the `successes`-th success, where `successes` is any positive real. |
| `distribution.no_count` | The largest `u64`, which a discrete quantile or draw gives where a float would be NaN, and at 1 for a family with no largest count. |
| `distribution.multivariate_normal_factor` | Factors a covariance, a `dense.matrix`, in place into its Cholesky factor, failing `dense.not_positive_definite`. The factor serves every density and draw after it. |
| `distribution.multivariate_normal_density`, `distribution.multivariate_normal_log_density` | The density at a vector and its logarithm, from the mean, the factor and scratch as long as the vector. |
| `distribution.multivariate_normal_draw` | Fills a vector with one draw: the mean plus the factor times independent normals. |

```landin
import numeric/distribution
import core/random

--  numeric/distribution at f32, small enough for Cortex-M0: the uniform
--  distribution on [2, 6] at points where its functions are exact, each
--  quantile undoing its distribution function, and a hundred draws from a
--  fixed seed inside its support.  The program exits 42 when every check
--  holds, and otherwise with the number of the first that did not, from 1.
low: f32 = 2.0
high: f32 = 6.0

--  The first check that failed, from 1, or 0.
exercise: () -> (failed: u8) =
    failed = 0
    if distribution.uniform_density(f32(3.0), low, high) <> f32(0.25)
      or distribution.uniform_below(f32(3.0), low, high) <> f32(0.25)
      or distribution.uniform_above(f32(3.0), low, high) <> f32(0.75) then
        failed = 1
        return
    end if
    if distribution.uniform_quantile(f32(0.25), low, high) <> f32(3.0)
      or distribution.uniform_quantile_above(f32(0.75), low, high) <> f32(3.0) then
        failed = 2
        return
    end if
```

### Domains and accuracy

Every routine takes `f32` or `f64` and computes at `f64`, so an `f32`
result is the `f64` one rounded once. A parameter outside its family's
domain, or a probability outside [0, 1], gives NaN, or `no_count` where
the result is a count, and a draw then takes nothing from the generator.
A mistake in a call's shape, a covariance that is not square or scratch
too short, stops the program, reported at the call.

At `f64` the distribution functions and quantiles are within a few ulp
to a few tens where the function is well conditioned. The log-normal's
and Weibull's densities and tails, and the gamma, beta, t and F densities
far from their modes, lose as many ulp as their exponent is large, as their
sensitivity to `x` does; the log-densities do not. The masses keep their
relative accuracy far into the tails. The `distribution-*` fixtures hold
each routine to its stated bound against 40-digit values on every target,
and [the measurements](../compiler/tests/statistics/README.md) give each
routine's largest error.

The distribution functions stand on `numeric/special`'s incomplete gamma and
beta functions and their inverses; the densities of large shapes and the
masses use Loader's saddle-point form. The binomial and Poisson are drawn
by inversion where the mean is small and by Hörmann's transformed
rejection where it is large. Left out: the multivariate normal's distribution
function, the probability of a box, and F with infinite degrees, which
gives NaN. Nothing allocates, and nothing keeps state but the caller's
generator.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-distribution/main.ldn)

## numeric/dataframe

Keep one slice of `dataframe.cell(T)` per column, with the same row
index across all columns. Read `value` only when `valid` is true.
Between `csv.begin_row` and `csv.end_row`, call `integer_field` for
an i64 column or `real_field` for an f64 column. Each consumes one
field. An empty field, quoted or bare, gives null. A missing field or
a number that `core/text` cannot parse raises `data.refused`. Check
`csv.more` before closing the row to reject extra fields.

To keep rows where a reading exceeds a threshold, give each boolean
cell the reading's validity and the result of the comparison when
valid. `filter` writes indices of true cells in order, skipping false
and null. Use the indices to read any column. For two i64 key columns,
`join` writes pairs of indices in left row order and then right row
order. Two left rows and three right rows with the same key give six
pairs. Null keys never match. Pass `keep_left` as true for a left join,
where an unmatched row gets a null right index, or false for an inner join.

`summarize` groups i64 keys in order of first appearance. All null keys
share a group. Each result counts rows and non-null values separately.
Only rows with both an f64 value and an f64 weight contribute to the
weight total and weighted mean. Zero total gives a null mean. The
[numerical rules](../numeric/statistics) of `weighted_moments_of` apply,
with `data.refused` for negative or nonfinite contributing weights,
overflow of their total or unequal column lengths.

All three operations return the number of entries written. Use separate
output and scratch buffers and discard their contents on `data.full` or
any other failure. The join scans the right column per left key. Grouping
can also take quadratic time and uses two f64 scratch slices, each as
long as the largest group's number of complete pairs.

[Executable example](../compiler/tests/fixtures/runtime/dataframe/main.ldn)

The seven-row example checks its peak buffer storage on 64-bit targets. Its columns, mask,
three indices, nine join pairs, four summaries and CSV and grouping
scratch together occupy 856 bytes, excluding input, expected answers
and fixed call frames.

## numeric/plots

Pass a column of `dataframe.cell(f64)` to `plots.line` or
`plots.histogram`. Both draw over the pixels you supply. Clear them
first for a fresh plot. In `plots.layout`, set `image` to a full
`glyphs.target` with `first` zero. Set `ink` for the
axes and title and `series` for the data, both in RRGGBBAA order.
Supply the title as Unicode scalars with the glyph table and masks.
The pen starts at column zero on `baseline` and moves by each glyph's
advance. Leave room above `top` for the title.

With coordinates starting at zero, the data run from column 3 to
width minus 2 and from row `top` to height minus 4. Allow at least
seven columns and six rows from `top` down. The left ticks mark the
top and bottom of that area. Empty and all-null columns still draw
the frame and title.

- `line` places the first and last rows at the bottom ticks and spaces
  the intervening rows evenly. A null keeps its place and breaks the
  line. The lowest and highest present values span the vertical range.
  A constant series sits halfway up and a lone row halfway across.
  Pixel ties round up in value and to the right in row index.
- `histogram` needs one scratch f64 per present value and one u64
  count per bin. Allow at least two horizontal pixel intervals per bin.
  The bottom ticks mark equal steps from `lower` to `upper`. As in
  `numeric/statistics`, a value on an interior edge
  goes to the bin on its right and the last bin includes `upper`.
  The tallest bar fills the height. Every nonzero count gets at least
  one pixel. The result counts values below and above the range and
  nulls separately.

Use disjoint buffers and finite observations. A missing title glyph
gives `glyphs.missing`. Invalid geometry, masks, nonfinite observations,
short storage or a histogram range without positive finite width give
`glyphs.invalid`. Discard outputs on failure.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-plots/main.ldn)

## numeric/statistics

What data determine: their moments, quantiles and histogram, the standard
tests of hypotheses, and least-squares regression, over `f32` and `f64`.
The data are the caller's slices. The p-values come from
`numeric/distribution`.

| Call | What it does |
|---|---|
| `statistics.moments`, `statistics.add`, `statistics.combine`, `statistics.moments_of` | An accumulator of the count, the mean and the central sums to the fourth. Its empty value is `zeroed`. `add` takes one value and `combine` another accumulator, so the results of chunks or threads merge; `moments_of` takes a slice in two passes, the more accurate where the data are at hand. |
| `statistics.mean`, `statistics.variance`, `statistics.population_variance`, `statistics.deviation` | The mean, the variance over n - 1 and over n, and the square root of the first. |
| `statistics.skewness`, `statistics.kurtosis`, `statistics.adjusted_skewness`, `statistics.adjusted_kurtosis` | The skewness and the excess kurtosis as the moments give them, and corrected for the sample's size, as SciPy's `bias=False`. |
| `statistics.pairs`, `statistics.add_pair`, `statistics.combine_pairs`, `statistics.pairs_of` | The same accumulator for pairs (x, y). |
| `statistics.covariance`, `statistics.population_covariance`, `statistics.correlation` | The covariance over n - 1 and over n, and Pearson's r, kept within [-1, 1]. |
| `statistics.quantile`, `statistics.median` | The quantile of data sorted ascending, by linear interpolation between order statistics (Hyndman and Fan's type 7, R's and NumPy's default), and the quantile at 1/2. |
| `statistics.histogram`, `statistics.outside` | Counts into the caller's equal bins over [lower, upper], the last closed at `upper`, and how many values fell `below`, `above` or were `missing`, NaN. |
| `statistics.test`, `statistics.alternative`, `statistics.two_sided`, `statistics.less`, `statistics.greater` | What every test returns: its `statistic`, its `p` and the `degrees` of freedom, NaN where the statistic's distribution has none. And the direction a test looks in, as SciPy's `alternative`: `greater` asks whether the first sample tends larger. |
| `statistics.t_test`, `statistics.t_test_paired` | Student's t-test of one sample's mean against a hypothesized value, and of paired samples' differences. |
| `statistics.t_test_pooled`, `statistics.t_test_welch` | The t-test of two independent samples, with equal variances assumed or with Welch's degrees of freedom. |
| `statistics.chi_squared_fit`, `statistics.chi_squared_independence` | Pearson's chi-squared of observed against expected counts, and of a contingency table, a `dense.matrix`, whose expected counts it writes; Yates's correction on a two by two table when asked. |
| `statistics.ranks` | The ranks of values from 1, ties sharing their average, with the tie sum the rank tests correct by. |
| `statistics.mann_whitney`, `statistics.mann_whitney_exact` | The Mann–Whitney U test of two samples by its normal approximation, and by U's exact distribution for samples without ties. |
| `statistics.wilcoxon` | Wilcoxon's signed-rank test of differences, zeros dropped. |
| `statistics.kruskal_wallis` | The Kruskal–Wallis H test of several samples, given one after another with their sizes. |
| `statistics.spearman` | Spearman's rank correlation and its test. |
| `statistics.kolmogorov_smirnov`, `statistics.kolmogorov_scratch` | The Kolmogorov–Smirnov test of a sorted sample against a continuous distribution function, a function value given a context as `numeric/calculus` takes one, and the length of its scratch. |
| `statistics.kolmogorov_smirnov_two`, `statistics.kolmogorov_smirnov_two_scratch` | The test of two sorted samples against each other, and the length of its scratch. |
| `statistics.kolmogorov_above`, `statistics.smirnov_above` | The distributions the tests read: the probability that the two-sided, or the one-sided, statistic of a sample of a given size is at least a value. |
| `statistics.linear_regression`, `statistics.regression_scratch`, `statistics.fit` | Least squares of a response on the columns of a design matrix by Householder QR. It writes the coefficients and their standard errors and returns the residual variance and degrees, R² and adjusted R², and the F statistic with its p. Fails `dense.singular` where the design is not of full rank. |
| `statistics.coefficient_test` | The t and p of one coefficient from its estimate, its error and the residual degrees. |
| `statistics.simple_regression`, `statistics.line` | The straight line through pairs, as SciPy's `linregress`: slope, intercept, correlation, p and both standard errors, without `numeric/dense`. |

### A worked example

```landin
import core/sort
import numeric/statistics

--  numeric/statistics at f32: eight readings near 1000, their mean and
--  variance streamed and in two passes, their lower quartile once sorted,
--  and a histogram of four bins with one reading above its range.  The
--  program exits 42 when every check holds, and otherwise with the number
--  of the first that did not, from 1.
readings: [8]f32 = [1004.0, 1007.0, 1013.0, 1016.0, 1004.0, 1007.0, 1013.0, 1030.0]

--  Whether `x` is within `by` of `y`.
near: (x: f32, y: f32, by: f32) -> (yes: bool) =
    yes = x - y < by and y - x < by
end near

--  The first check that failed, from 1, or 0.
exercise: () -> (failed: u8) =
    mut m: statistics.moments(f32) = zeroed
    for x in readings do
        statistics.add(m, x)
    end for
    whole := statistics.moments_of(readings[0..<8])
    --  The variance is 519.5 / 7.  Streamed, its error is bounded by n ε
    --  times the condition 1 + mean / deviation, about 120, so 0.005; the
    --  two passes keep it within a few ulp.
    variance := statistics.variance(m)
    mut sorted: [8]f32 = readings
    sort.sort(sorted[0..<8])
    lower := statistics.quantile(sorted[0..<8], f32(0.25))
    mut bins: [4]u64 = zeroed
    rest := statistics.histogram(readings[0..<8], f32(1000.0), f32(1020.0), bins[0..<4])
```

### Accuracy, allocation and what is left out

The moments are computed in the data's own width by methods that stay
accurate far from zero, where the textbook Σx² - (Σx)²/n loses every
digit. Streamed, the central sums of n values are within about n ε κ of
their size, where κ = 1 + |mean|/deviation; in two passes, within
n ε + (n ε κ)². Empty data give NaN; one value gives a NaN variance and a
zero population variance; constant data have a NaN skewness and
kurtosis.

For survey data, pass equal-length slices of observations and weights to
`weighted_moments_of`. It skips zero weights, even for missing readings.
Divide `m2`, `m3` or `m4` by `weight` for the population central moment.
An empty sample or zero total weight gives NaN for the mean and sums.
Use finite, nonnegative weights. An invalid weight or a total that
overflows gives NaN in every field.

`quantile_unsorted` sorts a copy in caller scratch, one element per
observation. For several probabilities, reuse that sorted prefix with
`quantile`. The latter needs sorted data: `sort.sort` puts every NaN at an
end, and a NaN there gives NaN. Quantiles and histogram counts are
NumPy's exactly.

Every test computes its statistic and p-value at `f64` and rounds once.
Each follows SciPy's definition, defaults included, so a result can be
checked against the reference most readers have. The rank tests give the
asymptotic p-values with SciPy's tie and continuity corrections. The
one-sample Kolmogorov–Smirnov p-value is exact for the sample's size, and
the two-sample one exact up to 10,000 values a sample. The `statistics-*`
fixtures hold every routine to its stated bound on every target, and
[the measurements](../compiler/tests/statistics/README.md) record the
errors.

Nothing allocates. The rank tests take `order` and `ranks` slices as long
as all the values together, `spearman` ranks of twice that, and the
Kolmogorov–Smirnov tests and the regression take scratch of the length
their companion gives. `linear_regression` leaves the design factored;
an intercept is a column of ones the caller puts in the design and
declares with `intercept`. Slices of unequal length, unsorted data where
sorted are required and scratch too short stop the program, reported at
the call.

Left out: the exact small-sample distributions of Wilcoxon's statistic,
of Kruskal–Wallis's H and of Spearman's coefficient, and any automatic
switch between exact and asymptotic p-values.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-statistics/main.ldn)

## numeric/learn

Learning from data: clustering, principal components, nearest
neighbours, linear, ridge and logistic regression, naive Bayes and
decision trees, with the scalings, cross-validation splits and scores
they are used with, over `f32` and `f64`. Each routine is written from
the published method and follows scikit-learn's definition, so a result
can be checked against the reference most readers have.

| Call | What it does |
|---|---|
| `learn.standard_scaling`, `learn.min_max_scaling`, `learn.max_abs_scaling` | Fit a scaling to the data: one centre and one scale a feature, written to the caller's slices. The mean and population deviation; the least value and the range, onto [0, 1]; 0 and the greatest magnitude. A constant feature gets a scale of 1. |
| `learn.robust_scaling`, `learn.robust_scaling_scratch` | The median and the distance between two quantiles, the interquartile range for 0.25 and 0.75, and the length of its scratch. |
| `learn.apply_scaling`, `learn.undo_scaling` | Map each value x of feature j to (x - centres[j]) / scales[j] in place, and back. |
| `learn.k_fold`, `learn.stratified_k_fold`, `learn.stratified_k_fold_scratch` | Write each sample's test fold: contiguous folds, or folds that keep each class's share, the assignments scikit-learn makes without shuffling. And the length of the second's scratch. |
| `learn.permutation`, `learn.train_test_split`, `learn.test_count` | An order of the samples drawn from `core/random`'s generator; the same with the count of its first entries that are the test set; and that count, the ceiling of the fraction times the samples. |
| `learn.accuracy`, `learn.confusion` | The share of predicted classes that are right, and the counts by true and predicted class, `classes` by `classes` laid out by rows. |
| `learn.mean_squared_error`, `learn.r_squared` | The mean squared difference between predictions and targets, and the coefficient of determination, with scikit-learn's values for constant targets. |
| `learn.kmeans`, `learn.kmeans_scratch`, `learn.clustering` | K-means by Lloyd's iterations from the centres the caller gives, until none changes a sample's cluster or a limit of iterations. It writes each sample's cluster and the final centres and returns the `inertia`, the `iterations` and whether they `converged`. An empty cluster takes the sample farthest from its centre. |
| `learn.kmeans_plus_plus`, `learn.kmeans_plus_plus_scratch` | Choose k starting centres among the samples by greedy k-means++, the best of 2 + floor(ln k) draws a centre, and say which samples they are. |
| `learn.nearest_centres` | Assign samples to the nearest of fitted centres, the smaller index on a tie, and return their inertia. |
| `learn.principal_components`, `learn.principal_components_scratch` | The feature means and the first q principal components, with their variances over n - 1, shares of the total variance and singular values, by `numeric/dense`'s singular value decomposition of a centred copy. Each component is signed so its largest element is positive. Fails `dense.not_converged`. |
| `learn.project` | The coordinates of samples along components after subtracting the means: the scores. |
| `learn.build_kd_tree`, `learn.kd_tree`, `learn.kd_tree_nodes` | A k-d tree over the samples in the caller's arrays, each node halving its samples at the median of the feature of widest spread, down to leaves of a given size; and the length of its arrays. The tree reads the data and copies none. |
| `learn.nearest`, `learn.within`, `learn.kd_tree_scratch`, `learn.search_cost` | The k nearest samples to a point by Euclidean distance, nearest first, a tie going to the smaller row; and the count of samples within a radius, with the smallest of their rows. `nearest` returns the `nodes` it entered and the `points` whose distance it computed. |
| `learn.nearest_brute` | The same k nearest by computing every distance. The tree's answer is exactly this one. |
| `learn.nearest_class`, `learn.nearest_mean` | The majority class of a list of neighbours, the smallest on a tie, and the mean of their targets: k-nearest-neighbour classification and regression with uniform weights. |
| `learn.fit_least_squares`, `learn.least_squares_scratch`, `learn.linear_fit` | Least squares of targets on the features with an intercept, by QR with column pivoting of the centred data. It writes the coefficients and returns the `intercept` and the `rank`; data of lower rank get the solution of least norm. |
| `learn.fit_ridge`, `learn.ridge_scratch` | The same fit with `alpha` times the coefficients' squared norm added, the intercept not penalized, by Cholesky on the centred normal equations. |
| `learn.predict_linear` | The predictions of either: each sample's product with the coefficients, plus the intercept. |
| `learn.fit_logistic`, `learn.logistic_scratch`, `learn.logistic_rows`, `learn.logistic_fit` | Logistic regression with an L2 penalty, binary for two classes and multinomial by the softmax for more, by Newton's method with the Hessian factored by Cholesky. It returns the objective's `value`, the `iterations` and whether the gradient `converged` to the tolerance. `logistic_rows` is the number of coefficient rows: 1 for two classes, else one a class. |
| `learn.logistic_probabilities`, `learn.predict_logistic` | Each sample's class probabilities under a fitted model, and its most probable class, the smaller on a tie. |
| `learn.gaussian_bayes`, `learn.gaussian_bayes_fit` | A Gaussian naive Bayes model, each class's means, variances and prior, in the caller's storage, and its fit. The fit adds `smoothing` times the largest feature variance to every variance and returns that amount. |
| `learn.gaussian_bayes_log_posteriors`, `learn.gaussian_bayes_classify` | The normalized log-probability of every class for every sample, and the most probable class, the first of equals. |
| `learn.categorical_bayes`, `learn.categorical_bayes_fit`, `learn.categorical_bayes_length`, `learn.categories_of` | The same for features that are whole numbers from 0: a table of log-probabilities by class and category for each feature, fitted with additive smoothing `alpha`; the table's length; and the number of categories the data show, one more than each feature's greatest value. |
| `learn.categorical_bayes_log_posteriors`, `learn.categorical_bayes_classify` | The log-probabilities and the most probable class under that model. |
| `learn.decision_tree_classifier`, `learn.decision_tree_measure`, `learn.gini`, `learn.entropy` | Grow a CART classification tree: each node splits on the feature and threshold that most reduce Gini's impurity or the entropy, the threshold midway between two consecutive values, a tie going to the first feature and then the first threshold. |
| `learn.decision_tree_regressor` | Grow a regression tree the same way by the squared error about each node's mean. |
| `learn.decision_tree`, `learn.decision_tree_limits`, `learn.decision_tree_size` | The tree as the caller's arrays, one element a node: its `feature`, `threshold`, `left` and `right` children, 0 for a leaf, the training `samples` that reached it, its `impurity` and `width` values, the class shares or the mean target. The limits: the `depth`, the fewest samples a node is `split` with and the fewest a `leaf` keeps. What growing returns: `nodes`, `leaves` and `depth`. |
| `learn.decision_tree_nodes`, `learn.decision_tree_scratch`, `learn.decision_tree_indices` | The most nodes a tree of so many samples under the limits can have, and the lengths of the scratch and of the indices growing it takes. |
| `learn.decision_tree_leaf`, `learn.decision_tree_class`, `learn.decision_tree_proportions`, `learn.decision_tree_value` | The leaf a sample reaches, going left where its feature is at most the threshold; and that leaf's most frequent class, its class shares, or its mean target. |

### A worked example

```landin
import numeric/dense
import numeric/learn

--  numeric/learn at f32: eight points in two groups, scaled to zero mean and
--  unit deviation, clustered by k-means from two of them, and a new point
--  given the class of its three nearest neighbours.  The program exits 42
--  when every check holds, and otherwise with the number of the first
--  that did not, from 1.
mut points: [16]f32 = [
    1.0, 2.0, 1.5, 1.8, 1.2, 2.4, 0.8, 2.2, 6.0, 7.0, 6.5, 7.4, 5.8, 6.6, 6.2, 7.2
]
classes: [8]usize = [0, 0, 0, 0, 1, 1, 1, 1]
mut centres: [4]f32 = zeroed
mut scales: [2]f32 = zeroed
mut middle: [4]f32 = zeroed
mut labels: [8]usize = zeroed
mut work: [14]f32 = zeroed

--  The first check that failed, from 1, or 0.
exercise: () -> (failed: u8) =
    data := dense.rows_over(points[0..<16], 8, 2)
    learn.standard_scaling(data, centres[0..<2], scales[0..<2])
    learn.apply_scaling(data, centres[0..<2], scales[0..<2])
    --  Start from the first and the last point.
    middle[0] = points[0]
    middle[1] = points[1]
    middle[2] = points[14]
    middle[3] = points[15]
    found := learn.kmeans(data, dense.rows_over(middle[0..<4], 2, 2), labels[0..<8], 10,
                          work[0..<14])
    mut point: [2]f32 = [1.4, 2.1]
    learn.apply_scaling(dense.rows_over(point[0..<2], 1, 2), centres[0..<2], scales[0..<2])
    mut nearest: [3]usize = zeroed
    mut distances: [3]f32 = zeroed
    learn.nearest_brute(data, point[0..<2], nearest[0..<3], distances[0..<3])
    mut counts: [2]usize = zeroed
    class := learn.nearest_class(classes[0..<8], nearest[0..<3], counts[0..<2])
    failed = if centres[0] <> f32(3.625) or centres[1] <> f32(4.575) then 1
             elsif not found.converged or found.iterations > 3 then 2
             elsif labels[0] <> 0 or labels[3] <> 0 or labels[4] <> 1 or labels[7] <> 1 then 3
             elsif nearest[0] <> 1 or class <> 0 or counts[0] <> 3 then 4
             else 0 end if
end exercise
```

### Data and models

The data are a `dense.matrix` of samples by features, one sample a row,
a view over the caller's values as `dense.rows_over` makes one. Classes
are counted from 0 in a `[]usize`, and a target is a value of the
data's width. A model is slices and matrices the caller owns, so it is
stored and passed like any other data.

The `learn-*` fixtures hold every routine against scikit-learn 1.8.0 on
the Iris, Wine, Airfoil Self-Noise and Zoo datasets, at both widths and
on every target. Folds, cluster labels, iteration counts, predicted
classes and the trees' nodes are scikit-learn's exactly. Fitted numbers
are within 2^-40 relative at `f64` and 2^-11 at `f32`, most much
closer. Two things can differ. Where distances or splits tie,
scikit-learn's choice is arbitrary or drawn at random, and these
routines take the smaller row or the first feature. And what is drawn,
k-means++ centres and permutations, comes from `core/random`, not
NumPy, so it matches in distribution only: give `kmeans` scikit-learn's
starting centres to reproduce its clustering. A NaN in the data is not
skipped or taken as missing as scikit-learn takes one: it makes a
feature's scaling and the Gaussian model's variances NaN, and k-means
and the trees need data without one.

Nothing allocates. A routine that needs work space takes `scratch`, and
some an `indices` slice, of the length the companion named beside it
gives. `kmeans` runs once from the centres it is given: for several
starts, seed and fit again and keep the least inertia. `fit_logistic`'s
Hessian takes the square of (features + 1) times the model's rows
elements, which suits tens of features. A model sized for other data, slices of unequal
length, a class not below the count given and scratch too short stop
the program, reported at the call.

Left out: neural networks, support vector machines, ensembles such as
forests and boosting, Gaussian mixtures, kernel methods and
reinforcement learning; the lasso and the elastic net; shuffled
stratified folds; and distances other than the Euclidean.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-learn/main.ldn)

## numeric/ode

Initial value problems of ordinary differential equations over `f32` and
`f64`. A system y' = f(t, y) is followed from its state at one time to
its state at another. The system is a function value given a context, as
`calculus`'s functions are: `f(by, t, y, slope)` writes y' at (t, y)
into `slope`, and `by` carries whatever data it needs. The state is the
caller's slice, advanced in place.

| Call | What it does |
|---|---|
| `ode.solve` | Integrates to the end with an adaptive method, writing the state at each time the caller asks for. |
| `ode.solve_until` | Integrates until an event function of the state changes sign in the direction asked, and stops at that time, which Brent's method locates. |
| `ode.start_stepper`, `ode.step`, `ode.step_jacobian`, `ode.interpolate` | The same, one step at a time: a stepper over the caller's state and scratch, one step taken to the tolerance, a stiff step with the caller's Jacobian, and the state anywhere within the last step. |
| `ode.dormand_prince`, `ode.bogacki_shampine`, `ode.rodas` | The adaptive methods. Dormand and Prince's explicit 5(4) pair is the one to reach for. Bogacki and Shampine's 3(2) pair is cheaper at loose tolerances. Rodas5P is a Rosenbrock method for stiff systems, and factors a matrix of the Jacobian each step. |
| `ode.tolerances`, `ode.control` | The relative and absolute tolerances, and beside them the first step, the largest step and the step limit. |
| `ode.fixed_step` | A given number of equal steps of Euler's, the midpoint, Heun's, the classical Runge–Kutta or the 3/8 method. |
| `ode.symplectic` | Equal steps of Störmer and Verlet's or Forest and Ruth's method, for a mechanical system whose energy is a kinetic and a potential part. |
| `ode.stepper_scratch`, `ode.stepper_pivots`, `ode.fixed_scratch`, `ode.symplectic_scratch` | How much scratch and how many pivots a method needs for a system's size. |
| `ode.run` | What every routine returns: the time reached, why it stopped, and the steps, rejected steps and evaluations it spent. |

```landin
import numeric/ode

--  numeric/ode at f32 with no function of core/math's: y' = -y from 1 at
--  t = 0 to t = 1, whose solution is e^-t, by ten steps of the classical
--  Runge–Kutta method, within its error of e^-1; and the harmonic
--  oscillator, H = (p² + q²)/2, over one period by fifty Störmer–Verlet
--  steps, its energy within h² of 1/2.
decay: (by: f32, t: f32, y: []f32, slope: []mut f32) -> none =
    slope[0] = -by * y[0]
end decay

velocity: (by: f32, p: []f32, rate: []mut f32) -> none =
    rate[0] = p[0]
end velocity

force: (by: f32, q: []f32, rate: []mut f32) -> none =
    rate[0] = -by * q[0]
end force

exercise: () -> (ok: bool) =
    ok = false
    mut y: [1]f32 = [1.0]
    mut scratch: [5]f32 = zeroed
    result := ode.fixed_step(ode.runge_kutta, decay, f32(1.0), f32(0.0), f32(1.0), 10, y,
                             scratch[0..<ode.fixed_scratch(ode.runge_kutta, 1)])
```

### Stiff systems, stopping and tolerance

A stiff system is one with time scales far apart, such as chemical
kinetics or a circuit. It makes an explicit method take steps as short as
its fastest scale even where the solution is smooth. `rodas` takes the
steps the solution needs.

An integration that cannot go on stops at its last step and says so in
the result's `ending` rather than failing. That happens when its step
limit is reached or its step is too small for the arithmetic.

The tolerance bounds the error of each step, not of the whole
integration. The whole integration's error is usually a small multiple of
it and grows with the problem's instability. The dense output between
steps is not held to the tolerance. So where an event is wanted to the
tolerance on a problem whose steps grow long, the caller bounds the steps
with `largest_step`.

A symplectic method keeps the energy's error bounded over long times,
where the other methods' error drifts. The `ode-*` fixtures hold each
method on problems with known solutions, stiff ones among them, on every
target, and
[the measurements](../compiler/tests/ode/README.md) record the steps and
evaluations each spent.

Nothing is ported: each routine is written from the published method its
doc comment names. Nothing allocates.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-ode/main.ldn)

## numeric/pde

Partial differential equations over `f32` and `f64`: a scalar field that
diffuses, is carried by a flow and has sources,
`∂φ/∂t + ∇·(u·φ) − ∇·(Γ·∇φ) = s`, discretized by finite differences on a
structured grid or by finite volumes on an unstructured mesh of polygons
or polyhedra in OpenFOAM's form. Either way the equation becomes a sparse
linear system, a row a node or a cell, which `numeric/sparse`'s solvers
solve. Nothing allocates: the matrix, the mesh's geometry and every work
space are the caller's arrays, and a function beside each routine gives
their lengths.

| Call | What it does |
|---|---|
| `pde.system`, `pde.clear`, `pde.add_source`, `pde.add_time`, `pde.rate` | The system `A·φ = b` of a grid or a mesh over `numeric/sparse`'s compressed rows; emptying it for a new assembly; a source; the time derivative of a step by the θ-method, implicit Euler at θ = 1 and Crank–Nicolson at 1/2; and `(b − A·φ)/V`, the field's rate of change, which a `numeric/ode` method follows by the method of lines. |
| `pde.patch`, `pde.condition`, `pde.fixed_value`, `pde.fixed_gradient` | A part of the boundary, a side of a grid or a patch of a mesh, with a value or an outward normal gradient at each of its nodes or faces. |
| `pde.scheme`, `pde.upwind`, `pde.central` | How convection takes a face's value: from upstream, of order 1, or linearly from both sides, of order 2. |
| `pde.grid`, `pde.grid_over`, `pde.nodes`, `pde.coordinate`, `pde.side_nodes`, `pde.side_node`, `pde.grid_volumes` | A grid of equally spaced nodes in one to three dimensions, its nodes, their coordinates, the nodes of each side, and the box each node stands for. |
| `pde.grid_system`, `pde.grid_entries`, `pde.clear_grid`, `pde.add_grid_diffusion`, `pde.add_grid_convection` | A grid's system and its pattern, emptied with its sides' fixed values held, and the diffusion and convection terms by differences of order 2, or upwind. |
| `pde.mesh`, `pde.mesh_over`, `pde.mesh_storage`, `pde.mesh_scratch`, `pde.faces`, `pde.internal_faces`, `pde.patches`, `pde.patch_faces`, `pde.degenerate` | A mesh of points, faces, owners and neighbours, its geometry computed into the caller's storage: face centres and area vectors, cell centres and volumes, interpolation weights; and the failure of a degenerate one. |
| `pde.mesh_system`, `pde.mesh_entries`, `pde.add_diffusion`, `pde.add_convection` | A mesh's system and its pattern, and the diffusion, corrected for faces askew to the lines between cell centres, and the convection terms. |
| `pde.gradient`, `pde.gradient_scratch`, `pde.gradient_method`, `pde.least_squares`, `pde.gauss` | A field's gradient on a mesh, by least squares or by Gauss's theorem. |
| `pde.flux`, `pde.interpolate`, `pde.divergence` | Each face's flux `u·S` from a velocity, a field's value at each face, and the divergence of face values carried by a flux. |

```landin
grid: () -> (ok: bool) =
    ok = false
    counts: [2]usize = [5, 5]
    lower: [2]f32 = [0.0, 0.0]
    upper: [2]f32 = [1.0, 1.0]
    g := pde.grid_over(2, counts, lower, upper)
    s := pde.grid_system(g, starts, indices, values, source, diagonal, held)
    sides: [4]pde.patch(f32) = [(kind: pde.fixed_value, values: left[0..<5]),
                                (kind: pde.fixed_value, values: right[0..<5]),
                                (kind: pde.fixed_gradient, values: right[0..<5]),
                                (kind: pde.fixed_gradient, values: right[0..<5])]
    pde.clear_grid(s, g, sides)
    pde.add_grid_diffusion(s, g, 1.0, sides)
    done := sparse.solve_conjugate_gradients(dense.vector_over(field), s.matrix,
                                             dense.vector_over(source),
                                             sparse.no_preconditioner(s.matrix), 0.000001, 50,
                                             scratch)
    return when done.outcome <> sparse.converged
    for node in usize(0)..<25 do
        return when not close(field[node], f32(1.0) - pde.coordinate(g, node, 0))
    end for
    ok = true
end grid
```

### Assembling and solving a system

A system is assembled term by term, each `add_` routine adding its term
integrated over the node's or cell's volume, and is solved by
`numeric/sparse`. Diffusion alone gives a symmetric positive definite
matrix, for conjugate gradients; with convection the matrix is not
symmetric, for BiCGSTAB or GMRES. A node of a grid on a side of fixed
value is held: its row says `φ = value`, and its neighbours take that
value into their right-hand side, so the diffusion's matrix stays
symmetric.

On a mesh whose faces meet the lines between cell centres askew, the
diffusion's flux needs the field's gradient as well as its values. That
part comes from the gradient the caller passes, of the field the system
is being assembled for. A steady problem is therefore solved several
times, each assembly from the last solution's gradient, until it settles;
the fixtures' meshes take six to eight. Upwind convection is of order 1
and never oscillates; central convection is of order 2 and oscillates
where convection outweighs diffusion across a cell.

A mesh is OpenFOAM's form: the internal faces first, each with an owner
and a neighbour, then the boundary's faces in patches. In two dimensions
a face is an edge of two points. A face's area vector is turned to point
out of its owner whichever way its points go. Mesh generation and mesh
files are not part of the module: a program builds its mesh's arrays or
reads them.

The `pde-*` fixtures hold each scheme's order on manufactured solutions
on grids and on meshes of skewed triangles, quadrilaterals, hexahedra and
prisms, on every target, and
[the measurements](../compiler/tests/pde/README.md) record the errors and
orders. [Heat and transport](../examples.md#heat-and-transport) is a
complete program.

Nothing is ported: each scheme is written from the method its doc comment
names.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-pde/main.ldn)

## numeric/reduced

Store 256 samples in 512 bytes with either `reduced.f16` (binary16) or
`reduced.bf16` (bfloat16). Binary16 keeps ten fraction bits. Bfloat16
keeps seven and has the exponent range of normal `f32` values.

```landin
import numeric/reduced

add: (a: reduced.f16, b: reduced.f16) -> (sum: reduced.f16) =
    total := reduced.widen(a) + reduced.widen(b)
    sum = reduced.half(f64(total))
end add
```

For bfloat16 use `reduced.widen_b` and `reduced.bfloat`. Both narrowing
routines take `f64`, so pass a double directly. Rounding to `f32` first
can change which side of a tie it falls on. Ties go to the even result.
Direct calls reject known finite overflow. Other finite overflows trap
at magnitude 65520 for binary16 or `0x1.ffp127`
for bfloat16. Zeros keep their signs and infinities stay infinite.

For a module constant, write the bits, for example
`one: reduced.f16 = reduced.f16(0x3c00)`. Both types are distinct over
`u16`. Copies and conversion back to `u16` preserve every bit. Comparisons
use unsigned encoding order, so widen first for numeric comparisons.
Numeric conversions give a positive quiet NaN for any NaN (D7679).

The [native comparison](../compiler/tests/reduced/README.md) checks rounding
against GCC's two reduced formats.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-reduced/main.ldn)

## numeric/scaled

Count money in cents or a sensor reading in sixteenths with
`scaled.number(radix, digits)`. It holds 64-bit signed `units`, and its
value is `units` divided by `radix` to the power `digits`. The radix is 2
or 10. `digits` goes up to 62 in radix 2 and 18 in radix 10. Any other
scale stops the program at its first operation.

```landin
import numeric/scaled

cents: type = scaled.number(10, 2)
rate: type = scaled.number(10, 4)

with_tax: (net: cents, tax: rate) -> (gross: cents) ! scaled.overflow =
    mut levy: cents = (units: 0)
    try scaled.multiply(net, tax, scaled.half_even, levy)
    gross = try scaled.add(net, levy)
end with_tax
```

The scale is part of the type. `add`, `subtract`, `less` and `equal` take
two values of one scale, so cents plus mills is a compile error. A binary
scale never meets a decimal one either. `negate` and `add_saturating`
keep the scale too. The type conforms to `cmp.ordered` and
`cmp.equatable`.

`multiply`, `divide` and `rescale` change the scale. You name the
destination with an `inout` value of the scale you want and give a
rounding mode. Each computes the exact product or quotient in `i128` and
rounds it once. `whole` stores a count of whole units. `ratio` rounds a
fraction of two `i64`s. A zero divisor stops the program, as `/` does.

The modes are `floor`, `ceiling`, `toward_zero`, `away_from_zero`,
`half_even`, `half_away` and `half_ceiling`. No default is chosen for you.
For 1.005 in cents, `half_even` gives 100 and `half_away` 101. For -1.5
units, `half_even` gives -2 and `half_ceiling` -1. `numeric/fractional`
rounds its Q15 and Q31 products like `half_ceiling`. Pick `half_even` for
nearest-even calibration.

Two limits raise `scaled.overflow`. The rounded result must fit the
destination's 64-bit units. Before rounding, the exact product, or a
numerator widened to the destination's scale, must fit `i128`. On failure
the destination keeps its old value (D7759).

The 128-bit arithmetic is large on a 32-bit core without a divide
instruction. On Cortex-M0 one multiply and one add link about 17 KB at
`--optimize=size`.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-scaled/main.ldn)

## numeric/fractional

Fixed-point fractions in the Q15 and Q31 formats that firmware signal
processing uses on a core without a float unit: saturating arithmetic,
conversion to and from floats, the elementary functions, dot products and
FIR filters. Everything is integer arithmetic, so a result is the same
bits on every target.

| Call | What it does |
|---|---|
| `fractional.add`, `fractional.subtract`, `fractional.negate`, `fractional.abs` | The sum, difference, negation and magnitude, saturated: the negation and the magnitude of -1 are the largest value. |
| `fractional.multiply`, `fractional.divide` | The product and the quotient, rounded and saturated. Division by zero gives the end of the range on the dividend's side, and zero for 0/0. |
| `fractional.shift` | `x · 2^power`: saturated when `power` is positive, rounded when it is negative. |
| `fractional.from_f32`, `fractional.from_f64` | The fraction nearest a float, saturated; NaN gives zero. `item:` names the format: `fractional.from_f64(item: fractional.q31, x: 0.25)`. |
| `fractional.to_f32`, `fractional.to_f64` | A fraction as a float. Exact, except a q31 as an `f32`, which is rounded to nearest. |
| `fractional.widen`, `fractional.narrow` | A q15 as a q31, exact, and a q31 as a q15, rounded and saturated. |
| `fractional.sqrt` | The square root; that of a negative fraction is zero. |
| `fractional.reciprocal`, `fractional.exp`, `fractional.log` | `1 / x`, e to the power `x`, and the natural logarithm, each as a `fractional.scaled`. |
| `fractional.sin`, `fractional.cos`, `fractional.tan` | The trigonometric functions of an angle in half-turns. `tan` is saturated: past a quarter-turn either way it is at an end of the range. |
| `fractional.atan`, `fractional.atan2` | The angle whose tangent is `x`, from -1/4 to 1/4, and the angle of the point (x, y), both in half-turns. |
| `fractional.dot` | The sum of `x[i] · y[i]`, summed exactly, then rounded once and saturated. |
| `fractional.fir` | One block of a finite impulse response filter: `output[n] = Σ taps[k] · input[n - k]`. |

A `fractional.q15` is a `distinct i16` whose integer n stands for n / 2^15,
and a `fractional.q31` a `distinct i32` standing for n / 2^31, so each
holds the values from -1 up to just below 1. `fractional.q15(16384)` is
one half, and `i16(x)` gives the integer back. Comparison works on both.
`+` does not: write `fractional.add(x, y)`, which saturates where the
integer sum would trap. Every routine takes either format, so
`fractional.multiply(half, half)` is the q15 product when `half` is a
q15. The module is named `fractional` because `fixed` is a keyword.

No routine traps on its values. A result between two values rounds once
to the nearer, a tie upward, toward +1. A result past the range is the
nearest end of it. A call whose mathematics has no value still returns
one, which its row above and its doc comment state.

An angle is counted in half-turns: the fraction x is the angle x·π, so -1
to 1 is one whole turn, and adding two angles' integers with `+%` wraps
as the angles do. `fractional.sin(fractional.q15(16384))` is the sine of
a quarter-turn, the largest value. `atan2` gives -1 for a half-turn
either way, the one the format holds, and zero for the point (0, 0).

### Scaled results, filtering and accuracy

A result that can leave -1 to 1 comes as a `fractional.scaled(item)`: a
`fraction` whose magnitude is at least one half and a `power`, the value
being fraction · 2^power. `fractional.shift(r.fraction, r.power)` brings
it back into the format, saturated. The reciprocal of zero is the largest
fraction at a power one past any other reciprocal's, and the logarithm of
zero or of a negative fraction is -1 at a power one past any other
logarithm's.

`fir`'s `state` holds the inputs before the block: the last
`lenof taps - 1` of them, oldest first, and zeros before the first block.
The call leaves it holding this block's last inputs, ready for the next.
`output` has `input`'s length and is other storage than `input`. A `dot`
of two lengths, or a `fir` whose lengths disagree, stops the program at
the call.

The arithmetic, the conversions, `dot`, `fir`, the square root and the
reciprocal are exact operations rounded once, so each is within half a
unit of the last place. Every q15 result of `sin`, `cos`, `tan`, `atan`,
`exp` and `log` is correctly rounded, checked for every input, and
`atan2`'s is within 0.501 units. Their q31 results are within the units
each doc comment states, from 0.9 for `log` to 3.4 for `tan` near a
magnitude of one, which the `fractional-*` fixtures hold against MPFR's
values on every target. Nothing is ported, nothing keeps state, and nothing
allocates.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-fractional/main.ldn)

## numeric/fourier

The discrete Fourier transform of any length, for complex and real data
in one and two dimensions, with its inverse; the discrete cosine
transforms of types II and III; convolution and correlation, directly
and by transform; and the transform in Q15 and Q31 for firmware, through
`numeric/fractional`.

| Call | What it does |
|---|---|
| `fourier.prepare`, `fourier.storage_length`, `fourier.work_length` | A `fourier.plan` for complex transforms of one length, its tables made in storage the caller gives, and how much storage and work space a length needs. |
| `fourier.forward`, `fourier.inverse` | The transform `X[k] = Σ x[j]·e^(-2πi·jk/n)` in place, and its inverse, divided by n, so that one undoes the other. |
| `fourier.prepare_real`, `fourier.forward_real`, `fourier.inverse_real` | A `fourier.real_plan`, the transform of real data into the first n/2 + 1 values of its conjugate-symmetric spectrum, and back. |
| `fourier.forward_plane`, `fourier.inverse_plane`, `fourier.forward_real_plane`, `fourier.inverse_real_plane` | The same in two dimensions, of data held row by row, through a plan for the rows and one for the columns. |
| `fourier.prepare_cosine`, `fourier.cosine_ii`, `fourier.cosine_iii` | A `fourier.cosine_plan` and the cosine transforms of types II and III, scaled as FFTW's REDFT10 and REDFT01, so that type III of type II is 2n times the data. |
| `fourier.convolve_direct`, `fourier.correlate_direct` | Every overlap of two real sequences, n + m - 1 values, summed directly. |
| `fourier.convolve`, `fourier.correlate` | The same by transform, through a real plan at least n + m - 1 long. |
| `fourier.prepare_fraction`, `fourier.forward_fraction`, `fourier.inverse_fraction` | A `fourier.fraction_plan` of a power-of-two length up to 65536 and the transform of `fourier.fraction_number`s in Q15 or Q31, in place, divided by n. |

```landin
    p := fourier.prepare_fraction(item: fractional.q15, length: 16, storage: storage)
    --  One half of e^(2πi·3j/16), the turns of the plan's own table.
    for j in usize(0)..<16 do
        turn := storage[(3 * j) % 8]
        data[j] = (real: fractional.shift(turn.real, -1),
                   imaginary: fractional.negate(fractional.shift(turn.imaginary, -1)))
        if (3 * j) % 16 >= 8 then
            data[j] = (real: fractional.negate(data[j].real),
                       imaginary: fractional.negate(data[j].imaginary))
        end if
    end for
    fourier.forward_fraction(p, data)
```

### Plans, lengths and the fixed-point transform

A plan is made once for its length, in storage the caller gives, and
then used for any number of transforms, each with work space the caller
gives; nothing allocates, and a plan is only read once made. The
`*_length` routines say how much of each a length needs; a plan of
another length or work space too short stops the program at the call.
Every routine takes `f32` or `f64` data, written once over
`math.floating`, and computes at the data's own width.

A length whose prime factors are all at most 31 is transformed by
Stockham's self-sorting mixed-radix passes; any other by Bluestein's
method, as a convolution of the next power of two at least 2n - 1, whose
storage and work space are larger. The tables of e^(-2πi·k/n) are rounded
once from values whose angle is reduced exactly to the first octant, so
the relative error of a transform grows with log n: within 1.5 units of
the last place times log2 n against a direct transform in twice f64's
precision, for every length the `fourier-*` fixtures try, on every
target, as [their measurements](../compiler/tests/fourier/README.md)
record. The cosine transforms take one complex transform of the same
length, by Makhoul's reordering, and the real ones one of half the length
for an even n.

The fixed-point transform is radix 2 in place, after the bit-reversed
permutation; each pass halves its results with one rounding, so nothing
overflows and a part is within 0.5·log2 n + 1 units of the exact
transform divided by n. Its twiddles come from `fractional.cos` and
`fractional.sin` of angles that are exact in half-turns.

Nothing is ported: each routine is written from the published method its
comment names. Not covered: transforms in more than two dimensions,
wavelets, the other cosine and sine transforms, number-theoretic
transforms and complex convolution. On Cortex-M0 the fixed-point
transform fits 32 KiB with a program, where a plan of floats does not
beside the soft double its tables are made in; the timing
workloads `firmware-fourier-q15` and `-q31` time a 256-point forward and
inverse transform on every board.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-fourier/main.ldn)

## numeric/audio

Pass the beginning of a little-endian RIFF/WAVE file to
`audio.header(bytes)`, through the first `data` chunk header. Keep the
returned `stream` and start reading at its byte `offset`. The reader skips
padded metadata chunks before the samples. It accepts PCM format 1 with
unsigned 8-bit or signed 16-, 24- or 32-bit samples. Other encodings give
`audio.unsupported`. A malformed or incomplete prefix gives `audio.invalid`.

Read exactly `n * info.channels * info.width` bytes for each block of
`n` frames. Call `audio.decode(info, first, block, channel, samples)`
once per channel with an independent destination of length `n`.
Frame and channel numbers start at zero. Advance `first` by `n` until
it reaches `info.frames`. Treat earlier EOF as truncation. The decoder
checks the entire block before writing, including channels after the
selected one. It divides by the magnitude of the most negative sample,
so full negative scale is −1 and large positive values can round to 1.

Carry separate filter history and a zero-initialized `audio.cursor` per
channel. Apply [numeric/filter](../numeric/filter) to the decoded samples.
Before reducing the rate, choose a low-pass filter for the lower Nyquist
frequency. Linear interpolation alone can alias.

Call `audio.resample(state, source, target, input, output)` with positive
rates in Hz and separate buffers. Send the first `written` samples and
repeat with the unconsumed input starting at `used`. A full output can
leave an interval unfinished even with zero input consumed. Keep both
rates fixed. Output sample k interpolates at input position
`k * source / target`, starting at zero and stopping at the last input
sample without extrapolation. Empty input produces nothing.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-audio/main.ldn)

The example compares both channels against SoX through the last input
timestamp with an absolute tolerance of `2^-22` of full scale. It uses a
three-tap FIR, blocks of three, one and five frames and a single output
slot. For stereo blocks of 256 frames, two planar f32 buffers take
4096 bytes total. Reuse the decoded buffer for resampler output after
filtering. The FIR keeps two samples per channel and interpolation one.

### Mixing and MIDI

Use one sample clock for all voices after resampling. For each channel,
pass `audio.mix(voices, output)` one `audio.voice` per source, with a slice
of finite f32 `samples` and a finite f32 `gain`. Keep output separate.
The mixer multiplies and adds in f64 in slice order, then clips the sum
to [−1, 1] and writes f32. A short voice contributes silence after its
last sample. No voices gives silence. A voice longer than the output
returns `audio.invalid` before any write.

For each block call `audio.schedule(events, start, frames, offsets)`.
Supply `audio.midi` messages in nondecreasing order of absolute u64
`frame`, starting at frame zero. Use a MIDI channel voice `status`
(0x80 through 0xef) and seven-bit data bytes `first` and `second`.
Set `second` to zero for program change and channel pressure.

The returned count covers the prefix before `start + frames`. Apply
event i just before sample `offsets[i]`, in input order for ties.
Drop that prefix and advance `start` by `frames` once per block across
all channels. A message on the end boundary waits for the next block.
The scan stops at the first future message. A late, out-of-order or
malformed due message, insufficient offset space or clock overflow
returns `audio.invalid` with offsets unchanged.

The [reference track](../compiler/tests/fixtures/runtime/library-shared-audio/main.ldn)
switches notes at frame three. At frame two a third voice brings the
sum from 1.25 back to 0.75 before clipping. Block sizes one through
eight give the same samples and event positions.

## numeric/filter

Digital filters over `f32` and `f64`: window functions, FIR filtering,
IIR filtering as cascades of second-order sections, their frequency
responses, and the design of windowed-sinc FIR filters and Butterworth
IIR filters. The same sections run in Q15 and Q31 through
`numeric/fractional`, for a core without a float unit. Windows, taps,
sections and filter state are the caller's slices.

| Call | What it does |
|---|---|
| `filter.shape`, `filter.window` | A window's shape, one of `filter.rectangular`, `filter.bartlett`, `filter.hann`, `filter.hamming`, `filter.blackman`, `filter.blackman_harris`, `filter.flat_top`, `filter.tukey`, `filter.gaussian` and `filter.kaiser`, and the window of that shape written into the caller's slice, symmetric or periodic. |
| `filter.kaiser_beta`, `filter.kaiser_length` | Kaiser's β for a stopband a given number of decibels down, and the number of taps his formula gives for that attenuation and a transition band's width. |
| `filter.fir` | One block of a finite impulse response filter: `output[n] = Σ taps[k] · input[n - k]`. |
| `filter.section`, `filter.cascade`, `filter.cascade_state` | A second-order section, one block of an IIR filter given as a cascade of them, and the length of state the cascade needs: two elements a section. |
| `filter.fir_response`, `filter.cascade_response` | The frequency response of an FIR filter's taps or of a cascade at one frequency, as a `numeric/complex` number: its magnitude the gain, its argument the phase shift. |
| `filter.windowed_lowpass`, `filter.windowed_highpass`, `filter.windowed_bandpass`, `filter.windowed_bandstop` | The taps of an FIR filter by the window method: the ideal response truncated to the taps, tapered by a window and scaled to a gain of 1 in its passband. |
| `filter.butterworth_lowpass`, `filter.butterworth_highpass`, `filter.butterworth_bandpass`, `filter.butterworth_bandstop`, `filter.butterworth_sections` | The sections of a Butterworth filter of a given order, and how many sections that order has. |
| `filter.fractional_section`, `filter.to_fractional` | A second-order section in `fractional.q15` or `fractional.q31`, and the fractional sections of float ones. |
| `filter.fractional_cascade`, `filter.fractional_state` | One block of an IIR filter given as a cascade of fractional sections, and the length of state it needs: four elements a section. |

```landin
import numeric/filter
import numeric/fractional

--  numeric/filter at f32 and q15 with no function of core/math's: a two-tap
--  average carrying its state across two blocks, a one-pole section's
--  impulse response, and the same section at q15, its output the exact
--  powers of a half.
exercise: () -> (ok: bool) =
    ok = false
    taps: [2]f32 = [0.5, 0.5]
    mut state: [1]f32 = zeroed
    input: [3]f32 = [1.0, 2.0, 3.0]
    mut output: [3]f32 = zeroed
    filter.fir(taps: taps, state: state, input: input[0..<1], output: output[0..<1])
    filter.fir(taps: taps, state: state, input: input[1..<3], output: output[1..<3])
    return when output[0] <> f32(0.5) or output[1] <> f32(1.5) or output[2] <> f32(2.5)
    pole: [1]filter.section(f32) = [(b0: 0.5, b1: 0.0, b2: 0.0, a1: -0.5, a2: 0.0)]
    mut held: [2]f32 = zeroed
    impulse: [3]f32 = [1.0, 0.0, 0.0]
    filter.cascade(sections: pole, state: held, input: impulse, output: output)
    return when output[0] <> f32(0.5) or output[1] <> f32(0.25) or output[2] <> f32(0.125)
    half := fractional.q15(16384)
    zero := fractional.q15(0)
    quantized: [1]filter.fractional_section(fractional.q15) =
        [(b0: half, b1: zero, b2: zero, a1: fractional.q15(-16384), a2: zero, shift: 0)]
    mut held_q15: [4]fractional.q15 = zeroed
    pulse: [3]fractional.q15 = [fractional.q15(32767), fractional.q15(0), fractional.q15(0)]
    mut output_q15: [3]fractional.q15 = zeroed
    filter.fractional_cascade(sections: quantized, state: held_q15, input: pulse,
                              output: output_q15)
    ok = output_q15[0] == fractional.q15(16384) and output_q15[1] == fractional.q15(8192)
         and output_q15[2] == fractional.q15(4096)
end exercise
```

### Frequencies, windows and filter state

A frequency is a fraction of the Nyquist frequency, half the sample
rate: 0 is a constant signal and 1 one that alternates sign every
sample, as `numeric/fractional` counts an angle in half-turns and as
scipy.signal's design routines count a frequency by default. A section
is `b0 + b1·z^-1 + b2·z^-2` over `1 + a1·z^-1 + a2·z^-2`, the leading
denominator coefficient 1 and the others' sign as scipy and MATLAB write
them; a first-order section has `b2` and `a2` zero. Every float routine
is generic over `math.floating`, which `f32` and `f64` meet. The module
is named `filter` because `core/io/signal` already binds `signal`.

`window` writes the symmetric form, the one a filter's taps take, when
`periodic` is false. When it is true it writes the first N of the
symmetric window of N + 1 points, the form spectral analysis takes, as
scipy.signal.get_window's `fftbins` gives. `parameter` is `tukey`'s
tapered fraction, from 0 to 1, `gaussian`'s standard deviation in
samples and `kaiser`'s β; the other shapes ignore it. The two halves of
a symmetric window are the same bits. `kaiser_beta` gives the β for an
attenuation and `kaiser_length` the number of taps for an attenuation
and a transition width, as scipy.signal's `kaiser_beta` and `kaiserord`
give them; a highpass or bandstop filter needs an odd count, one more
when `kaiser_length`'s is even. `kaiser` overflows when β passes about
700 at `f64` and 90 at `f32`.

Filter state carries a signal across blocks: a stream filtered block by
block gives the same output as the whole stream in one block. `fir`'s
`state` holds the last `lenof taps - 1` inputs, oldest first, as
`fractional.fir` keeps its state; `cascade`'s holds two elements for
each section, `filter.cascade_state` long. Either is zeros before the
first block, and the call leaves it ready for the next. `output` has
`input`'s length and is other storage than `input`. `cascade` runs each
section in direct form II transposed, as scipy.signal.sosfilt computes
it. Slices whose lengths disagree, a frequency outside 0 to 1, a window
parameter that is NaN or does not suit its shape, a design whose taps
have no gain to scale, or a Butterworth edge so near 0 or 1 that its
prewarped value is not a normal float, are a mistake in the calling
program and stop it, reported at the call.

### Windowed and Butterworth designs

The four `windowed_*` designs take the number of taps from the slice,
and the window's shape and parameter as `window` takes them, and give
what scipy.signal.firwin gives. A cutoff is the response's
half-amplitude point. The lowpass and the bandstop filter have a gain of
1 at frequency 0, the highpass at the Nyquist frequency and the bandpass
at the mean of its edges. The taps are symmetric, so the filter delays
every frequency by (`lenof taps` - 1)/2 samples. A highpass or bandstop
filter passes the Nyquist frequency, where a symmetric filter of an even
number of taps has a zero, so those two stop the program unless the
count is odd.

The four `butterworth_*` designs map the analog prototype's poles by the
bilinear transform, the cutoff prewarped, as scipy.signal.butter designs
with `output='sos'`. The gain is 1/√2 at the cutoff, or at both edges of
a band. A lowpass or highpass filter of order N has (N + 1)/2 sections;
a bandpass or bandstop one has N, its order that of its lowpass
prototype, as scipy counts it, and `butterworth_sections` gives either
count. Each section has a gain of 1 at its reference frequency, 0 for a
lowpass or bandstop filter, the Nyquist frequency for a highpass one and
the band's centre for a bandpass one, rather than scipy's whole gain in
the first section, so a section's coefficients keep their scale for
`to_fractional`. The sections ascend by their poles' magnitude, as scipy
orders them, so an odd order's first-order section comes first.

### Fixed-point filters and accuracy

The Q15 and Q31 FIR filter is `fractional.fir`, which this module does
not repeat. `to_fractional` divides a float section's five coefficients
by 2^`shift`, the least `shift` from 0 that brings every one of them
into the format's range, and rounds each to the nearest fraction,
saturated, as CMSIS-DSP's biquads' postShift scales them. A stable
section's `a1` needs a shift of 1 at most, as do the numerators of the
Butterworth lowpass and highpass designs. A bandpass or bandstop
design's numerators grow as its band widens toward 0 and 1, to a shift
of 9 for a bandstop from 0.001 to 0.5, which costs the other
coefficients as many bits. `fractional_cascade` runs each section
in direct form I: the five products are summed exactly, multiplied by
2^`shift`, then rounded once to the format and saturated, so the result
is the same bits on every target. Its `state` holds each section's last
two inputs and last two outputs, `filter.fractional_state` long. A
section whose gain passes 1 at some frequency, as a Butterworth
section's does near its cutoff, saturates there unless its input is
scaled down, and the saturated output is what the section keeps.

Each window value is within a few floats of 1 of its formula's value,
`kaiser`'s within about β floats; the fixtures hold every shape within
2^-50 at `f64` and 2^-20 at `f32` of scipy's, absolutely. Each
windowed-sinc tap is within a few floats of the design's exact value,
held within the same two bounds of scipy's, relative to the largest tap.
Each Butterworth coefficient is within a few floats of the exact
design's, held within 2^-49 at `f64` and 2^-21 at `f32` of the design
computed from scipy's poles, relative to the larger of 1 and the
coefficient. `fir` sums its products in the order of the taps, so within
(k + 1)·ε of Σ |taps[k] · input[n - k]| for k taps. `cascade`'s error
is a few floats of the signal times the gain from each section's state
to the output, which grows as a pole nears the unit circle.
`fir_response` reduces each term's angle within a float, so its error
is a few floats of Σ |taps[k]| at any frequency and length; `cascade_response` is within a
few floats of each section's response times its condition, which grows
near a pole. The fractional cascade is within half a unit of the exact
sum at each section.

Nothing is ported: each routine is written from the mathematics or the
published method its doc comment names. Nothing allocates, and nothing
keeps state but the caller's slices. The `filter-*` fixtures hold
windows, designed taps and sections, filter outputs and responses
against scipy's on every target, and the fractional sections against
exact integer references, as
[the references](../compiler/tests/filter/README.md) describe.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-filter/main.ldn)

## numeric/dense

Dense vectors and matrices over `f32` and `f64`, as linear algebra sees
them: a vector or a matrix is a view over the caller's storage, and every
routine computes on views without allocating. On the views are the
element-wise operations, reductions and norms, the products of the
BLAS's three levels, and on those the factorizations LAPACK solves
linear systems and least-squares problems with.

The usual calls run on the calling thread. For parallel work pass a
`dense.workers` provider as the first argument of `dense.multiply_threaded`,
`dense.solve_triangular_threaded`, `dense.factor_lu_threaded`,
`dense.factor_cholesky_threaded` (hosted) or `dense.factor_qr_threaded`.
The other arguments and failures are the same. Supply the serial scratch
length per participant. With less space the factorizations can use the
serial path. The product keeps each depth sum together even with short
scratch. Give every output entry its own address, and keep scratch and
worker stacks separate from each other and the operands.

A provider reports its capacity including the caller. Its `dispatch`
calls `perform(index, count)` on the supplied `dense.batch` once for each
index from zero up to but excluding `count`. It waits for all shares
before returning. Each share writes separate columns, right hand sides
or strips of the stored triangle. On a hosted system use `hosted/workers`.

| Call | What it does |
|---|---|
| `dense.vector_over`, `dense.strided_over` | A vector of a whole slice, or of every `step`-th element of one. |
| `dense.rows_over`, `dense.columns_over`, `dense.matrix_over` | A matrix laid out by rows, by columns as the BLAS lays it out, or with any steps, such as a leading dimension larger than its rows. |
| `dense.transposed`, `dense.block`, `dense.segment` | The transpose, a block of a matrix and a stretch of a vector, over the same storage. |
| `dense.row`, `dense.column`, `dense.diagonal`, `dense.as_row`, `dense.as_column` | A matrix's row, column or diagonal as a vector, and a vector as a matrix of one row or column. |
| `dense.get`, `dense.set`, `dense.element`, `dense.set_element` | One element of a vector, or of a matrix by row and column. |
| `dense.fill`, `dense.copy`, `dense.swap`, `dense.scale`, `dense.add_scaled` | Element-wise operations on vectors; `add_scaled` is the BLAS's `axpy`. |
| `dense.add`, `dense.subtract`, `dense.multiply_elements`, `dense.divide_elements` | Element by element, into a third vector. |
| `dense.fill_matrix`, `dense.set_identity`, `dense.copy_matrix`, `dense.scale_matrix`, `dense.add_matrices` | The same for matrices; `add_matrices` is `α·A + β·B`. |
| `dense.sum`, `dense.sum_magnitudes`, `dense.dot`, `dense.largest_magnitude` | Reductions: `asum`, `dot` and `iamax`. |
| `dense.norm_two`, `dense.norm_infinity` | A vector's Euclidean norm, which overflows only when the norm does, and its greatest magnitude. |
| `dense.matrix_norm_one`, `dense.matrix_norm_infinity`, `dense.matrix_norm_frobenius`, `dense.matrix_norm_max` | A matrix's norms. |
| `dense.rotation`, `dense.rotate`, `dense.modified_rotation`, `dense.rotate_modified` | Plane rotations: `rotg`, `rot`, `rotmg` and `rotm`. |
| `dense.multiply_vector`, `dense.add_outer` | `y ← α·A·x + β·y`, `gemv`, and `A ← α·x·yᵀ + A`, `ger`. |
| `dense.multiply_symmetric_vector`, `dense.add_symmetric_outer`, `dense.add_symmetric_outers` | `symv`, `syr` and `syr2`, on one triangle. |
| `dense.multiply_triangular_vector`, `dense.solve_triangular_vector` | `x ← A·x` and `x ← A⁻¹·x` in place for a triangular `A`: `trmv` and `trsv`. |
| `dense.multiply`, `dense.product_scratch` | `C ← α·A·B + β·C`, `gemm`, packed for the cache into a scratch `product_scratch` long. |
| `dense.multiply_symmetric`, `dense.add_symmetric_product`, `dense.add_symmetric_products` | `symm`, `syrk` and `syr2k`. |
| `dense.multiply_triangular`, `dense.solve_triangular` | `trmm` and `trsm`: a triangular product or solve with many right-hand sides, in place. |

### Vectors and matrices

A `dense.vector(f64)` is a slice, a length and a step; a
`dense.matrix(f64)` is a slice, its rows and columns, and a step for
each, so the element in row `i` and column `j` is
`values[i * row_step + j * column_step]`. A matrix laid out by rows and
one laid out by columns are read alike, and a transposed operand is a
transposed view: no routine takes the BLAS's `TRANS` flag. A triangle,
`dense.upper` or `dense.lower`, is the view's own, so the upper triangle
of a transposed view is the lower triangle of its storage. The diagonal
of a triangular matrix is `dense.stored` or `dense.unit`, and a square
operand multiplies on the `dense.left` or `dense.right`.

```landin
    --  A is 2 by 3 laid out by rows; Aᵀ·(1, 1) sums its columns.
    mut a_values: [6]f32 = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
    a := dense.rows_over(a_values[0..<6], 2, 3)
    mut ones_values: [2]f32 = [1.0, 1.0]
    ones := dense.vector_over(ones_values[0..<2])
    dense.multiply_vector(y, 1.0, dense.transposed(a), ones, 0.0)
```

A view holds a writable slice, so storage that is only readable, a
constant table, is copied into writable storage first. A routine writes
only the view its signature names `into`. Views that one routine writes
and another reads must not overlap, as in the BLAS, unless the routine
says it works in place. A view whose extent passes its storage, or
operands whose shapes disagree, is a mistake in the program: it stops the
program, and the report names the call. When `beta` is 0 the output is
not read, so a NaN there does not survive, and when `alpha` is 0 the
operands are not read. An empty product is the mathematics' zero: a
product with no columns gives `β·y`, where the reference BLAS returns
early and leaves `y` as it was. A step is never negative, so the BLAS's
negative increments have no counterpart.

### Products and scratch space

`dense.multiply` packs a panel of `B` and a block of `A` into the
caller's `scratch`. The scalar kernel computes four rows by two columns
at a time. The arm64 kernel uses four vectors of rows and four columns.
The x86-64 kernel uses two vectors of rows and four columns at the
baseline or six at `x86-64-v3`. Each sum follows the depth in order,
fusing each product with its addition. When `beta` is zero, the first
block adds the scaled sum to positive zero without reading the output.

`dense.product_scratch(rows, columns, depth)` gives the recommended
length in elements, at most 294,912. A shorter slice gives smaller
blocks. With fewer than six elements the product runs without packing.
The [product timings](../compiler/tests/dense/README.md) compare
1,000 by 1,000 matrices of `f64` with OpenBLAS.

On hosted targets the triangular solve, triangular product and symmetric
rank-k update use `dense.multiply` for rectangular blocks. The diagonal
blocks use only the selected triangle. Firmware keeps the unblocked
BLAS routines. The library implements
`norm_two` and `rotation` by Blue's scaling in Anderson's form, which
neither overflows nor underflows unless the result does. The `dense-blas-*`
fixtures translate the reference BLAS's own test programs and hold every
test ratio under their threshold of 16 at both widths, on every hosted
target and on the Cortex-M7 and Xtensa emulators. They are past the
32 KiB of Cortex-M0 and of the RV32 lanes, which run the small consumer
and record the rest as image limits.
Banded and packed storage, complex elements, extended-precision
accumulation and arrays of more than two dimensions are not here.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-dense/main.ldn)

### Linear systems and least squares

| Call | What it does |
|---|---|
| `dense.factor_lu`, `dense.lu_scratch` | `A = P·L·U` with partial pivoting, in place, `getrf`; `pivots[i]` is the row exchanged with row `i`. |
| `dense.solve_lu`, `dense.solve_lu_transposed` | `X ← A⁻¹·B` or `A⁻ᵀ·B` through the factors, `getrs`. |
| `dense.determinant_lu`, `dense.condition_lu` | The determinant, and the reciprocal of the condition number in the 1- or ∞-norm, estimated, `gecon`. |
| `dense.invert_lu`, `dense.lu_inverse_scratch`, `dense.invert_triangular` | `A⁻¹` from its factors, `getri`, and a triangular matrix's inverse, `trtri`. |
| `dense.factor_cholesky`, `dense.cholesky_scratch`, `dense.solve_cholesky` | `A = L·Lᵀ`, or `Uᵀ·U`, of a symmetric positive definite `A` from one triangle, `potrf` and `potrs`. |
| `dense.invert_cholesky`, `dense.condition_cholesky`, `dense.determinant_cholesky` | Its inverse, `potri`, condition estimate, `pocon`, and determinant. |
| `dense.factor_ldl`, `dense.ldl_scratch`, `dense.ldl_pivot`, `dense.solve_ldl` | `A = L·D·Lᵀ` of a symmetric indefinite `A` with Bunch and Kaufman's pivoting, `D` of 1 by 1 and 2 by 2 blocks, `sytrf` and `sytrs`. |
| `dense.invert_ldl`, `dense.condition_ldl`, `dense.determinant_ldl` | Its inverse, `sytri`, condition estimate, `sycon`, and determinant. |
| `dense.factor_qr`, `dense.qr_scratch`, `dense.multiply_q`, `dense.multiply_q_transposed`, `dense.multiply_q_scratch`, `dense.form_q`, `dense.form_q_scratch` | `A = Q·R` by Householder reflections, `geqrf`; `Q` or `Qᵀ` applied to a matrix, `ormqr`; `Q`'s leading columns formed, `orgqr`. |
| `dense.make_reflector`, `dense.apply_reflector` | One Householder reflection, made and applied: `larfg` and `larf`. |
| `dense.factor_qr_pivoted`, `dense.qr_pivoted_scratch` | `A·P = Q·R` with column pivoting, `geqp3`. |
| `dense.factor_complete_orthogonal`, `dense.multiply_z`, `dense.multiply_z_transposed` | `[R₁₁ R₁₂] = [T 0]·Z` for the leading rows of a pivoted `R`, `tzrzf`, and `Z` applied, `ormrz`. |
| `dense.solve_least_squares`, `dense.least_squares_scratch` | The least-squares solution of an overdetermined system of full rank, or the minimum-norm one of an underdetermined system, `gels`. |
| `dense.solve_least_squares_rank`, `dense.least_squares_rank_scratch` | The minimum-norm least-squares solution of any system, its rank found against a threshold, `gelsy`. |
| `dense.tridiagonal`, `dense.factor_tridiagonal`, `dense.solve_tridiagonal_lu`, `dense.solve_tridiagonal_lu_transposed`, `dense.condition_tridiagonal`, `dense.solve_tridiagonal` | A tridiagonal matrix of three vectors, its LU factorization with partial pivoting, solves and condition estimate, and the one-call solve: `gttrf`, `gttrs`, `gtcon` and `gtsv`. |
| `dense.symmetric_tridiagonal`, `dense.factor_tridiagonal_definite`, `dense.solve_tridiagonal_definite`, `dense.condition_tridiagonal_definite` | A symmetric positive definite tridiagonal matrix's `L·D·Lᵀ`, solve and condition number: `pttrf`, `pttrs` and `ptcon`. |
| `dense.norm_estimate`, `dense.start_norm_estimate`, `dense.estimate_norm_one`, `dense.norm_estimate_scratch` | Higham's estimate of a matrix's 1-norm from its products alone, which every condition estimate uses. |
| `dense.singular`, `dense.not_positive_definite`, `dense.norm_kind` | The two failures, and the norm a condition estimate is of, `dense.one_norm` or `dense.infinity_norm`. |

A factorization works in place: `factor_lu(a, pivots, scratch)` leaves
`L` and `U` in `a`, the pivots in caller storage, and the solves read
them. A matrix that is singular, a zero pivot, fails with
`dense.singular` after the factorization is complete, as LAPACK's
`INFO` reports it, and one that is not positive definite fails
`factor_cholesky` with `dense.not_positive_definite` at the column where
it stops.

### Work space and triangles

Each routine that needs work space takes `scratch`, and the function
beside it, `lu_scratch(rows, columns)` and the rest, gives the length it
is fastest with. A shorter scratch factors in narrower blocks, and the
routines whose blocks are all the work they need factor without one, a
column or a reflector at a time; the condition estimates and the
pivoted QR need a few vectors and stop the program without them. The
blocked routines factor a panel and update the rest of the matrix with
`dense.multiply`, as LAPACK does with the BLAS: LU in blocks of 64
columns with a recursive panel, Cholesky and LDLᵀ in blocks of 48, the
QR forms in blocks of 32 with the compact WY representation. At n=1000
each takes eight to eleven times the time LAPACK over OpenBLAS takes on
one core, about the product's own ratio, since most of the time is in it;
[the timing](../compiler/tests/lapack/README.md) says how it is measured.

A triangle is the view's own, as in the products: the upper triangle of
a symmetric matrix factors as `Uᵀ·U` and `Uᵀ·D·U`, the lower one's
algorithm on the transposed view. A transposed least-squares problem is
`solve_least_squares` on `dense.transposed(a)`; `factors` is left
holding the QR factorization of `A`, or of `Aᵀ` when `A` has more
columns than rows, and `scales` its reflectors' factors.
`solve_least_squares_rank` takes the rank to be the largest leading
block of the pivoted `R` whose estimated condition number is under
`1 / threshold`, returns it, and gives the solution of least norm.
Banded and packed forms beyond tridiagonal, constrained and generalized
least squares, equilibration, iterative refinement, updating a
factorization and complex matrices are not here.

The `dense-lapack-*` fixtures translate LAPACK's own test programs for
these routines, `TESTING/LIN`'s `dchkge`, `dchkpo`, `dchksy`, `dchkqr`,
`dchkq3`, `dchktz`, `dchkgt`, `dchkpt` and `ddrvls`, over its matrix
generator, and hold every scaled residual and test ratio under 20 at
both widths, on every hosted target and on the Cortex-M7 and Xtensa
emulators; Cortex-M0 and the RV32 lanes record them as image limits.

[Executable example](../compiler/tests/fixtures/runtime/dense-linear-systems/main.ldn)

### Eigenvalues, singular values and functions of a matrix

| Call | What it does |
|---|---|
| `dense.reduce_tridiagonal`, `dense.tridiagonal_reduction_scratch`, `dense.form_tridiagonal_q`, `dense.tridiagonal_q_scratch`, `dense.multiply_tridiagonal_q`, `dense.multiply_tridiagonal_q_transposed`, `dense.multiply_tridiagonal_q_scratch` | `A = Q·T·Qᵀ`, a symmetric matrix to tridiagonal form from either triangle, `sytrd`; `Q` formed, `orgtr`; `Q` or `Qᵀ` applied to a matrix, `ormtr`. |
| `dense.tridiagonal_eigenvalues`, `dense.tridiagonal_eigen`, `dense.tridiagonal_eigen_split`, `dense.tridiagonal_eigen_split_scratch`, `dense.tridiagonal_eigen_split_indices` | The eigenvalues of a `dense.symmetric_tridiagonal` by the root-free QL and QR iteration, `sterf`; with eigenvectors by the implicit one, its rotations accumulated into the caller's vectors, `steqr`; and by divide and conquer, `stedc`. |
| `dense.symmetric_eigenvalues`, `dense.symmetric_eigenvalues_scratch` | A symmetric matrix's eigenvalues, ascending, `syev`. |
| `dense.symmetric_eigen`, `dense.symmetric_eigen_scratch`, `dense.symmetric_eigen_indices` | Its eigenvalues and eigenvectors, the vectors overwriting the matrix: by divide and conquer, `syevd`, when the scratch and the indices hold it, and otherwise by the QL iteration, `syev`. |
| `dense.reduce_bidiagonal`, `dense.bidiagonal_reduction_scratch`, `dense.form_bidiagonal_q`, `dense.form_bidiagonal_p`, `dense.bidiagonal_vectors_scratch` | `A = Q·B·Pᵀ`, a matrix to bidiagonal form, `gebrd`, and `Q` or `Pᵀ` formed, `orgbr`. |
| `dense.bidiagonal_svd`, `dense.bidiagonal_svd_scratch` | The singular values and vectors of an upper or lower bidiagonal matrix by Demmel and Kahan's QR iteration, `bdsqr`. |
| `dense.singular_values`, `dense.singular_values_scratch`, `dense.singular_value_decomposition`, `dense.singular_value_decomposition_scratch` | A matrix's singular values, descending and nonnegative, and `A = U·Σ·Vᵀ`, `gesvd`. |
| `dense.pseudo_inverse`, `dense.pseudo_inverse_with_cutoff`, `dense.pseudo_inverse_scratch`, `dense.rank`, `dense.rank_with_cutoff`, `dense.rank_scratch` | Moore and Penrose's pseudo-inverse and the rank, from the singular values above a cut-off. |
| `dense.balance`, `dense.undo_balance` | A general matrix permuted and then scaled by powers of 2, `gebal`, and the balancing undone on eigenvectors, `gebak`. |
| `dense.reduce_hessenberg`, `dense.hessenberg_scratch`, `dense.form_hessenberg_q`, `dense.multiply_hessenberg_q`, `dense.multiply_hessenberg_q_transposed` | `A = Q·H·Qᵀ`, a general matrix to Hessenberg form, `gehrd`; `Q` formed, `orghr`; `Q` or `Qᵀ` applied to a matrix, `ormhr`. |
| `dense.schur`, `dense.schur_scratch`, `dense.schur_eigenvalues`, `dense.hessenberg_eigenvalues` | The real Schur form `T` of a Hessenberg matrix, with the Schur vectors updated, `hseqr`; the eigenvalues read from `T`'s blocks; and the eigenvalues alone. |
| `dense.schur_decomposition`, `dense.schur_decomposition_scratch` | `A = Z·T·Zᵀ` of a general matrix, `gees` without sorting. |
| `dense.schur_eigenvectors`, `dense.schur_eigenvectors_scratch`, `dense.eigenvectors_from_schur` | The eigenvectors of `T`, or those of `A`, transformed back by `Z`: `trevc3`. |
| `dense.eigenvalues`, `dense.eigenvalues_scratch`, `dense.eigen`, `dense.eigen_scratch`, `dense.eigen_both` | A general matrix's eigenvalues, with the eigenvectors of one side, or of both: `geev`. |
| `dense.exponential`, `dense.exponential_scratch` | `e^A` by Higham's scaling and squaring, as MATLAB's `expm` and SciPy's. |
| `dense.square_root`, `dense.square_root_scratch` | The principal square root by Higham's real Schur method, as `sqrtm`. |
| `dense.not_converged`, `dense.no_square_root` | The two failures. |

Every routine overwrites the matrix it is given, except `rank` and the
pseudo-inverse, which do not write `a`. Each takes `scratch` from the
caller, and the function beside it gives the length it is fastest with.
A shorter scratch works in narrower blocks or falls back to the slower
method, as `symmetric_eigen` does to the QL iteration, down to the
minimum each routine documents. An iteration that passes its bound fails
with `dense.not_converged`: 30 steps for each eigenvalue in the QL and QR
iterations, `6·n²` inner steps in the bidiagonal QR, 30 for each row and
at least 300 in the Hessenberg QR, and 80 in the secular equation of
divide and conquer.

`singular_value_decomposition` gives the thin or the full form by the
shapes of its views: for an `m` by `n` matrix and `k` the lesser of the
two, `left` is `m` by `m` or `m` by `k` and `right_transposed` is `n` by
`n` or `k` by `n`, and either is a view of no rows when it is not
wanted. `rank` and `pseudo_inverse` count a singular value at or below
`max(m, n)·σ₁·ε` as zero, `ε` the machine epsilon, 2⁻⁵² at `f64`, which
is NumPy's and MATLAB's cut-off; the `_with_cutoff` forms take the
cut-off instead. `balance` writes its permutation and its scales into
caller storage and returns `low` and `high`, the block `low..<high` that
the scaling worked on, and `undo_balance` takes `which`, `dense.right` or
`dense.left`, for the side its eigenvectors are of.

### Eigenvalues of a general matrix and the exponential

An eigenvalue of a general matrix is a `complex.number(item)` of
`numeric/complex`, and of a conjugate pair the one with the positive
imaginary part comes first. The eigenvectors are real columns, as LAPACK
packs them: a complex pair's vector is two consecutive columns, its real
and its imaginary part. Each vector has a 2-norm of one and its largest
element real. `eigen` gives the vectors of one side, `which`, and
`eigen_both` those of both. The 2 by 2 blocks of a Schur form are
standard: their diagonal elements are equal and their off-diagonal ones
of opposite sign. `schur` works on blocks of 75 rows and more by the
multishift QR with aggressive early deflation, and on smaller ones by
Francis's double shift.

`exponential` uses Padé approximants of degree 3 to 13, to 7 at `f32`,
and takes `pivots`, `n` long, beside its scratch. Its backward error is
within the unit roundoff of `‖A‖₁`, an infinite or NaN element gives NaN
throughout, and it never fails. `square_root` gives the root whose
eigenvalues have positive real parts, and fails with
`dense.no_square_root` for a matrix with a negative real eigenvalue or
with a nilpotent coupling such as `[0 1; 0 0]`; the zero matrix is its
own root.

The routines are blocked as LAPACK's are, the reductions in panels of 32
through `dense.multiply`. At n=1000 on one core the drivers take four to
eleven times the time LAPACK over OpenBLAS takes: 7.8 times for a
symmetric matrix's eigenvectors by divide and conquer, 8.0 for a general
one's, 3.8 for the singular vectors and 11.3 for the singular values
alone. Most of the difference is in the reductions' matrix-vector
products; [the timing](../compiler/tests/lapack/README.md) says how it
is measured.
Generalized problems over a pair of matrices and the generalized
singular value decomposition, banded and sparse eigensolvers, selecting
eigenvalues by range, reordering a Schur form, the CS decomposition,
other functions of a matrix and complex matrices are not here.

The `dense-lapack-*` fixtures translate LAPACK's own test programs for
these routines, `TESTING/EIG`'s `dchkst`, `ddrvst`, `dchkbd`, `ddrvbd`,
`dchkhs`, `ddrvev`, `ddrves`, `dchkbl` and `dchkbk`, over its matrix
generators. They hold every test ratio under 20 at both widths, except
the symmetric eigenvalue comparisons at the larger orders the fixtures
add, which they hold under 50 as LAPACK's `sep.in` allows, on every
hosted target and on the Cortex-M7 and Xtensa emulators; Cortex-M0 and
the RV32 lanes record them as image limits.

[Executable example](../compiler/tests/fixtures/runtime/dense-eigenvalues/main.ldn)

## numeric/sparse

Sparse matrices over `f32` and `f64`, compressed by rows or by columns:
a matrix is a view over the caller's three arrays, given as they stand
or built from triplets. The views support sparse products, Cholesky, products with
`numeric/dense`'s vectors and matrices, triangular solves, the Jacobi,
symmetric Gauss–Seidel and zero-fill incomplete Cholesky and LU
preconditioners, and the Krylov solvers: conjugate gradients, BiCGSTAB
and restarted GMRES. Nothing allocates.

| Call | What it does |
|---|---|
| `sparse.rows_over`, `sparse.columns_over`, `sparse.transposed` | A matrix of the caller's `starts`, `indices` and `values` laid out by rows or by columns, and the transpose, over the same arrays. |
| `sparse.matrix`, `sparse.layout`, `sparse.by_rows`, `sparse.by_columns` | The matrix's type, and which way it is compressed: each row's elements together, or each column's. |
| `sparse.stored`, `sparse.major_count`, `sparse.minor_count` | How many elements a matrix stores, how many rows or columns it is compressed in, and the bound on its `indices`. |
| `sparse.element`, `sparse.diagonal` | One element by row and column, 0 where none is stored, by a binary search; and a square matrix's diagonal written into a vector. |
| `sparse.rows_from_triplets`, `sparse.columns_from_triplets`, `sparse.triplets_scratch` | A matrix built from triplets of row, column and value in any order, into the caller's three arrays, and the length of the scratch that takes. |
| `sparse.product_stored`, `sparse.product` | Count the slots in a sparse product and form it by columns. |
| `sparse.cholesky_stored`, `sparse.cholesky_scratch`, `sparse.cholesky` | Count the lower factor's slots including fill, size the index workspace and factor a symmetric positive definite matrix in natural order. |
| `sparse.multiply_vector` | `y ← α·A·x + β·y` for dense vectors `x` and `y`: the inner loop of every iterative solver. |
| `sparse.multiply` | `C ← α·A·B + β·C` for a sparse `A` and dense `B` and `C` of any layout. |
| `sparse.solve_triangular` | `x ← T⁻¹·x` in place for the triangle `T` of a square matrix, `dense.lower` or `dense.upper`, its diagonal `dense.stored` or `dense.unit`. |
| `sparse.preconditioner`, `sparse.precondition` | A preconditioner `M` of a square matrix, and `z ← M⁻¹·r`. |
| `sparse.no_preconditioner`, `sparse.jacobi`, `sparse.symmetric_gauss_seidel` | `M = I`; `M = D`, the diagonal; and `M = (D + L)·D⁻¹·(D + U)`, a sweep forward and one back. |
| `sparse.incomplete_cholesky`, `sparse.incomplete_lu` | The incomplete factorizations of zero fill: IC(0), `M = L·Lᵀ`, of a symmetric positive definite matrix, and ILU(0), `M = L·U`, of a square one. |
| `sparse.solve_conjugate_gradients`, `sparse.conjugate_gradients_scratch` | `A·x = b` for a symmetric positive definite `A` by preconditioned conjugate gradients, in a scratch of four vectors. |
| `sparse.solve_bicgstab`, `sparse.bicgstab_scratch` | `A·x = b` for a nonsingular `A` by BiCGSTAB preconditioned on the right, in a scratch of six vectors. |
| `sparse.solve_gmres`, `sparse.gmres_scratch` | `A·x = b` for a nonsingular `A` by GMRES restarted every `restart` iterations, preconditioned on the right. |
| `sparse.report`, `sparse.outcome`, `sparse.converged`, `sparse.limit_reached`, `sparse.broke_down` | What a solve did: its iterations, the true residual it left, and how it ended. |

### Compressed storage and building a matrix

A `sparse.matrix(f64)` is three slices, its rows and columns, and a
layout. Laid out by rows, row `i`'s elements are
`values[starts[i]..<starts[i + 1]]` and their columns are at the same
places in `indices`, in increasing order with none repeated; laid out by
columns, the same with rows and columns exchanged. The sorted indices
let `sparse.element` find an element by a binary search and let a
factorization merge two rows in order. The transpose is a view: a matrix
laid out by rows is its transpose laid out by columns, over the same
arrays.

For two matrices by columns, `sparse.product_stored(a, b, marks)` counts
the slots in A·B, including sums that cancel. Give `marks` one `usize` per
row of A. Pass `sparse.product(a, b, starts, indices, values, marks, sums)`
one start per column of B plus the end, one index and value per slot
and one floating-point sum per row of A. For two inputs by rows, multiply
their transposes in reverse order and transpose the result.

For a symmetric positive definite A of order n, store its upper triangle
by columns. `sparse.cholesky_stored(a, scratch)` counts the slots in L,
including the diagonal and fill. Give `scratch` the `4*n` indices
`sparse.cholesky_scratch(n)` specifies. Then
`sparse.cholesky(a, starts, indices, values, scratch, sums)` takes n + 1
starts, one index and value per slot and n floating-point sums. Both
operations need separate inputs, output arrays and workspace. A missing
diagonal or nonpositive pivot fails with `dense.not_positive_definite`.
On success A = L·Lᵀ. To solve A·x = b, start x at b and call
`sparse.solve_triangular(x, l, dense.lower, dense.stored)` followed by
`sparse.solve_triangular(x, sparse.transposed(l), dense.upper, dense.stored)`.

`sparse.rows_from_triplets` takes the triplets' rows, columns and values
as three slices in any order. Triplets that name the same element are
summed, so the matrix may store fewer elements than the triplets give,
and a triplet whose value is 0 is kept, since the pattern is what a
preconditioner of zero fill computes on. Two counting sorts, by column
and then by row, leave each row's columns increasing in time linear in
the triplets and the matrix's order.

```landin
    --  A = [2 0 1; 0 3 0; 1 0 4] from five triplets, (0, 0) given twice.
    rows: [5]usize = [2, 0, 1, 0, 2]
    columns: [5]usize = [0, 2, 1, 0, 2]
    given: [5]f32 = [1.0, 1.0, 3.0, 2.0, 4.0]
    mut starts: [4]usize = zeroed
    mut indices: [5]usize = zeroed
    mut values: [5]f32 = zeroed
    mut scratch: [9]usize = zeroed
    a := sparse.rows_from_triplets(starts[0..<4], indices[0..<5], values[0..<5], 3, 3,
                                   rows[0..<5], columns[0..<5], given[0..<5],
                                   scratch[0..<9])
    return when sparse.stored(a) <> 5 or sparse.element(a, 0, 2) <> 1.0
      or sparse.element(a, 1, 0) <> 0.0

    --  A·(1, 2, 3) = (5, 6, 13), and Aᵀ·(1, 1, 1) = (3, 3, 5).
    mut x_values: [3]f32 = [1.0, 2.0, 3.0]
    mut y_values: [3]f32 = zeroed
    x := dense.vector_over(x_values[0..<3])
    y := dense.vector_over(y_values[0..<3])
    sparse.multiply_vector(y, 1.0, a, x, 0.0)
```

### Products and preconditioners

The products take `numeric/dense`'s vectors and matrices of any steps. When
`beta` is 0 the output is not read, and when `alpha` is 0 `multiply_vector`
reads neither the matrix nor `x`. A dense matrix times a sparse one,
`C ← α·B·A + β·C`, is `sparse.multiply` on the transposes, which are
views on both sides. `sparse.solve_triangular` reads one triangle of a
matrix and nothing past the diagonal, and the transpose's solve is the
call on `sparse.transposed(a)` with the other triangle.

A preconditioner is a value over the matrix and the storage it is given.
Jacobi and symmetric Gauss–Seidel keep the diagonal's reciprocals, and
fail with `dense.singular` when a diagonal element is 0 or not stored.
IC(0) and ILU(0) keep the matrix's pattern, its own `starts` and
`indices`, and write only `factors`, as many values as the matrix
stores. ILU(0) does not pivot and fails with `dense.singular` at a pivot
that is 0 or not stored; IC(0) fails with `dense.not_positive_definite`
at a pivot that is not positive, which a positive definite matrix that
is not an M-matrix can meet. Both failures are `numeric/dense`'s atoms.

[A Poisson problem](../compiler/tests/fixtures/runtime/sparse-poisson-cg/main.ldn)
makes IC(0) of its matrix and solves by conjugate gradients with it:

```landin
    factored := sparse.incomplete_cholesky(a, factors[0..<elements]) else begin
        return
    end
    dense.fill(x, 0.0)
    done = sparse.solve_conjugate_gradients(x, a, b, factored, tolerance, 200, scratch[0..<256])
```

### Solvers and their evidence

A solver takes the first guess in `x` and leaves the solution there. It
stops after `limit` iterations, or when the true residual, the Euclidean
norm of `b - A·x`, is at most `tolerance` times that of `b`. The
residual a method updates drifts from the true one by rounding, so when
it meets the tolerance the true residual is computed, and the solver
stops only if that meets it too and starts again from it otherwise. A
solve that does not converge is not a failure: the `sparse.report` gives
the iterations, the true residual relative to the norm of `b` and the
outcome, `sparse.broke_down` when the method divides by zero or its
residual stops being finite, as conjugate gradients do on a matrix that
is not positive definite. BiCGSTAB starts again from the true residual
when its residual turns orthogonal to its shadow, where the method as
published breaks down. GMRES minimizes the residual over `restart`
directions in each cycle: a larger `restart` converges in fewer
iterations and takes `order` more elements of scratch for each, for the
basis, beside the Hessenberg matrix: `sparse.gmres_scratch(order,
restart)` in all. A matrix that is not square, operands whose lengths
disagree or a scratch too short is a mistake in the program: it stops
the program at the call.

The evidence is eleven matrices of the SuiteSparse Matrix Collection,
fetched by hash: each solver reaches a true relative residual of 1e-8 on
them, unpreconditioned and with each of its preconditioners wherever the
case converges in ten thousand iterations, on every hosted target, and
the first matrices' cases on the Cortex-M7 and Xtensa emulators. On
HB/orsirr_1, of order 1,030, BiCGSTAB with ILU(0) takes 31 iterations
against 1,451 without preconditioning. On HB/nos6 conjugate gradients take 666
iterations unpreconditioned and 25 with IC(0). Cortex-M0 solves a
Poisson problem of 64 rows at `f32`, one fixture per solver so that each
image fits its 32 KiB at `size`. [The
measurements](../compiler/tests/sparse/README.md) give the iteration counts
and show how to time each case.

Fill-reducing orderings, algebraic
multigrid, sparse eigensolvers, block and hierarchical formats,
incomplete factorizations with fill and complex
elements are not here.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-sparse/main.ldn)

## numeric/geometry

Vectors and matrices of two, three and four elements, rotations and
transforms of space, and a perspective projection, over `f32` and `f64`.
It is what graphics, robotics and a firmware program fusing an inertial
sensor's readings reach for. Every value is a plain struct the caller
holds, so nothing allocates. Landin has no overloading, so a routine's
name ends in the size it works on: `add3` adds two `vector3`s.

| Call | What it does |
|---|---|
| `geometry.add2`, `subtract2`, `negate2`, `scale2`, and the same for 3 and 4 | Element-wise arithmetic, each element rounded once. |
| `geometry.dot2`, `length2`, `distance2`, `normalize2`, and the same for 3 and 4 | The dot product; the Euclidean length; the distance between two points; and the vector of length 1 in a direction, which fails with `geometry.zero_length` for a zero vector. |
| `geometry.lerp2`, `lerp3`, `lerp4` | The point a fraction `t` of the way between two, exact at either end. |
| `geometry.cross`, `geometry.cross2` | The right-handed cross product of two `vector3`s, and the plane's cross product, a scalar. |
| `geometry.identity2`, `transpose2`, `multiply_vector2`, `multiply_matrices2`, `determinant2`, `inverse2`, and the same for 3 and 4 | Matrices: the identity, the transpose, m·v, a·b, the determinant, and the inverse, which fails with `geometry.singular` when the determinant is zero. |
| `geometry.rotation2` | The rotation of the plane by an angle. |
| `geometry.identity_quaternion`, `multiply_quaternions`, `conjugate`, `quaternion_length`, `normalize_quaternion` | Quaternions. A rotation of space is a quaternion of length 1. A product is the two rotations in turn, and the conjugate undoes a rotation. |
| `geometry.rotate` | A vector rotated by a quaternion. |
| `geometry.matrix_from_quaternion`, `quaternion_from_matrix`, `quaternion_from_axis_angle`, `axis_angle_from_quaternion`, `matrix_from_axis_angle`, `axis_angle_from_matrix` | The conversions between the three forms of a rotation. |
| `geometry.rotation_between` | The shortest rotation taking one direction to another, opposite directions included. |
| `geometry.slerp`, `geometry.nlerp` | Interpolation between two rotations along the shorter arc. `slerp` moves at a constant rate. `nlerp` interpolates linearly and normalizes, which is cheaper. |
| `geometry.identity_rigid`, `apply_rigid`, `compose_rigid`, `invert_rigid`, `rigid_matrix` | Rigid transforms, each a rotation and a translation: a pose, a robot's link or a camera's placement. |
| `geometry.identity_affine`, `apply_affine`, `compose_affine`, `invert_affine`, `affine_matrix`, `affine_from_rigid` | Affine transforms, each any linear map and a translation. |
| `geometry.perspective`, `geometry.project` | The perspective projection's 4×4 matrix, and a point taken through a 4×4 matrix and divided by its fourth element. |

A vector is a struct of `x` and `y`, with `z` in a `vector3` and `w` as
well in a `vector4`, made with a struct literal:
`v: geometry.vector3(f32) = (x: 1.0, y: 2.0, z: 3.0)`. A matrix is a
struct of its columns, `x_axis` and `y_axis`, with `z_axis` in a
`matrix3` and `w_axis` as well in a `matrix4`.
Each column is the image of that axis, so a rotation's columns are the
rotated axes, and `m.y_axis.x` is the entry in the first row and second
column. Vectors are columns, multiplied on the right.
`multiply_matrices3(a, b)` applies `b` first, and so do
`compose_rigid(a, b)` and `multiply_quaternions(a, b)`.

### Quaternions, conversions and projection

A quaternion is `(w, x, y, z)`, where `w` is its real part. An
`axis_angle` is an `axis` of length 1 and an `angle` in radians. A
positive angle turns anticlockwise looking down the axis toward the
origin: the right-hand rule.

Each conversion has one answer. `quaternion_from_matrix` gives `w` at
least zero. `axis_angle_from_quaternion` gives an angle in [0, π], and
the x axis for the identity. `matrix_from_quaternion` accepts a
quaternion that has drifted from length 1 and gives its rotation.

`perspective(field, aspect, near, far)` takes a camera at the origin
looking down -z with y up. `field` is the vertical field of view in
radians, and `aspect` is the width over the height. The matrix maps the
near plane to depth 0 and the far plane to depth 1, the depth range of
Vulkan, Direct3D, Metal and WebGPU. Vulkan's y points down, so a Vulkan
program negates the matrix's `y_axis.y`. A `far` of +infinity gives the
limit as the far plane recedes.

Nothing is scaled against overflow. A length overflows where its sum of
squares does, past about 1.3e154 at `f64` and 1.8e19 at `f32`. Only an
exact zero length or determinant is refused. A matrix close to a singular
one has an inverse, and that inverse's error grows with the matrix's
condition number.

Each routine states its error in its doc comment as a multiple of ε
times the magnitude the error is relative to. ε is the distance from 1
to the next float at that width. The `geometry-*` fixtures check, on
every target the gate runs, that the identities those bounds imply hold.
Among them: a rotation's inverse is its transpose, its quaternion
survives the round trips, and a transform composed with its inverse is
the identity.

Cortex-M0 has 32 KiB of flash and soft float. Take a program that rotates,
transforms and inverts, with the checks of a fixture beside it. At `f32`
it needs 16 to 22 KB at `size/auto` and fits at every profile. At `f64`
the same work needs 24 to 32 KB and fits at the size and speed profiles,
but not at `none/off`. An axis and angle, `slerp`, `rotation2` and
`perspective` call `core/math`'s sine, cosine, tangent and arctangent.
With them a program is past 32 KiB at either width, because the `f32`
routines reduce their argument in `f64` and so bring the double soft float
too. The fixtures that check them run on the Cortex-M7 emulator lane and
the hosted targets instead.

Euler angles, a look-at view and affine transforms of the plane are left
out; each is a few lines over these. Computational geometry, dual
quaternions and camera models beyond the perspective projection are left
out too.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-geometry/main.ldn)

## The strings modules

Unicode; the character encodings; regular expressions; locales; Base64, hexadecimal, UUIDs and URI references.

## strings/unicode

What the Unicode Standard says about a scalar and about text, where
`core/text` reads and writes UTF-8 without interpreting it:
a scalar's properties, case mapping, the four normalization forms, and
where characters, words and sentences end and lines may wrap. It also
compares Latin text in a locale's order. The character data
is Unicode 18.0.0, which `unicode.unicode_version` names as a
`version_number` of `major`, `minor` and `update`.

| Call | What it does |
|---|---|
| `unicode.category`, `unicode.combining_class` | A scalar's general category and its canonical combining class. |
| `unicode.is_alphabetic`, `unicode.is_white_space`, `unicode.is_uppercase`, `unicode.is_lowercase`, `unicode.is_cased`, `unicode.is_case_ignorable` | Whether a scalar has a property. |
| `unicode.simple_upper`, `unicode.simple_lower`, `unicode.simple_title`, `unicode.simple_fold` | Map one scalar to one scalar. |
| `unicode.append_upper`, `unicode.append_lower`, `unicode.append_title`, `unicode.append_folded` | Append a text in another case, or folded for a comparison that ignores case. |
| `unicode.append_upper_in`, `unicode.append_lower_in`, `unicode.append_title_in`, `unicode.append_folded_in` | The same for a `strings/locale` locale's language: Turkish and Azerbaijani's dotted and dotless I, Lithuanian's dot above. |
| `unicode.equal_caseless_in`, `unicode.starts_with_caseless_in`, `unicode.ends_with_caseless_in`, `unicode.equal_canonical_caseless_in` | Compare without case as a locale's language folds. |
| `unicode.append_nfc`, `unicode.append_nfd`, `unicode.append_nfkc`, `unicode.append_nfkd` | Append a text in a normalization form. |
| `unicode.graphemes`, `unicode.words`, `unicode.sentences` | Walk a text's characters, words or sentences in a `for` loop. |
| `unicode.line_pieces`, `unicode.line_end`, `unicode.mandatory_break` | Find where a line can wrap and where it must end. |
| `unicode.collate_in` | Compare Latin text by letter, accent and case for a locale. |
| `unicode.grapheme_end`, `unicode.word_end`, `unicode.sentence_end` | Find the next boundary after a position. |

A scalar is a `u32`, as a `for` loop over `utf8` gives one. Every routine
that writes appends to a `text.utf8_builder`, which the caller makes over
its own buffer with `text.utf8_over`, and appends its whole result or
nothing: on `mem.out_of_memory` the builder holds what it held. Nothing
allocates and nothing keeps state. The Unicode property tables are immutable data, written
by `scripts/unicode_tables.py` from a pinned copy of the Unicode Character
Database.

### Properties

| Call | What it does |
|---|---|
| `category(scalar)` | The general category, a `general_category`: one of thirty atoms named as the database's long names are, in lower case, so Lu is `unicode.uppercase_letter` and Nd is `unicode.decimal_number`. A value above U+10FFFF is `unassigned`. |
| `script(scalar)` | The Unicode Script code, a `u8` local to this release. Unassigned scalars give Unknown (`Zzzz`). |
| `script_named(name)`, `script_name(code)` | Look up a short or long name in ASCII bytes, ignoring case, spaces, underscores and hyphens, or get the four-letter alias as `utf8`. An unknown name gives zero and an invalid code gives empty text. |
| `script_extensions(scalar)` | The Script_Extensions codes as a read-only slice. Where Unicode gives no separate set, the slice holds just the scalar's Script. |
| `script_run_end(scalar)` | The last scalar of a run sharing both script properties, starting at `scalar`. |
| `combining_class(scalar)` | The canonical combining class, a `u8`, which orders the marks after a base. It is zero for a base and for any scalar that is no mark. |
| `is_alphabetic(scalar)` | Whether the scalar is Alphabetic: a letter, or a mark or number that writes part of a word. |
| `is_white_space(scalar)` | Whether it is White_Space: a space, a tab, or a line or paragraph end. |
| `is_uppercase(scalar)`, `is_lowercase(scalar)` | Whether it is Uppercase, or Lowercase. |
| `is_cased(scalar)` | Whether it is Cased: upper, lower or title case. |
| `category_run_end(scalar)`, `property_run_end(scalar)` | The last scalar of the run beginning at `scalar` whose scalars all share its general category, or all answer the six `is_` properties as it does. Stepping from run to run covers every scalar in a few thousand steps, which is how `strings/regex` builds its classes. |
| `is_case_ignorable(scalar)` | Whether it is Case_Ignorable, which case mapping passes over when it looks for the letters around a sigma or for a word's first letter. |

Compare a category with `==`, as in
`unicode.category(scalar) == unicode.decimal_number`.

### Case

| Call | What it does |
|---|---|
| `simple_upper(scalar)`, `simple_lower(scalar)`, `simple_title(scalar)` | The simple mapping, one scalar for one, or the scalar itself when it has none. ß has no simple uppercase, since its uppercase is two letters. |
| `simple_fold(scalar)` | The simple case folding: what two scalars that differ only in case both fold to. |
| `append_upper(into, source)` | Append the uppercase of `source`, by each scalar's full mapping: "straße" gives "STRASSE". |
| `append_lower(into, source)` | Append the lowercase. A capital sigma that ends a word becomes ς, final sigma, and one elsewhere σ. |
| `append_title(into, source)` | Append the title case. In each word, as `word_end` finds them, the first cased scalar takes its titlecase mapping and the rest of the word its lowercase: "the ǆungla" gives "The ǅungla". |
| `append_folded(into, source)` | Append the case folding, so that two texts that differ only in case fold to the same text: "Straße" and "STRASSE" both give "strasse". |

The four `append_` routines apply Unicode's default full mappings, which
are right for every language except Turkish, Azerbaijani and Lithuanian.
For those three, the `_in` routines, `unicode.append_upper_in` among
them, take a `strings/locale` locale.

Three calls compare two texts without case, by each scalar's full case
folding, and keep no buffer:

| Call | What it does |
|---|---|
| `equal_caseless(left, right)` | Whether the texts are equal without case: "Straße" equals "STRASSE", and "ΣΑΣ" equals "σας". |
| `starts_with_caseless(source, prefix)`, `ends_with_caseless(source, suffix)` | Whether `source` begins or ends with the other text without case. The match must end where a scalar of `source` does, so "STRASSE" begins with "straß", but "ß" does not begin with "s". |
| `equal_canonical_caseless(left, right)` | Unicode's canonical caseless match, which also equates the spellings of an accent: "Å" as U+00C5, as "A" and U+030A, and as U+212B, the angstrom sign, all equal "å". |

`equal_caseless` compares no normalization form, so "é" as one scalar and
as "e" with U+0301 differ there and are equal under
`equal_canonical_caseless`. The folding is Unicode's default, as the
`append_` routines' is. Each runs in time linear in the texts, except
`equal_canonical_caseless` over a run of combining marks out of canonical
order, which takes longer, as normalizing it does.
`text.equal_ascii_caseless` and its kin fold only A to Z, for an image
that cannot carry the case tables.

`strings/unicode` has no caseless search. `strings/regex`'s `(?i)` searches
without case by simple folding, a scalar for a scalar, so "ß" does not
match "ss" there. To search by full folding, fold both texts with
`append_folded` and search with `text.find`.

### Normalization

| Call | What it does |
|---|---|
| `append_nfc(into, source)` | Append the NFC form: canonically decomposed and composed again, so "e" and U+0301 give "é", U+00E9. It is the form to store and compare text in. |
| `append_nfd(into, source)` | Append the NFD form: every scalar canonically decomposed, with its marks in canonical order. |
| `append_nfkc(into, source)` | Append the NFKC form: compatibility decomposed and canonically composed again. It is the form to match identifiers and search terms in. |
| `append_nfkd(into, source)` | Append the NFKD form: decomposed by the compatibility mappings too, so "ﬁ" gives "fi" and "²" gives "2". That loses formatting a reader may have meant. |

The routines allocate nothing. On a hosted target, NFC and NFD copy a
run of text that is already in the form whole, as ICU does, and put each
base's marks in order in a buffer of 32 scalars on the stack. A longer
run of marks, the compatibility forms, and every form on a
microcontroller read the text in place instead. Each takes time linear in
the text, except over a run of combining marks that is out of canonical
order, which takes the run's length times the number of combining
classes it holds.

`core/text` never normalizes: its equality, hashing and ordering compare
the encoded bytes. A program that wants "é" to equal "e" with U+0301
normalizes both texts first.

### Segmentation

The boundaries are those of the default rules of Unicode's UAX #29.

| Call | What it does |
|---|---|
| `graphemes(source)` | The extended grapheme clusters, each what a reader takes for one character: "é" written as "e" and U+0301 is one, and so is a flag or a family emoji. |
| `words(source)` | The pieces between word boundaries: each word, and each run of spaces or single punctuation mark between words. |
| `sentences(source)` | The sentences, each with the spaces after it. |
| `grapheme_end(source, at)`, `word_end(source, at)`, `sentence_end(source, at)` | The position where the piece that begins at `at` ends, or `at` itself at the end of the text. `at` is a boundary: the text's start, or a position one of these returned. |

`graphemes`, `words` and `sentences` each give a walk for `for`. Each
item is a `unicode.segment` holding two `text.position`s, `begins` and
`ends`, and the items cover the text in order. A segment holds positions
and not the text, so slice the text to read a piece:
`source[text.offset(piece.begins)..<text.offset(piece.ends)]`.

`words` gives the spaces and punctuation as pieces too. Whether a piece
is a word is the caller's question; a piece that holds an alphabetic
scalar or a digit is one.

Counting characters as a reader does is a walk over the clusters, beside
the walk over scalars that `for` gives over `utf8` itself:

```landin
--  How many scalars and how many characters `source` holds: a character
--  is what a reader takes for one, an extended grapheme cluster.
counts: (source: utf8) -> (scalars: usize, characters: usize) =
    scalars = 0
    characters = 0
    for scalar in source do
        _ = scalar
        inc scalars
    end for
    for cluster in unicode.graphemes(source) do
        _ = cluster
        inc characters
    end for
end counts
```

### Wrapping a line

Each `segment` in `unicode.line_pieces(source)` ends where Unicode's
default line breaking rules (UAX #14) allow a break. For example, the
pieces of `"red fox\r\nnext"` are `"red "`, `"fox\r\n"` and `"next"`.
Keep adding pieces while they fit, taking the break whenever
`unicode.mandatory_break(source, piece.ends)` is true. That includes
the end of nonempty text. The caller measures the width.

To step by hand, start at `text.start(source)` and pass each position
to `unicode.line_end(source, at)`. It returns the next opportunity and
stays at the end once there. Empty text yields no pieces. The walk uses
constant space and reads each scalar a bounded number of times.

### Comparing Latin text

`unicode.collate_in(left, right, language)` returns a `cmp.order`.
For example, "ä" precedes "z" with `locale.de` and follows it with
`locale.sv`. The comparison reads both texts in NFD, so "é" and
"e" followed by U+0301 compare equal. It compares all the letters
before considering accents, then case, lowercase first. Printable ASCII
punctuation and symbols precede digits, which precede letters. Digits
compare one at a time, so "10" precedes "2".

The common order expands æ, œ and ß to ae, oe and ss, with a secondary
difference. Spanish puts ñ after n. Swedish ends in å, ä, ö and groups
ü with y, æ with ä and ø with ö. Turkish distinguishes ç, ğ, ı, ö, ş
and ü, pairing I with ı and İ with i. These rules use the mark immediately
following the base in NFD. All other languages use the common order.
This Latin profile covers a subset of locale rules. Unlisted marks with
nonzero combining class follow the listed accents in scalar order.
Other unlisted scalars follow Latin letters in scalar order.

### What it leaves out

- Properties outside the list above.
- Dictionary segmentation and language-specific wrapping.
- Full Unicode collation and CLDR tailoring.

Case for Turkish, Azerbaijani and Lithuanian takes a locale from
`strings/locale`, the section after `strings/regex`. Encodings other than
UTF-8 are `strings/encoding`, the next section, and regular expressions are
`strings/regex`, after it.

### Conformance and size

Unicode's conformance tests for normalization and for grapheme cluster,
word, sentence and line boundaries run in full on hosted targets.
The line tests compare both APIs with all 19,346 cases in LineBreakTest.
The line table takes 9,008 bytes (`scripts/unicode_tables.py --sizes` with
the pinned archive). Collation adds 67 bytes of ranks to the tables
it reuses for normalization and locale selection. The collation fixture
checks 8,444 pairs against ICU 78.3 in English, German, Spanish, Swedish
and Turkish. Firmware samples the scalar property checks. The checks are the
`unicode-*` fixtures under `compiler/tests/fixtures/runtime/`.

The tables are immutable, so on a microcontroller they stay in flash and
take no RAM, and an image links only the tables that the routines it
calls reach. On Cortex-M0 at `size/auto`, in bytes of flash measured from
linked images:

| What a program calls | Tables | `strings/unicode` code |
|---|---:|---:|
| `category` | 12,420 | 380 |
| `combining_class` and the six `is_` properties | 12,134 | 1,190 |
| Simple and full upper, lower and folded case | 12,047 | 4,544 |
| Title case, which adds word boundaries | 19,147 | 6,226 |
| NFC and NFD | 19,817 | 7,098 |
| NFKC and NFKD, with NFC and NFD | 36,084 | 7,578 |
| Grapheme clusters | 5,388 | 2,636 |
| Words | 7,100 | 3,480 |
| Sentences | 7,964 | 2,816 |
| Equality, a prefix and a suffix without case | 5,662 | 3,648 |
| The canonical caseless match | 19,570 | 9,440 |

NFKC and NFKD do not fit Cortex-M0's 32 KiB profile beside anything. Each
of the others does. The caseless rows were measured against an image that
calls only `text.equal`; their ASCII variants in `core/text` take 724
bytes of code and no table.

[Executable example](../compiler/tests/fixtures/runtime/example-text-as-read/main.ldn)

The program is [Text as a reader sees it](../examples.md#text-as-a-reader-sees-it):
it counts the characters of a name and of two flags, lists the words of a
sentence, changes case, and compares two texts ignoring case.

## strings/encoding

Text in the encodings that are not UTF-8, converted to and from `utf8`.
The encodings are the 40 the WHATWG Encoding Standard names: UTF-8,
UTF-16BE and UTF-16LE, 28 single-byte encodings such as windows-1252,
the ISO-8859 family, KOI8-R, IBM866 and macintosh, GBK, gb18030, Big5,
EUC-JP, ISO-2022-JP, Shift_JIS, EUC-KR, replacement and x-user-defined.
Their decoders and encoders follow the standard's algorithms, but their
mappings come from ICU's tables, so nine encodings differ from the
standard in some byte sequences, which this section's part "Where the
mappings differ" lists.

| Call | What it does |
|---|---|
| `encoding.decoder_new`, `encoding.decode` | Decode bytes in an encoding, appending their text to a `text.utf8_builder`. |
| `encoding.encoder_new`, `encoding.encode` | Encode text in an encoding, appending its bytes to a `text.builder`. |
| `encoding.bom` | Name the encoding a byte order mark at the start of some bytes marks, and the mark's length. |
| `encoding.utf16_length`, `encoding.utf16_from_utf8`, `encoding.append_utf16`, `encoding.utf16_from_units` | Convert between `utf8` and `utf16`, the language's UTF-16 text. |
| `encoding.emit`, `encoding.emit_error`, `encoding.entry` | Write a decoder of your own. |

An encoding is an `encoding.scheme`, a value that holds its name as the
standard writes it, its decoder's and its encoder's step, the table they
read and whether its decoder drops a byte order mark. The values are in
four modules:

| Module | Encodings |
|---|---|
| `strings/encoding` | `encoding.utf_8`, `encoding.utf_16be`, `encoding.utf_16le`, the single-byte ones such as `encoding.windows_1252`, `encoding.iso_8859_2` and `encoding.koi8_r`, `encoding.replacement` and `encoding.x_user_defined` |
| `strings/encoding/chinese` | `chinese.gb18030`, `chinese.gbk`, `chinese.big5` |
| `strings/encoding/japanese` | `japanese.euc_jp`, `japanese.iso_2022_jp`, `japanese.shift_jis` |
| `strings/encoding/korean` | `korean.euc_kr` |

A program carries only the tables of the encodings it names. That is why
the Chinese, Japanese and Korean encodings are submodules: their tables
are tens of kilobytes each.

Every call writes whole or not at all. On a failure, the builder holds
what it held before the call and the decoder or encoder is as it was.
Nothing allocates.

### Decoding

`encoding.decoder_new(which, errors)` makes a decoder for the scheme
`which`. `errors` says what it does with bytes that are not in the
encoding:

| `errors` | Bytes not in the encoding |
|---|---|
| `encoding.replacing` | Become U+FFFD, the replacement character, as a browser shows a page. |
| `encoding.refusing` | Fail the call with `encoding.malformed`. |

`encoding.decode(decoder, into, source, last)` decodes the bytes `source`
and appends their text to `into`, a `text.utf8_builder` that
`text.utf8_over(buffer)` makes. It fails with `encoding.malformed` or
`mem.out_of_memory`.

The input may come in pieces cut anywhere. A sequence that a piece ends
inside is kept in the decoder for the next call. Pass `last` as true with
the final piece: a sequence still unfinished then is not in the encoding.

    mut into := text.utf8_over(buffer)
    mut decoding := encoding.decoder_new(encoding.windows_1252,
                                         encoding.replacing)
    try encoding.decode(decoding, into, bytes, true)
    decoded := text.utf8_used(into)

The decoders of UTF-8, UTF-16BE and UTF-16LE drop one U+FEFF at the very
start of the input, a byte order mark, as the standard's `TextDecoder`
does.

`encoding.bom(source)` reads a mark without decoding. It gives the
encoding as `which` and the mark's length in bytes as `length`: EF BB BF
is UTF-8, FE FF is UTF-16BE and FF FE is UTF-16LE. It fails with
`mem.not_found` when `source` starts with none.

### Encoding

`encoding.encoder_new(which, errors)` makes an encoder. `errors` says
what it does with a scalar the encoding has no bytes for:

| `errors` | A scalar the encoding cannot hold |
|---|---|
| `encoding.referencing` | Is written as an HTML numeric character reference such as `&#26085;`, as a browser submits a form. |
| `encoding.refusing` | Fails the call with `encoding.unmappable`. |

`encoding.encode(encoder, into, source, last)` encodes the `utf8` text
`source` and appends its bytes to `into`, a `text.builder`. It fails with
`encoding.unmappable` or `mem.out_of_memory`. Pass `last` as true with
the final piece of text, so that an encoding that must end in a mode
ends there: ISO-2022-JP returns to ASCII.

The standard gives UTF-16BE and UTF-16LE no encoder. Here
`encoding.utf_16be` and `encoding.utf_16le` write each scalar's UTF-16
units in their byte order. `encoding.replacement` encodes as UTF-8.

`chinese.gbk` decodes as `chinese.gb18030` does. Its encoder writes no
four-byte sequence, so a scalar outside GBK is unmappable.

### UTF-16 text

`utf16` is the language's UTF-16 text type, as `utf8` is its UTF-8 one.
These routines convert whole texts between the two. `encoding.utf_16be`
and `encoding.utf_16le` are for UTF-16 as bytes in a stated order.

| Call | Result |
|---|---|
| `encoding.utf16_length(source)` | The number of UTF-16 units that the `utf8` text `source` takes. |
| `encoding.utf16_from_utf8(source, into)` | `source` written into `into`, the caller's `[]mut u16`, and lent from it as `utf16`. |
| `encoding.append_utf16(into, source)` | The `utf16` text `source` appended to `into`, a `text.utf8_builder`. |
| `encoding.utf16_from_units(units)` | `units` as `utf16`, once checked to be well-formed UTF-16. It fails with `encoding.malformed`. |

The language's own conversion `utf16(units)` makes the same check and
traps where `utf16_from_units` fails. `[]u16(text)` gives a text's units
back.

### An encoding of your own

A program makes another encoding as the submodules make theirs: a
`scheme` struct that names its own steps.

- `encoding.decode_step` is the type of a decoder's step. It takes one
  byte, or `encoding.finished` when the input has ended, and appends the
  scalars that the byte completes with `encoding.emit(into, scalar)`.
  For bytes not in the encoding it calls
  `encoding.emit_error(into, refusing)`, which appends U+FFFD or fails
  with `encoding.malformed`.
- `encoding.encode_step` is the type of an encoder's step. It takes one
  scalar, or `encoding.finished`, writes its bytes and returns whether it
  could, as `mapped`.

A step keeps its state between calls in `held`, a `u64` that starts at
zero. `encoding.entry(table, at)` reads a 16-bit entry of a table of
little-endian pairs of bytes, as the generated tables hold theirs.

### Conformance and size

The tables are generated by `scripts/encoding_tables.py` from ICU's
mapping tables and Unicode's ISO 8859-16 table, at pinned versions. The
`encoding-*` fixtures under `compiler/tests/fixtures/runtime/` check every
two-byte input and every scalar of each encoding against
`scripts/encoding_oracle.py`, an independent reading of the standard's
algorithms over the standard's own indexes with the differences below
applied, so that each difference is expected by name. They also run the
web-platform-tests' decoder cases for ISO-2022-JP and gb18030.

### Where the mappings differ

Where ICU's table and the standard's index give a byte sequence
different scalars, `strings/encoding` decodes it as ICU does, and encodes
by the standard's rules over that table. `scripts/encoding_differences.json`
lists every such sequence; in short:

| Encoding | Sequences that differ | What differs |
|---|---|---|
| Big5 | 789 | 632 that ICU maps and the standard does not, most to the Private Use Area; 125 the standard maps and ICU does not; 32 ICU maps to the Private Use Area where the standard has a character. |
| EUC-KR | 188 | User-defined sequences, which ICU maps to the Private Use Area and the standard leaves unmapped. |
| EUC-JP | 21 | JIS X 0212 sequences ICU maps, small Roman numerals among them, which the standard leaves unmapped. |
| KOI8-U | 2 | 0xAE and 0xBE, box drawing in ICU and Belarusian letters in the standard. |
| windows-874 | 8 | Bytes the standard leaves unmapped, which ICU maps to the Private Use Area. |
| windows-1253 | 1 | 0xAA, which ICU maps to U+00AA and the standard leaves unmapped. |
| windows-1255 | 8 | Bytes the standard maps and ICU leaves unmapped, 0xA1 among them. |
| windows-1256 | 8 | Five bytes ICU maps to C1 controls where the standard has letters, and three it leaves unmapped. |
| windows-1257 | 7 | Five bytes ICU maps to C1 controls where the standard has accents, and two it leaves unmapped. |

GBK, gb18030, Shift_JIS, ISO-2022-JP and the other single-byte
encodings decode every byte sequence as the standard does. Bytes below
0x80 are ASCII in every legacy encoding but UTF-16, whatever a table says.

Firmware runs UTF-8, UTF-16 and the single-byte encodings on Cortex-M0.
The Chinese, Japanese and Korean tables are large, tens of kilobytes
each, and the firmware corpus records which images fit the 32 KiB
profile.

The failure atoms `encoding.malformed` and `encoding.unmappable` have
their phrases from `compiler.summary`.

An encoding is not found by a label such as "latin1": a program names its
scheme.

[Executable example](../compiler/tests/fixtures/runtime/example-text-encodings/main.ldn)

The program is [Text in other encodings](../examples.md#text-in-other-encodings):
it decodes a windows-1252 page and a Shift_JIS file,
encodes Japanese text as ISO-2022-JP for mail, and shows windows-1252
refusing Japanese and then writing it as character references.

## strings/encoding/chinese

The Chinese encodings of the Encoding Standard, as `encoding.scheme`
values for `encoding.decoder_new` and `encoding.encoder_new`.

| Value | Encoding |
|---|---|
| `chinese.gb18030` | gb18030, every Unicode scalar in one, two or four bytes, as GB 18030-2022 defines them. |
| `chinese.gbk` | GBK, which decodes as gb18030 and encodes only its two-byte part, the euro sign as the byte 0x80. |
| `chinese.big5` | Big5 with the Hong Kong Supplementary Character Set. |

Their tables are generated from ICU's; a program links
those of the values it names.

[Executable example](../compiler/tests/fixtures/runtime/encoding-gb18030-1/main.ldn)

## strings/encoding/japanese

The Japanese encodings of the Encoding Standard, as `encoding.scheme`
values.

| Value | Encoding |
|---|---|
| `japanese.euc_jp` | EUC-JP, which decodes JIS X 0212 too. |
| `japanese.iso_2022_jp` | ISO-2022-JP, the seven-bit encoding of mail, switching modes by escape sequences; its encoder returns to ASCII at the last piece. |
| `japanese.shift_jis` | Shift_JIS, Windows' code page 932. |

[Executable example](../compiler/tests/fixtures/runtime/encoding-shift-jis/main.ldn)

## strings/encoding/korean

The Korean encoding of the Encoding Standard, `korean.euc_kr`: EUC-KR as
Windows' code page 949 extends it, with every Hangul syllable in two
bytes.

[Executable example](../compiler/tests/fixtures/runtime/encoding-euc-kr/main.ldn)

## strings/regex

Regular expressions over `utf8`: a pattern is compiled when the program
runs, with the caller's allocator, and then searched for in texts. Use it
where the thing to find is a shape and not a fixed text; for a fixed
text, `core/text`'s searches are smaller and need no allocator.

The syntax and the meaning of a pattern are those of Rust's `regex`
crate, without backreferences and look-around. Every search takes time
linear in the text, whatever the pattern, which is why those two are
left out.

| Call | What it does |
|---|---|
| `regex.compile`, `regex.compile_with` | Compile a pattern, with the default options or with given ones. |
| `regex.release` | Give a compiled pattern's storage back. |
| `regex.defaults`, `regex.lean`, `regex.smallest`, `regex.with_size_limit`, `regex.with_cache_size`, `regex.with_anchored`, `regex.with_engine` | Make and change options. |
| `regex.is_match`, `regex.find`, `regex.find_at` | Whether a text has a match, and where the first one is. |
| `regex.captures`, `regex.captures_at`, `regex.group`, `regex.group_count`, `regex.group_named` | Find a match with what each group matched. |
| `regex.walk_start`, `regex.next_match`, `regex.matches` | Walk every match of a text. |
| `regex.replace_all` | Append a text with every match replaced from a template. |
| `regex.work`, `regex.fallbacks`, `regex.prepared`, `regex.program_size` | Measure a compiled pattern and its searches. |

A match is a `regex.span` holding two `text.position`s, `begins` and
`ends`, into the text searched. It holds positions and not the text, so
slice the text to read it:
`source[text.offset(found.begins)..<text.offset(found.ends)]`.

Nothing is allocated after the pattern is compiled. The compiled pattern
holds the storage its searches use, so every search takes it `inout`,
and one compiled pattern serves one search at a time.

### Compiling

| Call | What it does |
|---|---|
| `compile(memory, pattern)` | Compile `pattern` with the options `defaults()` gives. |
| `compile_with(memory, pattern, settings)` | Compile `pattern` with `settings`. |
| `release(expression, memory)` | Give the storage back to `memory`, the allocator the pattern was compiled with. The pattern is empty afterwards and matches nothing. |

`memory` is any `mem.allocator`: a heap on a hosted target, an arena
over a static buffer in firmware. Both calls give a `regex.regex`, which
the program holds in a `mut` binding, and fail with a
`regex.compile_failure`:

| Failure | When |
|---|---|
| `regex.invalid_pattern` | The pattern is not one the syntax reads: an unclosed group or bracket, a repetition of nothing, a range out of order such as `[z-a]`, an unknown escape or flag, or a class that could match bytes that are not UTF-8, such as `(?-u:\W)`. |
| `regex.unsupported_pattern` | The pattern writes a backreference such as `(a)\1` or a look-around such as `a(?=b)`, or names a Unicode property that `strings/unicode` holds no table for, such as `\p{Math}`. |
| `regex.pattern_too_large` | The pattern compiles to more than the options' size limit, or nests groups or brackets more than 64 deep, or counts a repetition past 100,000, as `a{100001}` does. |
| `regex.unicode_unavailable` | The pattern needs Unicode's tables and was compiled with `lean` options. |
| `mem.out_of_memory` | The allocator could not give the storage. |

### Options

A `regex.options` value says how a pattern is compiled. Start from one
of three, and change it with the `with_` calls, each of which returns the
changed options:

| Call | What it does |
|---|---|
| `defaults()` | The usual options. They use `strings/unicode`'s tables for `\w`, `\d`, `\s`, `\b`, `\p` and `(?i)`. |
| `lean()` | The same without Unicode's tables, so a program that compiles only with these links none of them. A pattern that needs them fails with `unicode_unavailable`. |
| `smallest()` | The `lean()` options with the Pike VM alone, so a program that compiles only with these links neither the tables nor the lazy DFA, the one-pass DFA and the literal prefilter. Every search takes the Pike VM's time. An engine `with_engine` asks for is not there, and the Pike VM answers. |
| `with_size_limit(settings, limit)` | Set the size limit, counted in the instructions and edges of the compiled program. It bounds a compiled pattern's storage, and so the time a search takes for each byte of text. The limit is 250,000 unless set. |
| `with_cache_size(settings, bytes)` | Set the bound on the lazy DFA's caches, in bytes, which `compile_with` allocates and the first search that uses the DFA fills as it builds states. It is 512 KiB unless set, and a small pattern takes far less of it. Below a few kilobytes the DFA is not used at all. |
| `with_anchored(settings)` | Anchor every search: a match must begin where the search does, at the text's start or at `find_at`'s position, and in a walk each match must begin where the one before it ended. |
| `with_engine(settings, which)` | Ask for one engine, for tests and measurement. See [Engines and linear time](#engines-and-linear-time). |

Under `lean()` a pattern can still use the classes by asking for their
ASCII meanings with the flag `(?-u)`: `(?-u)\w\d\s\b(?i)k` compiles with
no tables. Firmware usually wants `smallest()`, as the first example
below has it, or `lean()` and a small cache where its searches need the
DFA's speed.

### The syntax

A pattern means what it means to Rust's `regex` crate:

- A match is leftmost-first: of the matches that begin earliest, the one
  the pattern prefers, an alternation's earlier branch before a later
  one.
- Patterns are in Unicode mode unless they say otherwise: `.` and a
  class match whole scalars, and `\w`, `\d`, `\s`, `\b` and `(?i)` have
  their Unicode meanings.
- The flags are `i`, `m`, `s`, `U`, `u`, `x` and `R`, written `(?i)` or
  around a group as `(?i:...)`, and turned off after a `-`.
- A group is named as `(?P<name>...)` or as `(?<name>...)`.
- A bracketed class takes the set operations `&&`, `--` and `~~`, and
  the POSIX classes such as `[[:alpha:]]`.
- `\p{...}` names a general category or a group of them, by short or
  long name, or one of the binary properties `strings/unicode` has:
  Alphabetic, White_Space, Uppercase, Lowercase, Cased and
  Case_Ignorable. Case, spaces, underscores and hyphens in the name are
  ignored, so `\p{L}`, `\p{Letter}` and `\p{letter}` are one.
- `\p{Greek}`, `\p{sc:Grek}` and `\p{Script=Greek}` select the Greek
  script. Use `scx` or `Script_Extensions` for membership in a script
  set. For example, `\p{scx:Hira}` matches ー (U+30FC), whose Script
  is Common and whose Script_Extensions are Hiragana and Katakana.
- The word looks are `\b`, `\B`, `\b{start}` or `\<`, `\b{end}` or
  `\>`, `\b{start-half}` and `\b{end-half}`.

A failure of `compile` has its words from `compiler.summary(problem)`,
as every failure of the library has.

### Searching and groups

| Call | What it does |
|---|---|
| `is_match(expression, haystack)` | Whether the pattern matches anywhere in `haystack`. |
| `find(expression, haystack)` | The leftmost-first match, or `mem.not_found`. |
| `find_at(expression, haystack, start_at)` | The leftmost-first match that begins at or after `start_at`, a scalar's start in `haystack`, or `mem.not_found`. The text before `start_at` still counts for the looks: `\b` and `^` see it. |
| `captures(expression, haystack)` | As `find`, keeping what each group matched for `group`. |
| `captures_at(expression, haystack, start_at)` | As `find_at`, keeping the groups. |
| `group(expression, index)` | What group `index` matched in the last search that kept groups, as a `span`. Group 0 is the whole match. It fails with `mem.not_found` when the group took no part in the match, when there was no match, and when the pattern has no such group. |
| `group_count(expression)` | How many groups the pattern has, counting group 0: one more than its capturing groups. |
| `group_named(expression, name)` | The number of the group that `name` names, or `mem.not_found`. |

The groups `group` gives are those of the last search, so read them
before searching with the same pattern again. `find` and `find_at` keep
none.

### Walking every match

| Call | What it does |
|---|---|
| `walk_start()` | A `regex.cursor` before a text's first match. |
| `next_match(expression, haystack, at, groups)` | The match after the cursor `at`, moving `at` past it, or `mem.not_found` when there are no more. With `groups` true the match's groups are kept for `group`. |
| `matches(addr expression, haystack)` | Every match in order, as `next_match` finds them, for a `for` loop. |

Matches do not overlap. An empty match right where the previous match
ended is passed over, so `a*` over "aab" gives "aa" and then the empty
match at the end, and nothing between them.

The `for` form is the short one:
`for found in regex.matches(addr pattern, haystack) do`, where each
`found` is a `span`. The walk searches through the pointer as it goes,
so do not use the pattern for anything else inside the loop. It keeps no
groups; a loop that wants them calls `next_match` with `groups` true.

### Replacing

`replace_all(expression, haystack, template, into)` appends `haystack`
to the `text.builder` `into` with every match replaced by `template`,
and returns how many matches there were. The matches are those a walk
finds. It appends the whole result or nothing: on `mem.out_of_memory`,
its only failure, `into` holds what it held before.

In the template:

| Written | Stands for |
|---|---|
| `$1`, `${1}` | What group 1 matched, and so for each number. `$0` is the whole match. |
| `$name`, `${name}` | What the group of that name matched. |
| `$$` | A `$`. |

Without braces the name is the longest run of letters, digits and `_`
after the `$`, so `$1a` names a group called `1a`, where `${1}a` is
group 1 and then an `a`. A group that took no part in the match, or that
the pattern does not have, is empty. A `$` before anything else stands
for itself.

### What it leaves out

- Backreferences and look-around, which no engine matches in linear
  time. They fail with `unsupported_pattern`.
- The Emoji properties, Math, and the grapheme, word
  and sentence break properties as classes. They fail with
  `unsupported_pattern` too.
- Texts that are not UTF-8, and classes that could match part of a
  scalar.
- Several patterns searched as one set, match kinds other than
  leftmost-first, a search that stops before the text's end, and a line
  terminator other than `\n`, or `\r\n` under the flag `R`.
- Patterns compiled when the program is built. Landin runs nothing at
  compile time, so a pattern is compiled each time the program runs.

### Engines and linear time

A compiled pattern is a program over the text's bytes, and several
engines can run it. `compile` prepares those that suit the pattern, and
each search uses the cheapest that can answer it, as RE2 and Rust's
`regex` do:

| Engine | `regex.engine` | What it does |
|---|---|---|
| Pike VM | `pike_vm` | Runs every thread of the program in step over the text. It answers every search and finds the groups, and is the slowest. |
| Lazy DFA | `lazy_dfa` | Finds where a match ends, and run backward over the reversed pattern, where it begins. It builds its states as a search needs them, in a cache of bounded size. |
| One-pass DFA | `one_pass_dfa` | Finds the groups of a match in one pass, for a pattern in which the next byte always decides the one way on, as in `a[bc]d`, and not where one branch's text begins another's, as `a` begins `ab`. |
| Literal prefilter | `literal_prefilter` | Skips to where a match can begin, for a pattern whose every match begins with one of a few fixed texts, as `(?i)hello` does. |

The lazy DFA clears its cache when it fills. It gives a search up to the
Pike VM when that happens too often, and when a Unicode word boundary
meets a byte past ASCII. The answer is the same either way; only the
time differs.

The options' engine is `regex.automatic` unless `with_engine` sets one
of the four above. On x86-64 and arm64 with library kernels enabled,
automatic selection can scan greedy runs of a single ASCII range
directly. For example, in `([a-z]+)=([0-9]+)` each run ends at the
first byte outside its range. If the suffix fails, starting later in
the first run would reach the same separator, so the scan skips that
run. An engine that was asked for and cannot answer a
search leaves it to the Pike VM.

A search takes time linear in the text: at most the text's length times
the compiled program's size, which the size limit bounds. That holds for
patterns such as `(a*)*b` that take a backtracking engine exponential
time.

The bound is for one search. Walking every match of a text, with
`next_match`, `matches` or `replace_all`, can take time quadratic in the
text for some patterns, as it can in RE2 and in Rust's `regex`. With
`a+b|a` over a long run of "a", each match is one "a", and each search
first reads to the end of the text looking for a `b`.

Four calls measure a compiled pattern, for tests and tuning:

| Call | What it gives |
|---|---|
| `program_size(expression)` | The size of the compiled program, in the instructions and edges the size limit counts. |
| `prepared(expression)` | Three `bool`s, `lazy`, `one_pass` and `literals`: which of these engines were prepared. A direct scan needs none of the three. |
| `work(expression)` | A count of the work the pattern's searches have done since it was compiled: the threads the Pike VM stepped, the bytes the DFAs, direct scan and prefilter read, and the instructions the lazy DFA's new states reached. |
| `fallbacks(expression)` | How many searches the lazy DFA has left to the Pike VM since the pattern was compiled. |

### Conformance and size

The fixtures are the `regex-*` ones under
`compiler/tests/fixtures/runtime/`, and they run on every hosted target:

- `regex-rust-suite` runs the cases of the test suite of Rust's `regex`
  crate, release 1.12.2, that this module can state, comparing every
  match and its groups. `scripts/regex_tests.py` writes them from the
  pinned crate archive, and the header of the fixture's `cases.ldn`
  counts those taken and those left out of the suite's 1,184. The ones
  left out are sets of patterns, other match and search kinds, bounds,
  line terminators, texts that are not UTF-8, the cases of `regex-lite`,
  and the properties listed above as left out.
- `regex-api` also runs the three Greek script examples from the same
  crate's `src/lib.rs`, including intersection with the Letter category.
- `regex-engines-agree` checks the lazy DFA, the one-pass DFA and the
  literal prefilter against the Pike VM, every match and group, over
  patterns and texts from a seeded generator.
- `regex-linear-time` searches patterns that are exponential for a
  backtracking engine, or for a DFA built in full, over a text and over
  one twice as long, and holds the work `regex.work` counts to linear
  growth.

A program that compiles a pattern with `lean()` links the parser, the
compiler and every engine: about 140 KB of Thumb code at `size/auto`.
With `smallest()` it links the Pike VM alone, about 113 KB, a third of
it the containers' routines instantiated for each item type. Both are
past the 32 KiB Cortex-M0 profile, which records them as size limits, so
firmware runs `regex-linear-time`, over shorter texts and with `lean()`,
and the first example below, with `smallest()`, on the Cortex-M7 corpus
lane, whose map has 4 MiB. Both compile into an arena over a static
buffer.

`strings/unicode` gives a class its scalars a run at a time, through
`unicode.category_run_end` and `unicode.property_run_end`, so compiling
`\p{L}` or `\w` takes a few thousand steps and not one for each scalar.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-regex/main.ldn)

The program compiles `(?<key>[a-z]+)=([0-9]+)` with `smallest()`
options into an arena, reads a match and its numbered and named
groups, counts the matches with `for`, and replaces each from the
template `$2:${key}`. It runs on the Cortex-M7 corpus lane as on the
hosted targets.

[Executable example](../compiler/tests/fixtures/runtime/regex-api/main.ldn)

The program runs over a hosted heap. It shows a pattern for each failure
of `compile`, the forms of a replacement template and what a missing
group gives, a walk's empty matches, a search from a position, an
anchored walk, Unicode classes and case, and `smallest()` options
finding what the defaults find with the Pike VM alone.

## strings/locale

Numbers written as a place writes them, from the data of the Unicode
Common Locale Data Repository, CLDR 49. A locale is a value you pass,
never a setting of the process: `locale.de`, `locale.de_ch`,
`locale.zh_hant` and each of CLDR's 105 modern locales, named by its
identifier in lower case. A program carries the data only of the locales
it names.

| Call | What it does |
|---|---|
| `locale.decimal(using, value)`, `locale.integer(using, value)` | A number written plainly, grouped as the locale groups: "1.234.567,891" in German. |
| `locale.percent`, `locale.scientific`, `locale.compact`, `locale.compact_long` | A percent, scientific notation, and the short and long compact forms, "1,2 Mio." and "1,2 Millionen". |
| `locale.with_places(number, places)` | The number with exactly that many digits after its point. |
| `locale.append(into, number)` | Write a number into a `text.builder`; a template's `{}` takes one too, with its width, precision, `+`, `0` and `e`. |
| `locale.plural(number)` | The number's plural category, `locale.one` or `locale.other` and the rest, which chooses the word that counts it. |
| `locale.choose(tag, among, otherwise)` | The locale of `among` that fits a BCP 47 identifier, such as `hosted/system`'s `preferred_locale` gives. |
| `locale.every()`, `locale.tag_of(using)` | Every locale, which links them all, and a locale's identifier. |

A float is rounded from its shortest decimal, half to even, to at most
six places, as CLDR's test data and ICU write it. A locale of the
program's own is a `locale.locale` over a function returning its own
`locale.conventions`.

### What it leaves out

- Currencies, units, per mille and ordinal plural rules.
- Full CLDR collation. See `strings/unicode` for Latin ordering.
- A numbering system other than the locale's default.

### Conformance and size

Every row of CLDR's own decimal test data, 8,925 numbers in 105 locales
and five styles, and every plural sample CLDR lists, pass on every hosted
target: the `locale-*` fixtures under `compiler/tests/fixtures/runtime/`.
A program that writes numbers in German alone is 31,100 bytes on
Cortex-M0 at `size/auto`, `runtime/locale-firmware`, and holds no other
locale's data; it does not fit RV32's 32 KiB.

[Executable example](../compiler/tests/fixtures/runtime/locale-formatting/main.ldn)

## strings/base64

Base64, RFC 4648's encoding of bytes as text, in the standard or the
URL-safe alphabet, padded or not, over slices the caller supplies.

Choose the alphabet and padding the protocol specifies. For example,
`base64.encode(bytes, out, base64.url_safe, base64.unpadded)` uses
`-` and `_` and omits trailing `=`. For standard padded Base64 use
`base64.standard` and `base64.padded`. Pass the same choices to
`base64.decode`. It rejects whitespace, stray or missing padding, letters
outside the chosen alphabet and nonzero unused bits in the last group.
It never guesses the alphabet from the input.

Both calls take separate byte slices for input and output and return the
number of bytes written. Three bytes become four characters. A final one
or two bytes become two or three characters, padded to four if requested.
A short output slice or malformed input leaves the destination untouched.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-base64/main.ldn)

## strings/hex

Hexadecimal text of bytes, two digits a byte, over slices the caller
supplies.

`hex.encode(bytes, out, hex.lower)` writes two lowercase hexadecimal
digits per byte. Use `hex.upper` for RFC 4648 Base16. `hex.decode(digits,
out)` accepts either case, even mixed, and requires complete pairs without
a prefix or separators. Supply separate slices for input and output, and
read only the returned count of bytes. An error leaves the output untouched.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-hex/main.ldn)

## strings/uuid

UUIDs: made as version 4, of random bytes, or version 7, which sorts by
the Unix millisecond it records, and of any version read from text and
written as text.

`uuid.v4(entropy)` draws sixteen bytes from an `io.entropy` provider.
`uuid.v7(clock, entropy)` reads a `time.wall_clock` once for Unix
milliseconds and draws ten bytes for the remaining fields. Both set the
version and variant bits. Choose v7 for timestamp order across different
milliseconds. Draws in one millisecond have random order and the clock
can move backwards. A time outside the unsigned 48-bit range fails before
any draw.

`uuid.parse(source)` reads the hyphenated 8-4-4-4-12 form in either
case. It accepts all versions, including the special Nil and Max values.
`uuid.format(id)` returns 36 lowercase ASCII bytes. For a binary field,
`id.bytes` holds the sixteen bytes in network order.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-uuid/main.ldn)

## strings/url

URI references as RFC 3986 defines them: checked and taken apart,
resolved against a base, normalized, and their components
percent-encoded and decoded.

`url.parse(source)` checks the generic ASCII syntax of an RFC 3986 URI
reference. If it returns `r`, read the path as
`source[r.path.first..<r.path.past]`. A trailing `?` makes
`r.query.present` true with equal endpoints. Without the delimiter the
flag is false. Parsing leaves escapes intact so that an escaped slash
cannot split a path segment.

Use `url.resolve(base, reference, out)` with an absolute base. For
example, resolving `../g` against `http://a/b/c/d;p?q` gives
`http://a/b/g`. Leave room for the merged path before dot removal.
`url.normalize(source, out)` takes an absolute URI and applies generic
case, percent and dot-segment normalization. It preserves explicit ports.
These operations use RFC 3986 syntax. They perform no browser error
recovery, international domain conversion or scheme-specific host checks.

`url.encode(bytes, out)` quotes a component, including any slash, plus or
space. Supply UTF-8 bytes for text. `url.decode(bytes, out)` decodes
once, preserves literal plus and may return arbitrary bytes. `url.resolve`, `url.normalize`, `url.encode`
and `url.decode` each take separate input and output slices. Keep only the returned byte
count on success and discard any partial output on failure.

[Executable example](../compiler/tests/fixtures/runtime/library-shared-url/main.ldn)

## The hosted modules

The two providers a hosted program starts from, the system's own provider, the process heap, HTTP, SQL and threads.

## hosted/x11

On Linux with libc, call `x11.run(receiver, width, height, pixels)`.
Build the [Xlib adapter](../runtime/window/x11.c) with X11 development
headers and link its archive from your project directory.

```sh
cc -std=c11 -c runtime/window/x11.c -o x11.o
ar rcs liblandin_x11.a x11.o
refine compile --library=. --root=. --link=libc -L. main.ldn -o demo
```

The first event is a resize at one pixel per point. Configuration
changes can repeat the same size. Check each resize
with `fit` and skip painting when the surface no longer fits. Invalid
initial storage or a paint request beyond capacity fails with
`window.invalid`. The adapter requires a 24-bit TrueColor default visual
with RGB masks 0xff0000, 0xff00 and 0xff. It ignores alpha. Dimensions
up to 32767 per side are supported. Opening an unavailable display, using
an unsupported visual, a failed connection wait, or presenting an
oversized image or one the adapter cannot allocate fails with
`x11.unavailable`. Xlib retains its default protocol and I/O error handlers.

On the loop thread, `host.display` is the Display pointer, `host.handle`
the Window ID and `host.view` zero. Leave their lifetime and event queue
to the loop. Each XEvent reaches the callback once as `host.raw`.
Additional button events and timer wakes have no raw message.
Untranslated packets arrive as `window.message`. Key codes are X keycodes,
with the state before the transition. Mod1 and Mod4 stand for Alt and
Meta. Buttons 4 through 7 scroll. The GUI supplies its own XIM filtering
and text commits using the raw events. This provider emits no `text`.
The [Xvfb test](../examples/window/x11/test.sh) exercises the real loop
and reads a presented pixel back. Run it from the checkout root with
`refine`, Xvfb and Xlib development files installed.

Only Linux X11 implements this hosted loop. The separate AppKit and
browser examples retain their own bridges. AppKit still needs an external
framework link. Core has no X11, libc or display dependency.

[Executable example](../compiler/tests/fixtures/end-to-end/window-x11/main.ldn)

The red tile requests frames on a timer. The fixture checks the link
command without opening a display.

## hosted/frames

Use `frames.encode(reader, writer, format, input, output, maximum)` to
write one frame. Select `frames.zstandard` or `frames.lz4`.
`frames.decode` takes the same arguments and reads through EOF, sharing
one output limit across concatenated frames. Neither call closes the
files. Limit input separately to bound work. Discard partial output
on failure, including `frames.limit` or `frames.truncated`.

The codecs use native contexts released on return. Zstandard decoding
accepts windows up to 8 MiB. LZ4 uses the frame format. Both expect
streams that need no external dictionary. Link with `--link=libc` and
install both libzstd and liblz4, adding `-L` for their directories if
needed. In the pinned Linux x86-64 shell, run
[`./compiler/tests/frames.sh`](../compiler/tests/frames.sh) after a
debug build to cross-read both formats with their command-line tools.

[Executable example](../compiler/tests/fixtures/end-to-end/frames/main.ldn)

## hosted/blocking

The hosted provider whose waiting operations block the thread: what an
ordinary hosted program imports.

The provider is `host`, made by `new`. The module is written over
`platform/posix`, and on Windows over `platform/windows`, and is imported
as `blocking`, with no alias.

| Call | What it does |
|---|---|
| `blocking.new()` | The process's provider: a `host` handle that borrows nothing. |
| `blocking.over(space)` | A provider that keeps its last errno in a `space` the caller declares. |
| `blocking.last_errno(host)` | The errno number of the last failing call; on Windows its Win32 or Windows Sockets error code. |
| `blocking.last_signal(host)` | The signal that ended the last child waited for; always zero on Windows. |

`host` supplies every concept of `core/io`, `core/time` and `core/net`:
the shared I/O concepts and so `world`, `directories`, `environment`,
`programs`, `network`, `file_system`, `terminals`, `clock`, `wall_clock`
and `entropy`.

It is also a `fibre.scheduler`. It runs each task to its end before
`admit` returns, as `fibre.whole` does, and so is no provider of
`fibre.turns`: its calls block the thread.

`new` makes a `hosted/system` handle and builds the provider over it.
The two share the work by whether a call waits:

| Work | Whose it is |
|---|---|
| Everything that does not wait: opening and closing files, the standard streams' descriptors and the arguments, the environment, directories, the rest of the file system, terminals, entropy and the wall clock | The system handle's; the provider hands it over. |
| What waits: `read`, `write` and `write_some`, running programs, the network, and the monotonic clock with its `sleep` | The provider's own. |

Running a program takes both. The system handle's `start` starts the
child and does not wait; reading and writing the child's pipes and
waiting for the child are this provider's.

Both report through the system handle's one last-error cell, so
`last_errno` says the same whichever of them failed.

The provider's files are the system's: `hosted/system`'s
`descriptor_of`, `file_of` and `socket_of` convert them, and on Windows,
where a file is a handle, `handle_of` does.

### What the provider promises

| Call | Promise |
|---|---|
| `write` | Writes the whole slice, or fails. Bytes written before a failure stay written. |
| `write_some` | Makes one attempt and returns a positive count, which may be short. A failed attempt writes nothing. |
| either, on an empty slice | Succeeds without asking the system; `write_some` returns zero. |
| open, `read`, `write` | Retried after a signal interrupts them only when the system guarantees the attempt made no progress: completed progress is never repeated. |
| `close` | Consumes the file once, even when it fails, and is never retried blindly. |
| `same_file(left, right)` | Follows symbolic links and recognises hard links. The left path must exist; a missing right path gives false, and any other failure is an error. The check is not atomic: the names must stay put until the open that follows. |
| the arguments | Begin after the program's name: neither this provider nor the memory world includes `argv[0]`. |

### The network

`network` runs over `platform/posix`'s sockets. A socket is a descriptor
and a file of the provider like any other, so `read` and `write` take a
connection.

- A write to a socket the provider made is a send. On every system a
  send raises no SIGPIPE, even beside a C handler.
- A listener reuses its address.
- An IPv6 socket takes IPv6 alone on every system. BSD does that from
  the start and Linux does not.
- Up to 128 connections wait to be accepted.

The provider handles interruptions and partial results for you:

- It makes an interrupted call again.
- It waits out a connection a signal interrupted with `poll`, and reads
  the outcome from the socket.
- It makes a connection within a limit on a socket that does not block,
  and waits for it with `poll` until the limit has passed. The socket
  blocks again once the connection is made.
- When an accept is refused because its connection was reset before it
  was taken, it accepts the next.
- After a short send it goes on until every byte is sent.

When the peer has gone, the call fails:

| Call | Fails with | Last errno |
|---|---|---|
| a send | `disconnected` | EPIPE or ECONNRESET |
| a `write` | `io_failed` | EPIPE |

The process ignores SIGPIPE, so neither ends it.

On Windows `network` runs over Windows Sockets, and a socket is a handle:

- A listener is bound with no option: Windows refuses an address
  another socket listens at without being asked.
- A limit `set_timeouts` gave is waited out with `select` before the
  accept, receive or send, which then finds the socket ready. A call
  whose limit passes fails `timed_out`, keeping `WSAETIMEDOUT`.

### The clock

| Call | On the hosted provider |
|---|---|
| `now` | `platform/posix`'s monotonic clock, or on Windows the performance counter, in nanoseconds since the system started. |
| `sleep` | Takes its deadline from the monotonic clock, and asks the system to sleep for what is left until that clock has reached it. |

No hosted system fails to read its clock, so a clock the system cannot
read ends the program.

`sleep` never returns before its deadline as `now` reads it. When a
signal interrupts the sleep, or the system ends it early, it sleeps on.

A signal reaches a sleep only through a handler, and only C installs
one, since a Landin program waits for signals as events.
`runtime/sleep-signal-sleeps-on` installs a handler through the C
library and shows a sleep that ended with EINTR going on.

[Executable example](../compiler/tests/fixtures/runtime/library-system-arguments/main.ldn)

The program prints the arguments `blocking.new()`'s provider lends, one to
a line after its index. It then looks for a settings file that is not
there and prints why it could not be opened, in the phrase
`compiler.summary` gives and by `blocking.last_errno`'s number, before
going on with its defaults.

## hosted/events

The hosted provider whose waiting operations switch fibres: what a
program that serves several things at once, or waits for a signal, mints
instead of `blocking.new()`.

On `wasm32-browser`, `events.over` supplies `io.reader`, `io.writer`,
`io.process`, `time.clock` and `fibre.turns`. Its standard streams and
timers use `platform/browser`. Files, sockets, child processes and
signals are outside this provider.

On POSIX systems the provider is `host`, made by `over`. It uses
`platform/posix`, `platform/linux`'s epoll and signalfd and
`platform/kqueue`, and is imported as `events`, with no alias.

| Call | What it does |
|---|---|
| `events.over(state, fibres)` | Fill an `events.space` the caller declares `zeroed` and return a `host` over it and over `fibres`, the table of fibres that may be unfinished at once, one more than a group's count. |
| `events.last_errno(host)` | The errno of the provider's last failing call, kept in the provider's own `space`. |
| `events.last_signal(host)` | The signal that ended the last child waited for. |

On native systems `host` supplies every concept `hosted/blocking` does: `world`,
`programs`, `network`, `clock` and the system's. Beside them it is a
`fibre.turns` and a `signal.signals`.
[core/fibre](../core/fibre) lists the entries that may switch, under
"Which calls may switch".

### The loop

The provider's fibres take turns on a `stacks.round` over the caller's
table. When every fibre has taken a turn since anything last started or
ended, the round waits for events: epoll on Linux and kqueue on Darwin
and FreeBSD.

- The earliest deadline any fibre waits for limits the wait.
- When a fibre yielded of its own accord, the round does not wait at
  all.
- With nothing waiting, the wait returns at once.

A call that would wait submits a record on its fibre's own stack and
takes turns until the loop answers it: the descriptor is ready, the
deadline passed, or what it waited on was closed. A completion interface
could answer the same records with the call's result.

The event queue is closed on exec and stays open until the process ends.

### Files, pipes and terminals

The provider's sockets and a child's pipes are non-blocking.

A file the provider did not make is polled first, and read or written
once it is ready. So a regular file is read at once, and a terminal or a
pipe a fibre waits for lets the others run.

The provider never makes such a file non-blocking, since other processes
share its mode. What a write to one that is still blocking does depends
on what it is, which the provider asks at each write:

- A regular file never waits for a reader, and is written whole.
- A pipe is handed at most `PIPE_BUF` bytes at a time: 4096 on Linux and
  512 on Darwin and FreeBSD. A pipe ready to write takes that many
  without waiting (D1045).
- Anything else, a terminal, a socket the program made itself or a
  device, is refused. It can report room for less than a write hands it,
  and the write would then hold the thread, and every fibre on it, until
  the other end reads. `write` and `write_some` fail with `io_failed`
  before the system is asked, nothing is written, and
  `events.last_errno` reads EAGAIN, the errno of a call that would wait
  (D1278).

A program that meets the refusal makes the descriptor non-blocking,
`posix.set_non_blocking(system.descriptor_of(file), true)`, and the
provider then waits for it as it does for its own sockets; or it writes
through `hosted/blocking`, whose writes wait by design. Standard output
and standard error that are a terminal are such descriptors: a program
over `hosted/events` that prints for a person sets them non-blocking, or
prints through a `blocking.host` beside its event provider. Setting a
terminal non-blocking changes the open file its shell shares, so set it
back before the program ends.

Closing a file or a socket, or shutting a socket's side, through the
provider wakes every fibre waiting on it. The woken fibre's call fails
with `io_failed`.

### Sockets, sleeping, children and signals

- A socket's limits from `set_timeouts` bound each wait, and a wait that
  passes its limit fails with `timed_out`. A `connect` has no limit; a
  `connect_within` waits with its limit as the deadline.
  On native sockets, `events.send_until` and `events.receive_until`
  take an absolute instant from the event clock. They ignore socket
  timeouts and keep the same deadline across partial writes and waits.
  A timeout can follow partial output.
- `sleep` waits for its deadline in the loop, never early. No timer or
  descriptor is made for it.
- A child's end is waited for on a pidfd on Linux and with kqueue's
  process filter on Darwin and FreeBSD. The child is then reaped.
- `watch` blocks the signal and reads it through a signalfd on Linux. On
  Darwin and FreeBSD it ignores the signal and reports it through
  kqueue, and SIGCHLD keeps its default there. Every child started
  afterwards gets the signal's default back.
- `stop_watching` reads what arrived, gives each signal its default back
  and wakes every fibre in `next_signal`.

[Executable example](../compiler/tests/fixtures/runtime/events-tcp-exchange/main.ldn)

The program runs a server fibre and a client fibre over one loopback
connection; each waits in `receive` while the other runs, so their lines
interleave.

## hosted/system

What a hosted program needs that does not wait, the same under either
waiting provider.

On the browser target, `system.new()` gives access to the three standard
streams and the calling Worker's error cell. There are no arguments.
The file and directory operations below require a host with a filesystem.

The provider is `host`, made by `new`. The module is written over
`platform/posix`, and on Windows over `platform/windows`, and is imported
as `system`.

`hosted/blocking` and `hosted/events` are each built over it and supply
what waits, the one by blocking the thread and the other by switching
fibres. `host` itself reads and writes no stream, so it is not a `world`.
A program that never reads, writes or sleeps may use it alone.

| Call | What it does |
|---|---|
| `system.new()` | The process's services: a `host` handle that borrows nothing. |
| `system.over(space)` | A handle that keeps its last errno in a `space` the caller declares. |
| `system.last_errno(host)` | The errno number of the last failing call; on Windows its Win32 or Windows Sockets error code. |
| `system.last_signal(host)` | The signal that ended the last child waited for; always zero on Windows. |
| `system.descriptor_of(file)`, `system.file_of(descriptor)` | Convert between a provider's file and a `platform/posix` descriptor. On Windows `system.handle_of(file)` and `system.file_of(handle)` convert between a file and a `platform/windows` handle. |
| `system.preferred_locale(host, store)` | The BCP 47 identifier of the locale the user prefers, from `LC_ALL`, `LC_MESSAGES` or `LANG`, or Windows' user default, for `locale.choose`. |
| `system.socket_of(descriptor)`, `system.is_socket(file)` | A provider's socket from a socket of `platform/posix`'s, and whether a file is one. |
| `system.clear_errno(host)`, `system.record_errno(host, errno)` | Clear the last-error cell, or keep an errno in it, for a provider built over this one. |
| `system.start(host, path, arguments, environment, streams)` | Start a child as `io.spawn` does, for a provider built over this one that supplies `io.programs`. |
| `system.process_of(child)`, `system.ended(host, status)` | The child's `platform/posix` process ID, and the `io.ending` of the status a provider waited for, keeping its signal for `last_signal`. |

`host` supplies `files`, `process`, `environment`, `directories`,
`file_system`, `terminals`, `entropy` and `wall_clock`.

It is no provider of `programs`, because reading a child's pipes and
waiting for the child both wait. A provider built over it supplies
`programs` over its `start`.

### The provider

`new` makes a handle exposing process arguments, lent as OS strings,
and standard streams. They come from the root the hosted entry
establishes through `platform/posix`'s
`_landin_host_initialize_arguments`. A C `main` that drives Landin's
exported functions calls that initializer itself, as "A C `main` that
calls Landin" below describes. On Windows the entry keeps the root
itself, from the vectors it made from the command line and the
environment block, and defines no `_landin_host_initialize_arguments`, so
a program may define its own; a C `main` there calls
`_landin_host_initialize_command_line()` instead.

The handle borrows nothing, since the root and the descriptors belong to
the process. Where it keeps its last errno depends on how it was made:

| Made by | Keeps its last errno in |
|---|---|
| `new` | The last-error cell of whichever thread calls through it, a `link(thread)` binding (D503). |
| `over` | A `space` the caller declares, for a library that keeps its detail apart from the rest of its thread's. |

`last_errno` captures the terminal failing call as provider-specific
detail: the number of the errno `platform/posix` failed with, or on
Windows the Win32 or Windows Sockets error code. It is not a portable
error type.

- A call that succeeds clears it.
- A failure the provider reports itself, without asking the system, sets
  none.

`last_signal` is the number of the signal that ended the child last
waited for, beside `io.ending`'s `signalled`. After a child that exited
it is zero, and on Windows, which ends a process with a code and no
signal, it is always zero.

### A C `main` that calls Landin

A Landin entry point sets up the arguments before its body runs. A program
whose `main` is C's, calling public Landin functions, does it itself, by
calling `_landin_host_initialize_arguments(argc, argv, envp)` from
`platform/posix`:

- Call it before the first `system.new()` or `blocking.new()`, and before
  starting any thread that may make one. Both trap when they run before
  it. The trap is `unreachable` at a line of
  `platform/posix/processes.ldn`, and the line before it on standard
  error names the call: `landin: the host was not initialized: a C main
  calls _landin_host_initialize_arguments(argc, argv, envp) first`
  (D1281).
- Importing `core/io` does not initialize anything. Files, streams and
  the heap work without the call.
- The first call needs a nonnegative `argc` and a non-null `argv`, and
  keeps that exact `argc`, `argv` and `envp` as the process's root. A null
  `envp` is an empty environment.
- A later call with the identical three values is harmless. A negative
  count, a null table, or a call that would replace any of the three,
  traps.
- Nothing is copied: C keeps the tables and every string they name
  readable for as long as anything Landin made from them is used.
- The arguments a program sees begin at `argv[1]`, and there are
  `argc - 1` of them, or none. Looking up a null entry within that count
  traps.

On Windows a C `main` calls `_landin_host_initialize_command_line()` from
`platform/windows` instead. It takes nothing: it reads and splits the
command line and the environment block as the entry does, so the
arguments are the same host strings a Landin `main` sees, not C's `argv`
in the ANSI code page. A call when the root exists changes nothing.
Without it, `system.new()` and `blocking.new()` trap after the same line
on standard error, naming this call.

### Files and directories

- Standard input, output and error are descriptors 0, 1 and 2.
- Open-write creates or truncates regular files.
- A path that names nothing fails with `mem.not_found`, whether a component
  is missing (ENOENT) or one before the last is not a directory
  (ENOTDIR). `same_file` answers false for such an output path.
- A path that names a directory where a file is opened fails with
  `is_a_directory`, keeping EISDIR, from `open_read`, `open_write` and
  `open_file` alike. The system opens a directory to read and fails each
  read of it, so an open to read alone asks what it opened and closes a
  directory again (D1276). The atom's phrase is "is a directory".
- A path that holds a NUL fails with `io_failed` and EINVAL, and one
  longer than the system's PATH_MAX fails with `io_failed` and
  ENAMETOOLONG, as `platform/posix` refuses them.

A directory's buffer must hold at least `io.directory_buffer`, 1024
bytes, so that every entry a hosted system gives fits. With a smaller
buffer, opening the directory fails with `io_failed` before anything is
opened.

On Windows a file is the handle the system gives, and the standard
streams are `GetStdHandle`'s. The same failures come from Win32 codes: a
missing file, path or drive is `mem.not_found`, and denied access, a
sharing or lock violation and write protection are `io.no_access`. A
path, an argument and a variable are host strings in WTF-8, converted to
the system's 16-bit units at each call.

The provider reads a directory through `platform/posix`'s directory
streams and leaves out `.` and `..`. Where the file system does not
record an entry's type, the provider asks for it with a status call
relative to the directory.

`make_directory` gives a new directory 0777, which the process umask
filters. The provider does not retry it when interrupted, because a
directory made before the interruption would then report
`already_exists`.

### The environment and starting programs

The environment is the one the process's entry was given. The provider
reads it where the entry left it, and never copies or changes it.

`start` runs over `platform/posix`'s `spawn`:

- A discarded stream is the system's `/dev/null`.
- A piped stream is a pipe whose child end is closed in the parent once
  the child has it.
- A child receives only its three streams, since every descriptor the
  provider makes is closed on exec and the spawn closes any other.
- A child starts with no signal blocked.
- An interrupted spawn is made again.

The pipes `start` answers are files of this provider. The provider built
over it reads, writes and closes them as its own:

| Provider | How it handles the child's pipes |
|---|---|
| `hosted/blocking` | `read_child` polls both pipes when both are open, and reads the output first when both have something. `wait` closes the child's pipes before it waits, so a child still writing to one meets a closed pipe rather than a parent that never reads. An interrupted poll, read or wait is made again. |
| `hosted/events` | Sets the parent's ends non-blocking and waits on them, and on the child's end, in its loop. |

On Windows `start` calls `CreateProcessW`:

- The path is the program itself, never searched for and given no
  extension.
- A discarded stream is the `NUL` device.
- A piped stream is a named pipe whose parent end is overlapped.
- A child inherits exactly its three streams, which an attribute list
  names, and no other handle.
- A child's exit code is its whole 32 bits as `exited`.

### The rest of the file system and terminals

`file_system` and `terminals` run over `platform/posix`:

| Call | On the hosted provider |
|---|---|
| `open_file` | Creates a file 0666, which the process umask filters. Refuses options no open can have with `io_failed`, keeping EINVAL, before it asks the system. A taken name `exclusive` meets is `already_exists`. |
| `rename` | `renameat`: ENOENT is `mem.not_found` and the rest `io_failed` with the errno kept. Not retried when interrupted. |
| `read_only` status | A file is read-only when no permission bit lets anyone write it. |
| `set_read_only` | Clears every write bit, or sets the owner's again, reading the bits and setting them in two calls. |
| `synchronize` | `fsync`, or `fdatasync` for the data alone; on Darwin both request `F_FULLFSYNC`, with `fsync` only for unsupported requests. |
| `make_temporary` | Created exclusively with 0600; when every try finds its name taken, the last errno is EEXIST. |
| `window_size` | Of anything but a terminal is `not_a_terminal`, keeping ENOTTY. |

`descriptor_of` gives the `platform/posix` descriptor a file of this
provider is. Use it for a call the portable concepts do not make: a
permission bit, a lock or a terminal's raw mode. `file_of` gives the file
a descriptor is.

### The wall clock and entropy

| Call | On the hosted provider |
|---|---|
| `wall_now` | `platform/posix`'s realtime clock. |
| `fill_random` | `platform/posix`'s `random_bytes` until the buffer is full, asked again after an interruption: `getrandom` on Linux, which waits at boot until the kernel's pool is ready, and `arc4random_buf` on Darwin and FreeBSD. |

No hosted system fails to read its clock, so a clock the system cannot
read ends the program.

[Executable example](../compiler/tests/fixtures/runtime/hosted-system-alone/main.ldn)

The program uses `hosted/system` alone: it counts its arguments, finds a
variable of its environment, makes and removes a directory, and asks for
random bytes and the time, answering with its exit status since it has
nothing to write with.

## hosted/app

Use `code = app.run(work, "program-name")` in a hosted `main` when the work
needs the blocking host and the process heap. Declare `work` with a
`blocking.host` parameter, a `heap.heap` parameter and `-> none !` followed
by its failure set. `app.run` deduces the set, calls `work` once and returns
the exit status. Success gives 0. A failure gives 1 and the runner attempts to
write a line such as `program-name: not found` on standard error. Cleanup
belongs to the callback, which can use `defer` as usual.

[Exact numbers](../examples.md#exact-numbers) uses the runner. Choose an
explicit entry if the program needs different providers, custom exit
statuses or a different way to report failure.

[Executable example](../compiler/tests/fixtures/runtime/example-exact-numbers/main.ldn)

## hosted/python

Send one table per message. In Python, put [the adapter](../hosted/python)
on the import path and call `landin_columns.encode("qd", [[7, None],
[None, 1.25]])`. The two columns have two rows each. The first holds
signed 64-bit integers and the second holds binary64 numbers. Use
`landin_columns.decode("qd", reply)` to read the same schema back.

In Landin, wrap mutable [dataframe](../numeric/dataframe) cell slices with
`python.integers` and `python.reals` in that order. Pass the resulting
columns to `python.decode(input, columns)`. It checks the entire message
before filling the slices and returns the row count. To send those rows
back, `python.encode(columns, rows, output)` returns the number of bytes
to write. Keep the slices and wire buffer disjoint. Both calls borrow
caller storage and allocate nothing.

The wire header is Python `struct` format `<4sQQ` with magic `LDC1`,
column count (at least one) and row count. One ASCII byte per column
follows, `q` or `d`. Each column then has one presence byte per row
(0 for null, 1 for present), followed by one little-endian eight-byte
value per row. Writers zero null slots and readers ignore their values.
A truncated message raises `EOFError` or fails with `python.truncated`.
Schema mismatches, bad presence bytes and extra bytes give `ValueError`
or `python.malformed`. A short Landin destination gives
`python.short_buffer`.

[Executable example](../compiler/tests/fixtures/runtime/python-columns/main.ldn)

The pipe example reads to EOF, stages up to 65,536 bytes in each
direction and writes only after successful conversion. Discard stdout
on a nonzero exit, since a write can fail partway through. Run the
[Python test](../compiler/tests/python_columns.py) from the checkout
with `python3 compiler/tests/python_columns.py refine` and a built
compiler on PATH.

## hosted/lineedit

Keep a zeroed `lineedit.history` across calls. On POSIX, read a command with
`row := try lineedit.read(posix.standard_input, posix.standard_output, "> ", past, true, lineedit.no_completion)`.
On Windows pass the standard input and output handles. With console input
and redirected output, Windows keeps the console's current input mode and
reads plain lines without prompting. Stop on `row.eof`.
Otherwise `row.bytes[0..<row.length]` holds up to 4096 bytes without the
line terminator. An empty line is a valid result.

On a terminal the prompt and edits must be UTF-8 without control characters.
Left, Right, Backspace and Delete move or remove one extended grapheme
cluster. Home and End go to either end. Alt-B and Alt-F (also Ctrl-Left and
Ctrl-Right) move by space-separated words. Escape starts a key sequence.
The editor waits up to 75 ms for each subsequent byte and ignores an
incomplete sequence on timeout. The editor scrolls horizontally,
checking the width on each redraw. It counts wide and fullwidth characters
and emoji presentation as two cells, ambiguous characters as one. A terminal
with different width conventions may place the cursor differently.

Up recalls older lines and Down returns to newer ones and finally the draft.
Type part of a line and press Ctrl-R to search backwards. Press it again for
the preceding match. History holds the last sixteen nonempty lines. Pass
`false` for one prompt to disable both recall and recording. The input is
still visible. For Tab completion, supply a function that receives the bytes
before the cursor and writes a suffix into the available room. Return the
number of bytes to insert, or zero to leave the line unchanged.

Enter accepts the line. Ctrl-C fails with `interrupted`. Ctrl-D deletes the
next cluster or returns EOF on an empty line. The editor restores terminal
settings before returning, including on failure. As with other raw terminal
users, a process killed by a signal cannot perform this cleanup.

Redirected input reads bytes through LF, CRLF or the end of the stream.
The final unterminated line is returned before EOF. No prompt, control
sequences, completion or history are involved. A line that exceeds the
buffer fails with `full` after reading the first excess byte. If that byte
is CR, the reader takes one more byte to check for CRLF.

[Executable example](../compiler/tests/fixtures/runtime/lineedit/main.ldn)

## hosted/heap

An explicit allocator over the host runtime heap.

`new` returns a `heap`: a handle that borrows nothing, because the heap
belongs to the process. Allocations remain manual obligations. Nothing
installs an ambient allocator, and containers still receive the provider
explicitly.

The provider is written once for every hosted system. It keeps eight size
classes, of 32 to 4096 bytes, over chunks it maps through
`platform/posix`, or on Windows through `platform/windows`'s
`VirtualAlloc`:

- A freed slot goes back on its class's list and is the next one handed
  out. A class's chunks are never unmapped.
- A larger request gets pages of its own, rounded to the system's page:
  from the pages the heap kept when an earlier block was freed, or else a
  new mapping.
- A freed block's pages are kept for reuse, at most eight runs of pages
  and together at most 32 MiB. Once either bound is passed, the oldest
  runs are unmapped, and a block larger than 32 MiB is unmapped when it
  is freed.

On Linux, macOS and FreeBSD a kept run splits and joins: a block takes
the first pages of the smallest run that holds it, and runs side by side
join into one. Windows keeps whole mappings, and a block takes one that
holds it with at most twice its pages.

### Resizing and alignment

A resize takes the first of these that applies:

- The block grows or shrinks in place while its slot or mapping holds it.
  Pages a mapping gives up when it shrinks are kept like a freed block's.
- A mapping grows in place into kept pages that start where it ends,
  except on Windows.
- A mapping grows in place where the pages after it are free.
- On Linux, `mremap` moves a mapping's pages.
- Anything else is copied.

On Windows a mapping reserves whole 64 KiB units of address space and
commits the pages it holds. It grows in place into the rest of its
reservation, and past that it is copied, since Windows moves no pages.

The heap honours every `usize` alignment: it over-allocates and keeps a
header before the block.

### Threads, refusals and measurement

Threads share the heap:

- Once the program has started a thread, the size classes are behind one
  lock of `hosted/thread/lock`. A program that has started none never
  takes it.
- A mapping of its own is made and unmapped without the lock. The heap
  takes the lock only to count the mapping's bytes and to keep or take
  kept pages.
- A C thread calling in under `--link=libc` is none of the program's, and
  two of them may not use the heap at once.

When the heap refuses a request, it refuses before any state changes.

A program measures its own memory with four calls on the handle:

| Call | What it gives |
|---|---|
| `heap.in_use(memory)` | The bytes the heap holds for blocks not yet freed. Each block counts as its size class, or as the pages of its own mapping, so the total is at least what was asked for. |
| `heap.peak_in_use(memory)` | The most `in_use` has been since the program started. |
| `heap.kept(memory)` | The bytes the heap has mapped that hold no block: its size classes' free slots and the freed pages it keeps for reuse. With `in_use`, it is everything the heap has mapped. |
| `heap.peak_resident(memory)` | The process's peak resident size in bytes as the system counts it, which is every page it touched. This is `getrusage`'s maximum resident set, or Windows' peak working set. It is zero when the system does not say. FreeBSD reads it at its statistics clock, so a program that ends within a few milliseconds may not be seen at its largest. |

To test that repeated work keeps nothing, read `in_use` before and after
the work, [as this program does](../compiler/tests/fixtures/runtime/heap-in-use/main.ldn).
[Another program](../compiler/tests/fixtures/runtime/hosted-heap-kept/main.ldn)
reads `kept` to show the bounds on what the heap keeps.
Blocks a C library allocated are not in the heap's counts.

[Executable example](../compiler/tests/fixtures/runtime/hosted-heap-provider/main.ldn)

## hosted/http

HTTP/1.1 messages over a connection the program already holds: a client
sends requests and reads responses, and a server reads requests and
sends responses. HTTP never opens or closes a socket itself. A client
connects with `net.connect`, a server takes a connection from
`net.accept`, and either can use `hosted/blocking` or `hosted/events`.
For TLS, use `hosted/https` for HTTP/1.1 or `hosted/http2` for HTTP/2.

### One request and one response

A client sends one request and a server answers it, both ends in one
thread over a loopback connection:

```landin
    mut head: [512]u8 = zeroed
    mut body: [64]u8 = zeroed

    -- The client sends a request; GET has no body.
    mut client_out: http.stream = zeroed
    try http.send(client_out, host, client, false, false,
                  "GET /hello HTTP/1.1\r\nHost: localhost\r\n\r\n", "")

    -- The server reads it and answers.
    mut server_in: http.stream = zeroed
    request := try http.receive(server_in, host, server, false, false, head, body)
    target := head[request.method_end + 1..<request.target_end]
    fail io.io_failed when not text.equal_bytes(target, "/hello")
    mut server_out: http.stream = zeroed
    try http.send(server_out, host, server, true, false,
                  "HTTP/1.1 200 OK\r\nContent-Length: 5\r\n\r\n", "hello")

    -- The client reads the response: its request was no HEAD.
    mut client_in: http.stream = zeroed
    response := try http.receive(client_in, host, client, true, false, head, body)
    fail io.io_failed when response.status <> 200
    fail io.io_failed when not text.equal_bytes(body[0..<response.size], "hello")
```

- The first flag of `send` and `receive` says which kind of message it
  is: a response (`true`) or a request (`false`). A server reads with both
  flags false.
- For a response, the second flag must say whether its request was HEAD.
  Keep that fact for each request, in pipeline order.
- In a request that `receive` read, the method is
  `head[0..<request.method_end]` and the origin-form target is
  `head[request.method_end + 1..<request.target_end]`.
- Give `send` a complete head, including the empty line, and the decoded
  body apart from it.

`receive` answers an `http.message`:

| Field | Holds |
|---|---|
| `head_size`, `size` | The sizes of the complete head, empty line included, and of the decoded body. |
| `method_end`, `target_end` | Where a request's method and target end in the head; the method starts at zero. |
| `status` | A response's status code. |
| `chunked`, `has_length` | Whether the head carried `Transfer-Encoding: chunked`, or a Content-Length. A response to HEAD keeps them though no body is read. |
| `closing` | Whether the message ends the connection. |
| `head_only` | Whether the message is a response that cannot carry a body: to a HEAD request, or with status 1xx, 204 or 304. Its `size` is zero whatever its head advertised. A request without a body has `head_only` false and `size` zero. |

### Dispatch and multipart uploads

Pass the method and request target from the head to
`http.dispatch(routes, method, target)`. It returns the index of the
matching `http.route`, or `lenof routes` if none matches. Two matches
for this request give `http.invalid`, in either order. Methods and path
segments compare byte for byte. The query takes no part in dispatch.
A whole `*` segment matches one nonempty segment. For example, `/a/*`
matches `/a/b%2Fc` and misses `/a/b/c`. Split before decoding parameters
and keep decoded bytes separate from path syntax. A wildcard also
matches `.`, `..` and `%2e%2e`. Before using a captured segment as a
file name, reject dot segments and path separators after decoding.

For an upload, read just the request head with
`m := try http.begin_upload(s, host, fd, head, u)`, with a fresh
`http.upload` for `u`. Dispatch using `head[0..<m.method_end]` and
`head[m.method_end + 1..<m.target_end]`. Check Content-Type and extract
its unquoted boundary before reusing the head buffer. The caller owns
that parsing and the policy for part headers and file names.

1. Call `n := try http.part_head(u, host, s, fd, boundary, fields)`.
   Inspect `fields[0..<n]`, including the final blank line. Choose a
   writer and file for this part.
2. Call `last := try http.copy_part(u, host, writer, s, fd, file, limit)`.
   The limit counts payload bytes for this part. Repeat from step one
   with the same boundary until `last` is true.

The reader accepts Content-Length and chunked framing. Each part uses
CRLF lines and the final delimiter ends in `--` and CRLF. Omit preamble,
epilogue and delimiter padding. The boundary has 1 to 70 bytes.
The caller's buffer bounds part headers. Bound the number of parts and
the total bytes in the application. The stream stays retired until the
last part and the end of the HTTP body agree. A writer failure, malformed
body or limit breach can leave partial output. Discard it and close the
connection without draining the rest. On success check `s.retired`
before reading another request.

[Executable upload example](../compiler/tests/fixtures/runtime/http-upload/main.ldn)

### Who owns what

| What | Who owns it | What to do with it |
|---|---|---|
| The connection | The caller. HTTP never opens or closes it. | On any failure close the connection and discard both streams. When either stream is `retired` after a success, finish the current exchange and close. Set transport time limits for untrusted peers. |
| An `http.stream` | The caller: one zeroed stream per direction, kept for the life of each connection. | Read and write in order, with only one operation per direction at a time. The reader retains bytes of later messages in its stream. |
| The `head` and `body` that `receive` fills | The caller, as separate buffers. | Only the first `head_size` and `size` bytes belong to this message. The head includes the empty line. The body has no chunk framing. |
| The head and body given to `send` | The caller. | Construct the head from trusted fields only: validation cannot tell an injected, well-formed field from one the caller intended. |

### When a stream retires

Every failure of `send` or `receive` retires its stream, and so does a
message that ends the connection. Any later call on a retired stream
fails `http.invalid` and reads or writes nothing.

| What happens | The call | The stream | What the caller does |
|---|---|---|---|
| An otherwise valid informational response, 1xx other than 101, with no Content-Length, Transfer-Encoding or `Connection: close` | succeeds | stays open | The sender sends again, and the receiver reads again, for the same request until its final response. |
| An informational response with `Connection: close` | `send` and `receive` both fail `http.invalid`; the writer emits none of that head, and the reader treats the exchange as incomplete even if it has buffered another response | retires | Closes without retrying. |
| A valid request or final response with `Connection: close` | succeeds | retires | Finishes the exchange and closes. |
| A response that permits a body and has neither Content-Length nor chunked framing | succeeds; the body ends at the end of input | retires | Closes. |
| The end of input inside a message | fails `http.invalid` | retires | Closes. |
| The end of input while waiting for the next request | fails `http.invalid` | retires | Closes. |
| A body or head over the caller's buffer, or a line over its limit | fails `http.too_large` | retires | Closes. |
| Unsupported or malformed input | fails `http.invalid` | retires | Closes. |
| A head `send` refuses: malformed, a body that does not match its framing, or a head or line over its limit | fails `http.invalid`, or `http.too_large` for a limit, and sends nothing | retires | Closes. |
| A transport failure, including a writer reporting zero progress on nonempty input | fails `io.io_failed`; a write may already have sent part of the message | retires | Closes. |

### Pipelining

Both clients of the executable example pipeline two requests before
reading the responses. The blue connection stays open for a third
exchange.

```landin
    if state.second then
        try http.send(tx, host, fd, false, false,
                      "POST /blue HTTP/1.1\r\nHost: localhost\r\nTransfer-Encoding: chunked\r\n\r\n", "blue")
        try http.send(tx, host, fd, false, false, "GET /more HTTP/1.1\r\nHost: localhost\r\n\r\n", "")
    else
        try http.send(tx, host, fd, false, false,
                      "POST /red HTTP/1.1\r\nHost: localhost\r\nTransfer-Encoding: chunked\r\n\r\n", "red")
        try http.send(tx, host, fd, false, false,
                      "GET /last HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n", "")
    end if
    a := try http.receive(rx, host, fd, true, false, head, data)
```

### Framing, limits and what is refused

- Use Content-Length or Transfer-Encoding chunked for nonempty requests.
  For chunked messages the writer adds the chunk sizes and the
  terminator.
- The head limit is 32768 bytes, each line at most 8192 before CRLF,
  and a chunk size line at most 128 including CRLF. Buffer and line
  limits give `http.too_large`. Chunk extensions are checked and ignored.
- Only HTTP/1.1 is accepted. HTTP/1.0 requests and responses are refused.
- The interface accepts origin-form requests with one Host (up to 1024
  bytes), just chunked as a transfer coding, and only close or keep-alive
  as a Connection value.
- It refuses absolute-form targets, `OPTIONS *`, leading blank lines,
  Connection lists, duplicate lengths, mixed framing, bare line endings,
  folded fields, trailers, Expect, upgrades and CONNECT, each with
  `http.invalid`.

[Executable example](../compiler/tests/fixtures/runtime/http-events/main.ldn)

Two clients and two servers run as fibres. A blocking exchange then sends
the one request and response shown first, and a separate blocking exchange
checks that the server refuses a request with both Content-Length and
chunked Transfer-Encoding, and that its stream, retired by that refusal,
refuses the request queued behind it.

### WebSockets and server-sent events

For a streaming endpoint use `r := try http.subscribe(rx, host, fd, head)`
in place of `receive`. It reads a bodyless HTTP/1.1 GET and retires the
HTTP reader. Connection accepts keep-alive and Upgrade tokens, plus
close for event streams. The parser ignores up to 16 empty elements
across the Connection fields. A WebSocket request needs a Connection
Upgrade token, a single `Upgrade: websocket` field, version 13 and one
key encoding 16 bytes. For `http.unsupported_version`, answer with
HTTP 426 and `Sec-WebSocket-Version: 13` before closing.
Before accepting a request, check the target
`head[4..<r.target_end]`, Host and Origin against the application's
policy. The pairs `host_first`, `host_past` and `origin_first`,
`origin_past` delimit those fields in the same head. Missing fields
have zero offsets. Close the connection on failure.

If `r.websocket`, call `http.upgrade(host, fd, r, head)` with that
unchanged head. The server selects no extensions or subprotocol.
Keep `rx` for bytes already read, one zeroed `http.websocket_input`
called `state` and the same message buffer `room`. Each
`(op, size) := try http.read_socket(rx, host, fd, state, room)`
returns one of the following.

| Opcode | Payload | Action |
|---|---|---|
| 1 or 2 | `room[0..<size]` | Consume a complete UTF-8 text or binary message. |
| 9 | `state.control[0..<size]` | Send a pong with the same bytes, then continue reading. |
| 10 | `state.control[0..<size]` | Match a pong to an outstanding ping. |
| 8 | `state.control[0..<size]` | If a reply is due, echo close except for client-only status 1010, which takes an empty close reply. Then close the connection. |

Use `http.send_frame(host, fd, op, final, data)` for unmasked server
frames. To fragment a message, start with 1 or 2 and use 0 for each
continuation. Set `final` on the last fragment and on every control
frame. The sender must keep the sequence legal and fragmented text
valid across boundaries. The receiver checks client masking, lengths,
fragment order, control payloads and complete text within the caller's
buffer. Set transport deadlines to bound waiting for a peer.

For an event stream require `not r.websocket`. Look up
`head[r.id_first..<r.id_past]` in the application's event history and
resume after that Last-Event-ID. Call `http.start_events(host, fd)`
once. Give each reader a zeroed `http.event_queue`. The producer calls
`http.enqueue(q, id, data)` without doing I/O. Use UTF-8 with LF between
data lines and no CR. IDs exclude control bytes and leading or trailing
spaces. An empty ID resets the browser's cursor. If the encoded event
would exceed the 4096-byte queue, `http.too_large` leaves pending events
intact. Disconnect that reader or drain and retry.

Give each reader one writer fibre. Its call to
`http.flush_events(addr q, host, fd)` copies the pending data into
4096 bytes of local storage and empties the queue before the first
write. Other fibres on the same thread can enqueue while the writer
waits. Their events stay queued for the next flush. Keep the queue alive
through the call and discard it and the connection on write failure.
The queue provides no synchronization between threads. Closing the
response lets EventSource reconnect.

Run the [browser peer](../compiler/tests/http/browser.ldn) on loopback
with Firefox to exercise both protocols.

```sh
refine compile --library=. compiler/tests/http/browser.ldn -o ./landin-http
python3 compiler/tests/http/browser.py ./landin-http firefox
```

## hosted/https

Use one zeroed `https.connection` per connected socket. Put the socket
in both handle fields of a `tls.transport` and use the same provider
and handles throughout. Arrange to call `https.wipe` and close the
socket on every exit. Never copy a live connection.

Both roles need 64 fresh cryptographically random bytes for each handshake.
They require the `http/1.1` application protocol and use the certificate
profile and stack requirements of `core/tls`.

- Call `https.connect` with the DER trust anchor, current Unix time in
  seconds and the intended origin, such as `example.org:8443`. The client
  checks the DNS syntax before sending its first handshake bytes and
  verifies the name without the port. Every request must use that
  exact origin in Host, including the port if supplied. A mismatch fails
  before the first byte of the request goes out.
- Call `https.accept` with the leaf-first DER certificate chain and its
  Ed25519 seed. The server application decides which hosts it serves.

Exchange one request at a time with `https.send` and `https.receive`,
using the same heads and body buffers as `hosted/http`. Read again after
each informational reply. The connection remembers HEAD requests and
keeps bytes read ahead for the next request or after an informational
reply. After the final response, `https.reusable` says whether another
exchange can start. If HTTP or TLS has already buffered bytes past a
final response, the client returns that response and refuses reuse. Send the closing alert with
`https.close` when finished. On any failure discard the connection.
A close-delimited response needs the peer's TLS closing alert to finish.
Transport EOF alone gives `tls.truncated`.

The [duplex example](../compiler/tests/https/peer.ldn) uses both hosted
providers. Run it on a Unix host with OpenSSL 3 and GnuTLS installed.

```sh
refine compile --library=. compiler/tests/https/peer.ldn -o ./landin-https
python3 compiler/tests/https/peers.py ./landin-https
```

[Executable example](../compiler/tests/fixtures/runtime/https-events/main.ldn)

Two fibres exchange an informational response, a chunked body and a
close-delimited body over one loopback connection. The fixed entropy
and test certificate are for this fixture alone.

## hosted/http2

Use one zeroed `http2.connection` per socket. Give `connect` the DNS name
for HTTPS on port 443, or give `accept` the server chain and seed. Both
use the same transport and fresh entropy as `hosted/https` and
require TLS 1.3 to negotiate `h2`. Defer `wipe` and socket closure even if
the handshake fails. One caller drives both directions.

Bound each burst of writes and keep reading. HTTP/2 credit limits
DATA bytes. It says nothing about free space in the socket. TLS writes
whole records synchronously, including the control replies that
`receive` sends. The event provider suspends a blocked writer but cannot
read that connection for it. If both peers fill their transports while
writing, neither can reach its next read, even with credit left.

Use this interface where you can arrange who reads next. For example,
let the client send a small request and start reading before the server
sends a large response.
Limit outstanding writes to what the transport can absorb, allowing for
TLS framing and control replies, and return to `receive` between bursts.
Even one 16 KiB frame can block on a smaller transport. If you cannot
guarantee room or a reading peer, use a transport with independent,
bounded read and write buffering and a deadline. Never drive the same
connection concurrently from two fibres.

1. Call `receive` for the peer's SETTINGS. It sends the acknowledgement.
   When `available` is true the client can start a request on a new odd
   stream number greater than every previous one.
2. Build a zeroed `fields` with `add`. Put `:method`, `:scheme` (`https`),
   `:authority` (the exact DNS name) and `:path` before regular lowercase
   names. Start the path with `/` and use complete percent escapes in
   both path and query. OPTIONS also accepts `*`. The library checks
   DNS syntax and refuses explicit ports. The server application decides
   which names it serves and replies on the same stream with `:status`.
   Send the list with `headers`. Set the last argument to true to end
   that direction.
   For a body, call `write` with the unsent suffix. A short count leaves
   the end flag pending. When blocked, serve another stream or call
   `receive` for more credit.
3. Dispatch each returned event by `kind` and stream `id`. HEADERS (1)
   replaces the field list. For each of its first `count` entries, the
   name spans `first..<split` and the value `split..<last` in `bytes`.
   DATA (0) writes `size` bytes to your buffer. Supply 16,384 bytes.
   Both events report `finished` on END_STREAM. Return consumed bytes
   with `release` while the stream remains open. Connection credit is
   returned immediately, so withholding one stream's credit leaves
   credit for the others. Copy any bytes you need before reusing the
   buffers.
4. RST_STREAM (3) retires one stream. Drop pending writes and releases
   for that ID before continuing. GOAWAY (7) stops new requests and
   reports the last accepted ID. Clients must also stop using higher IDs.
   Both events carry `error`. The library handles
   SETTINGS, PING and WINDOW_UPDATE itself. Ignore unknown frame types.
   Call `close` after the exchanges finish. Discard the connection on
   any failure, including malformed messages.

The connection holds eight stream slots, one 16 KiB frame, one 16 KiB
compressed header block and a 4 KiB HPACK dynamic table. A field list
holds 128 entries and 16 KiB of decoded names and values. The decoder
accepts indexed and Huffman-coded fields. The encoder uses never-indexed
literals. There is no push, CONNECT, Host field or cleartext mode.

Run the [duplex peer](../compiler/tests/http2/peer.ldn) on Unix with
OpenSSL 3 and Python's `h2` package. This manual check runs both roles
against hyper-h2 and finishes a second exchange while the first has
exhausted its window.

```sh
refine test --library=. hosted/http2
refine compile --library=. compiler/tests/http2/peer.ldn -o ./landin-http2
python3 compiler/tests/http2/peers.py ./landin-http2
```

[Executable example](../compiler/tests/fixtures/runtime/http2-events/main.ldn)

Two fibres use the event provider over loopback. The server answers the
second request first and sends GOAWAY after answering both.

## hosted/rpc

Use a fresh HTTP/2 connection for each unary call. A
method has a path, a request type and a response type. Supply a pair
of Protocol Buffers codecs for each type. Each codec
writes into caller storage or reads one complete message. The wire
format is a POST on stream 1 with one raw protobuf body in each
direction, content type `application/protobuf` and status 200 on success.
There is no gRPC envelope or trailer. Messages fit in 16 KiB each.
A send that would need more peer credit fails with `http2.limit`.

1. Start with `rpc.empty()`. Install up to 16 addresses with
   `rpc.replace`, or call `rpc.refresh` with a network provider, DNS
   name and port. The provider resolves the name into at most 16 slots.
   Refresh explicitly. Failure leaves the previous list in place.
   Each replacement restarts round-robin selection at the first entry.
   An empty list makes `rpc.pick` fail with `net.unknown_name`.
2. Pick once, connect to that address and authenticate the service name
   with `http2.connect`. Keep the same authority across address changes.
   Discovery, TCP setup and the TLS handshake precede the call. Budget
   them separately. Leave the initial SETTINGS for the RPC routines.
3. On the client, use `rpc.arm` with the event provider, connected socket
   and absolute monotonic deadline. Give `rpc.call` the token's address.
   Each socket operation uses that deadline directly, including every
   wait after a partial write. The client checks the clock again before
   returning. Another fibre on the
   same loop can call `rpc.cancel` on the live token to shut down the
   socket. Only use the output on success.
4. On the server, call `rpc.serve` after `http2.accept`. It checks the
   authority and path, decodes the request, calls the handler once and
   sends the response. It waits for the client's GOAWAY so the client
   can return flow-control credit before the socket closes. Use a
   bounded transport for untrusted peers. Both roles must wipe the
   connection and close the socket on every exit.

A server may send a graceful GOAWAY before answering. The client keeps
reading if the last stream ID includes stream 1. Both roles reject a
GOAWAY reporting an error.

An expired or cancelled call may already have changed server state.
Deadlines and cancellation stop the client locally. They cannot interrupt
a running handler. The library never retries, even after discovery changes.

[Executable example](../compiler/tests/fixtures/runtime/rpc-services/main.ldn)

Two loopback servers keep independent counters. After one leaves the
list, the client times out on one increment and cancels another. The
next receipt includes each increment exactly once.

## hosted/telemetry

Pass a trace context with each call. To start a trace, supply
`telemetry.extract` with a version 00 W3C traceparent containing fresh
nonzero trace and span IDs in lowercase hex. The caller chooses the IDs
and flags. Forward the 55 bytes in `context.header` as the traceparent.
At the receiver, validate those bytes with `telemetry.extract`, then
call `telemetry.child` with that result and a fresh 16-digit span ID.
The child keeps the trace ID and flags and records the caller's span
ID as its parent. Decide which spans to record in the application.
`telemetry.emit` adds `trace_id` and `span_id` to a message sent through
a `core/log` handler.

Start each producer with a zeroed `telemetry.exporter`. Submit a
completed `span`, a monotonic `counter` increment through 2⁶³ − 1 or a
`histogram` of bucket counts. Use positive Unix nanoseconds for the
start and end. Metrics describe deltas over nonempty, nonoverlapping
intervals. Give the histogram up to 16 strictly increasing unsigned
32-bit upper bounds, inclusive, and one count per bucket including the
last open-ended bucket. Counts must sum without overflowing `u64`.

Names are nonempty and take up to 96 UTF-8 bytes. Metric names start
with an ASCII letter and continue with ASCII letters, digits or
`_.-/`. Each record takes up to eight distinct labels with keys of
1–32 bytes and values of up to 96 bytes, both UTF-8. Choose a bounded
set of label values to limit the number of series at the collector.

The exporter copies one record into 8192 bytes and keeps no series
table. While it waits, further submissions fail with `busy` and leave
the first record intact. On connection failure, keep it or call
`telemetry.discard`. For a connected collector socket `fd`, call
`telemetry.flush(q, host, fd, fd, "localhost:4318")` with the actual
authority. Use a dedicated stream with a suitable timeout and close
it after the call. The synchronous POST sends OTLP JSON to
`/v1/traces` or `/v1/metrics`. An HTTP 200 response must acknowledge
the record within a 2048-byte head and 1024-byte JSON body.
A failed flush clears the slot because the collector may already
have received the record. The saturating `dropped` count includes
invalid submissions, overflow of the slot, explicit discards and
unconfirmed deliveries.

[Executable example](../compiler/tests/fixtures/runtime/telemetry/main.ldn)

The parent passes its header to a child process and checks the
returned log and span against the caller's IDs. The default run uses
memory streams. To see the same trace and both metrics, enable an
OpenTelemetry Collector's OTLP HTTP receiver on loopback port 4318
with trace and metric pipelines and run the compiled example with
the argument `collector`. Success exits with 42.

## hosted/disk

Use a regular file for `core/io/kv`. Create it with
`io.creating`, extend it with `io.truncate(host, opened, 28672)` and
pass `(host: host, opened: opened)` as a `disk.device`. For an existing
store use `io.updating` and keep its contents. Close the file yourself.

Keep the file exclusively open without append. The adapter uses positional
I/O and `io.synchronize` with `io.data_and_status`. Recovery assumes a
durable file name and a system that honours the block and flush contract.
Provision the file and its directory entry before relying on commits.
On macOS, use a volume that supports `F_FULLFSYNC` for power-loss
durability. The system adapter can fall back to `fsync` on unsupported
volumes, which may leave writes in the device cache. An I/O error from
either call reaches the store as `kv.device_error`.

[Executable example](../compiler/tests/fixtures/runtime/kv-recovery/main.ldn)

## hosted/sql

Write a routine with a parameter `provider: type is sql.driver` and
pass it a live connection `db: provider`. Use `sql.execute(db, source)`
for a command without parameters or rows. A command that returns a row
can already have changed the database when `execute` reports `invalid`.

For a query, call `provider.prepare(db, source)` and immediately arrange
`defer provider.finish(db, s) else none`. Keep one mutable statement and use it
only with that connection. Bind positions starting at one before the first
step. Rebinding replaces the old value. The driver copies the bytes, so
the input may change as soon as the call returns. Unbound positions and
`sql.missing` both mean NULL.

While `provider.step(db, s)` returns true, read columns starting at zero.
Only the current row is available. If a column needs more space, retry
with a larger buffer before stepping again. The copy belongs to the caller.
After false or a step error, finish the statement. Prepare again to repeat.

For writes, step until false and check `try provider.finish(db, s)` before
reporting success. The deferred call only protects early exits. A write
with `RETURNING` can yield a row and still fail to commit. If you stop
at that row, check `finish` explicitly to catch the error. Finishing on
the owning connection releases the statement even on failure. Repeating
the call is harmless. Another connection reports `sql.invalid` and leaves
the statement for its owner to finish.

Serialize calls on a connection. Use `provider.transact(db, sql.start)`,
then commit or roll back after finishing the statements. A failed commit
may leave the transaction open. Check `provider.active(db)` before retrying
or rolling back.

[Executable example](../compiler/tests/fixtures/end-to-end/sqlite-inventory/main.ldn)

The inventory client binds six values and reads them back after rollback.

## hosted/couchdb

Use a network provider such as `blocking.new()` and a `couchdb.database`
with the peer address, HTTP Host value (`authority`), database name and
Authorization value (empty to omit it). Use a trusted connection such as
loopback to a local proxy. Each call opens a fresh plain HTTP connection,
so anyone on the link can read credentials and documents.

Call `couchdb.create(host, db, id, body, room)` with a document ID and a
JSON object of user fields. Leave out top-level names starting with an
underscore. Pass raw names and IDs, as the client quotes each path segment.
Use ordinary databases and documents, excluding names starting with an
underscore and the path segments `.` and `..`.

After `r := try couchdb.lookup(host, db, id, room)`, read the JSON document
in `room[0..<r.size]`. Pass `r.token[0..<r.length]` as `rev` to
`couchdb.update(host, db, id, rev, body, room)` for a full replacement or
`couchdb.delete(host, db, id, rev, room)` to delete it. Successful writes
also return the new revision. On `couchdb.conflict`, read the latest
document and decide how to reconcile the changes. A 404 gives
`couchdb.missing`, a failed connection gives `couchdb.unavailable`, and
other HTTP errors give `couchdb.rejected`. A failure after sending a
write can leave its outcome unknown.

For a Mango query, call `couchdb.find(host, db, selector, limit, "", room)`
with a JSON selector object and a positive page size. Read the `docs` array
from the response. While `r.count` equals the limit, repeat the same query
with `r.token[0..<r.length]` as the bookmark. The token survives reuse of
`room`. Tokens and decoded keys have 4096 bytes of space each. The client reserves 16 KiB
each for the HTTP head and Mango request body, including framing.

Run `./compiler/tests/couchdb.sh` after `./scripts/dev-build.sh` in the
Linux x86-64 development shell to test the client
against the CouchDB package pinned by the flake.

[Executable example](../compiler/tests/fixtures/end-to-end/couchdb/main.ldn)

## hosted/mongodb

Link with `--link=libc -L DIR` where DIR contains libmongoc-1.0 and
libbson-1.0. Only programs importing the package need those libraries.
Call `mongodb.initialize()` once before using the driver and
`mongodb.cleanup()` once after closing all clients.

Start with a zeroed `mongodb.connection` named `db`. Call
`mongodb.open(db, uri, database, collection)` and defer `mongodb.close(db)`.
Use one thread per handle and never copy a live handle. The URI, database
and collection take up to 8191, 63 and 255 bytes respectively, without
embedded zeros. The driver handles TLS, authentication and server selection
on demand. For a local standalone server use
`mongodb://127.0.0.1:27017/?directConnection=true`. For a router use its
MongoDB URI without the direct option. Choose TLS settings in the URI.

Pass complete BSON documents to `insert_one(db, document)`,
`update_one(db, filter, changes)` and `delete_one(db, filter)`. Use update
operators such as `$set` in changes. Writes report driver success even
when no document matched. An acknowledged duplicate key gives
`mongodb.duplicate_key`. To build a document, pass Extended JSON and a
byte buffer to `mongodb.encode` and use the first returned number of bytes.

Call `mongodb.find(db, filter, batch)` with a positive batch size and
defer `mongodb.finish(db)` for early exits. You can reuse the filter
buffer immediately. Each `mongodb.next(db, buffer)` copies one BSON
document and returns its byte count. The bytes survive cursor advance
and close. Retry `mongodb.short_buffer` with more room. Zero means the
cursor is exhausted. Finish one query before starting another.

The example runs against temporary loopback servers. After building
refine in the pinned Linux x86-64 shell, put MongoDB 8.0's `mongod` and
`mongos` on PATH and
PyMongo on PYTHONPATH. Run `python3 compiler/tests/mongodb.py DIR` with
the same library directory you use for linking.

[Executable example](../compiler/tests/fixtures/end-to-end/mongodb-documents/main.ldn)

## hosted/odbc

Use `odbc.open(addr room, settings)` with a zeroed `odbc.workspace` and a
connection string such as `DSN=inventory`. The driver manager selects the
data source at runtime without prompting. Keep the workspace at the same
address through `odbc.close(db)`. Provide a driver configured for UTF-8 on
its narrow character interface. Keep credentials out of logs.

Read `room.support.transactions` and `room.support.activities` for the
driver's transaction capability and concurrent statement limit. Zero means
no transactions for the first and no stated limit for the second. This
adapter allows one live statement per connection. Finish it before preparing
another or ending a transaction. A successful commit or rollback ends the
transaction immediately. The next standalone prepare restores autocommit
before submitting SQL. If that fails, retry the prepare, never the commit.

Close attempts rollback and releases the handles even when SQLite already
rolled back on a statement error. It reports the rollback error after
cleanup. Retry close if the driver refused to disconnect or free a handle.
On a driver error, read the first five bytes of `room.last.state` for
SQLSTATE, along with `native` and the zero-terminated `message`. The next
ODBC warning or error replaces that record.

Use one command with positional `?` markers. The workspace holds up to
16 parameters and 16 columns of signed integers, floating point numbers,
character strings or binary data. Text and binary values each have a
4096-byte limit. Text parameters containing a zero byte give `sql.invalid`.
Some drivers silently stop narrow text at the first zero on retrieval,
even for data stored by another client. Use binary columns and bindings
when a value can contain zero bytes. Unsupported result types and excess counts give
`sql.invalid`. A fetch warning, including truncation, gives
`sql.database_error`. For a smaller destination, retry `sql.short_buffer`
on the same row.

Only importing this driver requests unixODBC. Link with `--link=libc` and
`-L DIR` for the directory containing `libodbc.so`. In the pinned Linux
x86-64 shell, run `./scripts/dev-build.sh` then `./compiler/tests/odbc.sh`.
It builds this client once and runs it against temporary SQLite and
PostgreSQL databases using the locked driver packages.

[Executable example](../compiler/tests/fixtures/end-to-end/odbc-inventory/main.ldn)

## hosted/postgres

Use `postgres.open(addr room, host)` with a zeroed `postgres.workspace` and
one DNS name or IP address. Keep the workspace stationary until
`postgres.close(db)`. Set `PGDATABASE`, `PGUSER`, `PGPORT` and `PGSSLROOTCERT`
for your server and use a libpq password file for credentials. The driver
requires TCP, TLS 1.3 and certificate chain and host verification, even
if `PGSSLMODE` requests a weaker mode. Use a UTF-8 database.

Prepare one statement at a time, up to 8191 bytes. Use PostgreSQL parameters
`$1` through `$16` with types inferred from the query or supplied by casts
such as `$1::bigint`. Bind integers to smallint, integer or bigint, real
values to double precision, text to char, varchar or text, and binary data
to bytea. Text and binary parameters hold up to 4096 bytes each. Text and
SQL exclude zero bytes. The same types work for columns, with no 4096-byte
limit. libpq buffers the whole result. Unsupported types give `sql.invalid`.
Avoid COPY, which requires a separate protocol and disconnects this driver.

To cancel a long query, call `postgres.send(db, s)` after binding and
before the first step. Call `postgres.cancel(db, s)` while it is pending.
The request can race completion. Check step or finish for the outcome.
A server cancellation gives `sql.database_error` and SQLSTATE `57014` in
`room.state`. Read it before preparing another statement. Finish before
checking transaction state. Roll back an aborted transaction before reuse.
After losing the connection, finish, close and reopen. Check whether a
write committed before retrying it.

Link with `--link=libc -L DIR` where DIR contains libpq 17 or later.
In the pinned Linux x86-64 shell, run `./scripts/dev-build.sh` then
`./compiler/tests/postgres.sh` to test against a temporary TLS server.

[Executable example](../compiler/tests/fixtures/end-to-end/postgres-inventory/main.ldn)

## hosted/sqlite

`sqlite.open` opens or creates a database. Use `:memory:` for a private
database in memory. Arrange `defer sqlite.close(db) else none` after opening.
Close explicitly to check the result. A live statement makes close return `sql.busy` with the connection still open,
and a successful close rolls back uncommitted changes. A second close on
the cleared handle does nothing. Keep one owner of each handle.

Use SQLite placeholders such as `?`. Supply a single statement with no
bytes after its terminating semicolon. SQLite copies bound text and blobs,
including empty values. It maps lock contention to `sql.busy` without
installing a retry handler. SQLite owns its internal allocations.

For a query whose first column holds integers, prepare it with
`sqlite.prepare(db, source)`, bind any parameters with `sqlite.bind`
and arrange `defer sqlite.finish(db, s) else none`. Pass a mutable
`i64` to `try sqlite.next_integer(db, s, number)`. Each true result
sets `number` directly from column zero without a row buffer. SQLite
converts other values as for `sqlite3_column_int64`, including NULL
to zero. A false result sets zero and ends the scan. Use the generic
driver's `step` and `column` when you need to distinguish storage classes.
Call `try sqlite.finish(db, s)` to check completion.

Only importing this driver requests the SQLite C library. On Linux compile
with `--link=libc` and use `-L DIR` for the directory containing
`libsqlite3.so` if needed. From the repository root in the pinned Linux
x86-64 shell, run `./scripts/dev-build.sh` and then
`./compiler/tests/sqlite.sh`. The latter gets SQLite from the locked
Nix packages, checks the linked library and runs in a temporary directory.
Use `VALGRIND=1 ./compiler/tests/sqlite.sh` to check the client for memory
errors and leaks.

[Executable example](../compiler/tests/fixtures/end-to-end/sqlite-inventory/main.ldn)

Two connections contend for the same file. The reader returns early and
releases its statement so the other connection can update the stock.

## hosted/thread

Threads: tasks a function starts as a group and waits for before it goes
on, each on a thread of its own. The provider uses `platform/posix`,
`platform/windows` or `platform/browser`. On the browser target each
thread starts in a Worker directly on its prepared shadow stack.
Exhausting that stack traps. Exhausting the separate engine stack
ends the run as a host failure.

| Call | What it does |
|---|---|
| `thread.group(failure_type)` | The group's type, for tasks that fail with `failure_type`. |
| `thread.group_over(..., ..., ..., failure_type: ...)` | Cut a backing the caller lends into `count` equal stacks, over a `hosted/system` handle, and return the group `from` both. Its tasks fail with `failure_type`. |
| `thread.admit` | Wait for a free stack, copy a state onto it and start a thread that calls a function with the copy. |
| `thread.join` | Wait until every thread has ended, and fail with the first failure any task had. |
| `thread.least_stack()` | The least bytes one stack takes on this system. |

The module is `core/fibre`'s group over threads:

- A task is an ordinary function,
  `(inout state: T) -> none ! failure_type`, where `failure_type` is the
  set the group was made for. It is `group_over`'s first formal, and
  the call can name it after all the positional arguments, as in
  `thread.group_over(host, stacks, 2, failure_type: problem)`. `admit` and `join` deduce it from the group, and `join`
  fails with it. The set may hold the program's own atoms.
- Its state is copied onto its own stack and kept `escaping into` the
  group.
- A function making a group defers `thread.join(group) else none`, as it
  would a region's release.

Threads are no provider of `core/fibre`'s concepts. A thread runs beside
the one that started it, so what they share between `admit` and `join`
is the atomic wrapper's or a lock's.

### How a group behaves

- Everything the function did before `admit` happens before the task's
  first action, and everything the task did happens before `join`
  returns. Nothing else orders the two.
- `join` blocks the calling thread, so a fibre that joins holds its
  round. A thread may run a round of fibres of its own; a fibre never
  moves between threads.
- A thread starts with every asynchronous signal blocked. So a signal
  the process is sent reaches the provider that reads it, through a
  signalfd or kqueue, and never a thread's default disposition.
- Every stack is prepared as a fibre's is, so a task that goes too deep
  traps `stack_exhausted` at the function whose frame would not fit.
  Nothing is allocated and no guard page is mapped.
- The first failure is kept and the rest are dropped; nothing cancels a
  thread.
- A start the system refuses fails `admit` with `mem.out_of_memory` and
  starts nothing. Its errno is kept in the group's handle for
  `system.last_errno`.
- `admit` waits for a free stack by joining a thread whose task has
  ended, or else the one that started first.

### Stacks

Each stack holds three things: its record, at least 4 KiB for the task's
own stack and, at its top, the area its thread starts on. That start
area is the system's:

| System | Start area | Least stack |
|---|---|---|
| Linux, static | 2 KiB and the thread's own storage | about 6 KiB |
| Linux, `--link=libc` | glibc's least: 16 KiB, 128 KiB on arm64 | about 20 KiB, 132 KiB on arm64 |
| Darwin | 16 KiB, in whole 16 KiB pages | 32 KiB |
| FreeBSD | 16 KiB | about 20 KiB |
| Windows | none: the thread starts on a 64 KiB stack the system reserves and switches to its own | about 4 KiB |

A smaller backing fails `group_over` with `mem.out_of_memory`, before
any thread starts.

How a thread starts and how it is waited for also follow the system:

| Program | Starts each thread | Waits for it |
|---|---|---|
| Linux, static | with `clone` | on the word the kernel clears when the thread ends |
| Linux under `--link=libc`, Darwin, FreeBSD | the C library, with `pthread_create` on the area | with `pthread_join` |
| Windows | with `CreateThread` | with `WaitForSingleObject` |

A FreeBSD program that starts a thread links libthr.

[Executable example](../compiler/tests/fixtures/runtime/thread-creation-and-join-order-writes/main.ldn)

The program writes ordinary data, starts two threads that each read half
of it and write their results, and reads every result after `join`, with
no other synchronization of its own.

## hosted/thread/lock

A lock that threads share state behind, and the record that a thread has
started.

| Call | What it does |
|---|---|
| `lock.new` | Make a free lock for a local or a field; module storage starts one `zeroed`. |
| `lock.take` | Take the lock, waiting while another thread holds it. |
| `lock.take_if_free` | Take it if it is free, and say whether it did, without waiting. |
| `lock.give` | Give back a lock this thread took, waking one thread that waits for it. |
| `lock.note_start` | Record that the program is about to start a thread. The thread facility calls it. |
| `lock.threads_started` | Whether `note_start` has been called. |

A lock is one `u32` cell of `core/atomic`:

- Taking a free lock is one read-modify-write, and so is giving one
  nobody waits for.
- A thread that finds the lock held sleeps in the system's wait on the
  cell's address, `platform/posix`'s `wait_on` or on Windows
  `WaitOnAddress`, and the give wakes it.
- What the thread that gave the lock did while it held it is visible to
  the thread that takes it next.

The lock is not reentrant and keeps no owner: a thread that takes a lock
it holds waits for ever. A fibre that holds a lock across a switch holds
up the whole thread, and every other fibre of its round that wants the
lock.

The lock is a module beneath `hosted/thread` so that `hosted/heap` can
take a lock without the thread facility, which never imports the heap.
On Cortex-M0 there is no lock: `platform/cortex_m`'s critical section is
one.

[Executable example](../compiler/tests/fixtures/runtime/thread-lock-one-thread/main.ldn)

## hosted/trust

Use `trust.system_root` with a file provider and the system's plain PEM
CA bundle layout (`debian`, `fedora` or `freebsd_bundle`). For a different
administrator-managed file, give its path to `trust.trusted`. Supply
separate buffers for the complete file and the base64 encoding of the
candidate root. A root of 8192 bytes needs 10924 bytes for its encoding.

Only a true result establishes membership. A missing file, a failed read
or a short buffer fails closed. The adapter scans the entire file for
balanced, unnested certificate blocks. Outside a block it accepts only
blank lines and lines starting with `#`. Inside a block it compares the
joined lines with the candidate's canonical base64 encoding. Invalid
padding prevents that block from matching. Other blocks are never
decoded and do not invalidate a match. The adapter recognizes no
auxiliary trust attributes. Use a bundle
authorized for the intended purpose. These calls do not query Keychain
or the Windows certificate store. Pass the same unchanged DER root to
[core/x509](../core/x509) to validate the chain.

[Executable example](../compiler/tests/fixtures/runtime/x509-trust/main.ldn)

## hosted/workers

Threads for `numeric/dense`'s threaded operations: `workers.team`
provides `dense.workers` over `hosted/thread`, and the caller is one of
the team's participants.

For example, with a mutable byte slice `stacks`, use
`team: workers.team = (host: system.new(), backing: stacks, participants: 4)`
and call `dense.multiply_threaded(team, c, 1.0, a, b, 0.0, scratch)`.

- The caller runs one share and starts up to three threads: a team of
  `participants` is the caller and up to `participants - 1` threads.
- Lend the backing exclusively for the call, allowing space for the group
  header, alignment and the threads' stacks.
- If the group cannot be made or a thread cannot start, the caller runs
  the affected shares.
- Wrap the team in `workers.measured` with a pointer to a zeroed
  `workers.counts` to count successful starts and the shares the caller
  took over.

The executable example makes a measured team over 1 MiB of stacks:

```landin
    pool: workers.team = (host: system.new(), backing: stacks[0..<1048576], participants: 4)
    mut totals: workers.counts = zeroed
    team: workers.measured = (pool: pool, totals: addr totals)
```

[Executable example](../compiler/tests/fixtures/runtime/dense-threaded/main.ldn)

The program lends 1 MiB for stacks, checks both precisions against the
serial calls and repeats the `f32` check with an empty backing to
exercise local fallback.

## The platform modules

Each system's own interface, raw: POSIX, the C library, Linux, kqueue, WebAssembly's two hosts and Windows; C's scalar types; each processor family's interrupts, barriers and features.

## platform/posix

POSIX's facilities in Landin types, on Linux, Darwin and FreeBSD alike.

The calls are POSIX's own, not policy. This module is what `hosted/system`,
`hosted/blocking` and `hosted/events` are written over, and what a program
uses when it needs a call the portable concepts do not make.

Beneath its interface the module is written twice: over
`platform/linux`'s system calls, and over `platform/libc`. Windows is
not POSIX: a Windows program may import the module, which declares
nothing there, and a call to it is refused with L0201.

### Descriptors, failures and paths

A `descriptor` is a handle type, not a number to count with, so
descriptors compare with `==` and nothing else.

| Value | Is |
|---|---|
| `standard_input`, `standard_output`, `standard_error` | 0, 1 and 2 |
| `working_directory` | the directory an `*_at` call's relative path starts from |

A failure is the errno as an atom of `errno`. There is one atom for each
errno the three systems define, named after its C macro in lower case,
`enoent` and `eintr` among them.

| Name | What it gives |
|---|---|
| `number` | The number this system uses for an atom. |
| `errno_of` | The atom for a number. |
| `unlisted` | A failure with no errno this module names. |

Every errno begins its doc comment with a phrase for a person, which
`compiler.summary(problem)` gives as it gives a library failure's. The
phrases are C's `strerror` text as glibc gives it, and the BSDs' own for
errnos only they define. They are in lower case with no final stop, and
the same on every system. So one call words
`settings: no such file or directory` and `settings: not found` alike.

Two things the module leaves as the system reports them:

- An interrupted call fails with `eintr` and is not retried here.
- A short transfer is returned as it came.

A path or an argument is an OS string. The module copies it into a
buffer of the system's PATH_MAX with the NUL a C call needs. It refuses
one that holds a NUL with `einval`, and one too long with
`enametoolong`.

Every descriptor the module makes is closed when the process executes a
program; `closed_on_exec` says whether a descriptor is. No open makes a
terminal the process's controlling terminal, `O_NOCTTY`.

`duplicate_above(opened, lowest)` duplicates a descriptor at the lowest
free number that is `lowest` or above, closed on exec. A process started
with a standard stream closed is given that stream's number by its next
`pipe` or open; `duplicate_above(made, 3)` moves such a descriptor clear
of the three, as `hosted/system` does with every one it makes for a child.

### Files and directories

| Call | What it does |
|---|---|
| `open_at` | Open with `open_options`; `reading` and `writing` are the two the hosted provider uses. |
| `read`, `write`, `close` | As POSIX's. |
| `read_at`, `write_at` | `pread` and `pwrite`, refusing an offset C's `off_t` cannot hold with `einval`. |
| `truncate` | `ftruncate`. |
| `synchronize` | `fsync`, or `fdatasync` with `data_only`. |
| `status_at`, `status_of` | A structured `status` of a path, or of an open file. |
| `open_directory`, `read_directory`, `close_directory` | Read a directory over a caller's buffer, listing `.` and `..` as POSIX does. |
| `make_directory_at`, `unlink_at`, `remove_directory_at` | Change the tree. |
| `rename_at` | Rename in one step, replacing a file already at the new name. |
| `link_at` | Give a file a second name, without following a final link of the old one. |
| `symbolic_link_at`, `read_link_at` | Make a link, and read its target into the caller's buffer, `erange` when the target fills it. |
| `change_mode_at`, `change_mode` | Set permission bits; `einval` beyond `0o7777`. |
| `change_owner_at`, `change_owner` | Set an owner and group; `unchanged_user` and `unchanged_group` keep either, and a link's own with `follow` false. |
| `set_times_at`, `set_times` | Set when a file was last read and written, to the nanosecond; a link's own with `follow` false. |
| `current_directory` | `getcwd`; nothing here changes the working directory. |

A `status` gives:

- device, inode, kind and size;
- the file's permission bits and its links;
- its owner and group, as a `user_id` and a `group_id`;
- when it was last read, written and changed.

Its names and flags differ from `core/io`'s for the same things:

| | `platform/posix` | `core/io` |
|---|---|---|
| the status of a path | `status_at` | `status_of` |
| the status of an open file | `status_of`, over a descriptor | `status_of_file` |
| whether a final symbolic link is followed | `follow`, a `bool` | `following` or `not_following`, atoms |
| what `synchronize` writes | `data_only`, a `bool` | `data_and_status` or `data_only`, atoms |

### Locks

The module gives two kinds of advisory lock, as every one of the systems
has both:

| | `lock`, `unlock` | `lock_range`, `unlock_range` |
|---|---|---|
| Is | BSD's `flock`, a whole-file lock | POSIX's record locks, `fcntl`'s `F_SETLK` and `F_SETLKW` |
| Kind | a `lock_kind`, `shared_lock` or `exclusive_lock` | the same |
| Belongs to | the open file, so a second open of the file in the same process stands in its way | the process, so the process never stands in its own way, and a child does not inherit them |
| Lasts until | every descriptor of that open file is closed | any descriptor of the file is closed, even one opened elsewhere for a moment, which gives every one of them up |
| A refused attempt | `eagain` | `eagain`, or `eacces` where the system says so |

Use one kind on a file, since the systems differ in how the two see each
other.

### Memory and polling

| Call | What it does |
|---|---|
| `map`, `unmap` | Make and release anonymous memory. |
| `page_size` | Give the page size. |
| `extend` | Grow a mapping in place. |
| `remap` | Grow a mapping in place or by moving its pages. |

`poll` runs over entries made by `watch` and read by `happened`. Its
`poll_events` is a distinct flag set, combined with `|` and tested with
`&` against `poll_no_events`:

| Flags | Use |
|---|---|
| `poll_input`, `poll_output`, `poll_urgent` | asked about |
| `poll_error`, `poll_hung_up`, `poll_invalid` | only reported |

`set_non_blocking` sets `O_NONBLOCK`: a call on the descriptor that
would wait fails with `eagain` instead. `non_blocking` reads the mode
back. The mode belongs to the open file, so every duplicate of the
descriptor shares it.

A program that waits for readiness sets the mode and then waits with
`poll`, or with epoll or kqueue for many descriptors.

### Waiting on an address

| Call | What it does |
|---|---|
| `wait_on` | Sleep while a `core/atomic` cell of a `u32` holds a value. |
| `wait_on_within` | The same for at most a span, failing with `etimedout`. |
| `wake_one`, `wake_all` | Wake the cell's waiters. |

A wait returns at once when the cell differs, and may return unwoken, so
a waiter reads the cell again. It is the futex, `_umtx_op` and
`os_sync_wait_on_address`.

### Processes

| Call | What it does |
|---|---|
| `pipe` | Make a pipe's two ends. |
| `spawn` | Start a program by its path. |
| `default_in_children` | Give every child a signal's default disposition. |
| `wait` | `waitpid`, reporting a `child_status`. |
| `kill` | Send a signal, by its number, to a process: a child `spawn` started, or this one. |
| `current_process` | This process's own ID, `getpid`. |
| `signal_hangup`, `signal_interrupt`, `signal_kill`, `signal_terminate`, `signal_user1`, `signal_user2` | The numbers of SIGHUP, SIGINT, SIGKILL, SIGTERM, SIGUSR1 and SIGUSR2 on this system. |
| `exit` | End the process. |
| `arguments`, `argument` | The process's arguments. |
| `environment`, `variable` | The process's environment. |
| `program_name` | `argv[0]`. |

What `spawn` gives the program:

- its arguments after `argv[0]`, which is the path;
- an environment of `core/io`'s `variable` records;
- standard streams duplicated from three descriptors,
  `standard_streams`, of which `inherited_streams` are the parent's own.

Every other descriptor is closed in the child. A failure starts nothing:
`enoent` for a missing program, and `einval` for a NUL in an argument or
a bad name.

A `child_status`'s variant part is `exited` with a code, or `signalled`
with the signal's number, which each system numbers its own way.

The process's arguments and environment are its root, established by
`_landin_host_initialize_arguments` from C's `argc`, `argv` and `envp`.

How SIGPIPE is handled:

- The argument initializer ignores SIGPIPE when it finds the default, so
  a write to a pipe or a socket nobody reads is `epipe` and not the end
  of the process.
- A handler a C `main` installed first is kept.
- `broken_pipe_ignored` says whether SIGPIPE is ignored.
- `startup_signals()` reports what the argument initializer changed.
  Its `ignored_pipe` field is true if the initializer changed SIGPIPE
  from default to ignored. Its `restored_child` field is true if the
  initializer changed SIGCHLD from ignored to default. A repeated
  initialization with the same arguments preserves the first result.
- `spawn` gives every child SIGPIPE's default back.
- A program that imports no part of the POSIX layer keeps the system's
  default.

How SIGCHLD is handled:

- A process whose starter ignored SIGCHLD inherits the ignore, and the
  system then discards how each of its children ended: `wait` would fail
  with `echild`.
- The argument initializer therefore gives SIGCHLD its default back when
  it finds it ignored. A handler is kept.
- A program that wants its children discarded ignores SIGCHLD itself
  after the initializer has run.

### Signals and stopping a child

How signals reach a child:

- A child starts with no signal blocked, whatever the parent's mask. So
  a provider that blocks a signal to read it through a signalfd starts
  no child with it blocked.
- `default_in_children` names a signal a provider took from its
  disposition, ignoring it to read it through kqueue. Every child
  `spawn` starts from then on gets that signal's default back too.
- A signal nobody named keeps the parent's disposition in the child, an
  ignore included, as a shell's background job and `nohup` expect.
- `default_in_children` refuses with `einval` a number that is no
  signal, one past 64, or past 31 on Darwin, and SIGKILL and SIGSTOP.

`kill` is how a parent stops a child, how a process signals itself, and
how a group of processes is signalled at once (D1279, D1356). It takes a
`process_id`: `system.process_of(child)` gives the ID of a child
`io.spawn` started, and `current_process()` this process's own.

- A process group is named as C's `kill` names it: `process_id(0)` is
  every process in this process's own group, this one among them, and
  `process_id(-i32(leader))` every process in the group `leader` leads.
- The number zero sends nothing and asks whether the process or the
  group is there.
- It fails with `esrch` for a process or a group that is gone, a child
  already waited for among them, `eperm` for one this process may not
  signal, and `einval` for a number that is no signal's.
- An ID of -1, which C's `kill` takes for every process the caller may
  signal, is refused with `einval`: it names no group.
- It is Linux's `kill` system call and the C library's `kill` on Darwin
  and FreeBSD, so it needs no `--link=libc`.

A handler for a signal is the C library's to install, with
`platform/libc`'s `sigaction` (D1344): for an `extern(c)` function
`on_interrupt: (number: i32) -> none`, the program writes
`action: libc.signal_action = libc.handling(on_interrupt, 0)` and then
`libc.sigaction(libc.sigint, addr action, libc.no_address)`, which gives
0 when the system took it.

- `libc.signal_handler` is the handler's type, C's `void (*)(int)`, and
  `libc.handling(handler, flags)` makes the `signal_action` that calls
  it, with no further signal blocked while it runs.
- `signal_action.handler` is the word C's member holds, a `usize`: the
  dispositions `sig_dfl` and `sig_ign`, or a handler's address,
  `usize(on_interrupt)`, which is how `handling` writes it (D1343). A
  previous action read back is compared with `sig_dfl` and `sig_ign` as
  that word.
- A Linux program that installs a handler links the C library,
  `--link=libc`: a static one has no `sigaction`. `hosted/events`'
  `signal.watch` reads signals with no handler and no C library.

### Threads

| Call | What it does |
|---|---|
| `start_thread` | Start a thread that calls a C function with an argument, on a stack area the caller lends. |
| `join_thread` | Wait until it has ended. |
| `thread_start_bytes`, `thread_start_alignment` | What the area takes on this system. |

`hosted/thread` is written over these.

| Program | Starts the thread | Waits for it |
|---|---|---|
| Linux, static | with `platform/linux`'s `clone_thread` | on the word the kernel clears when the thread ends |
| elsewhere, and under `--link=libc` | the C library, with `pthread_create` | with `pthread_join` |

The thread begins with every asynchronous signal blocked, and the
caller's mask is as it was.

A start the system refuses fails with its errno, `eagain` when it lacks
what another thread needs, and starts nothing.

### Clocks and random bytes

| Call | What it does |
|---|---|
| `clock_time` | Read the `monotonic_clock` or the `realtime_clock` as a `time_value` of seconds and nanoseconds: POSIX's `clock_gettime`. |
| `sleep` | `nanosleep`, failing with `eintr` with part of the span unslept. |
| `random_bytes` | Fill a buffer with the system's random bytes. |

### Sockets

The sockets are POSIX's too.

| Call | What it does |
|---|---|
| `socket` | Make a socket of a `socket_family`, `internet`, `internet6` or `local` for Unix-domain sockets, and a `socket_kind`, `stream` or `datagram`. |
| `socket_pair` | Two connected Unix-domain sockets. |
| `bind`, `listen`, `accept`, `connect` | As POSIX's. A non-blocking `connect` fails with `einprogress` and goes on: `poll` for `poll_output`, then `pending_error`, says how it ended. |
| `accept_non_blocking` | `accept` for a program that waits for readiness: the new socket is non-blocking whatever the listener's mode, and no receive limit bounds it, so a non-blocking listener with no connection waiting fails with `eagain` at once. |
| `send`, `receive`, `send_to`, `receive_from` | As POSIX's. |
| `shutdown` | With a `shutdown_side`. |
| `socket_name`, `peer_name` | The two ends' addresses. |
| `set_reuse_address`, `set_no_delay`, `set_ipv6_only` | Options. |
| `set_receive_timeout`, `set_send_timeout`, `receive_timeout`, `send_timeout` | Time limits, set and read back. |
| `pending_error` | Fails with the error pending on a socket. |

The receive limit bounds an `accept` on every system, and the `accept`
fails with `eagain` when the limit passes.

A send to a peer that has gone fails with `epipe` without raising
SIGPIPE.

A `socket_address` is the system's own record, laid out here for each
system, Darwin's and FreeBSD's length byte included.

| Call | What it does |
|---|---|
| `internet_address` | Make one from a `net.address`, its zone the interface `interface_index` finds, `enodev` when there is none. |
| `interface_index`, `interface_name` | Turn an interface's name into its number and back, as C's `if_nametoindex` and `if_indextoname` do. |
| `unix_address` | Make one from a path, refusing one too long for the system. |
| `family_of`, `address_of`, `unix_path` | Read one back. |

### Terminals

| Call | What it does |
|---|---|
| `is_terminal` | Say whether a descriptor is a terminal. |
| `window_size_of`, `set_window_size` | A `window_size` of rows, columns and pixels. |
| `terminal_mode_of`, `set_terminal_mode` | Read and set a `terminal_mode`, the system's own record; a change applies `immediately`, `after_output` or `discarding_input`. |
| `raw_mode` | Make a mode raw, as `cfmakeraw` does. |
| `reads_lines` | Say whether a mode reads a line at a time, with echo. |
| `same_terminal_mode` | Say whether two modes are the same. |
| `open_pseudo_terminal` | Open a `pseudo_terminal`: a `controller` and its `terminal`, both closed on exec. |

There are no destructors, so a program that changes a terminal gives it
back the settings it found with a `defer`.

### Users and groups

| Call | What it does |
|---|---|
| `real_user`, `effective_user`, `real_group`, `effective_group` | The process's IDs. |
| `account_with_id`, `account_named` | Read an `account` into the caller's buffer. |
| `group_with_id`, `group_named` | Read a `group_entry` into the caller's buffer. |
| `parse_account`, `parse_group` | Read one line of /etc/passwd's or /etc/group's form. |
| `member_count`, `member` | Read a group's members. |

A lookup reports `mem.not_found` when there is none, and `erange` when the
buffer is too small. Where it looks is told apart by `compiler.c_runtime`
when the program is compiled; the table under "How each system does it"
says which.

A static Linux program reads /etc/passwd and /etc/group a line at a
time:

- The first entry that matches is taken.
- Every line that is not an entry is skipped.
- `erange` is reported when a line too long for the buffer might have
  been the one.

`parse_account` and `parse_group` refuse these with `malformed_entry`:

- a comment;
- an NIS line;
- a field missing or too many;
- an empty name;
- an ID that is not a decimal below `0xFFFFFFFF`.

`member` skips an empty name between commas.

### Shared objects

| Call | What it does |
|---|---|
| `open_library` | Load a shared object by its path, or by the system's search for a name with no slash. |
| `find_symbol` | A symbol's address, never zero, as a `usize`. |
| `close_library` | Give one use back. |
| `library_failure` | Copy the loader's own words for the last failure on this thread into the caller's buffer. |

`open_library` binds every symbol the object needs at once, POSIX's
`RTLD_NOW`. A call always says the scope of the object's symbols, because
Darwin's default is not the other systems':

| Scope | The object's symbols resolve |
|---|---|
| `local_symbols` | no other object's references |
| `global_symbols` | those of every object loaded after it |

A `library` is a handle that counts one use of the object. Loading it
again gives the same object and counts another.

A C function type applied to an address, `adder(address)`, makes the
function a value. Nothing can check that type, as nothing checks a C
cast.

A function found in a library is the program's to call only while a use
of it is open, which no check of the language follows.

A failure is `no_library` or `mem.not_found`. Call `library_failure` at once,
since asking clears the words and the next call may replace them.

It is the C library's `dlopen`, `dlsym`, `dlclose` and `dlerror` on every
system. So a static Linux program that loads a library is refused before
it links, naming the function and `--link=libc`. What is loaded is C, or
another language's code reached through its C entry points.

### How each system does it

| Call or fact | Linux | Darwin | FreeBSD |
|---|---|---|---|
| beneath the interface | `platform/linux`'s system calls | `platform/libc` | `platform/libc` |
| `pipe` | `pipe2` | `pipe` and `fcntl` | `pipe2` |
| `spawn` | copies the process with `clone`, as `fork` does; the child moves its streams into place and executes the program, reporting a failure through a pipe closed on exec | the C library's `posix_spawn` | the C library's `posix_spawn` |
| SIGPIPE's default in a child, and each signal's `default_in_children` named | restored in the child before it executes the program | `posix_spawnattr_setsigdefault` | `posix_spawnattr_setsigdefault` |
| a child's empty signal mask | `rt_sigprocmask` in the child before it executes the program | `posix_spawnattr_setsigmask` | `posix_spawnattr_setsigmask` |
| `clock_time` | the vDSO's `clock_gettime` when the auxiliary vector names a vDSO that has one, found once and kept, under `--link=libc` as under a static link; the system call otherwise | the C library | the C library |
| `sleep` | `clock_nanosleep` on the monotonic clock | `nanosleep` | `nanosleep` |
| `random_bytes` | `getrandom` without `GRND_NONBLOCK`, which may fill a request over 256 bytes short and fail `eintr` | `arc4random_buf`, which fills it all and never fails | `arc4random_buf`, likewise |
| `synchronize` | `fsync`, or `fdatasync` | `F_FULLFSYNC`, falling back to `fsync` only for `ENOTSUP`, `EINVAL` or `ENOTTY` | `fsync`, or `fdatasync` |
| `extend` | `mremap` without `MREMAP_MAYMOVE` | asks for the pages after the mapping, kept only when the system puts them there | as Darwin |
| `remap` | `mremap` with `MREMAP_MAYMOVE`, moving pages rather than copying bytes | cannot move a mapping: `extend` | as Darwin |
| a socket closed on exec | SOCK_CLOEXEC | `fcntl` just after | SOCK_CLOEXEC |
| a send without SIGPIPE | MSG_NOSIGNAL | SO_NOSIGPIPE set on each socket | SO_NOSIGPIPE set on each socket |
| `accept`'s time limit | the kernel limits it | `accept` polls for a connection for as long as the limit first | as Darwin |
| `accept_non_blocking` | `accept4` with SOCK_NONBLOCK | `accept`, then `fcntl` | `accept4` with SOCK_NONBLOCK |
| a socket `accept` takes from a non-blocking listener | blocking | non-blocking, as the listener is | blocking |
| `unix_address`'s longest path | 108 bytes | 104 bytes | 104 bytes |
| `open_pseudo_terminal` | /dev/ptmx and `TIOCGPTPEER`, or the terminal's /dev/pts path where a kernel or an emulator lacks it | `posix_openpt` | `posix_openpt` |
| accounts and groups | from /etc/passwd and /etc/group in a static program; through the C library under `--link=libc` | the C library, which asks every database the system is set to | as Darwin |
| shared objects | under `--link=libc` only | the C library | the C library |

On Linux `_landin_host_initialize_arguments` hands `platform/linux` the
tables it is given, so a program the C runtime started finds the
auxiliary vector after the initial stack's `envp` too.

[Executable example](../compiler/tests/fixtures/runtime/posix-files/main.ldn)

## platform/libc

The C library's declarations, as ordinary `extern(c)` imports, raw.

Its declarations are for the systems with a C library: Linux, Darwin
and FreeBSD. Every hosted system may import it, and on Windows it
declares nothing.

| System | Who uses this module |
|---|---|
| Darwin, FreeBSD | `platform/posix` reaches the operating system only through it, since their C library is their system interface. |
| Linux | `platform/posix` makes `platform/linux`'s system calls; this module serves a program linked with `--link=libc`. |

Every declaration is bodyless. So a program that names none of them
needs no C library, and a static Linux program that names one is refused
before it links.

A program that declares one of these C functions itself must declare it
with the same types. Otherwise the two declarations of one C symbol are
refused with L0347.

### Conventions

How a call is declared:

- `access(path, x_ok)` checks execute permission using the real user
  and group IDs. The file may change before a later launch.
- `getenv` returns the address of a value, or zero for an absent name.
  Copy it before changing the environment. Copy the message at the
  address returned by `strerror` before calling it again.
- `open` and `openat` are declared variadic, as C declares them, and take
  the mode as the one unnamed argument.
- Facts that differ between systems are chosen by `compiler.os`; the
  table under "How each system differs" lists them. `stat`'s record
  follows the system and the C ABI.

How a call reports a failure:

- Read the errno cell immediately after a failing call.
- The `pthread` calls return their errno, and set no errno cell. FreeBSD's
  are libthr's, which a program that starts a thread links.
- `posix_spawn` reports its failure as its result, not in errno.
- `mmap`'s failure is `map_failed`.
- `readdir`'s and `fdopendir`'s null pointer is `no_directory`;
  `dlopen`'s is `not_loaded` and the other loader calls' `no_address`. An
  optional pointer is the `no_address` union.

### What it declares

| Area | Declarations |
|---|---|
| processes | `pipe`, `pipe2` where it exists, the variadic `fcntl`, `waitpid` and `posix_spawn` with its file actions and attributes, each a C-library pointer in a `spawn_object` cell |
| directories | `fdopendir`, `readdir`, `closedir`, `fstatat`, `mkdirat` and `unlinkat`, with each system's `struct dirent` as `directory_record`, its `at_fdcwd`, `o_directory`, `at_symlink_nofollow` and `at_removedir`, and the `d_type` and mode bits |
| clocks and randomness | `clock_gettime` with a `clock_realtime` or a `clock_monotonic`, `nanosleep` with a `timespec`, and `arc4random_buf` |
| sockets | `socket`, `socketpair`, `bind`, `listen`, `accept`, `accept4`, `connect`, `send`, `recv`, `sendto`, `recvfrom`, `shutdown`, `setsockopt`, `getsockopt`, `getsockname` and `getpeername`, with each system's `af_inet6`, `sol_socket` and option numbers, `sock_cloexec` and `msg_nosignal` where they exist, `so_nosigpipe`, the address records' sizes and its `time_limit`, C's `struct timeval` |
| signals | `sigaction` with each system's `signal_action`, which `handling` makes from a `signal_handler`, and `signal_set`, `sigprocmask` with each system's `sig_block`, `sig_unblock` and `sig_setmask`, `getpid` and `kill`, the signals `sighup`, `sigint` and `sigterm` and each system's `sigusr1` and `sigusr2`, `posix_spawnattr_setsigdefault` with `posix_spawn_setsigdef`, and `posix_spawnattr_setsigmask` with `posix_spawn_setsigmask` |
| descriptors that do not block | `fcntl`'s `f_getfl` and `f_setfl`, each system's `o_nonblock`, and `sock_nonblock` where it exists |
| the rest of the file system | `pread`, `pwrite`, `ftruncate`, `fsync`, `fdatasync`, `getcwd`, `renameat`, `linkat`, `symlinkat`, `readlinkat`, `fchmodat`, `fchmod`, `fchownat`, `fchown`, `utimensat`, `futimens`, `fstat`, `flock` with its `lock_sh`, `lock_ex`, `lock_nb` and `lock_un`, and `fcntl`'s record locks with each system's `f_getlk`, `f_setlk`, `f_setlkw`, lock types and `lock_record`, C's `struct flock` |
| users and groups | `getuid`, `geteuid`, `getgid` and `getegid` for the process's IDs, and `getpwuid_r`, `getpwnam_r`, `getgrgid_r` and `getgrnam_r` over each system's `account_record`, C's `struct passwd`, and the shared `group_record` |
| shared objects | `dlopen`, `dlsym`, `dlclose` and `dlerror`, with `rtld_now` and each system's `rtld_local` and `rtld_global`; glibc keeps them in its libc since 2.34 |
| terminals, as Darwin and FreeBSD use them | `isatty`, the variadic `ioctl` with `tiocgwinsz` and `tiocswinsz` over a `window_record`, `tcgetattr` and `tcsetattr` with `tcsanow`, `tcsadrain` and `tcsaflush` over each system's `terminal_record`, its mode bits and `vmin` and `vtime`, and `posix_openpt`, `grantpt`, `unlockpt` and `ptsname_r`; `o_noctty` and `at_symlink_follow` are each system's |

### How each system differs

| Fact | Linux | Darwin | FreeBSD |
|---|---|---|---|
| the errno accessor `errno_cell` | `__errno_location` | `__error` | `__error` |
| `open` and `mmap` flags, `poll`'s count type | Linux's | Darwin's | FreeBSD's |
| `mkdirat`'s mode, as `mode_t` | 32 bits | 16 bits | 16 bits |
| `fchmodat`'s and `fchmod`'s mode | as `mode_t` | a `u16` | a `u16` |
| `clock_monotonic` | 1 | 6 | 4 |
| `arc4random_buf` | not declared | declared | declared |
| `accept4` | declared | not declared | declared |
| `sig_block`, `sig_unblock`, `sig_setmask` | 0, 1, 2 | 1, 2, 3 | 1, 2, 3 |
| `sigusr1`, `sigusr2` | 10, 12 | 30, 31 | 30, 31 |
| `o_nonblock` | 2048 | 4 | 4 |
| `sock_nonblock` | 2048 | none | its own |
| `fdatasync` | declared | not declared; `f_fullfsync` instead | declared |
| `so_nosigpipe` | none | yes | yes |
| `time_limit`'s microseconds | an `i64` | an `int` | an `i64` |
| `posix_spawnattr_setsigdefault`, `posix_spawnattr_setsigmask` | not declared | declared | declared |
| `posix_spawn` extras | none | `posix_spawn_cloexec_default` | `addclosefrom_np` |
| `rtld_local`, `rtld_global` | as FreeBSD's | numbered its own way | as Linux's |

[Executable example](../compiler/tests/fixtures/abi/r440-native-hosted/program.ldn)

## platform/libc/entry

FreeBSD x86-64's level check (D5155), which no program calls. FreeBSD's C
runtime starts every FreeBSD program, and its loader reads no level note,
so refine links this module into every FreeBSD program and its `main`
calls `check_level`, as `_landin_host_check_level`, before anything else.

Above the baseline, x86-64-v3 the default among them, a processor without
a feature of the level writes the line a static Linux executable's entry
writes to standard error, and the process ends with status 127. The
module writes and exits by FreeBSD's own system calls and declares no C
symbol, so a program's own C declarations never meet it. At the baseline,
and on every other system, it declares nothing and the call is not made.

[Executable example](../compiler/tests/fixtures/runtime/freebsd-level-check/main.ldn)

## platform/linux

Linux's system calls with no C library beneath them, and the process
entry of a static Linux executable, raw.

Every declaration is Linux-only. Landin has no conditional import, so
`platform/posix` imports this module on every system, and the module's
scope is every hosted system. On Darwin, FreeBSD and Windows it declares
nothing.

| Call | What it does |
|---|---|
| `linux.system_call` | The raw route to every Linux call: six `i64` arguments, unused ones zero, and the kernel's result. |
| the typed wrappers | The calls the library makes, listed below. |
| `_landin_start` | Where a static executable starts. |
| `adopt_start` | Take the tables from a C runtime's `main`, under `--link=libc`. |
| `environment`, `auxiliary` | What the entry found. |
| `level`, `read_cpu_words`, `missing_feature` | The CPU feature check. |
| `clone_thread`, `exit_thread`, `wait_until_cleared` | Start a thread with `clone`, end it alone, and wait for the word the kernel clears at its end. |

### Calls

- Each call is one assembly block on x86-64, arm64 and RV64.
- A failure comes back in its result as minus the errno; there is no
  errno cell.
- `platform/linux/numbers` names each call's number for `system_call`,
  and the wrappers' numbers come from the same generated tables.
- The `*at` calls take `at_fdcwd` for a path relative to the working
  directory.
- `statx`'s `file_status` is the kernel's one record on every
  architecture, and `statx_basic_stats` and `at_empty_path` ask `statx`
  for every field of an open file.
- `ppoll` is the poll call every architecture has.

The typed wrappers are the calls the library makes:

| Area | Wrappers |
|---|---|
| files and directories | `getdents64`, `mkdirat`, `unlinkat`, `pread64`, `pwrite64`, `ftruncate`, `fsync`, `fdatasync`, `getcwd`, `renameat2` (every architecture's rename), `linkat`, `symlinkat`, `readlinkat`, `fchmodat`, `fchmod`, `fchownat`, `fchown`, `utimensat` (whose path may be `no_path`), `flock` |
| descriptors | `ppoll`, `pipe2`, `dup3`, `fcntl`, `close_range`, `ioctl` |
| events | `epoll_create1`, `epoll_ctl`, `epoll_pwait` (every architecture's epoll wait), `signalfd4` and `rt_sigprocmask` |
| processes | `fork` (a `clone` with SIGCHLD and nothing shared), `execve`, `wait4`, `getpid`, `kill`, `rt_sigaction` and the four ID calls |
| time and randomness | `clock_gettime`, `clock_nanosleep`, `getrandom` |
| sockets | the socket calls from `socket` to `getpeername`, with `accept4`, `sendto` and `recvfrom` standing for the calls arm64 and x86-64 lack |

`rt_sigaction` takes the kernel's `signal_action`, which RV64 lays out
without a restorer.

No function but `_landin_start` and `_landin_start_main` is a global
symbol, so none of them replaces the C library's function of the same
name under `--link=libc`.

### Events

epoll waits until any of many descriptors is ready, and a signalfd reads
signals as records from a descriptor epoll can watch:

| Name | What it is |
|---|---|
| `epoll_record` | `struct epoll_event`: the events and a 64-bit word handed back with each report. Twelve bytes and packed on x86-64, as the kernel packs it there alone; sixteen on arm64 and RV64. |
| `epollin`, `epollout`, `epollpri`, `epollrdhup`, `epollerr`, `epollhup` | Events; the last two are reported whether asked or not. |
| `epolloneshot`, `epollet` | One report until asked again; a change of readiness rather than readiness. |
| `epoll_ctl_add`, `epoll_ctl_mod`, `epoll_ctl_del` | `epoll_ctl`'s operations. |
| `signalfd_record` | `struct signalfd_siginfo`, 128 bytes on every architecture: the signal, its sender and its code. |
| `signal_bit`, `sig_block`, `sig_unblock`, `sig_setmask` | A signal's bit in the kernel's eight-byte mask, and `rt_sigprocmask`'s operations. |
| `sighup`, `sigint`, `sigusr1`, `sigusr2`, `sigterm` | The signals, numbered alike on all three architectures. |
| `epoll_cloexec`, `sfd_cloexec`, `sfd_nonblock`, `o_nonblock`, `sock_nonblock`, `f_getfl`, `f_setfl` | The flags. |

A signalfd reads only pending signals, so the signals it reads are blocked
with `rt_sigprocmask` first. The mask is the thread's, and a child and a
program it executes keep it.

There is no eventfd or timerfd: a loop sleeps in its wait's time limit
and nothing else wakes it (D480).

### Terminals and record locks

A terminal is the kernel's own `terminal_record`, `struct termios`,
smaller than the C library's. `ioctl` reads and sets it with `tcgets`,
`tcsets`, `tcsetsw` and `tcsetsf`.

These are the generic architecture's, which x86-64, arm64 and RV64
share:

- the `terminal_record`'s mode bits, `vmin` and `vtime`;
- `window_record`, `tiocgwinsz` and `tiocswinsz`;
- the pseudo-terminal requests `tiocsptlck`, `tiocgptpeer` and
  `tiocgptn`.

`lock_record` is the kernel's `struct flock` on a 64-bit architecture.

### The static entry

`_landin_start` reads `argc`, `argv`, the environment and the auxiliary
vector from the initial stack, and calls `main` as C's runtime would. No
C library initialisation runs and there is no thread-local storage.
`environment` and `auxiliary` report what that entry found.

Before `main` it holds the processor to the executable's CPU feature
level, as a loader holds an x86-64 executable to its ISA note:

| Architecture | Checked with |
|---|---|
| x86-64 | `cpuid` and the operating system's enabled state |
| arm64 | AT_HWCAP |
| RV64 | `riscv_hwprobe` |

A processor without a feature of the level ends the process with status
127 and one line on standard error naming the level, the missing feature
and the baseline's `--level`, the build that runs on such a processor
(D5156). The baseline checks nothing. `level`, `read_cpu_words` and
`missing_feature` expose the check.

### Started by the C runtime

When the C runtime started the program instead, under `--link=libc`,
`adopt_start` takes the environment and the auxiliary vector from the
`argc`, `argv` and `envp` C's `main` was given, which `platform/posix`'s
argument initializer passes it. A static program's initializer makes no
such call, so its image does not hold `adopt_start` unless the program
calls it itself.

It takes them only when they are laid out as the kernel lays out the
initial stack:

- `argv` above the calling frame;
- `envp` right after `argv`'s null;
- every string above the tables;
- a vector ending in AT_NULL within 64 entries and before the lowest
  string;
- AT_PAGESZ a power of two of at least 4096;
- AT_RANDOM's bytes between the vector and the strings.

Nothing above the lowest string is read.

Tables a C `main` built itself, or C's `environ` after it changed, are
not taken. Then `environment` and `auxiliary` find nothing, and
`page_size` is 4096, as before.

[Executable example](../compiler/tests/fixtures/runtime/linux-system-calls/main.ldn)

## platform/linux/numbers

Every Linux system call's number on x86-64, arm64 and RV64, generated
from a pinned kernel release.

Each number is its call's name in the kernel's table followed by
`_number`, `numbers.getpid_number` for one, so no number can take a
reserved word's spelling. Give it to `linux.system_call`. A call the
running kernel lacks returns minus ENOSYS.

It is a module of its own, apart from `platform/linux`, so that a program
making no raw call does not compile a thousand declarations. Its scope is
`platform/linux`'s, and on Darwin, FreeBSD and Windows it declares
nothing.

The numbers are the kernel's own. `scripts/linux_syscalls.py` reads them
from each architecture's table, with the ABIs that architecture's 64-bit
build selects, x32's excluded. The file's header names the release and
its SHA-256, and nothing in it is written by hand.

A new typed wrapper in `platform/linux` needs no download:

- `scripts/linux_syscalls.py` with no release named holds this file to
  being its own rendering, and writes the wrappers' numbers from it;
- `--check` says whether they are current;
- the release is needed only to change the pin.

[Executable example](../compiler/tests/fixtures/runtime/linux-system-calls/main.ldn)

## platform/linux/vdso

The vDSO, the small shared object Linux maps into every process, and the
functions found in it, raw.

It is a submodule of `platform/linux`, so a program that never reads a
clock this way does not carry it. It declares nothing on Darwin and
FreeBSD.

The kernel's vDSO is found through the auxiliary vector's
AT_SYSINFO_EHDR.

| Call | What it does |
|---|---|
| `vdso.kernel_image` | The vDSO's bytes as far as its first load segment reaches: the image the kernel mapped. |
| `vdso.find` | Find a global or weak function by name and version in any image of a 64-bit little-endian ELF object, through its program headers, dynamic table, DT_HASH or DT_GNU_HASH, symbols and version definitions. |
| `vdso.symbol` | The function's address. |
| `vdso.clock_symbol`, `vdso.clock_version` | The name and version of its `clock_gettime`. |
| `vdso.clock_gettime` | That function's C type. |

| Architecture | `clock_gettime` in the vDSO |
|---|---|
| x86-64 | `__vdso_clock_gettime` of `LINUX_2.6` |
| arm64 | `__kernel_clock_gettime` of `LINUX_2.6.39` |
| RV64 | `__vdso_clock_gettime` of `LINUX_4.15` |

Every offset is held to lie within the image before a byte is read, so a
malformed, truncated or foreign image finds nothing and never traps.
A copy of the real one, damaged byte by byte, shows it.

### What the parser costs

The parser has a size. On Linux x86-64 its functions are 9.5 KB of a
static program at `--optimize size` and 12.1 KB at `speed`.

Reading a clock through `platform/posix` brings them with the clock
path, the errno table and the auxiliary-vector lookup. That grows the
program's text by 16.7 KB and 19.9 KB, against 5.9 KB for a program that
reads none.

A size-bound Linux program that needs a clock and not that speed can
call `linux.clock_gettime`, the system call, itself, and carry none of
it.

[Executable example](../compiler/tests/fixtures/runtime/linux-vdso/main.ldn)

## platform/kqueue

kqueue, the event interface Darwin and FreeBSD share, through their C
libraries, raw: a failure is -1 with the reason in `libc.errno_cell`.

Every declaration is Darwin's and FreeBSD's. The module's scope is every
hosted system, as `platform/linux`'s is, so a provider written once
imports both. On Linux and Windows it declares nothing (D481, D2267).

| Name | What it is |
|---|---|
| `kqueue` | Make a queue. It is not inherited by a child `fork` makes; set `libc.fd_cloexec` with `libc.fcntl` so a program executed does not keep it. |
| `kevent` | Make the changes given, then wait for events or a `libc.timespec` limit; `none_given` for no changes, no room or no limit. A change that fails comes back as an event with `ev_error` and the errno in its datum. |
| `change` | A change record: an identifier, a filter, flags, filter flags and a datum. |
| `event_record` | `struct kevent`: what is watched, the filter, the flags, the filter's flags, its datum and a word handed back with each event. |
| `evfilt_read`, `evfilt_write`, `evfilt_signal`, `evfilt_proc`, `evfilt_timer` | Filters: readiness, a signal, a process's end with `note_exit`, a timer. |
| `ev_add`, `ev_delete`, `ev_enable`, `ev_disable`, `ev_oneshot`, `ev_clear` | Change flags. |
| `ev_eof`, `ev_error` | Reported flags. |
| `note_seconds`, `note_useconds`, `note_nseconds`, and FreeBSD's `note_mseconds` | A timer's unit; with none it is milliseconds. |

The queue records a signal it watches even when the signal is ignored or
blocked. The signal is still delivered as its disposition says, so a
program ignores or blocks it.

Facts that differ between the two systems:

| Fact | Darwin | FreeBSD |
|---|---|---|
| `event_record` | 32 bytes | 64 bytes, with four extension words |
| `note_useconds`, `note_nseconds` | 2, 4 | 4, 8 |

[Executable example](../compiler/tests/fixtures/runtime/kqueue-events/main.ldn)

## platform/browser

On `wasm32-browser`, the JavaScript host supplies standard input, output
and error as handles 0, 1 and 2. `read` and `write` take a handle, byte
offset and count. They return the transferred count or `0xffffffff` on
error. A nonempty read returns zero at EOF. `try_read` can also return
`0xfffffffe` while input is pending. The host checks the entire range
against shared memory before copying.

Use `hosted/events` for operations that let other fibres run. Its clock
reads monotonic nanoseconds through `now`. When the round has no ready
work, `delay` lets the Worker return to the event loop.

The thread provider uses `start` to admit a prepared stack and `join` to
wait for its Worker. The fibre and thread providers call `finish` only
immediately before a terminal stack switch. A regular yield must keep
its continuation.

[Executable example](../compiler/tests/fixtures/runtime/thread-runs-fibres/main.ldn)

The browser test runner builds this shared example for a Worker.
A thread runs two fibres. After joining the thread, the caller checks
the order in which the fibres wrote their letters.

## platform/wasi

WASI Preview 1 calls take descriptors, lengths and byte offsets into
linear memory. A call returns zero on success or a WASI error number.
The two memory operations report page counts. Each page holds 64 KiB.

Use `hosted/system` for arguments, environment, paths and descriptors,
`hosted/blocking` for stream I/O and `hosted/heap` for allocation. The
runtime grants access to paths by preopening directories. A relative
path such as `input.txt` uses the directory preopened as `.` unless a
more specific mount matches. An absolute path needs a matching mount.
If a preopen name exceeds 4,096 bytes and is no longer than the path,
the provider cannot check whether it wins. It refuses the operation with
`io.io_failed` and Preview 1 errno 37 (ENAMETOOLONG) before using any
directory. The runtime enforces each directory's rights.

All hosted targets can import this module. Only `wasm32-wasi` sees its
declarations.

[Executable example](../compiler/tests/fixtures/runtime/library-system-arguments/main.ldn)

On WASI this program reads arguments through `hosted/blocking`. If its
settings file is absent under the preopened directory, the program
reports WASI error 44 and continues with defaults.

## platform/windows

Windows' own interface under the Windows x64 C convention, raw: a call
that fails returns the system's failure value and leaves the reason for
`last_error`. It is what the hosted providers are written over on
Windows, as they are over `platform/posix` elsewhere.

The module holds the process entry every Windows executable starts at,
which refine links into each one whether or not the program imports the
module. No C runtime is linked. Every hosted system may import the
module, and off Windows it declares nothing.

Each facility has a file of its own, which names the library it links
with `linker.library`:

| File | What it holds | Links |
|---|---|---|
| `windows.ldn` | The entry, the argument and environment root, handles, the error codes, `VirtualAlloc` and `VirtualFree`. | kernel32 |
| `level.ldn` | The CPU feature level the entry holds the processor to: `level`, `read_cpu_words` and `missing_feature`. | |
| `wide.ldn` | The conversion between a host string and the system's 16-bit units, and `terminate`, which makes the terminated wide string a call takes. | |
| `files.ldn` | Files, directories and the console. | |
| `processes.ldn` | Child processes, pipes, events and waiting on them. | |
| `time.ldn` | The wall clock, the performance counter, sleeping and `BCryptGenRandom`. | bcrypt |
| `threads.ldn` | Threads, and `WaitOnAddress` with its wakes. | synchronization |
| `memory.ldn` | What `VirtualQuery` says of a region, the page and the 64 KiB unit of reservation. | |
| `completion.ldn` | I/O completion ports, the job a child's end is learned through, and the console's control events. | |

Windows Sockets is the module `platform/windows/sockets`, below.

A Windows host string, a `text.os_string`, is WTF-8: UTF-8 for every
well-formed name, with a lone surrogate as the three bytes UTF-8 would
give its value. So every name the system gives survives the trip to
bytes and back.

| Name | What it is |
|---|---|
| `_landin_start` | The process entry. It holds the processor to the image's level, reads `GetCommandLineW` and the environment block, splits the command line as Microsoft's C runtime does, keeps the vectors as the process's argument root, calls the program's `main` and ends the process with `ExitProcess`, main's result the exit code's 32 bits. |
| `arguments`, `environment` | What the entry found, read as `platform/posix`'s are. |
| `level`, `read_cpu_words`, `missing_feature` | The CPU feature check, as `platform/linux`'s. |

An image built above its family's baseline level checks the processor
before anything else. One without a feature of the level writes
`landin: this executable needs LEVEL, and the processor lacks FEATURE; a
build with --level=BASELINE runs on it` to standard error and ends with
status 127, as a static Linux executable does. On x86-64 the check reads `cpuid` through `platform/x86_64`. On
arm64 `IsProcessorFeaturePresent` answers for LSE and CRC32; nothing
Windows documents reports RDM, armv8.1-a's third feature, so it is not
checked.

Every program of the Windows corpus starts at the entry, the first
example among them, which imports nothing and ends with its status. The
second starts the command processor `ComSpec` names, with pipes for its
three streams.

[Executable example](../compiler/tests/fixtures/runtime/add-exits-with-its-sum/main.ldn)

[Running programs on Windows](../compiler/tests/fixtures/runtime/windows-run-programs/main.ldn)

## platform/windows/sockets

Windows Sockets, ws2_32's calls, and iphlpapi's interface names, raw,
under the Windows x64 C convention: making, binding, connecting and
closing sockets, sending and receiving, their options, `select`, and the
overlapped calls `WSARecv`, `WSASend`, `WSARecvFrom` and `WSASendTo`,
with `ConnectEx` and `AcceptEx` reached through `WSAIoctl`. A call that
fails returns `socket_error` or `invalid_socket` and leaves the reason for
`socket_last_error`; `started` makes the one `WSAStartup` call a process
needs before its first socket.

It is a module of its own because refine links `platform/windows` into
every Windows program. Its calls' C names are `send`, `connect` and
`bind`, which a program may give its own C code, so only a program that
imports this module, as the hosted network providers do, has them
declared (D2281). Every hosted system may import it, and off Windows it
declares nothing.

[Executable example](../compiler/tests/fixtures/runtime/network-echo/main.ldn)

## platform/c

C scalar spellings for the target's C ABI, on every target whose C ABI is
enabled: the four LP64 ones, the two Windows LLP64 ones (x64 and arm64)
and Cortex-M's ILP32 AAPCS32.

LP64, LLP64 and ILP32 are data models, not architectures:

- Under LP64, C `int` is 32 bits while `long` and pointers are 64, as on
  every 64-bit Unix.
- Under Cortex-M's ILP32, all three are 32 bits.
- Windows' LLP64 keeps `long` at 32 bits with 64-bit pointers.
- RV32's and Xtensa's ILP32 ABIs are not admitted: the compiler
  describes them but does not enable them.

The C ABI, the application binary interface, depends on the operating
system as well as the architecture. So the compiler names it with one
fact per ABI rather than reading it from `compiler.arch` or the pointer
width:

| Target | ABI fact | Plain `char` |
|---|---|---|
| `linux-x86-64`, `freebsd-x86-64` | `compiler.c_sysv_lp64`: the System V AMD64 ABI | `i8` |
| `darwin-arm64` | `compiler.c_darwin_lp64`: Apple's arm64 variant of AAPCS64 | `i8` |
| `linux-arm64`, `freebsd-arm64` | `compiler.c_aapcs64_lp64`: the standard AAPCS64 | `u8` |
| `linux-rv64` | `compiler.c_riscv_lp64d`: RISC-V LP64D, LP64 with double-precision float registers | `u8` |
| `cortex-m0`, every level | `compiler.c_aapcs32`: AAPCS32, its VFP variant when the device description has a float unit | `u8` |
| `windows-x86-64` | `compiler.c_win64_llp64`: the Windows x64 convention, LLP64 | `i8` |
| `windows-arm64` | `compiler.c_windows_arm64_llp64`: Microsoft's arm64 variant of AAPCS64, LLP64 | `i8` |

Darwin and Linux share `compiler.arch == arm64` and still disagree on
`char`, which is why the fact names the ABI.

The other aliases differ only in `long`:

| Alias | LP64 | AAPCS32 | Windows' LLP64 |
|---|---|---|---|
| `c_int` | `i32` | `i32` | `i32` |
| `c_long` | `i64` | `i32` | `i32` |
| `c_longlong` | `i64` | `i64` | `i64` |
| `c_size` | `usize`, 64 bits | `usize`, 32 bits | `usize`, 64 bits |

The aliases keep ordinary Landin scalar identity; `c_char` is a numeric
byte and never a Unicode scalar.

On Cortex-M a variadic C function is not called; import a fixed-arity C
function that calls it instead.

[Executable example](../compiler/tests/fixtures/runtime/r440-c-aliases/main.ldn)

## platform/cortex_m

M-profile interrupt masking, waiting and memory barriers.

- Save the mask from `disable_interrupts` and restore it, including on
  early returns.
- NMI (the non-maskable interrupt) and HardFault are not masked.
- Waiting can wake spuriously.
- Barriers do not prove completion of a device protocol or supply a
  lifetime discipline for DMA (direct memory access).

[Executable example](../environments/cortex-m/probes/core-cpu.ldn)

## platform/cortex_m/crypto

Use `stm32h753` with RCC, HASH and CRYP bases or `rp2350` with RESETS
and SHA256. The RP2350 constructor returns the portable provider if
reset release times out, so test `p.sha <> 0` for the engine. [Board checks](crypto-verification.md#board-peripherals)
run this selection with the shared vectors.

[Executable example](../scripts/crypto/peripherals/devices/stm32h753.ldn)

## platform/riscv/crypto

Use `rp2350` for Hazard3, `esp32c3` with SYSTEM or `esp32c5` with PCR.
Pass the engine bases in the order shown in the declaration.
[Board checks](crypto-verification.md#board-peripherals) run this
selection with the shared vectors.

[Executable example](../scripts/crypto/peripherals/devices/esp32c5.ldn)

## platform/xtensa/crypto

Use `esp32` with DPORT or `esp32s3` with SYSTEM, followed by the SHA,
AES and RSA bases. [Board checks](crypto-verification.md#board-peripherals)
run this selection with the shared vectors.

[Executable example](../scripts/crypto/peripherals/devices/esp32s3.ldn)

## platform/cortex_m/l1

The Cortex-M7's level 1 caches as `core/cache`'s provider, on a cached
profile.

A cached profile is one whose description declares
`compiler.cache("armv7-m-l1", 32)`, the STM32H753's
`descriptions/stm32h753_cached` among the chips refine supports. Reset
has enabled the caches and the entry's return disables them; a program
does neither.

| Call | What it gives |
|---|---|
| `l1.new()` | The handle, its line the description's, 32 bytes. |
| `l1.geometry()` | CCSIDR, the data cache's sets, ways and line. |

Each operation writes every line's address to the System Control Block's
by-address register between two completion barriers, then issues ISB.

Elsewhere on an M-profile target the module declares nothing, and a call
says it is a cached profile's. A program that maintains no cache does not
import it, and its image carries none of `core/cache`.

[Executable example](../compiler/tests/board/stm32h753_cached/app/main.ldn)

## platform/riscv

RV32 machine-mode interrupt masking, the core's own interrupt lines,
waiting and memory barriers, declared on `rv32` alone.

- Save the state from `disable_interrupts` and restore it, including on
  early returns: `restore_interrupts` sets mstatus.MIE again only if it
  was set.
- `enable_lines` and `disable_lines` write `mie`, the machine software,
  timer and external interrupts on the cores that have them. An ESP32's
  CPU lines are enabled through its interrupt matrix or CLIC, which are
  the chip's generated modules.
- Waiting can wake spuriously.
- Barriers do not prove completion of a device protocol or supply a
  lifetime discipline for DMA (direct memory access).

[Executable example](../compiler/tests/fixtures/runtime/library-platform-riscv/main.ldn)

## platform/xtensa

Windowed Xtensa interrupt masking, enabled and pending CPU lines, the
cycle counter, waiting and memory barriers, declared on `xtensa` alone.

Masking:

- Save the PS from `disable_interrupts` or `mask_level_one` and restore
  it in reverse order, including on early returns.
- `mask_level_one` leaves higher-priority interrupts enabled; it may
  only raise the current level from zero or one.
- Masking does not stop exceptions, NMI (the non-maskable interrupt) or
  the debugger.

Device descriptions route peripheral sources through the interrupt matrix
to the CPU lines that `set_enabled_lines` selects.

Waiting and barriers:

- `wait_for_interrupt` enables ordinary interrupts and may wake
  spuriously. Recheck the condition after waking.
- Barriers order accesses; they do not prove a peripheral operation
  completed.

[Executable example](../compiler/tests/fixtures/runtime/library-platform-xtensa/main.ldn)

## platform/x86_64

What an x86-64 processor says of itself, `cpuid` and `xgetbv`, and each
CPU feature level's features, declared on `x86_64` alone. The Linux and
Windows process entries hold the processor to the executable's level
with it, and each gives the same names itself.

| Name | What it is |
|---|---|
| `cpu_words` | `cpuid` leaf 1's ecx, leaf 7's ebx and leaf 0x80000001's ecx, and XCR0's low half when the level needs AVX state. |
| `read_cpu_words` | The words this processor gives. |
| `level` | The level the executable was built for: `x86-64-v1` to `x86-64-v4`. |
| `missing_feature` | The first of the level's features the words lack, or `""`. |

[Executable example](../compiler/tests/fixtures/runtime/linux-level-check/main.ldn)

## platform/riscv/hazard3

Hazard3's external interrupt controller, the RP2350's RISC-V cores'.

| Calls | What they do |
|---|---|
| `enable_irq`, `disable_irq` | Write meiea. |
| `force_irq`, `clear_forced_irq` | Write meifa, which makes an IRQ pending as if its source had asserted it. |

The compiler's dispatch reads meinext and calls slot 16 + IRQ. Enabling
the IRQ, and `mie`'s external line through `platform/riscv`, is the
program's.

[Executable example](../compiler/tests/fixtures/positive/library-platform-riscv-hazard3/main.ldn)
