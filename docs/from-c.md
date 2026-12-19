# Landin for C programmers

This page has two halves. The first shows what to write in place of C's
habits. The second is a lookup that gives the Landin form of each C habit.

The page assumes that you write C and have read
[the first program](../README.md#your-first-program).
[The tour](../tour.md) teaches the language itself.

A C programmer reaches for the same few things first: `main` and `exit`,
`printf`, `malloc`, `errno`, strings, a header and a `#define`. The lookup
gives the Landin form of each. Every entry shows the C form, then the
Landin form, and gives the reason where Landin differs on purpose.

The lookup is ordered by how soon you are likely to need each entry:
[what nearly every program reaches for first](#the-first-things-you-reach-for),
then [everyday C](#everyday-c), then the habits that stand
[close to the machine](#close-to-the-machine).

The page says plainly where Landin has no answer yet. The entry then says
what to write today, and [What has no answer yet](#what-has-no-answer-yet)
lists those gaps together.

Every Landin block on this page is checked and compiled together with the
others as one module, for Linux, macOS and FreeBSD, so a block may use a
name that another block declares. No block is run as a program of its
own.

## Write Landin, not C in Landin

C makes you encode things that the compiler cannot see:

- an out pointer for a second result
- `-1` for "not found"
- a pointer and a length passed apart
- a `typedef` that mixes freely with its base
- a flag variable to escape two loops
- a label to jump to for cleanup
- I/O that any function can reach
- a heap that every function reaches for

Landin has a direct form for each, and the entries below take them in this
order. The compiler checks the first six. The last two, passing the I/O
handle and the allocator, are conventions that it does not check. Each
entry points to the tour entry that explains it, and [the tour](../tour.md)
is where the rest of them are.

### Several results, not out parameters

```c
void split_seconds(unsigned total, unsigned *minutes, unsigned *seconds);
```

```landin
--- A duration split into minutes and the seconds left over.
split_seconds: (total: u32) -> (minutes: u32, seconds: u32) =
    minutes = total / 60
    seconds = total % 60
end split_seconds

minutes_only: (total: u32) -> (whole_minutes: u32) =
    (minutes, _) := split_seconds(total)
    whole_minutes = minutes
end minutes_only
```

A function returns as many named results as it needs [0920]. The compiler
checks that each one is set on every path that returns successfully; a
path that fails returns no results [0930]. The caller takes the
results apart by name and ignores the rest with `_` [0990]. Nothing is
passed by address, so nothing can be left unwritten.

### Failures, not sentinel values

```c
int index_of(const unsigned *items, size_t n, unsigned wanted); /* -1: absent */
```

```landin
not_present: atom

--- Where `wanted` first appears in `items`.
index_of: (items: []u32, wanted: u32) -> (index: usize) ! not_present =
    for item, position in items do
        if item == wanted then
            index = position
            return
        end if
    end for
    fail not_present
end index_of
```

"Not found" is a failure that the signature declares, `! not_present`
[0940]. It is not a value of the result's own type, which a caller can
forget to test. The caller writes `try`, a fallback such as `else 0`, or a
handler; ignoring the failure is an error.

In `index_of` the failure comes after the `for` loop. A match returns from
inside the loop, so the code after it runs only when the loop ran out
[1170].

### Slices, not a pointer and a length

```c
uint8_t byte_sum(const uint8_t *bytes, size_t n);
```

```landin
--- The byte sum of a block, wrapping on purpose.
byte_sum: (bytes: []u8) -> (sum: u8) =
    sum = 0
    for byte in bytes do
        sum +%= byte
    end for
end byte_sum

header_sum: (packet: []u8) -> (sum: u8) =
    sum = byte_sum(packet[0..<4]) -- traps if the packet is shorter
end header_sum
```

A slice is a pointer and its length in one value, and by default every
index is checked against that length [0570]. An index outside it traps
before any address is computed, and an index into a fixed array that is
written as a literal and is outside it is refused when compiling. The
compiler may omit a check that it has proved cannot fail. Inside an
`unchecked` region the run-time index and slice checks of arrays and slices
are suppressed, whether proved or not; text boundaries and what the
compiler refuses when compiling stay checked [1120]. `packet[0..<4]` is a
view of the first four bytes, not a copy.

Ordinary integer arithmetic in a function body traps on overflow, even with
literal operands [0300]. `+%`, `-%` and `*%` wrap. So a checksum says that
it wraps, and a counter that overflows is caught. Float arithmetic follows
IEEE 754 and does not trap.

### Types that mean something, not `typedef`

```c
typedef int32_t celsius;      /* any int32_t fits, any int32_t mixes */
typedef uint8_t fill_level;   /* 0 to 100, by convention */
```

```landin
celsius: type = distinct i32
fahrenheit: type = distinct i32
fill_level: type = distinct u8

to_fahrenheit: (c: celsius) -> (f: fahrenheit) =
    f = fahrenheit(i32(c) * 9 / 5 + 32)
end to_fahrenheit

over_full: atom

--- How full a tank is, failing above 100.
tank_level: (litres: u32, capacity: u32) -> (level: fill_level) ! over_full =
    share := litres * 100 / capacity
    fail over_full when share > 100
    level = fill_level(u8(share))
end tank_level
```

A `distinct` type has its base's representation but not its arithmetic. A
`celsius` therefore never meets a `fahrenheit` or a bare `i32` without a
conversion you can see [0650]. Equality and ordering do carry over from the
base, and so do the bit operations when the base is unsigned.

There is no range type. A `fill_level` is a distinct type that `tank_level`
makes: it checks once, fails with `over_full` above 100, and whatever takes
a `fill_level` afterwards trusts it [0660]. The language does not stop other
code writing `fill_level(200)`; converting only inside the checking function
is a habit you keep.

A distinct type costs nothing at run time: it adds no storage and no
check of its own. Here `tank_level` tests the percentage against 100, and
the ordinary rules for multiplication, division and conversion also
apply.

That one test is not all the care this input needs. The example expects a
`capacity` above zero and a `litres * 100` that fits a `u32`: a zero
`capacity` or a product that overflows traps, which stops the program. The
division also truncates, so 201 litres in a tank of 200 gives 100 and
passes.

### Labelled loops, not flags and `goto`

```c
int found = 0;
for (int r = 0; r < 4 && !found; r++)
    for (int c = 0; c < 4; c++)
        if (grid[r][c] == 0) { found = 1; break; }
```

```landin
--- Whether any row of the grid holds a zero.
has_zero: (grid: [4][4]u8) -> (found: bool) =
    found = false
    rows: for row in grid do
        for cell in row do
            if cell == 0 then
                found = true
                break rows
            end if
        end for
    end rows
end has_zero
```

A loop can carry a label, and `break` and `continue` name the loop they
leave [1180].

A `for` walks an array, a slice or a range directly. It gives the position
as well when you ask for it, as in `for item, position in items` [1150].

### `defer`, not cleanup labels

```c
uint8_t *block = malloc(n);
if (block == NULL) return -1;
if (copy_in(block, bytes, n) < 0) goto out;
sum = byte_sum(block, n);
out:
    free(block);
```

```landin
import core/mem

--- The byte sum of `bytes` copied into a scratch block, which is freed on
--- every way out, the failing ones included.
scratch_sum: (provider: type is mem.allocator, memory: provider, bytes: []u8)
             -> (sum: u8) ! mem.out_of_memory | mem.out_of_bounds =
    mut block := try mem.allocate_bytes(memory, lenof bytes)
    defer mem.release_bytes(memory, block)
    try mem.copy(mem.bytes(block), bytes)
    sum = byte_sum(mem.bytes(block))
end scratch_sum
```

`defer` puts the cleanup beside what it cleans up. The cleanup runs however
the block is left: by falling through, by `return`, or by a `try` that
fails [1100]. Several run in the reverse of their order, which is the
ladder of labels that C writes by hand. [`goto` cleanup](#goto-cleanup)
below closes two files that way. A trap is the exception: it stops the
program without unwinding, so no cleanup runs.

### Passed capabilities, not global I/O

```c
size_t count_lines(FILE *source);   /* and anything else can call fopen */
```

```landin
import core/io

--- Count the lines a reader gives: a file, a pipe or a test's fake.
count_lines: (provider: type is io.reader, host: provider, source: io.file)
             -> (lines: usize) ! io.io_failed =
    lines = 0
    mut block: [512]u8 = zeroed
    loop do
        count := try io.read(host, source, block)
        break when count == 0
        for byte in block[0..<count] do
            if byte == u8('\n') then lines += 1 end if
        end for
    end loop
end count_lines
```

A provider is the value that supplies I/O or another host service, passed
in as a capability. Create the provider in `main` and pass it down [1660],
rather than making one where you need it. Then the signature says what a
function was passed, and a test can hand the function a fake. This is a
convention, not a rule: any hosted function may call `blocking.new()`
itself, and the compiler does not stop it [1680]. The signature is
therefore no bound on what a function reaches; a caller relies on the
convention.

The same `count_lines` reads a file, standard input, a pipe, or a fake in
a test, with no mocking framework. To test a function over files, use
`fake.volume` from `core/io/fake`. To run a whole program over memory, use
`io.memory_over`: it makes the memory world, which is firmware's own world
rather than a fake.

### An allocator you pass, not a global heap

```c
uint8_t *duplicate(const uint8_t *bytes, size_t n);   /* always malloc */
```

```landin
import core/mem

--- A copy of `bytes` in whatever memory the caller passes, which the
--- caller gives back with `mem.release_copy(memory, copy)`.
duplicate: (provider: type is mem.allocator, memory: provider, bytes: []u8)
           -> (copy: []mut u8) ! mem.out_of_memory =
    copy = try mem.allocate_copy(memory, bytes)
end duplicate
```

A function that allocates takes the allocator as a parameter. Its caller
therefore decides where the memory comes from: the heap, an arena over a
buffer in its own frame, or a test's allocator that fails on purpose
[1360]. Containers do not keep an allocator either: each call that grows a
container is given it.

Like passing capabilities, this is a convention that the compiler does not
check. [`malloc` and `free`](#malloc-and-free) shows the heap and an arena
serving the same function.

## The first things you reach for

### `main` and `exit`

```c
int main(int argc, char **argv) {
    if (argc < 2) { fputs("usage: tool FILE...\n", stderr); exit(2); }
    ...
    return 0;
}
```

```landin
import core/io
import hosted/blocking

public main: () -> (code: i32) =
    host := blocking.new()
    code = 2
    if io.arguments_length(host) == 0 then
        io.write(host, io.err(host), "usage: tool FILE...\n") else none
        return
    end if
    print_arguments(host) else begin
        code = 1
        return
    end
    code = 0
end main
```

`main` returns the exit status, and an early `return` is how a program
leaves [1650]. Leaving through `main` runs every `defer` on the way out.
There are no destructors and no `atexit`, so nothing flushes a buffered
writer for you. A later write that needs the room may write the earlier
bytes; flush what remains before returning.

On POSIX systems, which are Linux, macOS and FreeBSD, `posix.exit` from
`platform/posix` ends the process at once, as C's `_exit` does:

```landin
import platform/posix

--- Stop the program from wherever it is, with status 2.
give_up: () -> noreturn =
    posix.exit(2)
end give_up
```

Nothing runs after it, neither a `defer` nor a flush. It therefore suits
only a program with nothing left to clean up.

### `printf`

```c
printf("%s: %u items\n", name, count);
```

```landin
import core/io
import core/text
import hosted/blocking

--- Write a name and a count to standard output in one call.
report: (host: blocking.host, name: utf8, count: u32)
        -> none ! io.io_failed | text.invalid_format =
    try io.write_format(host, io.out(host), "{}: {} items\n",
                        [any(addr name), any(addr count)])
end report
```

`io.write_format` fills each `{}` with the next value [1370] [1380] and
writes the line to the file it is given, here standard output. It formats
into 128 bytes on its own stack, so a line that fits is one write to the
provider and a longer line goes out in pieces. Nothing is allocated.

Nothing runs at compile time, so the template is checked against the
values when the call runs [1540]. A mismatch is `invalid_format`, which
writes nothing, rather than undefined behaviour.

A program that prints many lines makes one buffered writer and passes it
down, much as C buffers `stdout`. The writer gathers the output in a buffer
of yours. It writes that output when a later `io.format` needs the room or
when you flush, so buffering can combine many lines into one write. How
many system calls that is depends on the provider, which may be memory.
`io.format` fills a template into the writer. A flush may take several
calls to the provider: it writes until the buffer is empty or a write
fails, and after a failure the writer keeps the bytes not yet written.
Flush the writer on the way out, because no destructor does it for you
[1100]:

```landin
import core/io
import core/mem
import core/text
import hosted/blocking

--- Many lines through one buffered writer: made once, passed down or used
--- in place, and flushed at the end.
print_report: (host: blocking.host, names: []utf8)
              -> none ! io.io_failed | mem.out_of_memory | text.invalid_format =
    mut storage: [4096]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none
    mut count: u32 = 0
    for name in names do
        inc count
        try io.format(out, "{}: {} items\n", [any(addr name), any(addr count)])
    end for
    try io.flush(out)
end print_report
```

A placeholder can say how its value is written, in Rust's spelling
rather than C's letters, since the value says its own type. The C forms
here are the nearest analogies, not exact equivalents: `{:5}` is like
`%5u`, `{:<10}` like `%-10s`, `{:05}` like `%05d`, `{:x}` like `%x`,
`{:#x}` like `%#x`, `{:.2}` like `%.2f` and `{:.3e}` like `%.3e`. A width
counts Unicode scalar values. A positive exponent omits C's plus sign,
as in `e23`; a negative one keeps the minus, as in `e-324`. A fixed number of decimals is the exact value rounded once, as
`printf("%.2f")` writes it. A placeholder has no named or positional
argument, and takes no width or precision from an argument:

```landin
import core/io
import core/mem
import core/text
import hosted/blocking

--- `printf("%-10s %5u %8.2f\n", name, count, share)`: the name left in
--- ten columns, the count right in five and the share to two places in
--- eight.
report_aligned: (inout out: io.buffered_writer(blocking.host), name: utf8,
                 count: u32, share: f64)
                -> none ! io.io_failed | mem.out_of_memory | text.invalid_format =
    try io.format(out, "{:<10} {:5} {:8.2}\n",
                  [any(addr name), any(addr count), any(addr share)])
end report_aligned
```

A plain `{}` writes a float as the shortest text that reads back as the
same value, `0.1` rather than `%f`'s `0.100000`. [The library
reference](library.md#formatting) lists every part of a placeholder.

### `malloc` and `free`

```c
struct point *cell = malloc(sizeof *cell);
if (cell == NULL) return -1;
free(cell);
```

```landin
import core/arena
import core/mem
import hosted/heap

point: type = struct
    x: i32
    y: i32
end point

--- Allocate a point, move it and free it, through the caller's allocator.
moved_point: (provider: type is mem.allocator, memory: provider, start: point)
             -> (x: i32) ! mem.out_of_memory =
    cell := try mem.allocate_item(memory, start)
    defer mem.release_item(memory, cell)
    cell.val.x += 1
    x = cell.val.x
end moved_point

from_heap_or_arena: () -> (sum: i32) ! mem.out_of_memory =
    origin: point = (x: 0, y: 0)
    sum = try moved_point(heap.new(), origin)
    mut backing: [64]u8 = zeroed
    mut state: arena.space = zeroed
    scratch := arena.over_unchecked(state, addr backing[0], 64)
    sum += try moved_point(scratch, origin)
end from_heap_or_arena
```

No function is handed a heap without asking. By the library's convention,
code that allocates takes an allocator as a parameter, so the same code
runs on the heap, in an arena over a buffer, or under a failure injector in
a test [1360]. The signature says which allocator was passed; it is not a
bound, because any hosted function may call `heap.new()` itself. A failed
allocation is `out_of_memory`, which the caller must handle.

Nothing is freed for you: Landin has no garbage collector and no
destructor. A free goes in a `defer` [1100]. An arena gives everything back
at once [0820].

### `errno`

```c
int fd = open("settings.conf", O_RDONLY);
if (fd < 0) { if (errno == ENOENT) return 0; return -1; }
```

```landin
import core/io
import core/mem
import core/text
import hosted/blocking

--- Whether the settings file is there; any other failure is the caller's.
settings_present: (host: blocking.host)
                  -> (present: bool)
                  ! io.no_access | io.is_a_directory | io.io_failed =
    present = false
    path := text.os_string_over("settings.conf")
    opened := io.open_read(host, path) else (problem)
        match problem
            mem.not_found: return
            io.no_access: fail io.no_access
            io.is_a_directory: fail io.is_a_directory
            io.io_failed: fail io.io_failed
        end match
    end
    io.close(host, opened) else none
    present = true
end settings_present
```

A function that can fail declares its failures as a set of atoms after `!`.
A caller handles them with `else` or passes them on with `try` [0940]
[1030]. Nothing is set behind your back and nothing can be forgotten: a
call that can fail and is neither handled nor passed on is a compile error.
Where a problem is visible in what you already hold, the advice is to
check for it and carry on rather than fail; input with no usable answer
may still be a failure, and what depends on the world, such as a missing
file, is one [0950].

The errno is still there when a log wants it. Read
`blocking.last_errno(host)` straight after the failed call, because the
provider's next call clears it. It gives the number that the failed call
set: `errno` on POSIX systems, a Preview 1 errno number on WASI, and the
Win32 or Winsock last-error code on Windows. Zero means that the last
call reported no errno. `platform/posix` names every errno as an atom.

For a person, `compiler.summary(problem)` turns a failure into a short
phrase, the one its atom's doc comment begins with: it is Landin's
`strerror`. It needs no import, and it words a program's own atoms too.

### `char *` strings

```c
const char *greeting = "héllo";
```

```landin
greeting: utf8 = "héllo"
greeting_bytes: []u8 = "héllo" -- six bytes; the NUL is not counted

spaces_in: (line: utf8) -> (count: u32) =
    count = 0
    for character in line do
        if character == ' ' then inc count end if
    end for
end spaces_in
```

Text is a view with its length, never a pointer to a NUL. Use `utf8` for
validated text, `[]u8` for bytes, and `cstring` only for C [0260] [0600]. A
literal still ends in a NUL that nobody counts, so it passes to C for
nothing.

Traversing `utf8` gives each Unicode scalar value as a `u32`, which is what
`' '` is [0250]. What a reader sees as one character may span several of
them.

### `argc` and `argv`

```c
for (int i = 1; i < argc; i++) puts(argv[i]);
```

```landin
import core/io
import core/text
import hosted/blocking

--- Write each argument on a line of its own.
print_arguments: (host: blocking.host) -> none ! io.io_failed =
    for index in usize(0)..<io.arguments_length(host) do
        argument := io.argument(host, index) else begin
            return
        end
        try io.write(host, io.out(host), text.os_string_bytes(argument))
        try io.write(host, io.out(host), "\n")
    end for
end print_arguments
```

The arguments belong to the hosted provider, which lends each one as a host
string, not necessarily UTF-8 [1660]. On POSIX systems it is the bytes the
system gave, unconverted. On Windows the provider converts the UTF-16
arguments to WTF-8, which keeps unpaired surrogates. On both, the sequence
starts after the program's name. On POSIX systems that is C's `argv[1]`; on
Windows the provider splits the command line itself.
`text.from_os_string` is the checked conversion to `utf8`.

### `fgets`

```c
char line[256];
while (fgets(line, sizeof line, stdin)) longest = max(longest, strlen(line));
```

```landin
import core/io
import core/mem
import hosted/blocking

--- The length of the longest line on standard input.
longest_line: (host: blocking.host)
              -> (longest: usize) ! io.io_failed | mem.out_of_memory =
    longest = 0
    mut buffer: [256]u8 = zeroed
    mut lines := io.lines_over(host, io.input(host), buffer)
    loop do
        line: io.line = try io.read_line(lines)
        break when line.at_end
        if lenof line.bytes > longest then longest = lenof line.bytes end if
    end loop
end longest_line
```

`io.lines_over` makes a line reader over a buffer you supply.
`io.read_line` lends each line from it until the next read, without its
`\n` or `\r\n` [0790] [0800]. The end of the input is a line that has
`at_end`.

A line that does not fit the buffer together with its `\n` or `\r\n` is
the failure `mem.out_of_memory`, rather than a line silently cut in two.
The content plus its `\n` or `\r\n` may exactly fill the buffer. Only an
unterminated final line can use every byte for content. The reader skips
the rest of a line that does not fit, so the next read gives the line after
it.

### `#include` and headers

```c
#include "paths.h"
```

```landin
import core/text

--- Where the tool reads its settings.
public config_path: () -> (path: text.os_string) =
    path = text.os_string_over("/etc/tool.conf")
end config_path
```

There are no header files. A module is a directory, and the declarations
of its files see each other. A file named `*_test.ldn` joins only under
`refine test`, and a `fixed if` arm that the build does not select declares
nothing [1500]. `public` is what another module may name [1410].

A plain `import core/text` binds `text`, and its members are named through
it, `text.os_string_over`. `as` renames it [1430]; a module is always imported
whole [1440].

A compilation never reads a C header. `refine bindings` asks Clang for one
and writes Landin declarations from it [1580].

### `#define` for a constant

```c
#define BUFFER_SIZE 4096
```

```landin
--- The size of every read buffer.
buffer_size: usize = 4096
```

The constant is a module value that is known when compiling. It has a type,
and nothing runs before `main` to compute it [1460].

A macro that computes is a function: Landin has no macros and no
compile-time execution [1540].

### Operators

```c
while (i < n && line[i] != ' ') i++;
h = h * 31 + c;
```

```landin
--- Where the word that starts at `start` ends.
word_end: (line: []u8, start: usize) -> (i: usize) =
    i = start
    while i < lenof line and line[i] <> u8(' ') do
        inc i
    end while
end word_end

--- A hash that wraps on purpose, which the operators say.
hash_bytes: (bytes: []u8) -> (h: u32) =
    h = 0
    for byte in bytes do
        h = h *% 31 +% u32(byte)
    end for
end hash_bytes
```

- Inequality is `<>`, and the logical operators are `and`, `or` and `not`
  [0340] [0350].
- There is `inc` and no `++` [0400].
- Ordinary integer arithmetic in a function body traps on overflow, even
  with literal operands, rather than wrapping or being undefined. `+%`,
  `-%` and `*%` wrap, and say so [0300]. The compiler may omit a check
  that it has proved cannot fail.
- Inside an `unchecked` region, addition, subtraction, multiplication and
  negation wrap, and the bounds checks of arrays and slices are
  suppressed. Text boundaries, what the compiler refuses when compiling,
  zero divisors and the overflow of a signed division stay checked [1120].
- Float arithmetic follows IEEE 754.
- A module-level integer value is computed when compiling, where nothing
  can trap. Its intermediate results must fit a wider range, from
  `-(2**64 - 1)` through `2**64 - 1`, and its result must fit its type;
  otherwise the compiler refuses it.
- The bitwise operators bind tighter than comparison, unlike C, so
  `flags & mask == 0` means what it looks like [0330].

### `switch`

```c
switch (light) { case RED: return 30; case AMBER: return 3; default: return 0; }
```

```landin
red: atom
amber: atom
green: atom

signal: type = red | amber | green

wait_seconds: (light: signal) -> (seconds: u32) =
    match light
        red: seconds = 30
        amber: seconds = 3
        green: seconds = 0
    end match
end wait_seconds

digit_name: (digit: u32) -> (name: utf8) =
    if digit == 0 then
        name = "zero"
    elsif digit == 1 then
        name = "one"
    else
        name = "many"
    end if
end digit_name
```

A `match` names atoms or variant cases. It has no fallthrough and no
`break`, and a case left out is a compile error [1210]. Several labels may
share one arm, `north, south:`, which is what C's stacked `case` labels
are. A final `_` covers the atoms that are left, or the other side of a
pointer union. A variant's cases are all named; it takes no `_`.

A number has no case to name, so a `switch` over an integer is an `if`
chain.

### `assert`

```c
assert(len % 4 == 0);
```

```landin
import core/panic

--- How many whole 32-bit words a block holds; it must hold nothing else.
words_in: (bytes: []u8) -> (words: usize) =
    panic.require(lenof bytes % 4 == 0)
    words = lenof bytes / 4
end words_in
```

There is no `assert` macro; `core/panic`'s `require` is a function. When
its condition is false it stops the program with the trap `unreachable`, as
a failed check does. A native hosted program that keeps the default trap
report first prints where it stopped on standard error, for example
`main.ldn:17:5: trap: unreachable` [1560].

That place is the line that called `require`, as C's `assert` names the
line it is written on: `require` takes a `caller` parameter, which the
compiler fills with the call's place [1040]. A check of your own does the
same. It takes `caller where: panic.call_site` and passes it on,
`panic.require(holds, where: where)`, so the stop is reported where your
check was called.

Nothing turns the check off as `NDEBUG` does. Many of C's assertions need
no function at all: indexing, conversions and overflow are checked by
default [0570] [0310] [0300]. The compiler may omit a check that it has
proved cannot fail, and an `unchecked` region suppresses some of those
checks for the code written inside it [1120].

## Everyday C

### `memcpy`, `memset` and `strcmp`

```c
memcpy(scratch, packet, n);
memset(scratch + n, 0, size - n);
same = memcmp(scratch, packet, n) == 0;
if (strcmp(name, "main") == 0) ...
```

```landin
import core/cmp
import core/mem
import core/text

--- Copy a packet into the front of `scratch`, clear the rest, and say
--- whether the copy matches.
byte_blocks: (packet: []u8, scratch: []mut u8)
             -> (same: bool) ! mem.out_of_bounds =
    try mem.copy(scratch, packet) -- fails, writing nothing, if it is short
    mem.fill(scratch[lenof packet..<lenof scratch], 0)
    same = cmp.compare(scratch[0..<lenof packet], packet) == cmp.equal
end byte_blocks

is_main: (name: utf8) -> (yes: bool) =
    yes = text.equal(name, "main")
end is_main
```

`mem.copy`, `mem.fill` and `mem.find` from `core/mem` are `memmove`,
`memset` and `memchr` over slices, with their lengths checked [0570].
`copy` lets the two slices overlap either way. When the destination is too
short, it fails with `out_of_bounds` before writing anything.

`cmp.compare` from `core/cmp` orders two byte strings as `less`, `equal` or
`greater`. It is `memcmp` with both lengths counted, and `strcmp` for text
that has no NUL to look for.

`text.equal` says whether two `utf8` texts are the same.

### `struct` layout

```c
struct header { uint8_t kind; uint16_t length; uint32_t id; };
```

```landin
--- A record C reads and writes, field for field.
header: type = layout(c) struct
    kind: u8
    length: u16
    id: u32
end header

header_size: usize = sizeof header -- 8: one byte of padding after kind
```

Every struct keeps its fields in the order they are written, with natural
alignment unless it is packed, so a hexdump matches the source [0750].

`layout(c)` applies the selected target's C rules and is what may cross to
C. Nothing reorders fields: for a smaller struct, write them largest
alignment first [0750].

A field holds the target's byte order. Data in another order is converted
with shifts where it crosses [0750].

### `NULL`

```c
uint32_t *first_entry(uint32_t *table, size_t n);  /* NULL when n is 0 */
```

```landin
no_entry: atom

--- A pointer that may be absent.
maybe_entry: type = no_entry | ptr mut u32

first_entry: (table: []mut u32) -> (found: maybe_entry from table) =
    found = no_entry
    if lenof table > 0 then found = addr table[0] end if
end first_entry

bump_first: (table: []mut u32) -> none =
    match first_entry(table)
        no_entry: return
        ptr (entry): entry.val += 1
    end match
end bump_first
```

There is no null pointer. A pointer that may be absent is a union of an
atom and the pointer. The compiler stores that union as a plain pointer,
with zero for the atom [0480].

Using it is a `match` that names both cases, so a missing check is a
compile error rather than a crash. `ptr(0)` is refused, and a zero
converted to a pointer at run time traps.

### Casts

```c
uint8_t low = (uint8_t)measured;
double ratio = (double)total / 1000.0;
uintptr_t address = (uintptr_t)cell;
```

```landin
narrowing: (measured: u32, total: i64) -> (low: u8, ratio: f64) =
    low = u8(measured & 0xFF) -- the low byte, which the mask says is wanted
    ratio = f64(total) / 1000.0
end narrowing

checked: (measured: u32) -> (small: u8) =
    small = u8(measured) -- traps when measured is above 255
end checked

as_address: (cell: ptr mut u32) -> (address: usize) =
    address = usize(cell) -- the integer has no origin from here on
end as_address
```

A conversion is the type applied to the value, and no numeric conversion
is implicit. (A writable reference does become read-only implicitly, and
a derived concept's `any` becomes its base.) A conversion converts the
value, never the bits: a value that does not fit traps, and one known when
compiling is a compile error [0310]. To keep the low byte, a mask says so.

Losing precision is not always a failure to fit. A finite float converts
to an integer by truncating toward zero before the range test. A NaN, an
infinity and a result outside the integer's range cannot convert. An
impossible conversion that is known when compiling is refused, and any
other traps at run time. An integer converts to a float by rounding, which
never traps.

Inside an `unchecked` region, integer-to-integer and pointer-to-integer
conversions skip the destination's range check, and a narrowing one keeps
the low bits. Conversions to `bool`, float conversions and the zero test of
an integer converted to a pointer stay checked there [1120].

A pointer becomes an integer and back the same way, and the integer carries
no origin [0470]. An origin is the kind of storage a reference comes from:
static, allocated, a function's frame or a parameter. The compiler's origin
checks are local. They refuse the escapes they can see, such as returning a
pointer to a local, and they do not follow a pointer made from an integer.

### `goto` cleanup

```c
    if ((in = open(src, O_RDONLY)) < 0) goto out;
    if ((to = creat(dst, 0644)) < 0) goto close_in;
    ...
    close(to);
close_in:
    close(in);
out:
    return result;
```

```landin
import core/io
import core/mem
import core/text
import hosted/blocking

--- Copy the first block of one file into another, closing both on every way
--- out.
copy_first_block: (host: blocking.host, source_path: text.os_string,
                   target_path: text.os_string)
                  -> none
                  ! mem.not_found | io.no_access | io.is_a_directory
                  | io.io_failed =
    source := try io.open_read(host, source_path)
    defer io.close(host, source) else none
    target := try io.open_write(host, target_path)
    defer io.close(host, target) else none
    mut block: [512]u8 = zeroed
    count := try io.read(host, source, block)
    try io.write(host, target, block[0..<count])
end copy_first_block
```

A `defer` runs when its block is left, by falling through, returning or
failing. Several run in reverse order, and each runs only after control
has reached it [1100]. The ladder of labels falls out of that order: the first
failure closes nothing and the second closes one [1200].

`undo` runs only when the block fails [1110]. A trap is a stop and runs
neither.

### Callbacks and function pointers

```c
int by_length(const void *a, const void *b);
qsort(words, count, sizeof *words, by_length);
```

```landin
import core/sort

--- Whether `left` goes before `right`: shorter first, or longer first when
--- `longest_first` says so.
by_length: (longest_first: bool, left: []u8, right: []u8) -> (yes: bool) =
    if longest_first then
        yes = lenof left > lenof right
    else
        yes = lenof left < lenof right
    end if
end by_length

--- Sort words by length, the comparison passed as a function value.
sort_words: (words: []mut []u8) -> none =
    sort.sort_by(words, false, by_length)
end sort_words
```

A function is a value of its function type, with no separate pointer type
and no `&` [1000]. On a native target the value is a code address; on
WebAssembly it is a nonzero table index. `sort.sort_by` takes its
comparison that way. Its `by` argument, passed unchanged to every call, is
the state that C passes through a `void *`.

Nothing is captured, so state always travels as an argument. There are no
anonymous functions: a callback is a declared function, passed by its name
[1010].

Where the items' type has an ordering, `sort.sort` needs no comparison at
all [1280].

### `void *`

```c
void *largest(void *items, size_t n, size_t size,
              int (*less)(const void *, const void *));
```

```landin
import core/cmp

--- The largest of the items, for any type with an ordering.
largest: (t: type is cmp.ordered, items: []t) -> (best: t) =
    best = items[0]
    for item in items do
        if t.less(best, item) then best = item end if
    end for
end largest

highest_reading: (readings: []u32) -> (high: u32) =
    high = largest(readings)
end highest_reading
```

What stands in for `void *` depends on its use:

- A function that works for any type takes the type as a parameter and its
  operations as a concept, and the compiler checks every call [1290].
- Values of different types behind one interface are `any C`, dispatched
  through a table at run time [1370].
- Raw memory is `ptr mut u8`, which is what an allocator returns and what
  stands for `void *` at the C boundary.

### `getenv`

```c
const char *home = getenv("HOME");
if (home == NULL) home = "/";
```

```landin
import core/io
import core/text
import hosted/blocking

--- The home directory, or `/` when the environment names none.
home_directory: (host: blocking.host) -> (home: text.os_string from host) =
    home = io.variable_named(host, text.os_string_over("HOME")) else begin
        text.os_string_over("/")
    end
end home_directory
```

A missing variable is the failure `mem.not_found`, not a null pointer.

The environment is read-only. A program gives a child the environment it
builds, rather than changing its own.

### `#ifdef` and `-D`

```c
#ifdef __APPLE__
#define LIBRARY_SUFFIX ".dylib"
#else
#define LIBRARY_SUFFIX ".so"
#endif
```

```landin
-- The suffix this system gives a shared library.
fixed if compiler.os == darwin then
    library_suffix: utf8 = ".dylib"
else
    library_suffix: utf8 = ".so"
end if

--- Whether the tool says what it does: `--option=verbose=true`.
option verbose: bool = false

fixed if verbose then
    log_capacity: usize = 256
else
    log_capacity: usize = 0
end if
```

`fixed if` chooses declarations, never statements. Its condition is
computed when compiling from literals, the compiler's facts and the
program's declared options, with unary minus and nonoverflowing integer
`+`, `-`, `*`, `/` and `%`, comparisons, `not`, `and` and `or`, and
`sizeof` and `alignof` of the predeclared scalar types [1500].

The first choice here is between macOS and Linux or FreeBSD, where a shared
library ends in `.so`. Windows, whose shared libraries are DLLs, is outside
this example.

An option is declared once, with a type and a default, and
`refine compile --option=verbose=true` sets it. A misspelt option is an
error rather than a silent false [1530].

### `_Static_assert`

```c
_Static_assert(sizeof(size_t) == 8, "64-bit only");
_Static_assert(sizeof(struct header) == 8 && offsetof(struct header, id) == 4,
               "C's layout");
```

```landin
-- This module is written for a 64-bit target.
compiler.assert(sizeof usize == 8)

-- The record C reads has C's size and the offset C gives its id.
compiler.assert(sizeof header == 8 and offsetof header.id == 4)
```

The condition is a closed fold over literals, the compiler's facts, the
program's options, and the sizes, alignments and field offsets of types
[1510]. An assertion that
measures a declared type is checked once the type is laid out for the
selected target; it runs no code.

A `fixed if` condition measures scalar types only, because the arms it
selects may declare the type.

### Calling C, and linking it

```c
int port = atoi("8080");
```

```landin
import platform/c

--- C's `atoi`, from the C library.
extern(c) atoi: (s: cstring) -> (value: c.c_int)

default_port: () -> (port: i32) =
    port = atoi("8080") -- the literal carries its NUL
end default_port
```

`extern(c)` declares a C function, and `platform/c` names C's integer types
for the target [1580].

A Linux program is linked statically, with no C library unless it asks. A
program that calls one is therefore compiled with
`refine compile --link=libc`, which links C's runtime and library. macOS
and FreeBSD always have it. `linker.library("m")` names another library
beside the code that needs it [1590].

`platform/libc` already declares some C functions, `strlen` among them.
Call such a function as `libc.strlen`, or declare it with exactly the same
types.

A pointer that C may return as null is a pointer union. No Landin failure
crosses the boundary, and a C signature has at most one result. A function
exported to C therefore handles its failures inside and returns what the C
interface promises; a status is one such convention [1600].

```c
#include "raylib.h"  /* cc game.c -Llib -lraylib -lm */
int face = GetRandomValue(1, 6);
```

```landin
import platform/c

linker.library("raylib")
linker.directory("lib")

color: type = layout(c) struct
    r: u8
    g: u8
    b: u8
    a: u8
end color

--- raylib's own mixed-case names, from `lib/libraylib.a` beside this file.
extern(c) link(symbol: "GetRandomValue") get_random_value:
    (min: c.c_int, max: c.c_int) -> (value: c.c_int)
extern(c) link(symbol: "ColorToInt") color_to_int:
    (shade: color) -> (packed: c.c_int)

roll: () -> (face: i32) =
    face = get_random_value(1, 6)
end roll
```

A library of your own is named where it is used. Here it is raylib's
`libraylib.a`, in `lib` beside the source:

- `linker.library("raylib")` is the C driver's `-lraylib`. It asks for the
  library by name, and the driver resolves it as it does for C, so it may
  take a shared library of that name rather than the archive.
- `linker.directory("lib")` is its `-L`. The directory is read against the
  directory of the file that says it, so the build finds it wherever it
  runs [1590].
- `-L DIR` on `refine compile` or `refine run` names another directory for
  one build, and is searched first.

Landin names are lower case. A C name that is not lower case is therefore
declared under a Landin name and linked by its own with
`link(symbol: "GetRandomValue")` [1610].

A C struct passed by value is a `layout(c)` struct [1580]. `refine
bindings` writes a header's pointer to one as `ptr color` or
`ptr mut color`, which a `color`'s `addr` passes.

The block above declares `roll` and no entry. A program adds a
`public main` that calls `roll`, and names whatever else the library needs,
such as `linker.library("m")` where it needs C's `-lm`. Build that program
with `refine compile --link=libc game.ldn -o game` on Linux. A library that
the link cannot find is reported with every directory you named, and the
report says that the C driver's own directories were searched as well.

### C owns `main`

```c
#include <stdbool.h>

extern char **environ;
extern void _landin_host_initialize_arguments(int argc, char **argv,
                                              char **envp);
extern bool l_root(void);  /* a public extern(c) Landin routine */

int main(int argc, char **argv)
{
    _landin_host_initialize_arguments(argc, argv, environ);
    return l_root() ? 0 : 1;
}
```

A program whose `main` is C's can call any public `extern(c)` Landin
function [1570]. No Landin entry runs first in such a program to keep the
process's arguments and environment, so C hands them over itself. It calls
`_landin_host_initialize_arguments(argc, argv, envp)`, from
`platform/posix`, before the first `system.new()` or `blocking.new()` and
before it starts a thread that may make one. On Windows it calls
`_landin_host_initialize_command_line()`, from `platform/windows`, which
takes nothing and reads the command line as a Landin entry does.

Without the call, `blocking.new()` or `system.new()` stops the program with
a trap. A trap's handler receives only the kind of trap and its site, so
the library first tries to name the missing call on standard error. With
the default trap report the trap's own line follows. On a POSIX system:

```text
landin: the host was not initialized: a C main calls _landin_host_initialize_arguments(argc, argv, envp) first
platform/posix/processes.ldn:69:9: trap: unreachable
```

On Windows the first line names `_landin_host_initialize_command_line()`
instead.

Files, standard streams and the heap work either way.

[A C `main` that calls Landin](library.md#a-c-main-that-calls-landin) in
the library reference has the rest: which values the call takes, and that
on POSIX systems nothing is copied, so C keeps `argv`, `envp` and the
strings they name readable. On Windows the library reads the command line
and the environment itself and keeps its own converted copies.

## Close to the machine

### Pointer arithmetic

```c
uint32_t value = table[index];  /* table came from C */
```

```landin
--- The entry at `index` of a table C handed over as a bare pointer.
entry_at: (table: ptr u32, index: usize) -> (value: u32) =
    entry: ptr u32 = ptr(usize(table) + index * sizeof u32)
    value = entry.val
end entry_at
```

Everyday Landin indexes a slice, which carries its length and is checked
by default [0570]. A pointer has no arithmetic. Compute the address as an integer and
convert it back [0470]. The result borrows nothing, so no lifetime check
follows it.

A pointer offset that keeps its base's origin is not yet supported;
[What has no answer yet](#what-has-no-answer-yet) lists it.

### `union`

```c
struct token { uint32_t offset; enum { NUMBER, WORD, END } tag;
               union { int64_t value; uint32_t letters; } as; };
```

```landin
--- A token and what it holds; the variant part is the tag and the union.
token: type = struct
    offset: u32
    kind: variant
        number: (value: i64) |
        word: (letters: u32) |
        end_of_input
    end kind
end token

token_width: (t: token) -> (width: u32) =
    match t.kind
        number(value): width = if value < 0 then 2 else 1 end if
        word(letters): width = letters
        end_of_input: width = 0
    end match
end token_width
```

A union whose tag says which member holds is a struct with a variant part
[0680], and a `match` on it names every case [1210]. Landin has no untagged
union. To read one type's bits as another's, go through an address:

```landin
--- The bits of a float, which C reads through a union or `memcpy`.
float_bits: (value: f32) -> (bits: u32) =
    view: ptr u32 = ptr(usize(addr value))
    bits = view.val
end float_bits
```

A pointer made from an integer borrows nothing, and no lifetime check
follows it [0470].

### `volatile`

```c
*(volatile uint32_t *)0x40021018 |= 1;
```

```landin
--- Turn on a port's clock: one read and one write of the device register.
enable_port_clock: () -> none =
    enable: ptr mut u32 = ptr(0x4002_1018)
    value: u32 = compiler.volatile_load(enable)
    compiler.volatile_store(enable, value | 1)
end enable_port_clock
```

Volatility belongs to the access, not to the pointer's type: each
`compiler.volatile_load` and `compiler.volatile_store` is exactly one access
[0850]. A device register with fields is a register type [0730].

### `offsetof`

```c
size_t at = offsetof(struct linux_dirent64, d_name);
```

```landin
--- Linux's `struct linux_dirent64`; its name is a flexible array member.
directory_record: type = layout(c) struct
    inode: u64
    offset: i64
    length: u16
    kind: u8
    name: [0]u8
end directory_record

--- Where the name begins: 19, the byte after `kind`.
name_offset: usize = offsetof directory_record.name
```

`offsetof t.field` is a `usize`, measured for the selected target. The
selection may continue through nested structs, as in
`offsetof frame.head.id` [0370]. Like `lenof`, the word is a name
everywhere else.

Do not compute an offset by hand or from `sizeof`. `sizeof` counts the
padding after the last field: `sizeof directory_record` is 24, and the name
begins at 19.

### `__attribute__((packed))`

```c
struct __attribute__((packed)) wire { uint8_t kind; uint32_t id; };
```

```landin
--- A record packed to the byte: `id` begins at 1, and the record is 5 bytes.
wire: type = layout(c, packed) struct
    kind: u8
    id: u32
end wire

--- A field is read by copy, wherever the record lies.
wire_id: (packet: ptr wire) -> (id: u32) =
    id = packet.val.id
end wire_id
```

`layout(c, packed)` places every field at alignment one with no padding,
as the attribute does [0750]. A field may therefore sit at any address, so
it has no address of its own. The compiler refuses `addr packet.val.id`,
an `inout` argument and a slice of a field; a field is read and written by
copy. Where a target needs aligned loads, the compiler moves such a field a
byte at a time.

At Landin's C boundary a packed record crosses only through a pointer, as
a parameter or as a result, and never by value [1580].
`refine bindings` writes this form for a header's packed struct, and a
typed pointer wherever the header passes one.

`layout(packed)` is a different thing: a hardware register's bits at stated
positions [0730].

### Flexible array members

```c
struct linux_dirent64 { ino64_t d_ino; off64_t d_off;
                        unsigned short d_reclen; unsigned char d_type;
                        char d_name[]; };
```

```landin
import core/mem

--- The name in the record at `at` of what `getdents64` read: the bytes from
--- the name's offset up to the NUL that ends them. Every hosted target is
--- little-endian, so the length's low byte comes first.
record_name: (buffer: []u8, at: usize) -> (name: []u8 from buffer) =
    length_at := at + offsetof directory_record.length
    length := usize(buffer[length_at]) | usize(buffer[length_at + 1]) << 8
    rest := buffer[at + name_offset..<at + length]
    name = rest[0..<mem.find(rest, 0)]
end record_name
```

A C record's last field may be `[0]T`, which is C's flexible array member.
The field takes its element's alignment, so the record's size and the
member's offset are C's [0750].

The member's elements are not the record's own storage. Take them as a
slice of the bytes that the call filled, from `offsetof` to the record's
length. That keeps their length and their origin.

The elements would overlap whatever follows the record. Such a record is
therefore no array element and no field of another C record, and at
Landin's C boundary it crosses only through a pointer, as a parameter or as
a result [1580]. `refine bindings` writes a header's flexible
member as this last `[0]T` field.

## Where to go next

Read [the tour](../tour.md) from the top. It starts with a hello world and
takes an hour or two. These parts have the least in common with C:

| tour section | what it gives you |
| --- | --- |
| [Control flow](../tour.md#control-flow) | errors with `fail`, `try` and `else`, `defer` and `undo`, `match` |
| [Types you declare](../tour.md#types-you-declare) | atoms, variants, distinct types, register layouts |
| [Lifetime and escape](../tour.md#lifetime-and-escape) | how the compiler catches a pointer to a dead frame, without a borrow checker |
| [Concepts and generic code](../tour.md#concepts-and-generic-code) | one function for every type, without `void *` or macros |
| [The toolchain, C, and the machine](../tour.md#the-toolchain-c-and-the-machine) | linking, C calls both ways, assembly and placement |

## What has no answer yet

| C habit | what to write today |
| --- | --- |
| pointer arithmetic that keeps the base's origin | the address as an integer; the result borrows nothing |

Open work belongs to `ROADMAP.md`. Its register says for each gap what
would close it and when it will be taken up.

## About this page

This page is derived and decides nothing. The tour explains the language
and `spec.md` decides it; a paragraph number in brackets, such as [0480],
says where.

Every Landin block on the page is checked: `refine` accepts and compiles
the blocks together as one module, for Linux, macOS and FreeBSD, and each
has the layout that `refine fmt` gives.
