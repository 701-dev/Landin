# Running examples

Complete Landin programs you can copy, compile and run. They come in six
groups, in this order:

| group | what it covers |
| --- | --- |
| Short lessons | [Printing formatted values](#printing-formatted-values) and [Reporting a failure in words](#reporting-a-failure-in-words), with two small tools: [one](#counting-lines-in-a-named-file) counts the lines of the file you name, and [one](#adding-up-the-arguments) adds up however many numbers you give it |
| Classic exercises and applications | from [FizzBuzz](#fizzbuzz) to [Merge sort](#merge-sort) and [Dice and a shuffled deck](#dice-and-a-shuffled-deck); [Sensors](#sensors), a program that puts the language's main ideas together; and [Heat and transport](#heat-and-transport), two fields solved on a grid and on a mesh |
| Small tools that read their input | [Word count](#word-count), [Correcting a misspelling](#correcting-a-misspelling), which reads its input as text, and [Line numbers](#line-numbers) |
| Larger tools | tools that use threads, load a library or use processes, the network and the file system, from [Counting primes on threads](#counting-primes-on-threads) to [Copying a tree](#copying-a-tree) |
| [Firmware](#firmware-for-a-microcontroller) | a program with no operating system under it, built for a Cortex-M0 and run in an emulator |
| [Benchmarks Game ports](#benchmarks-game-programs) | the programs used to compare Landin with other languages |

Most sections name the tour entries they lean on, such as [0570], so you
can read up on anything new.

## Compile and run

Install `refine` as [the README](README.md#installing) describes. Copy a
program into a file called `main.ldn` in a directory of its own, then run
it there:

```sh
refine run main.ldn
```

To keep the executable, compile the program and run the result:

```sh
refine compile main.ldn -o fizzbuzz
./fizzbuzz
```

`refine run` builds for the computer it runs on and runs the program
there, nowhere else. `refine compile` builds for that computer too unless
`--target` names another target, whose executable you then run on a system
of that kind. A program for Windows is built on Linux and run on Windows.

Each program writes what it computes to its standard output and returns 0
when it succeeds. Under its listing you find that output: all of it, its
first lines where it is long, or a description where it is an image. A
program that reads its standard input or takes an argument says so in its
section.

The project's automated tests compile and run every program here and
check what it prints. They do so on Linux, macOS and FreeBSD, and for all
but seven of the programs on Windows. The `Fixture source:` line above
each listing says where the program lives in the repository.
[The firmware example](#firmware-for-a-microcontroller) is the exception
to both paragraphs: it is built for a microcontroller, has no standard
output or exit status, writes its one line to a serial port, runs in an
emulator and has its own commands.

## Printing formatted values

A template's `{}` placeholders take values of any type that conforms to
`text.formattable`.

To print one line, make one call: `io.write_format(host, io.out(host),
"{} lines\n", [any(addr lines)])`.
[Counting lines in a named file](#counting-lines-in-a-named-file) prints
its count that way.

A program that prints many lines, as this one does, gathers them in a
buffered writer, which writes them in a few large writes. Three pieces do
the work here:

- `io.buffered_over` makes the writer over a buffer in `main`'s frame.
- `io.format` takes the template and an inline list of the values, each
  written `any(addr value)` [1370] [1380].
- When `main` returns, `defer io.flush(out) else none` tries to write the
  bytes still waiting and ignores a failure [1100] [1030]. Without it,
  any bytes still waiting are lost.

Integers, floats, `bool`, `utf8`, `[]u8` and host strings format
themselves. Write `{{` or `}}` for a brace. The template is checked
against its values when it runs, and a mismatch is the failure
`text.invalid_format`.

A placeholder may say how its value is written, as Rust's do: the
program's last line writes the average to one place after the point with
`{:.1}`. `{:8}` pads a shorter value to eight Unicode scalars, a number to
the right and text to the left; that is eight columns where each scalar
takes one. `{:x}` writes an integer in hexadecimal. A float in a plain `{}`
is the shortest text that reads back as the same value.

A buffered writer has two failures to know about:

- `io.format` formats each line straight into the buffer, so a line larger
  than the whole buffer fails with `mem.out_of_memory`.
- The deferred flush drops a failure without a word. A program that must
  know its output arrived flushes once more at the end and handles that
  call's failure, `io.flush(out) else (problem) ... end`, as
  [Word count](#word-count) does.

Fixture source: `compiler/tests/fixtures/runtime/example-formatted-output/main.ldn`.

```landin
--  Values of different types printed into one line each, through a
--  buffered writer that gathers the lines and writes them together.
import core/io
import hosted/blocking

person: type = struct
    name: utf8
    born: u32
    died: u32
end person

public main: () -> (code: i32) =
    host := blocking.new()
    --  The lines wait in this buffer and are written when it needs the
    --  room, and the deferred flush tries to write what is left on the way
    --  out of main.
    mut storage: [256]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none

    people: [3]person = [(name: "Ada Lovelace", born: 1815, died: 1852),
                         (name: "Grace Hopper", born: 1906, died: 1992),
                         (name: "Peter Landin", born: 1930, died: 2009)]
    mut lived: u32 = 0
    for someone in people do
        io.format(out, "{} was born in {} and died in {}.\n",
                  [any(addr someone.name), any(addr someone.born),
                   any(addr someone.died)]) else none
        lived += someone.died - someone.born
    end for

    count: usize = lenof people
    io.format(out, "{} people in all.\n", [any(addr count)]) else none

    --  `{:.1}` writes a float to one place after the point, rounded.
    average: f64 = f64(lived) / f64(count)
    io.format(out, "They lived {:.1} years on average.\n", [any(addr average)])
        else none
    code = 0
end main
```

It prints

```text
Ada Lovelace was born in 1815 and died in 1852.
Grace Hopper was born in 1906 and died in 1992.
Peter Landin was born in 1930 and died in 2009.
3 people in all.
They lived 67.3 years on average.
```

## Reporting a failure in words

A failure is an atom [0630] [0940]. To tell a person what went wrong,
`compiler.summary(problem)` gives the atom's phrase as `utf8` text. The
phrase is the first paragraph of the atom's doc comment, and every atom
the library fails with begins its doc comment with one. `compiler` needs
no import. In this program:

- `percent` passes a parse failure on with `try` [0960], and reports a
  value over 100 as the library's `text.number_overflow` with `fail`
  [0970].
- `main` handles each failure with `else (problem)` [1030] and hands
  `problem` to `report`.
- `report` is generic over the set of atoms it is given: `failure_type`
  is a type formal, which each call deduces from `problem`. So one
  routine takes a parse failure and a failure to open a file.

A program's own atoms are worded the same way. Begin an atom's doc
comment with its phrase, in a paragraph of its own, and
`compiler.summary` gives it, with no `match` and whatever the set mixes.
An atom with no doc comment gives its name.

A real tool writes these lines to standard error, `io.err(host)`, and
returns 1, as the next program does.

Fixture source: `compiler/tests/fixtures/runtime/example-failure-words/main.ldn`.

```landin
--  Turn a failure into words for a person: every atom the library fails
--  with begins its doc comment with a short phrase, which
--  `compiler.summary` gives, for the library's atoms and a program's own.
import core/io
import core/text
import hosted/blocking

--- The percentage written in `given`, a whole number from 0 to 100.
percent: (given: utf8) -> (value: u8)
         ! text.invalid_number | text.number_overflow =
    value = try text.parse_u8(text.bytes(given))
    fail text.number_overflow when value > 100
end percent

--- One line for a person: what was being done, a colon, and why it failed.
report: (failure_type: type, inout out: io.buffered_writer(blocking.host),
         subject: []u8, problem: failure_type) -> none =
    reason: utf8 = compiler.summary(problem)
    io.format(out, "{}: {}\n", [any(addr subject), any(addr reason)])
        else none
end report

public main: () -> (code: i32) =
    host := blocking.new()
    mut storage: [256]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none
    code = 0

    inputs: [3]utf8 = ["75", "250", "half"]
    for given in inputs do
        value := percent(given) else (problem)
            report(out, text.bytes(given), problem)
            continue
        end
        io.format(out, "{}: {} per cent\n", [any(addr given), any(addr value)])
            else none
    end for

    path: []u8 = "missing-settings.conf"
    file := io.open_read(host, text.os_string_over(path)) else (problem)
        report(out, path, problem)
        return
    end
    defer io.close(host, file) else none
    io.format(out, "{}: opened\n", [any(addr path)]) else none
end main
```

It prints

```text
75: 75 per cent
250: number out of range
half: not a number
missing-settings.conf: not found
```

## Counting lines in a named file

The program opens the file its first argument names, counts its lines and
prints the count. It is like `wc -l` for one file, except that a last line
without its newline counts too. When the file cannot be opened or read, or
the count cannot be written, the program says what in words on standard
error and returns 1.

- `core/args` reads the command line against a table the program
  declares, here one positional argument, `FILE`. `args.parse_process`
  takes the process's arguments into `parsed`, allocating from the heap,
  and `defer args.release` gives that back [1100].
- When the arguments are not what the table says, `args.reply` writes what
  was wrong and the usage line on standard error and gives the status to
  exit with, 2; asked for `--help`, it writes the help and gives 0.
- `args.value_of` gives `FILE`'s value, which a required argument always
  has once parsing succeeded. Its `bytes` are a host string [1660]: on a
  POSIX system the bytes the system gave, unchanged, and on Windows the
  argument converted from UTF-16 to WTF-8.
- `count_lines` declares its failures as `! ...`, which lets the compiler
  infer the set from every `fail` and `try` in the body. Only a function
  that is not `public` may leave its set to the compiler [0960].
- `io.lines_over` makes a line reader over a buffer in the function's frame,
  and `io.read_line` lends each line [0790] [0800]. A line that does not
  fit the buffer together with its `\n` or `\r\n` is the failure
  `mem.out_of_memory`, which the count takes as one more line. A last line
  with no ending may fill the buffer.
- Once the file is open, a `defer` tries to close it however
  `count_lines` is left, by its end, a `return` or a failure, and ignores
  a failure to close [1100]. A trap runs no deferred call.
- `complain` writes the program's name, what it was working on and the
  failure's words, from `compiler.summary`, to `io.err(host)`. It is
  generic over the failure set, so `main` hands it whatever `count_lines`
  failed with. `main` writes the count to `io.out(host)`. Each is one
  `io.write_format` call, whose `{}` take the values in order [1370]
  [1380].

Fixture source: `compiler/tests/fixtures/runtime/line-count/main.ldn`.

```landin
--  Count the lines of the file named by the first argument, as `wc -l`
--  does, and a last line without a newline too.  A failure is said in words on standard error, and the program
--  then returns 1.
import core/args
import core/io
import core/mem
import core/text
import hosted/blocking
import hosted/heap

--- How many lines the file at `path` holds.  A last line without its
--- newline counts, and so does a line too long for the buffer.
count_lines: (host: blocking.host, path: text.os_string)
             -> (lines: u64) ! ... =
    lines = 0
    opened: io.file = try io.open_read(host, path)
    defer io.close(host, opened) else none
    mut buffer: [4096]u8 = zeroed
    mut reader := io.lines_over(host, opened, buffer)
    loop do
        item: io.line = io.read_line(reader) else (problem)
            fail problem when problem <> mem.out_of_memory
            inc lines
            continue
        end
        break when item.at_end
        inc lines
    end loop
end count_lines

--- Say on standard error what failed and why: `count: notes.log: not
--- found`.
complain: (failure_type: type, host: blocking.host, subject: []u8,
           problem: failure_type) -> none =
    words: utf8 = compiler.summary(problem)
    io.write_format(host, io.err(host), "count: {}: {}\n",
                    [any(addr subject), any(addr words)]) else none
end complain

public main: () -> (code: i32) =
    host := blocking.new()
    memory := heap.new()
    table: [1]args.argument = [args.positional("FILE", "the file to count")]
    program := args.command_of("count", "Count the lines of a file.",
                               table[0..<1])
    mut parsed := args.new()
    defer args.release(parsed, memory)
    args.parse_process(memory, host, program, parsed) else begin
        code = args.reply(memory, host, parsed)
        return
    end
    code = 1
    file := args.value_of(parsed, "FILE")
    lines := count_lines(host, file.bytes) else (problem)
        complain(host, text.os_string_bytes(file.bytes), problem)
        return
    end
    io.write_format(host, io.out(host), "{} lines\n", [any(addr lines)])
        else (problem)
        complain(host, "standard output", problem)
        return
    end
    code = 0
end main
```

Named a file of four lines:

```sh
refine compile main.ldn -o count
./count notes.log
```

it prints `4 lines`. Named a file that is not there, it prints
`count: missing.log: not found` on standard error and returns 1. Named
two files, it prints `count: unexpected argument "b"` and its usage line,
`usage: count [options] FILE`, and returns 2.

## Adding up the arguments

The program adds up the numbers you give it as arguments, however many
there are, and prints the sum. When an argument is not a number, the
program names it on standard error and returns 2.

- The table declares one positional argument, `NUMBER`, made `repeated`
  so that it takes every word left, and `typed` as `args.as_unsigned`, so
  that `core/args` reads each as `text.parse_u64` reads decimal digits.
  It is required, so at least one must be given.
- `args.parse_process` refuses a word that is no number, or digits too
  large for a `u64`, before the program sees it; `args.reply` then says
  which on standard error, with the usage line, and gives the status 2.
- `args.count(parsed, "NUMBER")` is how many were given, and
  `args.get_at` reads each by its index, its `unsigned` field the number
  read [1150].
- A sum too large for a `u64` traps, as overflow does [0300].

Fixture source: `compiler/tests/fixtures/runtime/example-sum-arguments/main.ldn`.

```landin
--  Add up the numbers given as arguments, however many there are, and
--  print the sum.  An argument that is no number is named on standard
--  error with what was expected, and the program then returns 2.
import core/args
import core/io
import hosted/blocking
import hosted/heap

public main: () -> (code: i32) =
    host := blocking.new()
    memory := heap.new()
    table: [1]args.argument = [
        args.repeated(args.typed(args.positional("NUMBER", "a number to add"),
                                 args.as_unsigned))
    ]
    program := args.command_of("sum", "Add up numbers.", table[0..<1])
    mut parsed := args.new()
    defer args.release(parsed, memory)
    args.parse_process(memory, host, program, parsed) else begin
        code = args.reply(memory, host, parsed)
        return
    end
    mut sum: u64 = 0
    for at in usize(0)..<args.count(parsed, "NUMBER") do
        number := args.get_at(parsed, "NUMBER", at) else begin
            break
        end
        sum += number.unsigned
    end for
    io.write_format(host, io.out(host), "{}\n", [any(addr sum)]) else none
    code = 0
end main
```

Given three numbers:

```sh
refine compile main.ldn -o sum
./sum 3 40 500
```

it prints `543`. Given `./sum 3 x 5`, it prints
`sum: argument NUMBER expects an unsigned number, given "x"` on standard
error, then `usage: sum [options] NUMBER...`, and returns 2.

## FizzBuzz

The familiar exercise from
[Rosetta Code](https://rosettacode.org/wiki/FizzBuzz): a `for` over a range
[1150] [0360] and an `if` on remainders [1050] [0290]. The program writes
fixed words with `io.put` and numbers with `io.format`.

Fixture source: `compiler/tests/fixtures/runtime/example-fizzbuzz/main.ldn`.

```landin
--  One to a hundred, with Fizz for a multiple of three, Buzz for a
--  multiple of five and FizzBuzz for a multiple of both.
import core/io
import hosted/blocking

public main: () -> (code: i32) =
    host := blocking.new()
    mut storage: [512]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none

    for n in 1..100 do
        if n % 15 == 0 then
            io.put(out, "FizzBuzz\n") else none
        elsif n % 3 == 0 then
            io.put(out, "Fizz\n") else none
        elsif n % 5 == 0 then
            io.put(out, "Buzz\n") else none
        else
            io.format(out, "{}\n", [any(addr n)]) else none
        end if
    end for
    code = 0
end main
```

It prints a hundred lines, beginning

```text
1
2
Fizz
4
Buzz
Fizz
7
```

## Greatest common divisor

Euclid's algorithm from
[Rosetta Code](https://rosettacode.org/wiki/Greatest_common_divisor), as a
`while` loop [1140] over two mutable variables [0060]. The pairs are an
array of struct literals [0670] [0710].

Fixture source: `compiler/tests/fixtures/runtime/example-greatest-common-divisor/main.ldn`.

```landin
--  Euclid's algorithm: replace the pair by the divisor and the remainder
--  until the remainder is zero.
import core/io
import hosted/blocking

gcd: (a: u32, b: u32) -> (result: u32) =
    mut dividend: u32 = a
    mut divisor: u32 = b
    while divisor <> 0 do
        remainder: u32 = dividend % divisor
        dividend = divisor
        divisor = remainder
    end while
    result = dividend
end gcd

pair: type = struct
    a: u32
    b: u32
end pair

public main: () -> (code: i32) =
    host := blocking.new()
    mut storage: [256]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none

    pairs: [4]pair = [(a: 1071, b: 462), (a: 54, b: 24), (a: 42, b: 0),
                      (a: 37, b: 600)]
    for each in pairs do
        divisor: u32 = gcd(each.a, each.b)
        io.format(out, "gcd({}, {}) = {}\n",
                  [any(addr each.a), any(addr each.b), any(addr divisor)])
            else none
    end for
    code = 0
end main
```

It prints

```text
gcd(1071, 462) = 21
gcd(54, 24) = 6
gcd(42, 0) = 42
gcd(37, 600) = 1
```

## Great-circle distance

The distance between two places on the Earth's surface by the haversine
formula, from [Rosetta Code](https://rosettacode.org/wiki/Haversine_formula),
with `core/math`'s sine, cosine, arcsine and square root. Each of the four
takes either float width, here `f64`, and gives the same result on every
target, except which NaN a NaN result is. `{:.1}` writes each distance to a
tenth of a kilometre.

Fixture source: `compiler/tests/fixtures/runtime/example-great-circle-distance/main.ldn`.

```landin
--  The great-circle distance between two places on the Earth, by the
--  haversine formula, which stays accurate for places close together.
import core/io
import core/math
import hosted/blocking

--- The mean radius the Rosetta Code task takes, in kilometres.
earth_radius: f64 = 6372.8

place: type = struct
    name: utf8
    latitude: f64
    longitude: f64
end place

radians: (degrees: f64) -> (result: f64) =
    result = degrees * math.pi / 180.0
end radians

--- The distance along the surface from `start` to `finish`, in kilometres.
distance: (start: place, finish: place) -> (kilometres: f64) =
    across := math.sin(radians(finish.latitude - start.latitude) / 2.0)
    along := math.sin(radians(finish.longitude - start.longitude) / 2.0)
    h := across * across
         + math.cos(radians(start.latitude)) * math.cos(radians(finish.latitude)) * along * along
    kilometres = 2.0 * earth_radius * math.asin(math.sqrt(h))
end distance

public main: () -> (code: i32) =
    host := blocking.new()
    mut storage: [256]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none

    places: [6]place = [(name: "Nashville", latitude: 36.12, longitude: -86.67),
                        (name: "Los Angeles", latitude: 33.94, longitude: -118.40),
                        (name: "Big Ben", latitude: 51.5007, longitude: -0.1246),
                        (name: "the Eiffel Tower", latitude: 48.8584, longitude: 2.2945),
                        (name: "the Sydney Opera House", latitude: -33.8568,
                         longitude: 151.2153),
                        (name: "the Statue of Liberty", latitude: 40.6892,
                         longitude: -74.0445)]
    for pair in usize(0)..<3 do
        start := places[2 * pair]
        finish := places[2 * pair + 1]
        kilometres := distance(start, finish)
        io.format(out, "{} to {}: {:.1} km\n",
                  [any(addr start.name), any(addr finish.name), any(addr kilometres)])
            else none
    end for
    code = 0
end main
```

It prints

```text
Nashville to Los Angeles: 2887.3 km
Big Ben to the Eiffel Tower: 340.6 km
the Sydney Opera House to the Statue of Liberty: 15988.8 km
```

## Exact numbers

Numbers past any machine integer, with `core/big`: two to the 200th and
50 factorial as integers of any size, and the 30th harmonic number, a sum
of thirty fractions kept exact and in lowest terms after every step. An
`f64` holds only about sixteen significant digits, so its forty decimal
places come from integer arithmetic: the program multiplies the exact sum
by ten to the 40th, takes the integer part of the product, and prints it
with a point before its last forty digits.

`app.run` passes the blocking host and heap to `show`, then returns its
exit status. `show` passes the heap through to the routines that need it.
If the work fails, the runner reports the failed atom's summary on
standard error with the prefix `exact: `.

Fixture source: `compiler/tests/fixtures/runtime/example-exact-numbers/main.ldn`.

```landin
--  Numbers no machine integer holds, and fractions kept exact: two to the
--  200th, 50 factorial, and the 30th harmonic number, 1 + 1/2 + ... + 1/30,
--  as a fraction and to forty decimal places.
import core/big
import core/io
import core/mem
import core/text
import hosted/app
import hosted/blocking
import hosted/heap

--- Append `value` with a decimal point before its last `places` digits;
--- `value` is at least 10^places, so a digit stands before the point.
append_scaled: (inout line: text.builder, memory: heap.heap,
                value: big.integer, places: usize)
               -> none ! mem.out_of_memory =
    mut digits := text.growing(any(addr memory))
    defer text.release(digits)
    try big.append_decimal(digits, memory, value)
    written: []u8 = text.used(digits)
    point: usize = lenof written - places
    try text.append(line, written[0..<point])
    try text.append(line, ".")
    try text.append(line, written[point..<lenof written])
end append_scaled

lines: (inout line: text.builder, memory: heap.heap)
       -> none ! mem.out_of_memory =
    mut value := big.new()
    defer big.release(value, memory)
    mut factor := big.new()
    defer big.release(factor, memory)

    try big.set_i64(factor, memory, 2)
    try big.power(value, memory, factor, 200)
    try text.append(line, "2^200 = ")
    try big.append_decimal(line, memory, value)

    try big.set_i64(value, memory, 1)
    for n in i64(2)..50 do
        try big.set_i64(factor, memory, n)
        try big.multiply(value, memory, value, factor)
    end for
    try text.append(line, "\n50! = ")
    try big.append_decimal(line, memory, value)

    --  The sum stays in lowest terms after every step.
    mut sum := big.rational_new()
    defer big.rational_release(sum, memory)
    mut term := big.rational_new()
    defer big.rational_release(term, memory)
    mut one := big.new()
    defer big.release(one, memory)
    try big.set_i64(one, memory, 1)
    for n in i64(1)..30 do
        try big.set_i64(factor, memory, n)
        try big.rational_set_ratio(term, memory, one, factor)
        try big.rational_add(sum, memory, sum, term)
    end for
    try text.append(line, "\nH(30) = ")
    try big.rational_append(line, memory, sum)

    --  Forty places: the whole part of the sum times 10^40.
    try big.set_i64(factor, memory, 10)
    try big.power(value, memory, factor, 40)
    try big.rational_set_integer(term, memory, value)
    try big.rational_multiply(term, memory, term, sum)
    try big.rational_floor(value, memory, term)
    try text.append(line, "\n       = ")
    try append_scaled(line, memory, value, 40)
    try text.append(line, "...\n")
end lines

show: (host: blocking.host, memory: heap.heap)
      -> none ! mem.out_of_memory | io.io_failed =
    mut line := text.growing(any(addr memory))
    defer text.release(line)
    try lines(line, memory)
    try io.write(host, io.out(host), text.used(line))
end show

public main: () -> (code: i32) =
    code = app.run(show, "exact")
end main
```

It prints

```text
2^200 = 1606938044258990275541962092341162602522202993782792835301376
50! = 30414093201713378043612608166064768844377641568960512000000000000
H(30) = 9304682830147/2329089562800
       = 3.9949871309203910705017736641243773126748...
```

## Text as a reader sees it

What a person counts as a character, a word and the same text, with
`strings/unicode`. A character on the screen can be several scalars: an
accent written apart from its letter, or a flag, which is two regional
indicators. `unicode.graphemes` walks the characters, `unicode.words` the
pieces between word boundaries, and case mapping writes into a
`text.utf8_builder` over the caller's buffer, so nothing is allocated.
Two texts that differ in case, or in how an accent is written, are equal
under `unicode.equal_canonical_caseless`, which needs no buffer at all.

Fixture source: `compiler/tests/fixtures/runtime/example-text-as-read/main.ldn`.

```landin
--  Text as a reader sees it: the characters a person counts, the words
--  in a sentence, and case that a comparison ignores, by strings/unicode.
import core/io
import core/text
import strings/unicode
import hosted/blocking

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

public main: () -> (code: i32) =
    code = 1
    host := blocking.new()
    mut storage: [256]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none
    version := unicode.unicode_version
    io.format(out, "Unicode {}.{}.{}\n", [any(addr version.major),
                                          any(addr version.minor),
                                          any(addr version.update)])
        else none

    --  "Amélie" with its é written as e and a combining acute, and two
    --  flags, each two regional indicators.
    names: [2]utf8 = ["Ame\u{301}lie", "the flags of the Netherlands and Japan"]
    samples: [2]utf8 = ["Ame\u{301}lie", "\u{1f1f3}\u{1f1f1}\u{1f1ef}\u{1f1f5}"]
    for index in usize(0)..<2 do
        name := names[index]
        sample := samples[index]
        (scalars, characters) := counts(sample)
        bytes := lenof text.bytes(sample)
        io.format(out, "{}: {} bytes, {} scalars, {} characters\n",
                  [any(addr name), any(addr bytes), any(addr scalars),
                   any(addr characters)])
            else none
    end for

    --  The words of a sentence: the pieces between word boundaries that
    --  hold a letter or a digit, not the spaces and punctuation between.
    sentence: utf8 = "Don't panic: it's 3.14, not 22/7."
    mut separator: utf8 = ""
    for piece in unicode.words(sentence) do
        word: utf8 = sentence[text.offset(piece.begins)..<text.offset(piece.ends)]
        mut wordlike: bool = false
        for scalar in word do
            if unicode.is_alphabetic(scalar)
              or unicode.category(scalar) == unicode.decimal_number
            then
                wordlike = true
            end if
        end for
        if wordlike then
            io.format(out, "{}[{}]", [any(addr separator), any(addr word)])
                else none
            separator = " "
        end if
    end for
    io.format(out, "\n", []) else none

    mut cased: [64]u8 = zeroed
    mut into: text.utf8_builder = text.utf8_over(cased)
    unicode.append_upper(into, "Straße") else begin return end
    upper: utf8 = text.utf8_used(into)
    io.format(out, "{}\n", [any(addr upper)]) else none
    text.utf8_clear(into)
    unicode.append_title(into, "the ǆungla of STRAẞE") else begin return end
    title: utf8 = text.utf8_used(into)
    io.format(out, "{}\n", [any(addr title)]) else none

    --  The same text whatever its case and however its accents are
    --  spelled: Unicode's canonical caseless match.
    same: bool = unicode.equal_canonical_caseless("STRASSE", "Stra\u{df}e")
    io.format(out, "STRASSE and Straße say the same: {}\n", [any(addr same)])
        else none
    code = 0
end main
```

It prints

```text
Unicode 18.0.0
Amélie: 8 bytes, 7 scalars, 6 characters
the flags of the Netherlands and Japan: 16 bytes, 4 scalars, 2 characters
[Don't] [panic] [it's] [3.14] [not] [22] [7]
STRASSE
The ǅungla Of Straße
STRASSE and Straße say the same: true
```

## Text in other encodings

Text that is not UTF-8, with `strings/encoding`. Each encoding is a value
the program names, `encoding.windows_1252` or `japanese.shift_jis`, and
a decoder appends the bytes' text to a `text.utf8_builder` over the
caller's buffer. An encoder writes text in an encoding, here ISO-2022-JP with its
escape sequences, and meets a scalar the encoding cannot hold by failing
or by writing an HTML character reference, as the program chose.

Fixture source: `compiler/tests/fixtures/runtime/example-text-encodings/main.ldn`.

```landin
--  Text in other encodings: bytes from Windows decoded to UTF-8, text
--  encoded for an old mail reader, and what an encoding cannot hold, by
--  strings/encoding.
import strings/encoding
import strings/encoding/japanese
import core/io
import core/text
import hosted/blocking

--  Write `bytes` as two hexadecimal digits each, a space between them.
hex: (inout out: io.buffered_writer(blocking.host), bytes: []u8) -> none =
    digits: []u8 = "0123456789abcdef"
    mut pair: [3]u8 = [0x20, 0, 0]
    mut first: usize = 1
    for byte in bytes do
        pair[1] = digits[usize(byte >> 4)]
        pair[2] = digits[usize(byte & 15)]
        io.put(out, pair[first..<3]) else none
        first = 0
    end for
    io.put(out, "\n") else none
end hex

--  Write `scalar` as itself if it is Latin or a currency sign, and as its
--  number, [U+65E5], if it is beyond them.
shown: (inout out: io.buffered_writer(blocking.host), scalar: u32) -> none =
    mut bytes: [8]u8 = zeroed
    mut piece := text.over(bytes)
    if scalar < 0x2100 then
        text.append_scalar(piece, scalar) else none
    else
        text.append(piece, "[U+") else none
        digits: []u8 = "0123456789ABCDEF"
        mut shift: u32 = 16
        while shift > 0 do
            shift -= 4
            text.append_byte(piece, digits[usize((scalar >> shift) & 15)])
                else none
        end while
        text.append_byte(piece, u8(']')) else none
    end if
    io.put(out, text.used(piece)) else none
end shown

public main: () -> (code: i32) =
    code = 1
    host := blocking.new()
    mut storage: [256]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none

    --  A page in windows-1252 and a file from Windows in Japanese,
    --  Shift_JIS: each scheme's decoder makes the bytes text.  The
    --  Japanese is printed as its scalars' numbers.
    pages: [2][]u8 = ["caf\xe9 cr\xe8me \x80 3", "\x93\xfa\x96{\x8c\xea"]
    schemes: [2]encoding.scheme = [encoding.windows_1252, japanese.shift_jis]
    mut buffer: [64]u8 = zeroed
    for index in usize(0)..<2 do
        which := schemes[index]
        mut into := text.utf8_over(buffer)
        mut decoding := encoding.decoder_new(which, encoding.replacing)
        encoding.decode(decoding, into, pages[index], true)
            else begin return end
        decoded := text.utf8_used(into)
        io.format(out, "{}: ", [any(addr which.name)])
            else none
        for scalar in decoded do
            shown(out, scalar)
        end for
        io.put(out, "\n") else none
    end for

    --  The same text for a mail reader that takes only ISO-2022-JP, which
    --  switches to JIS X 0208 and back to ASCII by escape sequences.
    mut bytes: [64]u8 = zeroed
    mut mail := text.over(bytes)
    mut jis := encoding.encoder_new(japanese.iso_2022_jp, encoding.refusing)
    encoding.encode(jis, mail, "\u{65e5}\u{672c}\u{8a9e} mail", true) else begin return end
    hex(out, text.used(mail))

    --  windows-1252 has no Japanese: refused, or written as references.
    mut narrow := text.over(bytes)
    mut strict := encoding.encoder_new(encoding.windows_1252, encoding.refusing)
    encoding.encode(strict, narrow, "caf\u{e9} \u{65e5}\u{672c}", true) else (problem)
        _ = problem
        io.format(out, "windows-1252 cannot hold U+65E5\n", []) else none
    end
    mut lenient := encoding.encoder_new(encoding.windows_1252,
                                        encoding.referencing)
    encoding.encode(lenient, narrow, "caf\u{e9} \u{65e5}\u{672c}", true) else begin return end
    hex(out, text.used(narrow))
    --  Read back, as a browser shows a submitted form's references.
    mut into := text.utf8_over(buffer)
    mut decoding := encoding.decoder_new(encoding.windows_1252,
                                         encoding.replacing)
    encoding.decode(decoding, into, text.used(narrow), true)
        else begin return end
    shown := text.utf8_used(into)
    io.format(out, "{}\n", [any(addr shown)]) else none
    code = 0
end main
```

It prints

```text
windows-1252: café crème € 3
Shift_JIS: [U+65E5][U+672C][U+8A9E]
1b 24 42 46 7c 4b 5c 38 6c 1b 28 42 20 6d 61 69 6c
windows-1252 cannot hold U+65E5
63 61 66 e9 20 26 23 32 36 30 38 35 3b 26 23 32 36 34 31 32 3b
café &#26085;&#26412;
```

## Insertion sort

Insertion sort grows a sorted prefix, moving each new value left past the
larger ones. It sorts a writable slice in place [0570].

The `show` helper declares what can fail and passes each failure on with
`try` [0940] [0960]. `main` does not mind a failed print, so it calls
`show` with `else none` [1030].

Fixture source: `compiler/tests/fixtures/runtime/example-insertion-sort/main.ldn`.

```landin
--  Insertion sort grows a sorted prefix, moving each new value left past
--  the larger ones before it.
import core/io
import core/mem
import core/text
import hosted/blocking

insertion_sort: (values: []mut i32) -> none =
    for index in 1..<lenof values do
        mut current: usize = index
        while current > 0 and values[current - 1] > values[current] do
            saved: i32 = values[current - 1]
            values[current - 1] = values[current]
            values[current] = saved
            dec current
        end while
    end for
end insertion_sort

--- `label`, then each of `values` after a space, then a newline.
show: (inout out: io.buffered_writer(blocking.host), label: utf8,
       values: []i32)
      -> none ! io.io_failed | mem.out_of_memory | text.invalid_format =
    try io.format(out, "{}:", [any(addr label)])
    for value in values do
        try io.format(out, " {}", [any(addr value)])
    end for
    try io.put(out, "\n")
end show

public main: () -> (code: i32) =
    host := blocking.new()
    mut storage: [256]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none

    mut values: [8]i32 = [9, -4, 7, 7, 0, -9, 42, 1]
    show(out, "before", values) else none
    insertion_sort(values)
    show(out, "after", values) else none
    code = 0
end main
```

It prints

```text
before: 9 -4 7 7 0 -9 42 1
after: -9 -4 0 1 7 7 9 42
```

## Binary search

Binary search from [Rosetta Code](https://rosettacode.org/wiki/Binary_search)
returns an `answer`, a struct whose `kind` is a variant [0680]: `found`
with the value's index, counted from zero, or `missing`.

`search` is a function of its own, so it returns from inside the loop when
it finds the value [1190]. The statement after the loop runs only when the
loop ran out, and sets `missing` [1170]. `main` takes the answer apart with
`match` [1210].

Fixture source: `compiler/tests/fixtures/runtime/example-binary-search/main.ldn`.

```landin
--  Binary search halves a sorted slice until it finds the value or runs
--  out of places to look.  The answer is a variant: found, with an index,
--  or missing.
import core/io
import hosted/blocking

answer: type = struct
    kind: variant
        found: (index: usize) |
        missing
    end kind
end answer

search: (values: []i32, needle: i32) -> (result: answer) =
    mut left: usize = 0
    mut right: usize = lenof values
    while left < right do
        middle: usize = left + (right - left) / 2
        if values[middle] == needle then
            result = answer(kind: found(index: middle))
            return
        end if
        if values[middle] < needle then
            left = middle + 1
        else
            right = middle
        end if
    end while
    result = answer(kind: missing)
end search

public main: () -> (code: i32) =
    host := blocking.new()
    mut storage: [256]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none

    values: [10]i32 = [-20, -5, 0, 3, 8, 11, 18, 21, 34, 55]
    needles: [4]i32 = [-20, 3, 4, 55]
    for needle in needles do
        result: answer = search(values, needle)
        match result.kind
            found(index):
                io.format(out, "{} is at index {}\n",
                          [any(addr needle), any(addr index)]) else none
            missing: io.format(out, "{} is missing\n", [any(addr needle)])
                else none
        end match
    end for
    code = 0
end main
```

It prints

```text
-20 is at index 0
3 is at index 3
4 is missing
55 is at index 9
```

## Sieve of Eratosthenes

The [Rosetta Code](https://rosettacode.org/wiki/Sieve_of_Eratosthenes)
classic: a `zeroed` array of flags [0540], marked through a writable slice
[0570], and the numbers left unmarked are the primes.

Fixture source: `compiler/tests/fixtures/runtime/example-sieve-of-eratosthenes/main.ldn`.

```landin
--  The sieve of Eratosthenes: cross out the multiples of each prime, and
--  the numbers left are the primes.
import core/io
import hosted/blocking

--- Mark every number below `lenof composite` that is not prime.
sieve: (composite: []mut bool) -> none =
    composite[0] = true
    composite[1] = true
    for candidate in 2..<lenof composite do
        --  A smaller multiple has a smaller prime factor, which has already
        --  marked it, so the marking starts at the square.
        if not composite[candidate]
          and candidate <= (lenof composite - 1) / candidate
        then
            mut multiple: usize = candidate * candidate
            while multiple < lenof composite do
                composite[multiple] = true
                multiple += candidate
            end while
        end if
    end for
end sieve

public main: () -> (code: i32) =
    host := blocking.new()
    mut storage: [512]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none

    mut composite: [100]bool = zeroed
    sieve(composite)
    io.put(out, "primes below 100:") else none
    mut count: u32 = 0
    for number in 0..<lenof composite do
        if not composite[number] then
            io.format(out, " {}", [any(addr number)]) else none
            inc count
        end if
    end for
    io.format(out, "\n{} primes\n", [any(addr count)]) else none
    code = 0
end main
```

It prints

```text
primes below 100: 2 3 5 7 11 13 17 19 23 29 31 37 41 43 47 53 59 61 67 71 73 79 83 89 97
25 primes
```

## Run-length encoding

[Run-length encoding](https://rosettacode.org/wiki/Run-length_encoding)
writes each run of one repeated byte as its length and the byte. `encode`
fills storage its caller provides with `run` structs [0670] [0700], one
slot per input byte so that every run fits. The text literal is a `[]u8`
because its declaration says so [0260].

Fixture source: `compiler/tests/fixtures/runtime/example-run-length-encoding/main.ldn`.

```landin
--  Run-length encoding: each run of one repeated byte becomes its length
--  and the byte, so AAAB is 3A1B.
import core/io
import hosted/blocking

--- A run: where in the input it starts, and how many bytes long it is.
run: type = struct
    start: usize
    length: usize
end run

--- The runs of `input`, written into `runs`, which the caller makes as
--- long as the input so that every run fits.
encode: (input: []u8, runs: []mut run) -> (used: usize) =
    used = 0
    for at in 0..<lenof input do
        if used > 0 and input[runs[used - 1].start] == input[at] then
            inc runs[used - 1].length
        else
            runs[used] = run(start: at, length: 1)
            inc used
        end if
    end for
end encode

public main: () -> (code: i32) =
    host := blocking.new()
    mut storage: [256]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none

    input: []u8 = "AAAABBBCCDAA"
    mut runs: [12]run = zeroed
    used: usize = encode(input, runs)

    io.format(out, "input:   {}\nencoded: ", [any(addr input)]) else none
    for each in runs[0..<used] do
        byte: []u8 = input[each.start..<each.start + 1]
        io.format(out, "{}{}", [any(addr each.length), any(addr byte)])
            else none
    end for
    io.put(out, "\n") else none
    code = 0
end main
```

It prints

```text
input:   AAAABBBCCDAA
encoded: 4A3B2C1D2A
```

## Sections of a WebAssembly module

The program reads the WebAssembly module its first argument names and
prints its version and a line for each section, as `wasm-objdump -h` does.
It adds a custom section's name and the exports of the export section. A
module is a magic number, a version and a run of sections, each an
identifier byte and a length before its contents. When something fails,
the program says what in words on standard error and returns 1.

The program runs on the host and reads the sections of a `.wasm` file;
compiling Landin to WebAssembly is in
[the refine manual](docs/refine.md#browser-webassembly) and
[the target contracts](docs/target-wasm.md#freestanding-webassembly).

- Every `core/bits` read takes the bytes and `at`, the offset of the next
  byte, and moves `at` past what it read. Only `at` is `inout` [0900], so
  the bytes stay readable while earlier views of them are in use.
- `bits.take(bytes, at, 4)` lends the next four bytes as a view of
  `bytes`, here the magic number, and copies nothing. A file shorter than
  that fails, and the `else` block turns the failure into the program's
  own `not_a_module` [1030].
- `bits.read_u32(bytes, at, bits.little)` reads the version, four bytes
  with the least significant first. The byte order is an argument of
  every fixed-width read wider than a byte; a LEB128 read takes none.
- `bits.read_uleb128` reads a length, a count or an index in LEB128, the
  variable-length form WebAssembly writes them in. It fails
  `bits.invalid_varint` for one longer than 64 bits allow.
- A read with too few bytes left fails `mem.out_of_bounds` and does not
  trap, and `try` passes the failure on [0960]. A file cut short where
  the program reads, in the magic number, a header, a length, a name or an
  export entry, therefore ends in a message. The program skips the
  contents of most sections, so most corruption inside one goes
  unnoticed.
- `read_name` returns a view declared `from bytes`, so the name it lends
  is known to come from the module's bytes [0790]. The program checks a
  length against the bytes left before narrowing it to `usize`.
- `list_exports` reads a section's contents with an offset of its own,
  starting at 0, since `contents` is a slice like any other.
- The file is read into a module-level buffer of 65536 bytes, and a
  `defer` tries to close it when `read_file` returns or fails, ignoring
  a failure to close [1100]. A file that
  fills the buffer, one of 65,536 bytes or more, is the failure
  `mem.out_of_memory`.
- `not_a_module` begins its doc comment with its phrase. `complain` is
  generic over the failure set, so it takes the library's failures and
  `not_a_module` in one parameter, and `compiler.summary` gives the words
  for each.

Fixture source: `compiler/tests/fixtures/runtime/example-wasm-sections/main.ldn`.

```landin
--  List the sections of the WebAssembly module the first argument names,
--  and the names its export section gives, as `wasm-objdump -h` and `-x`
--  do.  A module is a magic number, a version and a run of sections, each
--  an identifier byte and a length in LEB128 before its contents.  A
--  failure is said in words on standard error, and the program then
--  returns 1.
import core/bits
import core/io
import core/mem
import core/text
import hosted/blocking

--- The most of a module the program reads.
capacity: usize = 65536

--- not a WebAssembly module
---
--- A file that does not begin as a WebAssembly module does.
not_a_module: atom

--- The name the specification gives section `id`.
section_name: (id: u8) -> (name: []u8) =
    name = if id == 0 then "custom" elsif id == 1 then "type"
           elsif id == 2 then "import" elsif id == 3 then "function"
           elsif id == 4 then "table" elsif id == 5 then "memory"
           elsif id == 6 then "global" elsif id == 7 then "export"
           elsif id == 8 then "start" elsif id == 9 then "element"
           elsif id == 10 then "code" elsif id == 11 then "data"
           elsif id == 12 then "data count" else "unknown" end if
end section_name

--- What an export's kind byte says it is.
kind_name: (kind: u8) -> (name: []u8) =
    name = if kind == 0 then "function" elsif kind == 1 then "table"
           elsif kind == 2 then "memory" elsif kind == 3 then "global"
           else "unknown" end if
end kind_name

--- A name at `at`: its length in LEB128, then its bytes, lent from
--- `bytes`.
read_name: (bytes: []u8, inout at: usize) -> (name: []u8 from bytes) ! ... =
    length: u64 = try bits.read_uleb128(bytes, at)
    fail mem.out_of_bounds when length > u64(lenof bytes - at)
    name = try bits.take(bytes, at, usize(length))
end read_name

--- Print each export of an export section's `contents`: its kind, its
--- index and its name.
list_exports: (host: blocking.host, contents: []u8) -> none ! ... =
    mut at: usize = 0
    count: u64 = try bits.read_uleb128(contents, at)
    for each in u64(0)..<count do
        _ = each
        name: []u8 = try read_name(contents, at)
        kind: []u8 = kind_name(try bits.read_u8(contents, at))
        index: u64 = try bits.read_uleb128(contents, at)
        try io.write_format(host, io.out(host), "  export {} {} {}\n",
                            [any(addr kind), any(addr index), any(addr name)])
    end for
end list_exports

--- Print the version of the module in `bytes` and a line for each of its
--- sections, with a custom section's name and an export section's
--- exports.
list_sections: (host: blocking.host, bytes: []u8) -> none ! ... =
    mut at: usize = 0
    magic: []u8 = bits.take(bytes, at, 4) else begin
        fail not_a_module
    end
    fail not_a_module when magic[0] <> 0 or magic[1] <> 0x61
      or magic[2] <> 0x73 or magic[3] <> 0x6d
    version: u32 = try bits.read_u32(bytes, at, bits.little)
    try io.write_format(host, io.out(host), "version {}\n",
                        [any(addr version)])
    while at < lenof bytes do
        id: u8 = try bits.read_u8(bytes, at)
        size: u64 = try bits.read_uleb128(bytes, at)
        fail mem.out_of_bounds when size > u64(lenof bytes - at)
        contents: []u8 = try bits.take(bytes, at, usize(size))
        name: []u8 = section_name(id)
        try io.write_format(host, io.out(host), "{} section, {} bytes",
                            [any(addr name), any(addr size)])
        if id == 0 then
            mut inside: usize = 0
            label: []u8 = try read_name(contents, inside)
            try io.write_format(host, io.out(host), ": {}",
                                [any(addr label)])
        end if
        try io.write(host, io.out(host), "\n")
        if id == 7 then try list_exports(host, contents) end if
    end while
end list_sections

--- Read up to `capacity` bytes of the file at `path` into `storage`, and
--- say how many it held.
read_file: (host: blocking.host, path: text.os_string, storage: []mut u8)
           -> (count: usize) ! ... =
    count = 0
    file := try io.open_read(host, path)
    defer io.close(host, file) else none
    loop do
        got: usize = try io.read(host, file, storage[count..<lenof storage])
        break when got == 0
        count = count + got
        fail mem.out_of_memory when count == lenof storage
    end loop
end read_file

--- Say on standard error what failed and why.
complain: (failure_type: type, host: blocking.host, subject: []u8,
           problem: failure_type) -> none =
    words: utf8 = compiler.summary(problem)
    io.write_format(host, io.err(host), "sections: {}: {}\n",
                    [any(addr subject), any(addr words)]) else none
end complain

mut storage: [capacity]u8 = zeroed

public main: () -> (code: i32) =
    host := blocking.new()
    code = 1
    path := io.argument(host, 0) else begin
        io.write(host, io.err(host), "usage: sections FILE\n") else none
        return
    end
    subject: []u8 = text.os_string_bytes(path)
    count := read_file(host, path, storage) else (problem)
        complain(host, subject, problem)
        return
    end
    list_sections(host, storage[0..<count]) else (problem)
        complain(host, subject, problem)
        return
    end
    code = 0
end main
```

Named a module that exports two functions and its memory:

```sh
refine compile main.ldn -o sections
./sections module.wasm
```

it prints the text below. Named a file that does not begin with a
module's magic number, it prints
`sections: notes.log: not a WebAssembly module` on standard error and
returns 1.

```text
version 1
type section, 7 bytes
function section, 3 bytes
memory section, 3 bytes
export section, 24 bytes
  export function 0 add
  export function 1 twice
  export memory 0 memory
code section, 17 bytes
custom section, 29 bytes: producers
```

## Merge sort

Merge sort halves the range, sorts each half by calling itself, and merges
the two halves through a work array the caller lends. `return when` ends
the recursion at a range of fewer than two elements, an empty range
included [0970].

Fixture source: `compiler/tests/fixtures/runtime/example-merge-sort/main.ldn`.

```landin
--  Merge sort halves the range, sorts each half, and merges the two sorted
--  halves back through a work array the caller lends.
import core/io
import core/mem
import core/text
import hosted/blocking

merge_sort: (values: []mut i32, work: []mut i32, left: usize, right: usize)
            -> none =
    return when right - left < 2
    middle: usize = left + (right - left) / 2
    merge_sort(values, work, left, middle)
    merge_sort(values, work, middle, right)

    for index in left..<right do
        work[index] = values[index]
    end for
    mut from_left: usize = left
    mut from_right: usize = middle
    for destination in left..<right do
        if from_right >= right
          or (from_left < middle and work[from_left] <= work[from_right])
        then
            values[destination] = work[from_left]
            inc from_left
        else
            values[destination] = work[from_right]
            inc from_right
        end if
    end for
end merge_sort

--- `label`, then each of `values` after a space, then a newline.
show: (inout out: io.buffered_writer(blocking.host), label: utf8,
       values: []i32)
      -> none ! io.io_failed | mem.out_of_memory | text.invalid_format =
    try io.format(out, "{}:", [any(addr label)])
    for value in values do
        try io.format(out, " {}", [any(addr value)])
    end for
    try io.put(out, "\n")
end show

public main: () -> (code: i32) =
    host := blocking.new()
    mut storage: [256]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none

    mut values: [8]i32 = [-12, 5, 0, 99, 5, 2, -3, 18]
    mut work: [8]i32 = zeroed
    show(out, "before", values) else none
    merge_sort(values, work, 0, 8)
    show(out, "after", values) else none
    code = 0
end main
```

It prints

```text
before: -12 5 0 99 5 2 -3 18
after: -12 -3 0 2 5 5 18 99
```

## Dice and a shuffled deck

The program rolls two dice 600 times and prints how often each total came
up. It then rolls a loaded die sixty times, shuffles a deck of cards,
deals five and picks a trump suit. Every draw comes from a `core/random`
generator seeded with the number you give as the argument. With no
argument the seed comes from the system's entropy.

- `random.new(seed)` makes a generator from a number. A seed gives the same
  sequence on every target, so `./dice 2026` prints the same report
  wherever it runs. The generator is not cryptographic: bytes for a key
  come from `io.fill_random`.
- The table declares one optional positional argument, `SEED`, read as
  an unsigned number; `args.parse_process` refuses one that is not, and
  `args.reply` says so on standard error and gives the status 2.
- `seeded` takes `SEED` when `args.count` says it was given [1650].
  Otherwise `random.from_entropy(host)` asks the host for a seed, since
  entropy is a capability like any other [1660], and `try` passes on a
  failure to read it [0960].
- `random.between_i64(source, 1, 6)` draws a number from 1 to 6, both
  ends included, each equally likely. The generator is an `inout`
  parameter, because every draw changes it.
- `random.weighted(source, loaded)` draws a face of the loaded die. A
  face's chance is its weight's share of all the weights, so on each
  draw the six, weighted 5, is five times as likely as any other face.
- `random.shuffle(deck, source)` puts the deck in a random order with the
  Fisher-Yates shuffle, each of its steps a uniform draw among the cards
  not yet placed.
  `random.pick(source, suits)` then draws one of the four suits.
- `roll_dice` lines its columns up with placeholder widths: `{:2}` writes
  a total at least two wide and `{:3}` a count at least three, as
  [formatting in `core/text`](docs/library.md#formatting) describes. A
  `while` loop draws each bar [1140], and `for` walks the totals and the
  first five cards [1150].
- When the system's entropy cannot be read, `main` says why on standard
  error and returns 1 [1030].

Fixture source: `compiler/tests/fixtures/runtime/example-dice-and-cards/main.ldn`.

```landin
--  Roll two dice six hundred times and count each total, roll a loaded
--  die, then shuffle a deck of cards, deal a hand of five and pick the
--  trump suit.  The draws come from a generator
--  seeded with the number given as the argument, so a seed prints the same
--  report on every target; with no argument the seed comes from the
--  system's entropy, and every run differs.
import core/args
import core/io
import core/random
import hosted/blocking
import hosted/heap

--- How many times the two dice are rolled.
rolls: u32 = 600

--- The generator the report draws from: seeded with the argument `SEED`
--- when it was given, so a run can be repeated, and from the system's
--- entropy when it was not.
seeded: (host: blocking.host, parsed: args.found)
        -> (source: random.generator) ! ... =
    if args.count(parsed, "SEED") == 0 then
        source = try random.from_entropy(host)
        return
    end if
    seed := try args.get(parsed, "SEED")
    source = random.new(seed.unsigned)
end seeded

--- Roll two dice `rolls` times and print how often each total came up, with
--- a bar of one `#` for every five rolls.
roll_dice: (host: blocking.host, inout source: random.generator)
           -> none ! ... =
    mut counts: [13]u32 = zeroed
    mut left: u32 = rolls
    while left > 0 do
        dec left
        first: i64 = random.between_i64(source, 1, 6)
        second: i64 = random.between_i64(source, 1, 6)
        inc counts[usize(first + second)]
    end while
    for total in usize(2)..<13 do
        count: u32 = counts[total]
        --  `{:2}` writes the total two wide and `{:3}` the count three,
        --  a number to the right of its width.
        try io.write_format(host, io.out(host), "{:2} {:3} ",
                            [any(addr total), any(addr count)])
        mut marks: u32 = count / 5
        while marks > 0 do
            dec marks
            try io.write(host, io.out(host), "#")
        end while
        try io.write(host, io.out(host), "\n")
    end for
end roll_dice

--- A die loaded so that a six comes up five times as often as each other
--- face: the weight of each face, one to six.
loaded: [6]u64 = [1, 1, 1, 1, 1, 5]

--- Roll the loaded die sixty times and print the faces it showed.
roll_loaded: (host: blocking.host, inout source: random.generator)
             -> none ! ... =
    try io.write(host, io.out(host), "loaded:")
    for roll in usize(0)..<60 do
        _ = roll
        face: usize = random.weighted(source, loaded[0..<6]) + 1
        try io.write_format(host, io.out(host), " {}", [any(addr face)])
    end for
    try io.write(host, io.out(host), "\n")
end roll_loaded

--- Shuffle a deck of 52 cards, each a number from 0 to 51 whose rank is
--- the number modulo 13 and whose suit is the number divided by 13, and
--- print the first five, then a trump suit picked from the four.
deal: (host: blocking.host, inout source: random.generator) -> none ! ... =
    ranks: []u8 = "A23456789TJQK"
    suits: []u8 = "SHDC"
    mut deck: [52]u8 = zeroed
    for card in usize(0)..<52 do
        deck[card] = u8(card)
    end for
    random.shuffle(deck, source)
    try io.write(host, io.out(host), "hand:")
    for card in deck[0..<5] do
        name: [3]u8 = [u8(' '), ranks[usize(card) % 13], suits[usize(card) / 13]]
        try io.write(host, io.out(host), name)
    end for
    trump: [1]u8 = [random.pick(source, suits)]
    try io.write(host, io.out(host), "\ntrumps: ")
    try io.write(host, io.out(host), trump)
    try io.write(host, io.out(host), "\n")
end deal

--- Seed a generator, roll the dice and the loaded die and deal a hand
--- from it.
report: (host: blocking.host, parsed: args.found) -> none ! ... =
    mut source: random.generator = try seeded(host, parsed)
    try roll_dice(host, source)
    try roll_loaded(host, source)
    try deal(host, source)
end report

public main: () -> (code: i32) =
    host := blocking.new()
    memory := heap.new()
    table: [1]args.argument = [
        args.optional(args.typed(args.positional("SEED",
                                                 "the number to draw from"),
                                 args.as_unsigned))
    ]
    program := args.command_of("dice", "Roll dice and deal a hand of cards.",
                               table[0..<1])
    mut parsed := args.new()
    defer args.release(parsed, memory)
    args.parse_process(memory, host, program, parsed) else begin
        code = args.reply(memory, host, parsed)
        return
    end
    code = 1
    report(host, parsed) else (problem)
        words: utf8 = compiler.summary(problem)
        io.write_format(host, io.err(host), "dice: {}\n",
                        [any(addr words)]) else none
        return
    end
    code = 0
end main
```

Given a seed:

```sh
refine compile main.ldn -o dice
./dice 2026
```

it prints

```text
 2  20 ####
 3  36 #######
 4  49 #########
 5  58 ###########
 6  93 ##################
 7 107 #####################
 8  63 ############
 9  70 ##############
10  51 ##########
11  37 #######
12  16 ###
loaded: 1 5 2 6 6 6 6 6 6 6 6 5 5 5 2 4 4 6 3 6 1 3 3 3 2 4 3 6 6 6 2 6 4 6 6 6 3 6 6 1 3 6 6 6 3 6 6 6 1 2 4 5 6 6 6 6 2 3 6 2
hand: 7D JC AC 7C QD
trumps: C
```

## Sensors

The language's main ideas working together in one program. Two kinds of
sensor conform to one concept [1230] [1240] and share one array as
`any sensor` values [1370], so each read is dispatched at runtime.

- `poll` is generic over its allocator [1290] [1360]; `main` lends it an
  arena over 256 bytes of its own frame [0820], and the list of readings
  grows there and nowhere else.
- A read can fail with a declared atom [0940]: the poll skips the unplugged
  door, would stop at a jammed sensor, and passes running out of memory on
  with `try` [0960].

Fixture source: `compiler/tests/fixtures/runtime/example-sensors/main.ldn`.

```landin
--  Sensors of different kinds behind one concept, polled through `any`,
--  their readings kept in a list whose memory the caller lends.
import core/arena
import core/io
import core/mem
import core/vec
import hosted/blocking

offline: atom
jammed: atom

sensor: type = concept (t: type)
    read: (self: ptr mut t) -> (value: i32) ! offline | jammed
end sensor

thermometer: type = struct
    celsius: i32
end thermometer

door: type = struct
    openings: i32
    wired: bool
end door

read_thermometer: (self: ptr mut thermometer)
                  -> (value: i32) ! offline | jammed =
    fail jammed when self.val.celsius < -40
    value = self.val.celsius
end read_thermometer

read_door: (self: ptr mut door) -> (value: i32) ! offline | jammed =
    fail offline when not self.val.wired
    inc self.val.openings
    value = self.val.openings
end read_door

thermometer is sensor (read: read_thermometer)
door is sensor (read: read_door)

--- Generic over where the memory comes from; the caller decides.
poll: (provider: type is mem.allocator, memory: provider,
       sensors: []mut any sensor)
      -> (readings: vec.list(i32)) ! mem.out_of_memory | jammed =
    readings = vec.new(item: i32)
    for device in sensors do
        --  An unplugged sensor is skipped; a jammed one stops the poll.
        value := device.read() else (why)
            fail jammed when why == jammed
            continue
        end
        try vec.push(readings, memory, value)
    end for
end poll

public main: () -> (code: i32) =
    host := blocking.new()
    mut storage: [256]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none

    --  The readings live in an arena over 256 bytes of this frame.
    mut bytes: [256]u8 = zeroed
    mut space: arena.space = zeroed
    bump := arena.over_unchecked(space, addr bytes[0], lenof bytes)

    mut kitchen: thermometer = (celsius: 21)
    mut hall: thermometer = (celsius: 19)
    mut front: door = (openings: 1, wired: true)
    mut cellar: door = (openings: 0, wired: false)
    mut sensors: [4]any sensor
    sensors[0] = any(addr kitchen)
    sensors[1] = any(addr front)
    sensors[2] = any(addr cellar)
    sensors[3] = any(addr hall)

    mut readings := poll(bump, sensors[0..<4]) else (problem)
        if problem == jammed then
            io.put(out, "a sensor is jammed\n") else none
        else
            io.put(out, "out of memory\n") else none
        end if
        code = 1
        return
    end
    defer vec.release(readings, bump)

    for value in vec.used(readings) do
        io.format(out, "read {}\n", [any(addr value)]) else none
    end for
    count: usize = vec.length(readings)
    io.format(out, "{} of 4 sensors answered\n", [any(addr count)]) else none
    code = 0
end main
```

It prints

```text
read 21
read 2
read 19
3 of 4 sensors answered
```

## Heat and transport

Two fields of `numeric/pde`. Heat spreads through a square plate whose left
edge is held at 100 degrees and right edge at 0, its top and bottom
insulated: finite differences on a grid of 11 by 11 nodes turn the heat
equation into a sparse system, and `numeric/ode`'s Dormand–Prince method
follows its rate of change through time, printing the temperatures along
the plate's middle at three times.

Then a dye enters the lower half of a
channel and is carried along it by a steady flow, diffusing as it goes:
finite volumes on a mesh of 400 triangles, which the program builds,
convection taken upwind, and `numeric/sparse`'s BiCGSTAB solving the steady
state. The triangles' faces meet the lines between their centres askew,
so the diffusion is assembled again from each solution's gradient four
times.

- The plate's system is a struct the program defines [0670], passed to
  the stepper as its context, and the mesh's failure to be built is
  passed on with `try` [0960].
- The program supplies all the storage and allocates nothing from a heap.
  The large arrays are in module storage; the grid's bounds, the patches,
  the times and the output buffer are locals.

Fixture source: `compiler/tests/fixtures/runtime/example-heat-and-transport/main.ldn`.

```landin
--  Two fields: heat spreading through a square plate whose left edge is
--  held at 100 degrees and right edge at 0, by finite differences on a
--  grid and numeric/ode's Dormand–Prince method; and a dye carried along a
--  channel by a steady flow, by finite volumes on a mesh of triangles.
import numeric/dense
import core/io
import numeric/ode
import numeric/pde
import numeric/sparse
import hosted/blocking

--- What the plate's equation needs: its system, assembled once, and
--- the area each node stands for.
plate: type = struct
    s: pde.system(f64)
    areas: []f64
end plate

--  The rate of change of each node's temperature.
warming: (by: plate, t: f64, y: []f64, slope: []mut f64) -> none =
    pde.rate(by.s, by.areas, y, slope)
end warming

mut starts: [122]usize = zeroed
mut indices: [561]usize = zeroed
mut values: [561]f64 = zeroed
mut source: [121]f64 = zeroed
mut diagonal: [121]usize = zeroed
mut held: [121]bool = zeroed
mut areas: [121]f64 = zeroed
mut temperature: [121]f64 = zeroed
mut states: [363]f64 = zeroed
mut scratch: [1210]f64 = zeroed
mut hot: [11]f64 = zeroed
mut cold: [11]f64 = zeroed
mut insulated: [11]f64 = zeroed

--  The temperatures along the plate's middle at three times.
heat: (inout out: io.buffered_writer(blocking.host)) -> none =
    lower: [2]f64 = [0.0, 0.0]
    upper: [2]f64 = [1.0, 1.0]
    counts: [2]usize = [11, 11]
    g := pde.grid_over(2, counts, lower, upper)
    s := pde.grid_system(g, starts, indices, values, source, diagonal, held)
    for k in usize(0)..<11 do
        hot[k] = 100.0
    end for
    --  Left and right held at 100 and 0, top and bottom insulated.
    sides: [4]pde.patch(f64) = [(kind: pde.fixed_value, values: hot[0..<11]),
                                (kind: pde.fixed_value, values: cold[0..<11]),
                                (kind: pde.fixed_gradient, values: insulated[0..<11]),
                                (kind: pde.fixed_gradient, values: insulated[0..<11])]
    pde.clear_grid(s, g, sides)
    pde.add_grid_diffusion(s, g, 1.0, sides)
    pde.grid_volumes(g, areas)
    for node in usize(0)..<121 do
        temperature[node] = if held[node] then source[node] else 0.0 end if
    end for
    times: [3]f64 = [0.01, 0.05, 0.2]
    by: plate = (s: s, areas: areas[0..<121])
    result := ode.solve(ode.dormand_prince, warming, by, 0.0, 0.2, temperature,
                        ode.tolerances(f64(1.0e-6), f64(1.0e-6)), times, states, scratch,
                        diagonal[0..<0])
    io.format(out, "Heat, {} steps:\n", [any(addr result.steps)]) else none
    for k in usize(0)..<3 do
        io.format(out, "  t = {:.2}:", [any(addr times[k])]) else none
        for i in usize(0)..<11 do
            io.format(out, " {:5.1}", [any(addr states[k * 121 + 55 + i])]) else none
        end for
        io.format(out, "\n", []) else none
    end for
end heat

--  The channel, 2 long and 1 high, in 20 by 10 squares each split
--  into two triangles along its rising diagonal.
long: usize = 20
high: usize = 10
mut points: [462]f64 = zeroed
mut face_starts: [631]usize = zeroed
mut face_points: [1260]usize = zeroed
mut owner: [630]usize = zeroed
mut neighbour: [570]usize = zeroed
mut patch_starts: [5]usize = zeroed
mut storage: [4290]f64 = zeroed
mut mesh_scratch: [800]f64 = zeroed
mut cell_starts: [401]usize = zeroed
mut cell_indices: [1540]usize = zeroed
mut cell_values: [1540]f64 = zeroed
mut factors: [1540]f64 = zeroed
mut cell_source: [400]f64 = zeroed
mut cell_diagonal: [400]usize = zeroed
mut cell_held: [400]bool = zeroed
mut couplings: [1140]usize = zeroed
mut dye: [400]f64 = zeroed
mut gradient: [800]f64 = zeroed
mut gradient_scratch: [1200]f64 = zeroed
mut velocity: [1260]f64 = zeroed
mut fluxes: [630]f64 = zeroed
mut face_dye: [630]f64 = zeroed
mut inlet: [10]f64 = zeroed
mut walls: [20]f64 = zeroed
mut outlet: [10]f64 = zeroed
mut solve_scratch: [2400]f64 = zeroed

--  Point (i, j) of the channel.
at: (i: usize, j: usize) -> (p: usize) =
    p = j * (long + 1) + i
end at

--  The triangle of square (i, j) on its bottom or right edge, `upper`
--  false, or on its top or left edge.
triangle: (i: usize, j: usize, upper: bool) -> (c: usize) =
    c = 2 * (j * long + i) + (if upper then usize(1) else usize(0) end if)
end triangle

--  Face `f` from point `a` to point `b`, between cells `p` and `q`.
edge: (f: usize, a: usize, b: usize, p: usize, q: usize) -> none =
    face_starts[f] = 2 * f
    face_points[2 * f] = a
    face_points[2 * f + 1] = b
    owner[f] = p
    if f < 570 then
        neighbour[f] = q
    end if
end edge

--  The channel's mesh: its internal edges, then the inlet, the outlet,
--  the floor and the roof.
channel: () -> (m: pde.mesh(f64)) ! pde.degenerate =
    for j in usize(0)..<high + 1 do
        for i in usize(0)..<long + 1 do
            points[2 * at(i, j)] = f64(i) / 10.0
            points[2 * at(i, j) + 1] = f64(j) / 10.0
        end for
    end for
    mut f: usize = 0
    for j in usize(0)..<high do
        for i in usize(0)..<long do
            edge(f, at(i, j), at(i + 1, j + 1), triangle(i, j, false), triangle(i, j, true))
            inc f
            if i + 1 < long then
                edge(f, at(i + 1, j), at(i + 1, j + 1), triangle(i, j, false),
                     triangle(i + 1, j, true))
                inc f
            end if
            if j + 1 < high then
                edge(f, at(i, j + 1), at(i + 1, j + 1), triangle(i, j, true),
                     triangle(i, j + 1, false))
                inc f
            end if
        end for
    end for
    patch_starts[0] = f
    for j in usize(0)..<high do
        edge(f, at(0, j), at(0, j + 1), triangle(0, j, true), 0)
        inc f
    end for
    patch_starts[1] = f
    for j in usize(0)..<high do
        edge(f, at(long, j), at(long, j + 1), triangle(long - 1, j, false), 0)
        inc f
    end for
    patch_starts[2] = f
    for i in usize(0)..<long do
        edge(f, at(i, 0), at(i + 1, 0), triangle(i, 0, false), 0)
        inc f
    end for
    for i in usize(0)..<long do
        edge(f, at(i, high), at(i + 1, high), triangle(i, high - 1, true), 0)
        inc f
    end for
    patch_starts[3] = patch_starts[2] + long
    patch_starts[4] = f
    face_starts[f] = 2 * f
    m = try pde.mesh_over(2, points, face_starts, face_points, owner, neighbour, patch_starts,
                          400, storage, mesh_scratch)
end channel

--  Dye entering the lower half of the channel's inlet, carried to the
--  right at unit speed and diffusing as it goes; the dye leaving at each
--  height.
transport: (inout out: io.buffered_writer(blocking.host)) -> none ! pde.degenerate =
    m := try channel()
    s := pde.mesh_system(m, cell_starts, cell_indices, cell_values, cell_source, cell_diagonal,
                         cell_held, couplings)
    for j in usize(0)..<high do
        inlet[j] = if j < high / 2 then 1.0 else 0.0 end if
    end for
    patches: [4]pde.patch(f64) = [(kind: pde.fixed_value, values: inlet[0..<10]),
                                  (kind: pde.fixed_gradient, values: outlet[0..<10]),
                                  (kind: pde.fixed_gradient, values: walls[0..<long]),
                                  (kind: pde.fixed_gradient, values: walls[0..<long])]
    for f in usize(0)..<630 do
        velocity[2 * f] = 1.0
    end for
    pde.flux(m, velocity, fluxes)
    --  The triangles' faces meet the lines between their centres
    --  askew, so the system is assembled again from each solution's
    --  gradient.
    for pass in usize(0)..<4 do
        try pde.gradient(m, dye, patches, pde.least_squares, gradient, gradient_scratch)
        pde.clear(s)
        pde.add_diffusion(s, m, 0.01, patches, gradient)
        pde.add_convection(s, m, fluxes, pde.upwind, patches, gradient)
        p := sparse.incomplete_lu(s.matrix, factors) else begin
            return
        end
        _ = sparse.solve_bicgstab(dense.vector_over(dye), s.matrix, dense.vector_over(cell_source),
                                  p, 1.0e-10, 1000, solve_scratch)
    end for
    pde.interpolate(m, dye, patches, pde.upwind, fluxes, gradient, face_dye)
    mut carried: f64 = 0.0
    for f in patch_starts[1]..<patch_starts[2] do
        carried = carried + fluxes[f] * face_dye[f]
    end for
    io.format(out, "Dye leaving the channel, {:.3} of it in all, bottom to top:\n ",
              [any(addr carried)]) else none
    for j in usize(0)..<high do
        io.format(out, " {:.2}", [any(addr dye[triangle(long - 1, j, false)])]) else none
    end for
    io.format(out, "\n", []) else none
end transport

public main: () -> (code: i32) =
    host := blocking.new()
    mut text: [512]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), text)
    defer io.flush(out) else none
    heat(out)
    transport(out) else begin
        code = 1
        return
    end
    code = 0
end main
```

It prints

```text
Heat, 57 steps:
  t = 0.01: 100.0  47.6  16.8   4.6   1.0   0.2   0.0   0.0   0.0   0.0   0.0
  t = 0.05: 100.0  75.1  52.6  34.3  20.7  11.6   6.0   2.9   1.3   0.5   0.0
  t = 0.20: 100.0  87.2  74.7  62.8  51.5  41.1  31.5  22.8  14.8   7.3   0.0
Dye leaving the channel, 0.499 of it in all, bottom to top:
  0.97 0.94 0.88 0.78 0.62 0.44 0.27 0.14 0.07 0.03
```

## Word count

`wc` with no file named: the program reads its standard input to the end
and prints how many lines, words and bytes it held. A line is counted at
each `\n` byte, so a last line without one adds none, unlike in
[Counting lines in a named file](#counting-lines-in-a-named-file). A word
is a run of bytes between white space, which is the space and the bytes 9
to 13. Every byte counts as a byte.

The counting function, `count`, asks only for an `io.reader` [1290] [1230],
the narrowest capability it uses. So the same code counts a pipe, a file or
bytes in memory, and it counts bytes held in memory on targets with no
standard input at all, Cortex-M included.

- `count` reads a buffer at a time until a read returns zero, which is the
  end of the input. `main` lends its whole array as the buffer [0570].
- The totals go out through a buffered writer and `io.format`, as in
  [Printing formatted values](#printing-formatted-values).
- `main` checks the format and the final flush, so a total that could not
  be written makes the program say why on standard error and return 1
  rather than 0 [1030].

Fixture source: `compiler/tests/fixtures/runtime/word-count/main.ldn`.

```landin
--  Count the lines, words and bytes on standard input, as `wc` does when it
--  is named no file.  The counting asks only for a reader, the narrowest
--  capability it uses, so the same routine counts a pipe, a file or bytes in
--  memory.
import core/io
import hosted/blocking

counts: type = struct
    lines: u64
    words: u64
    bytes: u64
end counts

--- White space as C's isspace has it: space, tab, newline, vertical tab,
--- form feed and carriage return.  Every other byte belongs to a word.
blank: (byte: u8) -> (yes: bool) =
    yes = byte == 32 or (byte >= 9 and byte <= 13)
end blank

--- Read `opened` to its end through `buffer`, a buffer at a time.  A line
--- is counted at its newline, so a last line without one adds no line; a
--- word is counted at its first byte, and may run on from one buffer into
--- the next.
count: (provider: type is io.reader, source: provider,
        opened: io.file, buffer: []mut u8)
       -> (totals: counts) ! io.io_failed =
    totals = (lines: 0, words: 0, bytes: 0)
    mut inside: bool = false
    loop do
        got: usize = try io.read(source, opened, buffer)
        break when got == 0
        totals.bytes += u64(got)
        for byte in buffer[0..<got] do
            if byte == 10 then inc totals.lines end if
            if blank(byte) then
                inside = false
            elsif not inside then
                inside = true
                inc totals.words
            end if
        end for
    end loop
end count

--- Say on standard error why the totals could not be written.
complain: (failure_type: type, host: blocking.host, problem: failure_type)
          -> none =
    io.write(host, io.err(host), "wc: ") else none
    io.write_text(host, io.err(host), compiler.summary(problem)) else none
    io.write(host, io.err(host), "\n") else none
end complain

public main: () -> (code: i32) =
    host := blocking.new()
    mut storage: [64]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none
    code = 1
    mut buffer: [4096]u8 = zeroed
    totals := count(host, io.input(host), buffer) else begin
        io.write(host, io.err(host), "wc: standard input could not be read\n")
            else none
        return
    end
    io.format(out, "{} {} {}\n",
              [any(addr totals.lines), any(addr totals.words),
               any(addr totals.bytes)]) else (problem)
        complain(host, problem)
        return
    end
    io.flush(out) else (problem)
        complain(host, problem)
        return
    end
    code = 0
end main
```

Pipe anything into it:

```sh
refine compile main.ldn -o wc
printf 'one two\nthree\n' | ./wc
```

which prints `2 3 14`.

## Correcting a misspelling

Input arrives as bytes, and `core/text`'s calls for text take `utf8`. This
program reads its standard input whole, checks once that it is UTF-8, and
from then on works on it as text: every "teh" becomes "the", and the last
line says how many it corrected.

- `io.read_all` appends everything left on standard input to a builder
  that grows on the heap; `text.used` lends the bytes it holds.
- `text.from_bytes` checks those bytes are UTF-8 and lends them as `utf8`,
  copying nothing [0600]. It refuses bytes that are not UTF-8 here, once,
  and every later call takes the text as it is.
- `text.lines` walks the lines; `text.part` gives each line's text,
  `text.occurrences` counts the misspellings and `text.append_replaced`
  writes the corrected line.
- The corrected line is built with `text.over` on a 256-byte buffer on
  the stack, so nothing is allocated per line. A line too long for the
  buffer is refused rather than cut short.

Fixture source: `compiler/tests/fixtures/runtime/example-correct-a-word/main.ldn`.

```landin
--  Correct one misspelling on standard input: every "teh" becomes "the",
--  and the last line says how many were corrected.  Input arrives as bytes;
--  the program reads it whole, checks once that it is UTF-8, and from then
--  on works on it with `core/text`'s calls for text.  Each corrected line is
--  built in a buffer on the stack before it is written.
import core/io
import core/text
import hosted/blocking
import hosted/heap

public main: () -> (code: i32) =
    host := blocking.new()
    memory := heap.new()
    code = 1

    --  All of standard input, in storage the heap grows as it arrives.
    mut whole := text.growing(any(addr memory))
    defer text.release(whole)
    io.read_all(host, io.input(host), whole) else begin
        io.write(host, io.err(host), "correct: the input could not be read\n")
            else none
        return
    end

    --  The bytes become text here, once, and stay where they are.
    input: utf8 = text.from_bytes(text.used(whole)) else begin
        io.write(host, io.err(host), "correct: the input is not UTF-8\n")
            else none
        return
    end

    mut corrected: usize = 0
    mut buffer: [256]u8 = zeroed
    for piece in text.lines(input) do
        line: utf8 = text.part(input, piece)
        corrected += text.occurrences(line, "teh")
        --  A builder over the stack buffer: nothing is allocated, and a
        --  line too long for it is refused rather than cut short.
        mut out := text.over(buffer)
        text.append_replaced(out, line, "teh", "the") else begin
            io.write(host, io.err(host), "correct: a line is too long\n")
                else none
            return
        end
        text.append_byte(out, u8('\n')) else begin
            io.write(host, io.err(host), "correct: a line is too long\n")
                else none
            return
        end
        io.write(host, io.out(host), text.used(out)) else none
    end for
    io.write_format(host, io.out(host), "{} corrected\n",
                    [any(addr corrected)]) else none
    code = 0
end main
```

Pipe text into it:

```sh
refine compile main.ldn -o correct
printf 'teh cat\nTeh dog\n' | ./correct
```

It prints `the cat`, `Teh dog` and `1 corrected`: the search is exact, so
it leaves the capital alone.

## Line numbers

`cat -n`: the program writes each line of its standard input after its
number and a tab, the number right-aligned in six columns.

- `io.lines_over` makes a line reader over a 32-byte buffer, and
  `io.read_line` lends each line from that buffer until the next read
  [0790] [0800], without its `\n` or `\r\n`.
- A line that does not fit the buffer together with its ending is the
  failure `mem.out_of_memory`; a last line with no ending may fill the
  buffer. The program numbers the long line with a note in its place and
  goes on.
- The program right-aligns the number with `text.align_right` in a small
  `text.builder`, and writes each piece with `io.put`.
- The output goes through a buffered writer. There are no destructors, so
  `main` flushes at the end, and a `defer` tries a flush when `main`
  returns early, ignoring a failure [1100].
- When the numbering or the last flush fails, as writing to `/dev/full`
  does, `main` says why on standard error and returns 1.

Fixture source: `compiler/tests/fixtures/runtime/line-numbers/main.ldn`.

```landin
--  Number the lines of standard input, as `cat -n` does: each line after
--  its number, right-aligned in six columns, and a tab.  A line is read
--  through a buffer of 32 bytes; one too long for it is numbered with a
--  note in its place, and the lines after it are numbered as usual.  The
--  output goes through a buffered writer, flushed on every way out.
import core/io
import core/mem
import core/text
import hosted/blocking

--- Write every line of `host`'s standard input to `out`, numbered.
numbered: (provider: type is io.world, host: provider,
           inout out: io.buffered_writer(provider))
          -> none ! ... =
    mut buffer: [32]u8 = zeroed
    mut lines := io.lines_over(host, io.input(host), buffer)
    mut room: [16]u8 = zeroed
    mut prefix := text.over(room)
    mut number: u64 = 0
    loop do
        inc number
        text.clear(prefix)
        try text.append_u64(prefix, number)
        try text.align_right(prefix, 0, 6, u8(' '))
        try text.append_byte(prefix, u8('\t'))
        item: io.line = io.read_line(lines) else (problem)
            fail problem when problem <> mem.out_of_memory
            try io.put(out, text.used(prefix))
            try io.put(out, "(a line too long to show)\n")
            continue
        end
        break when item.at_end
        try io.put(out, text.used(prefix))
        try io.put(out, item.bytes)
        try io.put(out, "\n")
    end loop
end numbered

--- Say on standard error why the lines could not be numbered.
complain: (failure_type: type, host: blocking.host, problem: failure_type)
          -> none =
    io.write(host, io.err(host), "numbers: ") else none
    io.write_text(host, io.err(host), compiler.summary(problem)) else none
    io.write(host, io.err(host), "\n") else none
end complain

public main: () -> (code: i32) =
    host := blocking.new()
    mut storage: [256]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none
    code = 1
    numbered(host, out) else (problem)
        complain(host, problem)
        return
    end
    io.flush(out) else (problem)
        complain(host, problem)
        return
    end
    code = 0
end main
```

Pipe text into it:

```sh
refine compile main.ldn -o numbers
printf 'one\r\ntwo\n\nlast' | ./numbers
```

which prints

```text
     1	one
     2	two
     3	
     4	last
```

## Counting primes on threads

The program counts the primes below a million on four threads that run in
parallel, each counting its own quarter of the numbers, and prints what
each found and the total. Read `count_all`, which starts the threads and
waits for them, and then `count`, which each thread runs.

- `thread.group_over` makes a group of up to four threads over a backing
  the program lends, and each thread's stack is cut from it. Its last
  argument, `failure_type: failures`, names the set the threads can fail with. The host
  is a capability, here `system.new()` [1660].
- `thread.admit(group, count, work)` starts a thread running `count`. The
  threads are started only as a group that the caller joins, as fibres
  are [1675].
- A thread gets a copy of the state it is admitted with, so it cannot hand
  its result back through it. Each writes its count into the module array
  `found` at the index its state carries, and no thread touches another's
  slot.
- `thread.join(group)` waits for every thread, and fails with the first
  failure any task had, which `try` passes on [0960]. It is also deferred,
  with its failure ignored, so the threads are waited for whenever
  `count_all` returns or fails, a failed admission among them.
- `main` reads `found` only after `count_all` returns, when every thread
  has ended, so the program needs no lock.
- `for` walks each quarter's numbers and the four parts [1150]. When a
  thread cannot be started, `main` says why on standard error and
  returns 1 [1030].

Fixture source: `compiler/tests/fixtures/runtime/example-primes-on-threads/main.ldn`.

```landin
--  Count the primes below a million on four threads at once, each
--  counting its own quarter of the numbers, and print what each found and
--  the total.  Each thread writes only its own part, and the program reads
--  the parts only after `join` has waited for every thread, so nothing
--  they share needs a lock.
import core/io
import core/mem
import hosted/blocking
import hosted/system
import hosted/thread

--- What the work here fails with.
failures: type = mem.out_of_memory

--- The numbers counted run from zero up to this, which is left out.
limit: u32 = 1000000

--- How many threads share the work.
workers: usize = 4

--- Each thread's part, which it fills in.  A thread is given a copy of the
--- state it is admitted with, so it writes its count here, by the index the
--- state carries, for `main` to read once the threads have ended.
mut found: [workers]u32 = zeroed

--- What a thread is admitted with: which part it is.
task: type = struct
    index: usize
end task

--- Whether `number` is prime, by trial division up to its square root.
prime: (number: u32) -> (yes: bool) =
    yes = number >= 2
    mut divisor: u32 = 2
    while yes and divisor * divisor <= number do
        yes = number % divisor <> 0
        inc divisor
    end while
end prime

--- Count the primes of the part `state` names, on a thread of its own.
count: (inout state: task) -> none ! failures =
    first: u32 = u32(state.index) * (limit / u32(workers))
    last: u32 = first + limit / u32(workers)
    mut primes: u32 = 0
    for number in first..<last do
        if prime(number) then inc primes end if
    end for
    found[state.index] = primes
end count

--- The threads' stacks, 192 KiB each: `count` needs little, but each
--- stack also holds the area its thread starts on, the system's least,
--- which is 128 KiB on arm64 under C's runtime (`thread.least_stack`).
mut backing: [workers * 192 * 1024]u8 = zeroed

--- Start one thread for each part and wait for all of them.  `join` is
--- deferred, so the threads are waited for on every way out, a failed
--- admission among them.
count_all: (host: system.host) -> none ! failures =
    mut group := try thread.group_over(host, backing, workers, failure_type: failures)
    defer thread.join(group) else none
    for index in usize(0)..<workers do
        work: task = (index: index)
        try thread.admit(group, count, work)
    end for
    try thread.join(group)
end count_all

public main: () -> (code: i32) =
    host := blocking.new()
    code = 1
    count_all(system.new()) else (problem)
        words: []u8 = []u8(compiler.summary(problem))
        io.write_format(host, io.err(host), "primes: {}\n",
                        [any(addr words)]) else none
        return
    end
    mut total: u32 = 0
    for index in usize(0)..<workers do
        primes: u32 = found[index]
        first: u32 = u32(index) * (limit / u32(workers))
        io.write_format(host, io.out(host), "from {}: {} primes\n",
                        [any(addr first), any(addr primes)]) else none
        total += primes
    end for
    io.write_format(host, io.out(host), "below {}: {} primes\n",
                    [any(addr limit), any(addr total)]) else none
    code = 0
end main
```

It prints

```text
from 0: 22044 primes
from 250000: 19494 primes
from 500000: 18700 primes
from 750000: 18260 primes
below 1000000: 78498 primes
```

## Loading a library

A plugin host: the program loads the shared object it is named, finds two
C functions in it by name and calls them, handing one a function of its
own to call back. Read `main`, which loads and looks up, and then
`report`, which calls.

- The library's path is the one positional argument, `LIBRARY`, which
  `core/args` reads as [the line count](#counting-lines-in-a-named-file)
  reads its file's, a host string the system gave.
- `posix.open_library` loads with the system's own loader. A program has
  that loader only when C's runtime started it, so on Linux this program
  is compiled with `--link=libc`. Without the flag, `refine` refuses the
  program and names the flag.
- `posix.find_symbol` gives an address with no type. The program names
  the C function type it is, `adder(added)`, and nothing can check that
  the library's function is one [1580], as a C cast cannot.
- `doubled` is an `extern(c)` function [1570], so the plugin can call it
  through a C function pointer.
- A symbol the library does not define is `mem.not_found`, a failure to
  recover from [1030]. A library that cannot be loaded is
  `posix.no_library`, and `posix.library_failure` gives the loader's own
  words for either.
- A `defer` keeps the library loaded until `main` returns [1100]: use an
  address found in it only while the library is open.

Fixture source: `compiler/tests/fixtures/runtime/plugin-loading/main.ldn`.

```landin
--  Load the shared object named on the command line, find two functions
--  in it by name and call them, one with a function of the program's
--  own, then ask for one it does not define.  When the loader refuses,
--  say why in its own words.
import core/args
import core/io
import core/text
import hosted/blocking
import hosted/heap
import platform/posix

--  The C types of the functions the program looks for: nothing can check
--  that the library's are these, as a C cast cannot.
adder: type = extern(c) (a: i32, b: i32) -> (sum: i32)
callback: type = extern(c) (value: i32) -> (result: i32)
applier: type = extern(c) (call: callback, value: i32) -> (result: i32)

--  What the plugin calls back.
extern(c) doubled: (value: i32) -> (result: i32) =
    result = value * 2
end doubled

--- Say on standard error why the loader refused, in its own words, which
--- name the file or the symbol it could not find.
refused: (host: blocking.host) -> none =
    mut room: [1024]u8 = zeroed
    said: []u8 = posix.library_failure(room[0..<lenof room])
    io.write(host, io.err(host), "plugin: ") else none
    io.write(host, io.err(host), said) else none
    io.write(host, io.err(host), "\n") else none
end refused

--- Call `add` and `apply`, and print what each gave back and whether the
--- library has a `subtract`.
report: (host: blocking.host, add: adder, apply: applier, subtracts: bool)
        -> none ! ... =
    sum: i32 = add(40, 2)
    try io.write_format(host, io.out(host), "add(40, 2) is {}\n",
                        [any(addr sum)])
    twice: i32 = apply(doubled, 21)
    try io.write_format(host, io.out(host), "apply(doubled, 21) is {}\n",
                        [any(addr twice)])
    if subtracts then
        try io.write(host, io.out(host), "the plugin has a subtract\n")
    else
        try io.write(host, io.out(host), "the plugin has no subtract\n")
    end if
end report

public main: () -> (code: i32) =
    host := blocking.new()
    memory := heap.new()
    table: [1]args.argument = [
        args.positional("LIBRARY", "the shared object to load")
    ]
    program := args.command_of("plugin", "Call two functions of a library.",
                               table[0..<1])
    mut parsed := args.new()
    defer args.release(parsed, memory)
    args.parse_process(memory, host, program, parsed) else begin
        code = args.reply(memory, host, parsed)
        return
    end
    code = 1
    library := args.value_of(parsed, "LIBRARY")
    path: text.os_string = library.bytes
    plugin := posix.open_library(path, posix.local_symbols) else (problem)
        if problem == posix.no_library then
            refused(host)
        else
            io.write(host, io.err(host), "plugin: ") else none
            io.write(host, io.err(host), text.os_string_bytes(path)) else none
            io.write(host, io.err(host), " is not a path the system takes\n")
                else none
        end if
        return
    end
    --  Every address found in the plugin names nothing once it is closed,
    --  so it stays loaded until `main` returns.
    defer posix.close_library(plugin) else none
    added: usize = posix.find_symbol(plugin, "add") else (problem)
        _ = problem
        refused(host)
        return
    end
    applied: usize = posix.find_symbol(plugin, "apply") else (problem)
        _ = problem
        refused(host)
        return
    end
    --  A symbol the plugin does not define is a failure to recover from;
    --  asking for the loader's words clears them.
    mut subtracts: bool = true
    _ = posix.find_symbol(plugin, "subtract") else (problem)
        _ = problem
        subtracts = false
        mut room: [1024]u8 = zeroed
        _ = posix.library_failure(room[0..<lenof room])
        0
    end
    report(host, adder(added), applier(applied), subtracts) else (problem)
        io.write(host, io.err(host), "standard output: ") else none
        io.write_text(host, io.err(host), compiler.summary(problem)) else none
        io.write(host, io.err(host), "\n") else none
        return
    end
    code = 0
end main
```

The plugin, `plugin.c`, beside it:

```c
/* A plugin: two functions a program finds by name once it has loaded
   this file's shared object. */

int add(int a, int b) { return a + b; }

int apply(int (*callback)(int), int value) { return callback(value); }
```

Build the plugin with the system's C compiler, then compile the program
and give it the plugin's path:

```sh
cc -fPIC -shared plugin.c -o plugin.so
refine compile --link=libc main.ldn -o plugin
./plugin ./plugin.so
```

which prints

```text
add(40, 2) is 42
apply(doubled, 21) is 42
the plugin has no subtract
```

On macOS and FreeBSD a program always starts in C's runtime, so
`--link=libc` is not needed there, and on macOS the plugin is built with
`cc -dynamiclib plugin.c -o plugin.dylib`.

## Running a shell

The program runs `/bin/sh` with a script of its own, gives it an
environment the program builds, reads what the shell writes while it runs,
and reports it. Read `main`, which starts the shell, and then `capture`,
which reads from it.

- `io.spawn` starts a program by its path, never searching for it, with
  exactly the arguments and the variables, each an `text.os_variable`, that
  you pass. The parent's own `HOME` is not passed on, as the third line
  of the report shows.
- `io.capturing` pipes the child's output and errors to the parent, and
  `io.read_child` reads both pipes together, so neither fills up while the
  other is read.
- `io.wait` consumes the child [0910] and says how it ended, a variant
  [0680]: `exited` with a code, or `signalled`.
- `capture` waits for the child on its failing way out too, when a read
  fails or a builder fills. Nothing waits for a child the program drops:
  it would keep its pipes open and its place in the system's table.
- `time.now` and `time.elapsed` time the child on the monotonic clock.
- `search_path` passes on the parent's `PATH`, and its `else` supplies a
  fallback value when there is none [1030].
- When the shell cannot be started, read or reported, `main` says why on
  standard error and returns 1.

Fixture source: `compiler/tests/fixtures/runtime/run-shell/main.ldn`.

```landin
--  Run a shell with an environment built for it, read what it writes to
--  its output and its errors while it runs, time it, and report what it
--  said, what it complained of, how it ended and how long it took.  The
--  report goes through a buffered writer, flushed on every way out.
import core/io
import core/text
import core/time
import hosted/blocking

--- What the shell runs: it says what its environment holds, complains
--- once, sleeps for a second and ends with code 3.  Its environment is
--- only what the program gives it, so the HOME the program itself has is
--- not among it; its PATH is, which is how the shell finds `sleep`.
script: []u8 = """
    printf 'NAME=%s\n' "$NAME"
    printf 'GREETING=%s\n' "$GREETING"
    printf 'HOME is %s\n' "${HOME-not set}"
    echo 'something went wrong' >&2
    sleep 1
    exit 3
    """

--- Read what the child `running` writes to its output and its errors into
--- `output` and `errors`, from whichever has something, until both have
--- ended.  Reading both while it runs is what lets a child write more than
--- a pipe holds to either.
gather: (provider: type is io.programs, host: provider,
         inout running: io.child, inout output: text.builder,
         inout errors: text.builder) -> none ! ... =
    mut buffer: [256]u8 = zeroed
    loop do
        part: io.child_read = try io.read_child(host, running, buffer)
        break when part.finished
        if part.stream == io.child_errors then
            try text.append(errors, buffer[0..<part.count])
        else
            try text.append(output, buffer[0..<part.count])
        end if
    end loop
end gather

--- Read everything the child `started` writes into `output` and `errors`,
--- and wait for it.  The child is waited for however the reading went, a
--- builder that filled among the ways it can fail: there are no
--- destructors, so a child left unwaited keeps its pipes open and its
--- place in the system's table.  The wait closes the pipes it still has,
--- which ends a child that is still writing to them.
capture: (provider: type is io.programs, host: provider,
          sink started: io.child, inout output: text.builder,
          inout errors: text.builder)
         -> (ended: io.ending) ! ... =
    mut running: io.child = started
    gather(host, running, output, errors) else (problem)
        _ = io.wait(host, running) else (again)
            _ = again
            fail problem
        end
        fail problem
    end
    ended = try io.wait(host, running)
end capture

--- Write each line of `bytes` to `out` after a bar.
quoted: (provider: type is io.writer, inout out: io.buffered_writer(provider),
         bytes: []u8) -> none ! ... =
    mut start: usize = 0
    for at in usize(0)..<lenof bytes do
        if bytes[at] == 10 then
            try io.put(out, "| ")
            try io.put(out, bytes[start..<at + 1])
            start = at + 1
        end if
    end for
    if start < lenof bytes then
        try io.put(out, "| ")
        try io.put(out, bytes[start..<lenof bytes])
        try io.put(out, "\n")
    end if
end quoted

--- Report to `out` what the child wrote, how it ended and how long it
--- took, which is never less than the second it slept.
report: (provider: type is io.writer, inout out: io.buffered_writer(provider),
         output: []u8, errors: []u8, ended: io.ending, took: time.duration)
        -> none ! ... =
    try io.put(out, "the shell said:\n")
    try quoted(out, output)
    try io.put(out, "and complained:\n")
    try quoted(out, errors)
    mut room: [64]u8 = zeroed
    mut line := text.over(room)
    match ended.how
        io.exited(code): try text.format(line, "and exited with code {}\n",
                                         [any(addr code)])
        io.signalled: try text.append(line, "and was ended by a signal\n")
    end match
    if took >= time.seconds(1) then
        try text.append(line, "after a second or more\n")
    else
        whole: u64 = time.in_milliseconds(took)
        try text.format(line, "after only {} ms\n", [any(addr whole)])
    end if
    try io.put(out, text.used(line))
end report

--- The parent's own PATH, the one variable of its environment it passes
--- on, or the directories every hosted system keeps `sleep` in when it
--- has none.
search_path: (host: blocking.host) -> (path: text.os_string from host) =
    path = io.variable_named(host, text.os_string_over("PATH"))
        else text.os_string_over("/bin:/usr/bin")
end search_path

--- Say on standard error why the shell could not be run or reported.
complain: (failure_type: type, host: blocking.host, problem: failure_type)
          -> none =
    io.write(host, io.err(host), "run-shell: ") else none
    io.write_text(host, io.err(host), compiler.summary(problem)) else none
    io.write(host, io.err(host), "\n") else none
end complain

public main: () -> (code: i32) =
    host := blocking.new()
    mut storage: [256]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none
    code = 1
    arguments: [2]text.os_string = [text.os_string_over("-c"),
                                    text.os_string_over(script)]
    variables: [3]text.os_variable =
        [(name: text.os_string_over("NAME"), value: text.os_string_over("landin")),
         (name: text.os_string_over("GREETING"),
          value: text.os_string_over("hello, world")),
         (name: text.os_string_over("PATH"), value: search_path(host))]
    began: time.instant = time.now(host)
    started := io.spawn(host, text.os_string_over("/bin/sh"),
                        arguments, variables,
                        io.capturing) else (problem)
        complain(host, problem)
        return
    end
    mut said: [512]u8 = zeroed
    mut complained: [512]u8 = zeroed
    mut output := text.over(said)
    mut errors := text.over(complained)
    ended: io.ending = capture(host, started, output, errors) else (problem)
        complain(host, problem)
        return
    end
    took: time.duration = time.elapsed(began, time.now(host))
    report(out, text.used(output), text.used(errors), ended,
           took) else (problem)
        complain(host, problem)
        return
    end
    io.flush(out) else (problem)
        complain(host, problem)
        return
    end
    match ended.how
        io.exited(status): if status == 3 then code = 0 end if
        io.signalled: code = 2
    end match
end main
```

It prints

```text
the shell said:
| NAME=landin
| GREETING=hello, world
| HOME is not set
and complained:
| something went wrong
and exited with code 3
after a second or more
```

## Echo over loopback

A server and its client in one program: it listens, connects to itself,
sends, accepts, echoes and reads the echo back, first over TCP and then
over UDP, on `127.0.0.1` and then on `::1`. Read `tcp_echo` first, then
`serve`, the server's side of it, and `udp_echo`.

- `net.loopback` makes an address. The listener asks for port 0, any free
  one, and `net.local_address` says which it got.
- Every call waits until it can do what it was asked, so the order matters
  in one thread: the client connects and sends before the server accepts,
  and `net.shutdown` tells the server it has finished sending.
- A connection is a file, so the server reads it with a line reader and
  answers through a buffered writer.
- `net.set_timeouts` makes a receive give up with `net.timed_out` rather
  than wait for ever. Every failure is an atom of its concept [0940].
- A system without IPv6's loopback address cannot run the second half: the
  program says so and returns 2. The program reports any other failure in
  words on standard error and returns 1.

Fixture source: `compiler/tests/fixtures/runtime/network-echo/main.ldn`.

```landin
--  Echo over loopback: a server and its client in one program, over TCP
--  and over UDP, on IPv4's loopback address and on IPv6's.  The server
--  reads the client's lines through a line reader and writes them back
--  through a buffered writer, the client reads them back through a line
--  reader of its own, and the report goes to standard output through a
--  buffered writer, flushed on every way out.
import core/io
import core/net
import core/text
import core/time
import hosted/blocking

--- What the client sends over TCP: three lines.
request: []u8 = "one\ntwo\nhello, world\n"

--- What the client sends over UDP: two datagrams.
messages: [2][]u8 = ["ping", "hello, datagram"]

--- a datagram came from the wrong sender
---
--- A reply came from somewhere other than the server it was sent to.
wrong_sender: atom

--- Serve `connection`: read each line through a line reader and write it
--- back through a buffered writer, until the client has finished sending,
--- and then finish sending too.  `lines` is how many it echoed.
serve: (provider: type is net.network, host: provider, connection: io.file)
       -> (lines: usize) ! ... =
    mut incoming: [64]u8 = zeroed
    mut reader := io.lines_over(host, connection, incoming)
    mut outgoing: [64]u8 = zeroed
    mut writer := io.buffered_over(host, connection, outgoing)
    lines = 0
    loop do
        item: io.line = try io.read_line(reader)
        break when item.at_end
        try io.put(writer, item.bytes)
        try io.put(writer, "\n")
        inc lines
    end loop
    try io.flush(writer)
    try net.shutdown(host, connection, net.sending)
end serve

--- Echo `request` over TCP between a server and a client on `family`'s
--- loopback address, and put what the client read back in `echoed`, a line
--- at a time; `lines` is how many the server echoed.  The listener asks for
--- port 0, any free one, and says which it got; the client sends all of
--- its lines and finishes sending before the server accepts, which the
--- system's buffers allow in one thread.
tcp_echo: (provider: type is net.network, host: provider,
           family: net.address_family, inout echoed: text.builder)
          -> (lines: usize) ! ... =
    listener: io.file = try net.listen(host, net.loopback(family, 0))
    defer net.close(host, listener) else none
    at: net.address = try net.local_address(host, listener)
    client: io.file = try net.connect(host, at)
    defer net.close(host, client) else none
    try net.set_timeouts(host, client, time.seconds(5), time.seconds(5))
    try net.send(host, client, request)
    try net.shutdown(host, client, net.sending)
    server: io.file = try net.accept(host, listener)
    defer net.close(host, server) else none
    try net.set_timeouts(host, server, time.seconds(5), time.seconds(5))
    lines = try serve(host, server)
    mut incoming: [64]u8 = zeroed
    mut replies := io.lines_over(host, client, incoming)
    loop do
        item: io.line = try io.read_line(replies)
        break when item.at_end
        try text.append(echoed, item.bytes)
        try text.append_byte(echoed, u8('\n'))
    end loop
end tcp_echo

--- Echo `messages` over UDP between two sockets on `family`'s loopback
--- address: the server sends each datagram back to whoever sent it, and
--- the client puts each reply in `echoed`, a line each.
udp_echo: (provider: type is net.network, host: provider,
           family: net.address_family, inout echoed: text.builder)
          -> none ! ... =
    server: io.file = try net.open_datagram(host, net.loopback(family, 0))
    defer net.close(host, server) else none
    client: io.file = try net.open_datagram(host, net.loopback(family, 0))
    defer net.close(host, client) else none
    try net.set_timeouts(host, server, time.seconds(5), time.seconds(5))
    try net.set_timeouts(host, client, time.seconds(5), time.seconds(5))
    at: net.address = try net.local_address(host, server)
    mut buffer: [64]u8 = zeroed
    for message in messages do
        try net.send_to(host, client, message, at)
        got: net.datagram = try net.receive_from(host, server, buffer)
        try net.send_to(host, server, buffer[0..<got.count], got.sender)
        back: net.datagram = try net.receive_from(host, client, buffer)
        fail wrong_sender when not net.same_address(back.sender, at)
        try text.append(echoed, buffer[0..<back.count])
        try text.append_byte(echoed, u8('\n'))
    end for
end udp_echo

--- Write each line of `bytes` to `out` after a bar.
quoted: (provider: type is io.writer, inout out: io.buffered_writer(provider),
         bytes: []u8) -> none ! ... =
    mut start: usize = 0
    for at in usize(0)..<lenof bytes do
        if bytes[at] == 10 then
            try io.put(out, "| ")
            try io.put(out, bytes[start..<at + 1])
            start = at + 1
        end if
    end for
end quoted

--- Report what came back over `protocol` on `family`'s loopback address:
--- `count` of `what` the server echoed, and each of them.
report: (provider: type is io.writer, inout out: io.buffered_writer(provider),
         protocol: []u8, family: net.address_family, count: usize,
         what: []u8, echoed: []u8) -> none ! ... =
    mut room: [64]u8 = zeroed
    mut line := text.over(room)
    at: net.address = net.loopback(family, 0)
    try text.append(line, protocol)
    try text.append(line, " over ")
    try net.append_ip(line, at)
    try text.format(line, ": the server echoed {} {}\n",
                    [any(addr count), any(addr what)])
    try io.put(out, text.used(line))
    try quoted(out, echoed)
end report

--- Echo over TCP and then UDP on `family`'s loopback address, and report
--- what came back to `out`.
exchange: (host: blocking.host,
           inout out: io.buffered_writer(blocking.host),
           family: net.address_family) -> none ! ... =
    mut room: [256]u8 = zeroed
    mut echoed := text.over(room)
    lines: usize = try tcp_echo(host, family, echoed)
    try report(out, "TCP", family, lines, "lines", text.used(echoed))
    text.clear(echoed)
    try udp_echo(host, family, echoed)
    try report(out, "UDP", family, lenof messages, "datagrams",
               text.used(echoed))
end exchange

--- Say on standard error why the echo could not be run or reported.
complain: (failure_type: type, host: blocking.host, problem: failure_type)
          -> none =
    io.write(host, io.err(host), "echo: ") else none
    io.write_text(host, io.err(host), compiler.summary(problem)) else none
    io.write(host, io.err(host), "\n") else none
end complain

public main: () -> (code: i32) =
    host := blocking.new()
    mut storage: [512]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none
    code = 1
    families: [2]net.address_family = [net.ipv4, net.ipv6]
    for family in families do
        exchange(host, out, family) else (problem)
            --  A system without IPv6 cannot run the second half, which
            --  says so rather than passing over it.
            if problem == net.address_unavailable then
                io.put(out, "this system has no such loopback address\n")
                    else none
                code = 2
            else
                complain(host, problem)
            end if
            return
        end
    end for
    io.flush(out) else (problem)
        complain(host, problem)
        return
    end
    code = 0
end main
```

It prints

```text
TCP over 127.0.0.1: the server echoed 3 lines
| one
| two
| hello, world
UDP over 127.0.0.1: the server echoed 2 datagrams
| ping
| hello, datagram
TCP over ::1: the server echoed 3 lines
| one
| two
| hello, world
UDP over ::1: the server echoed 2 datagrams
| ping
| hello, datagram
```

## Connecting by name

A client that reaches a server by its host's name instead of its address:
the program listens on `127.0.0.1` and connects to `localhost`, which the
provider resolves. The system's resolver does it, or a static Linux program
itself, from `/etc/hosts` and `/etc/resolv.conf`. Read `exchange` first,
then `serve`, the server's side of it.

- `net.connect_by_name` resolves the name and tries each address it has in
  turn, each within the limit given, here five seconds. It connects even
  where the resolver gives `::1` first, which nothing here listens at,
  provided `127.0.0.1` is among the addresses.
- The listener asks for port 0, and the client takes the port from
  `net.local_address`, so the name supplies the address alone.
- Had no address connected, the call would fail as its last attempt did,
  and a name no one knows is `net.unknown_name`. Every failure is an atom
  of its concept [0940].
- The client sends before the server accepts, as in the echo above: one
  thread does both, and the system completes the handshake.
- The program reports a failure in words on standard error and returns 1.

Fixture source: `compiler/tests/fixtures/runtime/example-connect-by-name/main.ldn`.

```landin
--  Connecting by name: a server on 127.0.0.1 and a client that reaches it
--  by the name `localhost`, which the system resolves.  The client tries
--  each address the name has in turn, so it connects even where the
--  resolver gives ::1 first, which nothing here listens at.
import core/io
import core/net
import core/time
import hosted/blocking

--- the answer differed
---
--- The server's answer was not what it sent.
wrong_answer: atom

--- Serve one connection on `listener`: read a word and send it back.
serve: (host: blocking.host, listener: io.file) -> none ! ... =
    accepted: io.file = try net.accept(host, listener)
    defer net.close(host, accepted) else none
    mut buffer: [16]u8 = zeroed
    got: usize = try net.receive(host, accepted, buffer[0..<16])
    try net.send(host, accepted, buffer[0..<got])
end serve

--- Listen on 127.0.0.1, connect to `localhost` at its port, and have the
--- word sent come back.
exchange: (host: blocking.host, out: io.file) -> none ! ... =
    listener: io.file = try net.listen(host, net.loopback(net.ipv4, 0))
    defer net.close(host, listener) else none
    at: net.address = try net.local_address(host, listener)
    connection: io.file = try net.connect_by_name(host, "localhost", at.port,
                                                  time.seconds(5))
    defer net.close(host, connection) else none
    try net.send(host, connection, "hello")
    try serve(host, listener)
    mut buffer: [16]u8 = zeroed
    got: usize = try net.receive(host, connection, buffer[0..<16])
    fail wrong_answer when got <> 5
    try io.write(host, out, "connected to localhost and read back: ")
    try io.write(host, out, buffer[0..<got])
    try io.write(host, out, "\n")
end exchange

public main: () -> (code: i32) =
    host := blocking.new()
    code = 0
    exchange(host, io.out(host)) else (problem)
        io.write_text(host, io.err(host), compiler.summary(problem))
            else none
        io.write(host, io.err(host), "\n") else none
        code = 1
    end
end main
```

It prints

```text
connected to localhost and read back: hello
```

## Directory listing

`ls -l` cut down to what every hosted system agrees on: each entry of a
directory with its kind, a file's size in bytes and its name, in byte order.
Read `list`, which reads the entries, and `show`, which prints them: they
are at the top of the file.

The program runs in two ways:

- Given a path, `./listing DIR` lists that directory, up to 256 entries.
- With no argument, so that it has something known to list, the program
  builds a small directory where it runs, lists it, checks the listing and
  removes the directory again. That code comes after the comment
  `Everything below`.

The program refuses to run this demonstration if `listing-scratch` already
exists, and leaves that directory untouched. Once it creates the directory,
an `undo` attempts cleanup if setup or listing fails, and reports any
cleanup failure with the directory to remove.

In the code:

- `DIRECTORY` is an optional positional argument, which `core/args` reads
  as [the line count](#counting-lines-in-a-named-file) reads its file's;
  `args.count` says whether it was given.
- `io.read_entry` lends each name from the directory's buffer until the
  next read [0790] [0800], so the program copies each name it keeps with
  `mem.copy`.
- A name is a host string and need not be UTF-8. One that `text.valid`
  accepts prints as it is. In one it refuses, each backslash and each byte
  outside printable ASCII is written as `\xHH`.
- `core/sort` sorts the copies by the `cmp.ordered` conformance the
  program declares for them [1280].
- A `defer` tries to close the directory when `list` returns or fails,
  ignoring a failure to close [1100].
- The program's own atoms begin their doc comments with their phrases.
  `complain` is generic over the failure set and words every failure,
  the program's and the library's, with `compiler.summary`, as
  [Reporting a failure in words](#reporting-a-failure-in-words) describes.

Fixture source: `compiler/tests/fixtures/runtime/directory-listing/main.ldn`.

```landin
--  List a directory: each entry's kind, a file's size in bytes and the
--  entry's name, in byte order.  `list` reads the entries and `show`
--  prints them.  A name is bytes, which need not be UTF-8: core/text
--  validates each one, and a name that is not prints with its other bytes
--  escaped.  The code after the comment `Everything below` only builds a
--  directory to list and checks the result.
import core/args
import core/cmp
import core/io
import core/mem
import core/sort
import core/text
import hosted/blocking
import hosted/heap

--- Read every entry of the directory at `path` into `into`, with each
--- file's size; `count` is how many there are.
list: (host: blocking.host, path: []u8, into: []mut kept)
      -> (count: usize) ! ... =
    count = 0
    mut buffer: [1024]u8 = zeroed
    mut listing: io.directory =
        try io.open_directory(host, text.os_string_over(path), buffer)
    defer io.close_directory(host, listing) else none
    loop do
        item: io.entry = try io.read_entry(host, listing)
        break when item.at_end
        name: []u8 = text.os_string_bytes(item.name)
        fail too_many when count == lenof into
        fail too_long when lenof name > 255
        try mem.copy(into[count].name[0..<255], name)
        into[count].length = lenof name
        into[count].kind = item.kind
        into[count].size = 0
        if item.kind == io.regular then
            into[count].size = try io.entry_size(host, listing, item.name)
        end if
        inc count
    end loop
end list

--- Sort `entries` and write them to `out`, a line each, and then how many
--- there are and the files' bytes; `total` is those bytes.
show: (inout out: io.buffered_writer(blocking.host), entries: []mut kept)
      -> (total: u64) ! ... =
    sort.sort(entries)
    mut room: [300]u8 = zeroed
    mut text_line := text.over(room)
    total = 0
    for entry in entries do
        try line(entry, text_line)
        try io.put(out, text.used(text_line))
        total += entry.size
    end for
    count: usize = lenof entries
    try io.format(out, "{} entries, {} bytes in files\n",
                  [any(addr count), any(addr total)])
end show

--- An entry kept past the read that gave it.  The directory lends a name
--- only until its next read, which reuses the buffer the name is in, so
--- the listing keeps a copy.
kept: type = struct
    name: [255]u8
    length: usize
    kind: io.entry_kind
    size: u64
end kept

--- more entries than the listing keeps
too_many: atom
--- a name longer than the listing keeps
too_long: atom

--- Byte order, the order `ls` gives in the C locale.
before: (left: kept, right: kept) -> (yes: bool) =
    yes = cmp.compare(left.name[0..<left.length],
                      right.name[0..<right.length]) == cmp.less
end before

kept is cmp.ordered (less: before)

--- One line for `entry` into `into`: its kind, a file's size or `-`, and
--- its name as it is shown.
line: (entry: kept, inout into: text.builder) -> none ! ... =
    word: []u8 = match entry.kind
        io.regular: "file"
        io.subdirectory: "directory"
        io.symbolic_link: "link"
        io.special: "special"
    end match
    dash: []u8 = "-"
    size: u64 = entry.size
    amount: any text.formattable =
        if entry.kind == io.regular then any(addr size) else any(addr dash) end if
    name: shown = (name: entry.name[0..<entry.length])
    text.clear(into)
    try text.format(into, "{} {} {}\n", [any(addr word), amount, any(addr name)])
end line

--- A name as the listing shows it: as it is when it is UTF-8, and
--- otherwise with each byte outside printable ASCII written as `\xHH`, so
--- the line stays text.  Its conformance lets `format` write it.
shown: type = struct
    name: []u8
end shown

append_shown: (self: ptr shown, inout into: text.builder)
              -> none ! mem.out_of_memory =
    start: usize = text.length(into)
    escaped(self.val.name, into) else (problem)
        text.truncate(into, start)
        fail problem
    end
end append_shown

shown is text.formattable (append: append_shown)

escaped: (name: []u8, inout into: text.builder) -> none ! mem.out_of_memory =
    if text.valid(name) then
        try text.append(into, name)
        return
    end if
    for byte in name do
        if byte >= 32 and byte < 127 and byte <> 92 then
            try text.append_byte(into, byte)
        else
            try text.append(into, "\\x")
            digits: usize = text.length(into)
            try text.append_hex_u32(into, u32(byte))
            try text.align_right(into, digits, 2, u8('0'))
        end if
    end for
end escaped

--- List the directory the argument `DIRECTORY` names, up to 256 entries.
list_named: (host: blocking.host, inout out: io.buffered_writer(blocking.host),
             parsed: args.found) -> none ! ... =
    directory := try args.get(parsed, "DIRECTORY")
    path: []u8 = text.os_string_bytes(directory.bytes)
    blank: kept = (name: [255 of 0], length: 0, kind: io.special, size: 0)
    mut entries: [256]kept = [256 of blank]
    count: usize = try list(host, path, entries)
    _ = try show(out, entries[0..<count])
end list_named

--- Say on standard error why the listing stopped.
complain: (failure_type: type, host: blocking.host, problem: failure_type)
          -> none =
    io.write(host, io.err(host), "listing: ") else none
    io.write_text(host, io.err(host), compiler.summary(problem)) else none
    io.write(host, io.err(host), "\n") else none
end complain

--  Everything below only sets up the demonstration: it builds a small
--  directory where the program runs, lists it, checks that the listing
--  holds what it built, and removes the directory again.

--- The directory the program builds, lists and removes, in the directory
--- it runs in.
top: []u8 = "listing-scratch"

--- the listing does not hold what was built
---
--- The listing does not hold what the program built.
differs: atom

--- The path of `name` in the top directory, or of the top directory itself
--- when `name` is empty, built in `path`.
joined: (name: []u8, inout path: text.builder) -> none ! mem.out_of_memory =
    text.clear(path)
    try text.append(path, top)
    if lenof name > 0 then
        try text.append_byte(path, u8('/'))
        try text.append(path, name)
    end if
end joined

--- Make the file `name` in the top directory, holding `contents`.
make_file: (host: blocking.host, name: []u8, contents: []u8) -> none ! ... =
    mut scratch: [64]u8 = zeroed
    mut path := text.over(scratch)
    try joined(name, path)
    opened: io.file = try io.open_write(host, text.os_string_over(text.used(path)))
    io.write(host, opened, contents) else (problem)
        io.close(host, opened) else none
        fail problem
    end
    try io.close(host, opened)
end make_file

--- Remove the file `path` names, or with `directory` the empty directory.
remove: (host: blocking.host, path: text.os_string, directory: bool)
        -> none ! ... =
    if directory then
        try io.remove_directory(host, path)
    else
        try io.remove_file(host, path)
    end if
end remove

--- Remove `name` from the top directory, or the top directory itself when
--- `name` is empty, if it is there.
forget: (host: blocking.host, name: []u8, directory: bool) -> none ! ... =
    mut scratch: [64]u8 = zeroed
    mut path := text.over(scratch)
    try joined(name, path)
    remove(host, text.os_string_over(text.used(path)), directory) else (problem)
        fail problem when problem <> mem.not_found
    end
end forget

--- Remove everything the program makes in the directory it created.
clear: (host: blocking.host) -> none ! ... =
    try forget(host, "nested/gamma.log", false)
    try forget(host, "nested", true)
    try forget(host, "alpha.log", false)
    try forget(host, "beta.log", false)
    try forget(host, "café.log", false)
    try forget(host, "empty", false)
    try forget(host, "", true)
end clear

--- Clean up after a failure, reporting why an owned scratch directory
--- could not be removed as well as the original failure.
abandon: (host: blocking.host) -> none =
    clear(host) else (problem)
        io.write(host, io.err(host),
                 "listing: could not remove listing-scratch; remove it before rerunning\n")
            else none
        complain(host, problem)
    end
end abandon

--- Make the directory `name` in the top directory, or the top directory
--- itself when `name` is empty.
make_directory: (host: blocking.host, name: []u8) -> none ! ... =
    mut scratch: [64]u8 = zeroed
    mut path := text.over(scratch)
    try joined(name, path)
    try io.make_directory(host, text.os_string_over(text.used(path)))
end make_directory

--- Four files, one of them empty and one with a name beyond ASCII, and a
--- subdirectory holding a fifth.
build: (host: blocking.host) -> none ! ... =
    try make_file(host, "alpha.log", "alpha\n")
    line_of_beta: []u8 = "beta\n"
    mut lines: [1000]u8 = zeroed
    for at in usize(0)..<usize(1000) do
        lines[at] = line_of_beta[at % 5]
    end for
    try make_file(host, "beta.log", lines)
    try make_file(host, "café.log", "café\n")
    try make_file(host, "empty", "")
    try make_directory(host, "nested")
    try make_file(host, "nested/gamma.log", "gamma\n")
end build

--- Build the directory, list it to `out`, check the listing and remove the
--- directory.
demonstrate: (host: blocking.host, inout out: io.buffered_writer(blocking.host))
             -> none ! ... =
    try make_directory(host, "")
    undo abandon(host)
    try build(host)
    blank: kept = (name: [255 of 0], length: 0, kind: io.special, size: 0)
    mut entries: [8]kept = [8 of blank]
    count: usize = try list(host, top, entries)
    total: u64 = try show(out, entries[0..<count])
    try clear(host)
    fail differs when count <> 5 or total <> 1012
end demonstrate

public main: () -> (code: i32) =
    host := blocking.new()
    memory := heap.new()
    table: [1]args.argument = [
        args.optional(args.positional("DIRECTORY", "the directory to list"))
    ]
    program := args.command_of("listing", "List a directory.", table[0..<1])
    mut parsed := args.new()
    defer args.release(parsed, memory)
    args.parse_process(memory, host, program, parsed) else begin
        code = args.reply(memory, host, parsed)
        return
    end
    mut storage: [512]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none
    code = 1
    if args.count(parsed, "DIRECTORY") > 0 then
        list_named(host, out, parsed) else (problem)
            complain(host, problem)
            return
        end
    else
        demonstrate(host, out) else (problem)
            complain(host, problem)
            return
        end
    end if
    io.flush(out) else (problem)
        complain(host, problem)
        return
    end
    code = 0
end main
```

Compiled and run in an empty directory:

```sh
refine compile main.ldn -o listing
./listing
```

it prints

```text
file 6 alpha.log
file 1000 beta.log
file 6 café.log
file 0 empty
directory - nested
5 entries, 1012 bytes in files
```

and leaves the directory as it found it.

## Copying a tree

`cp -a` cut down to what Linux, macOS and FreeBSD all keep: each file's
bytes, its permission bits and its times, and each symbolic link as a link
to the same target, never followed. Read `copy_directory` first, at the top
of the file, and then `copy_file`, `filled` and `copy_link`, which it calls.

The program runs in two ways:

- Given two paths, `./tree-copy FROM TO` copies the directory FROM to TO
  and says how many files, links and directories it copied. `FROM` and
  `TO` are optional positional arguments, which `core/args` reads as
  [the line count](#counting-lines-in-a-named-file) reads its file's.
  The table declares that `FROM` requires `TO`, so the parser refuses
  a single path.
- With no arguments, so that it has something known to copy, the program
  builds a small tree where it runs, copies it twice, checks the copy,
  prints a listing of it and removes both. That code comes after the
  comment `Everything below`.

A directory may hold up to 256 entries, a name up to 255 bytes and a path
up to 256 bytes.

This demonstration refuses an existing `tree-copy-scratch`, leaving it
untouched. Once it creates the directory, an `undo` attempts cleanup if
setup or copying fails, and reports any cleanup failure with the directory
to remove.

How the copy works:

- The destination must lie outside the source. Before creating anything,
  `outside_source` walks up from the destination, or from its parent when
  the destination does not exist yet, following symbolic links, and refuses
  any directory on the way with the source's device and inode. The program
  assumes paths stay put while it runs: it does not defend against a
  concurrent rename or a change of mounts.
- Each file is written to a temporary file that `io.make_temporary` makes
  beside its destination. `io.synchronize` then puts its bytes on the disk
  and `io.rename` moves it into place, so a program reading the copy sees
  the old file or the new one, never half of either.
- `io.read_at`, `io.write_at` and `io.truncate` copy a file in blocks of
  up to 4096 bytes. A block that reads as all zeros is not written, any
  other block is written whole, and the copy is then given the source's
  size. The copy has the source's bytes and length, and a hole in the
  source can stay a hole, though the copy's holes need not match the
  source's exactly.
- `platform/posix` gives what the portable concepts do not: permission
  bits, owners, times and symbolic links.
- `complain` words a failure with `compiler.summary`, which gives the
  phrase its atom's doc comment begins with. That covers the copy's own
  atoms, the library's failures and every errno, whose phrase is C's
  `strerror` wording.

What the copy leaves out:

- It does not keep the owner unless the process is root, the time a file
  last changed, extended attributes, or that two names are one file.
- It keeps the set-user-ID and set-group-ID bits only when it gave the
  copy its owner, as `cp -a` does: on a copy owned by whoever ran the
  program they would lend that person's identity.
- It skips anything that is not a file, a directory or a link.

What the copy refuses at the destination:

- A directory of the copy is made, or is already there from an earlier
  copy. Anything else under its name is in the way and stops the copy, a
  symbolic link to a directory included: the copy would write through it,
  and set the owner, bits and times of a directory outside the
  destination.
- The check reads the name once. Like the rest of the program it assumes
  the destination stays put, so it is no defence against someone who
  changes the destination while the copy runs.

Fixture source: `compiler/tests/fixtures/runtime/tree-copy/main.ldn`.

```landin
--  Copy a directory tree as `cp -a` does, keeping what every hosted
--  system keeps: each file's contents, holes and all, its permission bits
--  and its times, each directory's, and each symbolic link as a link to
--  the same target.  Every file and link is made under a temporary name
--  and renamed into place, so a copy over an earlier one replaces each
--  entry in one step.  `copy_directory` is the copy; read it and the three
--  routines after it first.  The code after the comment `Everything below`
--  only builds a tree to copy, checks the copy and removes both.
import core/args
import core/cmp
import core/io
import core/mem
import core/sort
import core/text
import hosted/blocking
import hosted/heap
import hosted/system
import platform/posix

--- Copy the directory `from_path` to `to_path`, every entry in it and
--- below it, and then its owner when the process may, its permission bits
--- and its times, which adding its entries changed.  A directory already
--- there from an earlier copy is copied into; anything else there is in
--- the way, a symbolic link to a directory too, which the copy would
--- follow out of the destination.  `done` counts what it did.
copy_directory: (host: blocking.host, from_path: []u8, to_path: []u8,
                 inout done: tally) -> none ! ... =
    found: posix.status = try posix.status_at(posix.working_directory,
                                              text.os_string_over(from_path),
                                              false)
    io.make_directory(host, text.os_string_over(to_path)) else (problem)
        fail problem when problem <> io.already_exists
        there: posix.status = try posix.status_at(posix.working_directory,
                                                  text.os_string_over(to_path),
                                                  false)
        fail in_the_way when there.kind <> posix.directory
    end
    mut entries: [256]kept = [256 of blank]
    count: usize = try entries_of(host, from_path, entries)
    mut from_room: [256]u8 = zeroed
    mut from_child := text.over(from_room)
    mut to_room: [256]u8 = zeroed
    mut to_child := text.over(to_room)
    for item in entries[0..<count] do
        name: []u8 = item.name[0..<item.length]
        try joined(from_path, name, from_child)
        try joined(to_path, name, to_child)
        match item.kind
            io.regular: try copy_file(host, text.used(from_child),
                                      text.used(to_child), done)
            io.symbolic_link: try copy_link(host, text.used(from_child),
                                            text.used(to_child), done)
            io.subdirectory: try copy_directory(host, text.used(from_child),
                                                text.used(to_child), done)
            io.special: inc done.skipped
        end match
    end for
    target: text.os_string = text.os_string_over(to_path)
    if privileged() then
        try posix.change_owner_at(posix.working_directory, target, found.user,
                                  found.group, true)
    end if
    try posix.change_mode_at(posix.working_directory, target, kept_bits(found))
    try posix.set_times_at(posix.working_directory, target, found.accessed,
                           found.modified, true)
    inc done.directories
end copy_directory

--- Copy the file `from_path` to `to_path`: into a temporary file beside
--- `to_path`, renamed onto it once it is whole, replacing a file already
--- there in one step.
copy_file: (host: blocking.host, from_path: []u8, to_path: []u8,
            inout done: tally) -> none ! ... =
    found: posix.status = try posix.status_at(posix.working_directory,
                                              text.os_string_over(from_path),
                                              false)
    input: io.file = try io.open_read(host, text.os_string_over(from_path))
    defer io.close(host, input) else none
    mut room: [256]u8 = zeroed
    made: io.temporary =
        try io.make_temporary(host, host, text.os_string_over(parent_of(to_path)),
                              room)
    filled(host, input, made.opened, found) else (problem)
        io.close(host, made.opened) else none
        dropped(host, made.path)
        fail problem
    end
    io.close(host, made.opened) else (problem)
        dropped(host, made.path)
        fail problem
    end
    target: text.os_string = text.os_string_over(to_path)
    replacing: bool = try present(host, target)
    io.rename(host, made.path, target) else (problem)
        dropped(host, made.path)
        fail problem
    end
    if replacing then inc done.replaced end if
    inc done.files
end copy_file

--- Copy `input`'s bytes into `target` at the same offsets, writing no
--- block that is all zeros, so a hole stays a hole, and give `target` the
--- size `found` gives and then its owner, when the process may give a file
--- away, its permission bits, which a change of owner may clear, and its
--- times.
filled: (host: blocking.host, input: io.file, target: io.file,
         found: posix.status) -> none ! ... =
    mut block: [4096]u8 = zeroed
    mut offset: u64 = 0
    loop do
        count: usize = try io.read_at(host, input, offset, block)
        break when count == 0
        if not zeros(block[0..<count]) then
            try io.write_at(host, target, offset, block[0..<count])
        end if
        offset += u64(count)
    end loop
    --  A file ending in a hole was never written there: its size makes it.
    try io.truncate(host, target, found.size)
    made: posix.descriptor = system.descriptor_of(target)
    if privileged() then
        try posix.change_owner(made, found.user, found.group)
    end if
    try posix.change_mode(made, kept_bits(found))
    try posix.set_times(made, found.accessed, found.modified)
    try io.synchronize(host, target, io.data_only)
end filled

--- Copy the symbolic link `from_path` to `to_path` as a link to the same
--- target, made under a fresh name beside `to_path` and renamed onto it.
copy_link: (host: blocking.host, from_path: []u8, to_path: []u8,
            inout done: tally) -> none ! ... =
    found: posix.status = try posix.status_at(posix.working_directory,
                                              text.os_string_over(from_path),
                                              false)
    mut target_room: [256]u8 = zeroed
    target: text.os_string =
        try posix.read_link_at(posix.working_directory,
                               text.os_string_over(from_path), target_room)
    mut room: [256]u8 = zeroed
    mut name: text.os_string = text.os_string_over(room[0..<0])
    mut made: bool = false
    for attempt in usize(0)..<io.temporary_tries do
        _ = attempt
        mut bytes: [8]u8 = zeroed
        try io.fill_random(host, bytes)
        name = try io.temporary_path(text.os_string_over(parent_of(to_path)), bytes,
                                     room)
        posix.symbolic_link_at(target, posix.working_directory, name)
            else (problem)
            continue when problem == posix.eexist
            fail problem
        end
        made = true
        break
    end for
    fail io.io_failed when not made
    undo dropped(host, name)
    if privileged() then
        try posix.change_owner_at(posix.working_directory, name, found.user,
                                  found.group, false)
    end if
    try posix.set_times_at(posix.working_directory, name, found.accessed,
                           found.modified, false)
    destination: text.os_string = text.os_string_over(to_path)
    replacing: bool = try present(host, destination)
    try io.rename(host, name, destination)
    if replacing then inc done.replaced end if
    inc done.links
end copy_link

--- What a copy did.
tally: type = struct
    files: usize
    links: usize
    directories: usize
    skipped: usize
    replaced: usize
end tally

--- a directory holds more entries than the copy keeps
too_many: atom
--- a name is longer than the copy keeps
too_long: atom

--- the destination is the source directory or lies inside it
---
--- A destination is the source directory or is below it.
inside_source: atom

--- something that is not a directory is where the copy needs one
---
--- Something that is not a directory is where the copy needs one.
in_the_way: atom

--- An entry kept past the read that gave it: a directory lends a name only
--- until its next read.
kept: type = struct
    name: [255]u8
    length: usize
    kind: io.entry_kind
end kept

--- Byte order, as `ls` sorts in the C locale.
before: (left: kept, right: kept) -> (yes: bool) =
    yes = cmp.compare(left.name[0..<left.length],
                      right.name[0..<right.length]) == cmp.less
end before

kept is cmp.ordered (less: before)

blank: kept = (name: [255 of 0], length: 0, kind: io.special)

--- The entries of the directory `path`, sorted by name, into `into`;
--- `count` is how many there are.
entries_of: (host: blocking.host, path: []u8, into: []mut kept)
            -> (count: usize) ! ... =
    count = 0
    mut buffer: [1024]u8 = zeroed
    mut listing: io.directory =
        try io.open_directory(host, text.os_string_over(path), buffer)
    defer io.close_directory(host, listing) else none
    loop do
        item: io.entry = try io.read_entry(host, listing)
        break when item.at_end
        name: []u8 = text.os_string_bytes(item.name)
        fail too_many when count == lenof into
        fail too_long when lenof name > 255
        into[count] = blank
        try mem.copy(into[count].name[0..<255], name)
        into[count].length = lenof name
        into[count].kind = item.kind
        inc count
    end loop
    sort.sort(into[0..<count])
end entries_of

--- The path `name` in `parent`, or `parent` when `name` is empty, built in
--- `into`.
joined: (parent: []u8, name: []u8, inout into: text.builder)
        -> none ! mem.out_of_memory =
    text.clear(into)
    try text.append(into, parent)
    separator: []u8 = if lenof name > 0 then "/" else "" end if
    try text.append(into, separator)
    try text.append(into, name)
end joined

--- The directory `path` lies in.
parent_of: (path: []u8) -> (parent: []u8 from path) =
    mut at: usize = lenof path
    while at > 0 and path[at - 1] <> 47 do
        dec at
    end while
    parent = if at == 0 then "."
             elsif at == 1 then "/"
             else path[0..<at - 1] end if
end parent_of

--- Whether the process may read and write any file whatever its
--- permission bits say, as root may: what it can keep and what a
--- read-only file refuses it both differ.
privileged: () -> (yes: bool) =
    yes = posix.effective_user() == posix.user_id(0)
end privileged

--- The permission bits a copy of `found` is given.  The set-user-ID and
--- set-group-ID bits say whose identity a program runs with and whose
--- group a directory's new entries get, so they are kept only on a copy
--- that was given its owner and group too, as `cp -a` keeps them: on any
--- other they would name whoever made the copy.
kept_bits: (found: posix.status) -> (bits: u32) =
    bits = found.permissions
    if not privileged() then
        bits = bits & 0o1777
    end if
end kept_bits

--- Whether every byte of `bytes` is zero: a block the copy need not write.
zeros: (bytes: []u8) -> (yes: bool) =
    yes = true
    for byte in bytes do
        if byte <> 0 then yes = false end if
    end for
end zeros

--- Whether anything is at `path`, a link not followed.
present: (host: blocking.host, path: text.os_string) -> (yes: bool) ! ... =
    yes = true
    _ = io.status_of(host, path, io.not_following) else (problem)
        fail problem when problem <> mem.not_found
        yes = false
        return
    end
end present

--- Forget a temporary file that will not be renamed into place.
dropped: (host: blocking.host, path: text.os_string) -> none =
    io.remove_file(host, path) else none
end dropped

--- Refuse a destination in the source before making anything.  Follow
--- links while walking existing destination ancestors by device and inode;
--- spelling a path with `..` or a link cannot hide the source.  As with the
--- copy itself, paths must stay put while the operation runs.
outside_source: (from_path: []u8, to_path: []u8) -> none ! ... =
    source_status: posix.status =
        try posix.status_at(posix.working_directory,
                            text.os_string_over(from_path), true)
    mut room: [256]u8 = zeroed
    mut path := text.over(room)
    mut length: usize = lenof to_path
    while length > 1 and to_path[length - 1] == 47 do
        dec length
    end while
    try text.append(path, to_path[0..<length])
    mut found: posix.status =
        posix.status_at(posix.working_directory,
                        text.os_string_over(text.used(path)), true) else (problem)
            fail problem when problem <> posix.enoent
            text.clear(path)
            try text.append(path, parent_of(to_path[0..<length]))
            try posix.status_at(posix.working_directory,
                                text.os_string_over(text.used(path)), true)
        end
    loop do
        fail inside_source when found.device == source_status.device
          and found.inode == source_status.inode
        try text.append(path, "/..")
        parent: posix.status =
            try posix.status_at(posix.working_directory,
                                text.os_string_over(text.used(path)), true)
        break when parent.device == found.device
          and parent.inode == found.inode
        found = parent
    end loop
end outside_source

--- Copy the directory the argument `FROM` names to the path `TO` names,
--- and say what the copy did.
copy_named: (host: blocking.host, inout out: io.buffered_writer(blocking.host),
             parsed: args.found) -> none ! ... =
    source := try args.get(parsed, "FROM")
    target := try args.get(parsed, "TO")
    from_path: []u8 = text.os_string_bytes(source.bytes)
    to_path: []u8 = text.os_string_bytes(target.bytes)
    try outside_source(from_path, to_path)
    mut done: tally = (files: 0, links: 0, directories: 0, skipped: 0,
                       replaced: 0)
    try copy_directory(host, from_path, to_path, done)
    try io.format(out, "copied {} files, {} links, {} directories\n",
                  [any(addr done.files), any(addr done.links),
                   any(addr done.directories)])
    try io.format(out, "skipped {} entries of other kinds\n",
                  [any(addr done.skipped)])
end copy_named

--- Say on standard error why the copy stopped, in the words each atom's
--- doc comment begins with: the copy's own, an errno's or the library's.
complain: (failure_type: type, host: blocking.host, problem: failure_type)
          -> none =
    io.write(host, io.err(host), "tree-copy: ") else none
    io.write(host, io.err(host), []u8(compiler.summary(problem))) else none
    io.write(host, io.err(host), "\n") else none
end complain

--  Everything below only sets up the demonstration: it builds a small tree
--  where the program runs, copies it twice, checks the copy against it,
--  lists the copy and removes both.

--- Where the program works, what it copies and where the copy goes.
top: []u8 = "tree-copy-scratch"
source: []u8 = "tree-copy-scratch/source"
copy: []u8 = "tree-copy-scratch/copy"

--- The source's times: midnight UTC on 2000-01-01, and a second later for
--- each entry after the first.
epoch: i64 = 946684800

--- the copy differs from what was copied
---
--- A copy that differs from what it was copied from.
differs: atom

--- Remove the tree at `path`, whatever is in it, if it is there.
remove_tree: (host: blocking.host, path: []u8) -> none ! ... =
    found: io.status = io.status_of(host, text.os_string_over(path), io.not_following)
        else (problem)
        fail problem when problem <> mem.not_found
        return
    end
    if found.kind <> io.subdirectory then
        try io.remove_file(host, text.os_string_over(path))
        return
    end if
    mut entries: [16]kept = [16 of blank]
    count: usize = try entries_of(host, path, entries)
    mut room: [256]u8 = zeroed
    mut child := text.over(room)
    for item in entries[0..<count] do
        try joined(path, item.name[0..<item.length], child)
        try remove_tree(host, text.used(child))
    end for
    try io.remove_directory(host, text.os_string_over(path))
end remove_tree

--- Clean up after a failure, reporting why an owned scratch directory
--- could not be removed as well as the original failure.
abandon: (host: blocking.host) -> none =
    remove_tree(host, top) else (problem)
        io.write(host, io.err(host),
                 "tree-copy: could not remove tree-copy-scratch; remove it before rerunning\n")
            else none
        complain(host, problem)
    end
end abandon

--- Make the file `name` in the source holding `contents`, with
--- `permissions`.
make_file: (host: blocking.host, name: []u8, contents: []u8,
            permissions: u32) -> none ! ... =
    mut room: [256]u8 = zeroed
    mut path := text.over(room)
    try joined(source, name, path)
    opened: io.file = try io.open_write(host, text.os_string_over(text.used(path)))
    io.write(host, opened, contents) else (problem)
        io.close(host, opened) else none
        fail problem
    end
    try io.close(host, opened)
    try posix.change_mode_at(posix.working_directory,
                             text.os_string_over(text.used(path)), permissions)
end make_file

--- Make the directory `name` in the source, or the source when it is
--- empty.
make_folder: (host: blocking.host, name: []u8) -> none ! ... =
    mut room: [256]u8 = zeroed
    mut path := text.over(room)
    try joined(source, name, path)
    try io.make_directory(host, text.os_string_over(text.used(path)))
    try posix.change_mode_at(posix.working_directory,
                             text.os_string_over(text.used(path)), 0o755)
end make_folder

--- Give the source entry `name` the times `epoch` and `second` seconds,
--- its own when it is a link.
stamp: (name: []u8, second: i64) -> none ! ... =
    mut room: [256]u8 = zeroed
    mut path := text.over(room)
    try joined(source, name, path)
    at: posix.time_value = (seconds: epoch + second, nanoseconds: 0)
    try posix.set_times_at(posix.working_directory,
                           text.os_string_over(text.used(path)), at, at, false)
end stamp

--- The names the source holds, in the order their times are given:
--- everything inside a directory before the directory itself.
stamped: [12][]u8 = ["dangling", "link-to-notes", "link-to-readme",
                     "locked", "notes/todo", "notes", "readme-again",
                     "readme", "run", "sparse.bin", "socket", ""]

--- One mebibyte: how far into sparse.bin its second part lies.
mebibyte: u64 = 1048576

--- Write a sparse file, `name` in the source: four bytes at its start,
--- four more a mebibyte in, and a hole between them that reads as zeros.
make_sparse: (host: blocking.host, name: []u8) -> none ! ... =
    mut room: [256]u8 = zeroed
    mut path := text.over(room)
    try joined(source, name, path)
    sparse: text.os_string = text.os_string_over(text.used(path))
    opened: io.file = try io.open_file(host, sparse, io.creating)
    defer io.close(host, opened) else none
    try io.write_at(host, opened, u64(0), "head")
    try io.write_at(host, opened, mebibyte, "tail")
    try posix.change_mode(system.descriptor_of(opened), 0o644)
end make_sparse

--- Make `name` in the source a symbolic link to `target`, or with `hard`
--- a second name of the source file `target`.
make_link: (target: []u8, name: []u8, hard: bool) -> none ! ... =
    mut room: [256]u8 = zeroed
    mut path := text.over(room)
    try joined(source, name, path)
    made: text.os_string = text.os_string_over(text.used(path))
    if not hard then
        try posix.symbolic_link_at(text.os_string_over(target),
                                   posix.working_directory, made)
        return
    end if
    mut other: [256]u8 = zeroed
    mut existing := text.over(other)
    try joined(source, target, existing)
    try posix.link_at(posix.working_directory,
                      text.os_string_over(text.used(existing)),
                      posix.working_directory, made)
end make_link

--- Make `name` in the source a Unix-domain socket's name, which stays
--- when the socket is closed.
make_socket: (name: []u8) -> none ! ... =
    mut room: [256]u8 = zeroed
    mut path := text.over(room)
    try joined(source, name, path)
    socket: posix.descriptor = try posix.socket(posix.local, posix.stream)
    defer posix.close(socket) else none
    at: posix.socket_address =
        try posix.unix_address(text.os_string_over(text.used(path)))
    try posix.bind(socket, at)
    named: posix.status = try posix.status_at(posix.working_directory,
                                              text.os_string_over(text.used(path)),
                                              false)
    fail differs when named.kind <> posix.socket_file
end make_socket

--- Build the tree the program copies: files of each kind of permission, a
--- read-only one, one with two names, a sparse one, symbolic links to a
--- directory, to a file and to nothing, and a socket, which no copy makes.
build: (host: blocking.host) -> none ! ... =
    try make_folder(host, "")
    try make_folder(host, "notes")
    try make_file(host, "readme", "a tree to copy\n", 0o644)
    try make_file(host, "run", "#!/bin/sh\necho copied\n", 0o755)
    try make_file(host, "notes/todo", "keep the times\n", 0o600)
    try make_file(host, "locked", "nobody writes this\n", 0o644)
    mut room: [256]u8 = zeroed
    mut locked := text.over(room)
    try joined(source, "locked", locked)
    try io.set_read_only(host, text.os_string_over(text.used(locked)), true)
    try make_sparse(host, "sparse.bin")
    try make_link("readme", "readme-again", true)
    try make_link("notes", "link-to-notes", false)
    try make_link("readme", "link-to-readme", false)
    try make_link("missing", "dangling", false)
    try make_socket("socket")
    for index in usize(0)..<lenof stamped do
        try stamp(stamped[index], i64(index))
    end for
end build

--- Write `permissions` as four octal digits.
append_mode: (inout into: text.builder, permissions: u32)
             -> none ! mem.out_of_memory =
    shifts: [4]u32 = [9, 6, 3, 0]
    for shift in shifts do
        try text.append_byte(into, u8(48 + ((permissions >> shift) & 7)))
    end for
end append_mode

--- One line of the listing for the copied entry at `path`, `name`
--- relative to the copy: its kind, its permission bits, a file's size, its
--- time, and a link's target.
line: (path: []u8, name: []u8, kind: io.entry_kind,
       inout into: text.builder) -> none ! ... =
    found: posix.status = try posix.status_at(posix.working_directory,
                                              text.os_string_over(path), false)
    text.clear(into)
    if kind == io.symbolic_link then
        mut room: [256]u8 = zeroed
        target: text.os_string =
            try posix.read_link_at(posix.working_directory,
                                   text.os_string_over(path), room)
        seconds: i64 = found.modified.seconds - epoch
        try text.format(into, "link +{} {} -> {}\n",
                        [any(addr seconds), any(addr name), any(addr target)])
        return
    end if
    word: []u8 = if kind == io.subdirectory then "directory" else "file" end if
    try text.append(into, word)
    try text.append(into, " ")
    try append_mode(into, found.permissions)
    if kind == io.regular then
        size: u64 = found.size
        try text.format(into, " {}", [any(addr size)])
    end if
    seconds: i64 = found.modified.seconds - epoch
    try text.format(into, " +{} {}\n", [any(addr seconds), any(addr name)])
end line

--- Write the copy's listing to `out`, depth first in byte order: what is
--- at `path`, `name` relative to the copy, and below it.
show: (host: blocking.host, inout out: io.buffered_writer(blocking.host),
       path: []u8, name: []u8, kind: io.entry_kind) -> none ! ... =
    mut room: [300]u8 = zeroed
    mut text_line := text.over(room)
    shown: []u8 = if lenof name == 0 then "." else name end if
    try line(path, shown, kind, text_line)
    try io.put(out, text.used(text_line))
    return when kind <> io.subdirectory
    mut entries: [16]kept = [16 of blank]
    count: usize = try entries_of(host, path, entries)
    mut path_room: [256]u8 = zeroed
    mut child := text.over(path_room)
    mut name_room: [256]u8 = zeroed
    mut child_name := text.over(name_room)
    for item in entries[0..<count] do
        entry_name: []u8 = item.name[0..<item.length]
        try joined(path, entry_name, child)
        text.clear(child_name)
        if lenof name > 0 then
            try joined(name, entry_name, child_name)
        else
            try text.append(child_name, entry_name)
        end if
        try show(host, out, text.used(child), text.used(child_name),
                 item.kind)
    end for
end show

--- Whether the copied entry at `to_path` is what was copied from
--- `from_path`: the same kind, permission bits and time, the same bytes in
--- a file, and the same target in a link.  No name of the copy is a
--- temporary one.
same_entry: (host: blocking.host, from_path: []u8, to_path: []u8,
             kind: io.entry_kind) -> none ! ... =
    original: posix.status = try posix.status_at(posix.working_directory,
                                                 text.os_string_over(from_path),
                                                 false)
    copied: posix.status = try posix.status_at(posix.working_directory,
                                               text.os_string_over(to_path), false)
    fail differs when original.kind <> copied.kind
      or original.modified.seconds <> copied.modified.seconds
      or original.modified.nanoseconds <> copied.modified.nanoseconds
    if kind == io.symbolic_link then
        mut first_room: [256]u8 = zeroed
        first: text.os_string =
            try posix.read_link_at(posix.working_directory,
                                   text.os_string_over(from_path), first_room)
        mut second_room: [256]u8 = zeroed
        second: text.os_string =
            try posix.read_link_at(posix.working_directory,
                                   text.os_string_over(to_path), second_room)
        fail differs when cmp.compare(text.os_string_bytes(first),
                                      text.os_string_bytes(second)) <> cmp.equal
        return
    end if
    fail differs when original.permissions <> copied.permissions
    return when kind <> io.regular
    fail differs when original.size <> copied.size
    left: io.file = try io.open_read(host, text.os_string_over(from_path))
    defer io.close(host, left) else none
    right: io.file = try io.open_read(host, text.os_string_over(to_path))
    defer io.close(host, right) else none
    mut first_block: [4096]u8 = zeroed
    mut second_block: [4096]u8 = zeroed
    mut offset: u64 = 0
    loop do
        count: usize = try io.read_at(host, left, offset, first_block)
        other: usize = try io.read_at(host, right, offset, second_block)
        fail differs when count <> other
          or cmp.compare(first_block[0..<count], second_block[0..<count])
             <> cmp.equal
        break when count == 0
        offset += u64(count)
    end loop
end same_entry

--- Check the copy at `to_path` against the tree at `from_path`, entry by
--- entry.
same_tree: (host: blocking.host, from_path: []u8, to_path: []u8)
           -> none ! ... =
    try same_entry(host, from_path, to_path, io.subdirectory)
    mut entries: [16]kept = [16 of blank]
    count: usize = try entries_of(host, to_path, entries)
    mut from_room: [256]u8 = zeroed
    mut from_child := text.over(from_room)
    mut to_room: [256]u8 = zeroed
    mut to_child := text.over(to_room)
    for item in entries[0..<count] do
        name: []u8 = item.name[0..<item.length]
        fail differs when lenof name >= 5
          and cmp.compare(name[0..<5], ".tmp-") == cmp.equal
        try joined(from_path, name, from_child)
        try joined(to_path, name, to_child)
        if item.kind == io.subdirectory then
            try same_tree(host, text.used(from_child), text.used(to_child))
        else
            try same_entry(host, text.used(from_child), text.used(to_child),
                           item.kind)
        end if
    end for
end same_tree

--- An unsafe destination is refused before a copy can create it.
refuses_inside: (from_path: []u8, to_path: []u8) -> none ! ... =
    mut refused: bool = false
    outside_source(from_path, to_path) else (problem)
        fail problem when problem <> inside_source
        refused = true
    end
    fail differs when not refused
end refuses_inside

--- The edge cases the copy must get right: a read-only file refuses a
--- write, a read past the end of a sparse file gives nothing, and a file
--- with two names in the source is two files in the copy.
edge_cases: (host: blocking.host) -> none ! ... =
    mut room: [256]u8 = zeroed
    mut path := text.over(room)
    try joined(copy, "locked", path)
    locked: text.os_string = text.os_string_over(text.used(path))
    found: io.status = try io.status_of(host, locked, io.following)
    fail differs when not found.read_only
    --  A file open only for reading refuses a write whoever writes, root
    --  as well, and the system says why, EBADF.
    reading: io.file = try io.open_read(host, locked)
    mut refused: bool = false
    io.write(host, reading, "overwritten\n") else begin
        refused = blocking.last_errno(host) == posix.number(posix.ebadf)
    end
    try io.close(host, reading)
    fail differs when not refused
    --  Opening it to write is refused by its permission bits, unless the
    --  process is root, whom no permission bit refuses.
    writing: io.open_options = (read: false, write: true, append: false,
                                create: false, exclusive: false,
                                truncate: false)
    if privileged() then
        opened: io.file = try io.open_file(host, locked, writing)
        try io.close(host, opened)
    else
        opened: io.file = io.open_file(host, locked, writing) else (problem)
            fail differs when problem <> io.no_access
            return
        end
        try io.close(host, opened)
        fail differs
    end if
    --  The copy of the sparse file reads zeros in its hole and nothing past
    --  its end, opened by platform/posix and read as the provider's file
    --  `system.file_of` makes of its descriptor.
    mut sparse_room: [256]u8 = zeroed
    mut sparse_path := text.over(sparse_room)
    try joined(copy, "sparse.bin", sparse_path)
    sparse: io.file = system.file_of(
        try posix.open_at(posix.working_directory,
                          text.os_string_over(text.used(sparse_path)),
                          posix.reading, 0))
    defer io.close(host, sparse) else none
    size: io.status = try io.status_of_file(host, sparse)
    mut probe: [16]u8 = zeroed
    past: usize = try io.read_at(host, sparse, size.size + 10, probe)
    hole: usize = try io.read_at(host, sparse, u64(500000), probe)
    fail differs when size.size <> mebibyte + 4 or past <> 0 or hole <> 16
      or not zeros(probe)
    --  Two names of one file in the source, and two files in the copy.
    mut first_room: [256]u8 = zeroed
    mut first_path := text.over(first_room)
    try joined(source, "readme", first_path)
    first: posix.status =
        try posix.status_at(posix.working_directory,
                            text.os_string_over(text.used(first_path)), false)
    mut second_room: [256]u8 = zeroed
    mut second_path := text.over(second_room)
    try joined(copy, "readme", second_path)
    second: posix.status =
        try posix.status_at(posix.working_directory,
                            text.os_string_over(text.used(second_path)), false)
    fail differs when first.links <> 2 or second.links <> 1
end edge_cases

--- What the copy guards against.  A symbolic link where a directory of
--- the copy goes is refused, and nothing reaches the directory it points
--- to.  A set-user-ID file is copied with the bit only by a process that
--- gave the copy its owner.
guards: (host: blocking.host) -> none ! ... =
    try io.make_directory(host, text.os_string_over("tree-copy-scratch/elsewhere"))
    try io.make_directory(host, text.os_string_over("tree-copy-scratch/trap"))
    try posix.symbolic_link_at(text.os_string_over("../elsewhere"),
                               posix.working_directory,
                               text.os_string_over("tree-copy-scratch/trap/notes"))
    mut done: tally = (files: 0, links: 0, directories: 0, skipped: 0,
                       replaced: 0)
    mut refused: bool = false
    copy_directory(host, source, "tree-copy-scratch/trap", done) else (problem)
        fail problem when problem <> in_the_way
        refused = true
    end
    fail differs when not refused
    mut entries: [16]kept = [16 of blank]
    reached: usize = try entries_of(host, "tree-copy-scratch/elsewhere",
                                    entries)
    fail differs when reached <> 0

    tool: text.os_string = text.os_string_over("tree-copy-scratch/tool")
    opened: io.file = try io.open_write(host, tool)
    try io.close(host, opened)
    try posix.change_mode_at(posix.working_directory, tool, 0o4755)
    original: posix.status = try posix.status_at(posix.working_directory,
                                                 tool, false)
    try copy_file(host, "tree-copy-scratch/tool", "tree-copy-scratch/tool-copy",
                  done)
    copied: posix.status =
        try posix.status_at(posix.working_directory,
                            text.os_string_over("tree-copy-scratch/tool-copy"),
                            false)
    wanted: u32 = if privileged() then original.permissions
                  else original.permissions & 0o1777 end if
    fail differs when copied.permissions <> wanted
end guards

--- What the program checked, which `report` prints after the listing.
checked: []u8 = """readme has two names in the source and one in the copy
    locked is read-only and refuses a write
    sparse.bin reads as zeros in its hole and as nothing past its end
    a link where a directory goes is refused, and set-ID bits need the owner
    """

--- Write to `out` what the two copies did, `first` and `second`, and what
--- the program checked.
report: (inout out: io.buffered_writer(blocking.host), first: tally,
         second: tally) -> none ! ... =
    copied: usize = first.files + first.links + first.directories
    try io.format(out,
                  "{} entries copied twice, {} socket skipped each time\n",
                  [any(addr copied), any(addr second.skipped)])
    try io.format(out,
                  "the second copy replaced {} files and {} links in place\n",
                  [any(addr second.files), any(addr second.links)])
    try io.put(out, checked)
end report

--- Build the tree, copy it, change it and copy it again over the first
--- copy, check the copy, list it to `out` and remove both trees.
demonstrate: (host: blocking.host, inout out: io.buffered_writer(blocking.host))
             -> none ! ... =
    try io.make_directory(host, text.os_string_over(top))
    undo abandon(host)
    try build(host)
    try refuses_inside(source, source)
    try refuses_inside(source, "tree-copy-scratch/source/child")
    try refuses_inside(source, "tree-copy-scratch/source/../source/child")
    try posix.symbolic_link_at(text.os_string_over("source"),
                               posix.working_directory,
                               text.os_string_over("tree-copy-scratch/alias"))
    try refuses_inside(source, "tree-copy-scratch/alias/child")
    mut first: tally = (files: 0, links: 0, directories: 0, skipped: 0,
                        replaced: 0)
    try copy_directory(host, source, copy, first)
    --  The source changes, and the second copy goes over the first.
    mut second: tally = (files: 0, links: 0, directories: 0, skipped: 0,
                         replaced: 0)
    try make_file(host, "readme", "a tree copied twice\n", 0o644)
    try stamp("readme", 7)
    try copy_directory(host, source, copy, second)
    try same_tree(host, source, copy)
    try edge_cases(host)
    try guards(host)
    try show(host, out, copy, "", io.subdirectory)
    try report(out, first, second)
    try remove_tree(host, top)
    fail differs when first.replaced <> 0 or second.replaced <> 9
      or first.skipped <> 1
end demonstrate

public main: () -> (code: i32) =
    host := blocking.new()
    memory := heap.new()
    table: [2]args.argument = [
        args.requires(
            args.optional(args.positional("FROM", "the directory to copy")),
            ["TO"]),
        args.optional(args.positional("TO", "where to copy it"))
    ]
    program := args.command_of("tree-copy", "Copy a directory tree.",
                               table[0..<2])
    mut parsed := args.new()
    defer args.release(parsed, memory)
    args.parse_process(memory, host, program, parsed) else begin
        code = args.reply(memory, host, parsed)
        return
    end
    mut storage: [512]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none
    code = 1
    if args.count(parsed, "TO") > 0 then
        copy_named(host, out, parsed) else (problem)
            complain(host, problem)
            return
        end
    else
        demonstrate(host, out) else (problem)
            complain(host, problem)
            return
        end
    end if
    io.flush(out) else (problem)
        complain(host, problem)
        return
    end
    code = 0
end main
```

Compiled and run in an empty directory:

```sh
refine compile main.ldn -o tree-copy
./tree-copy
```

it prints

```text
directory 0755 +11 .
link +0 dangling -> missing
link +1 link-to-notes -> notes
link +2 link-to-readme -> readme
file 0444 19 +3 locked
directory 0755 +5 notes
file 0600 15 +4 notes/todo
file 0644 20 +7 readme
file 0644 20 +7 readme-again
file 0755 22 +8 run
file 0644 1048580 +9 sparse.bin
11 entries copied twice, 1 socket skipped each time
the second copy replaced 6 files and 3 links in place
readme has two names in the source and one in the copy
locked is read-only and refuses a write
sparse.bin reads as zeros in its hole and as nothing past its end
a link where a directory goes is refused, and set-ID bits need the owner
```

The number after each `+` is the entry's time in seconds after the start
of 2000, which the program gave the source.

## Firmware for a microcontroller

The program is firmware for a Cortex-M0: it adds up the squares of 1 to 10
and writes the sum as a line to a serial port. No operating system is
under it, so it has no `main`, no host and no exit status, and you run it
in an emulator.

- The build names the entry, `--firmware-entry=start`: an ordinary
  function that takes and returns nothing [1650]. The compiler supplies
  the vector table and the reset code that calls it [1640].
- The program imports no device description, so the image has the
  reference profile's memory: 32 KiB of flash and 16 KiB of RAM [1640].
  That map fits QEMU's `microbit` machine, a BBC micro:bit.
- `ptr(uart + offset)` makes a pointer from a device's address [0810], and
  `compiler.register_write` and `compiler.register_read` are the device
  transactions [0740]. The serial port is the micro:bit's UART. The
  program does only what QEMU's model of it needs; a real micro:bit also
  needs its transmit pin selected.
- `core/text` needs no host: `text.format` writes the line into a buffer
  in `start`'s frame [1370].
- When `start` returns, the compiler's code traps and waits, because
  firmware has nowhere to return to [1650].

Fixture source: `compiler/tests/fixtures/end-to-end/example-firmware-serial/main.ldn`.

```landin
--  Firmware for a Cortex-M0: add up the squares of 1 to 10 and write the
--  sum as a line to the serial port of QEMU's `microbit` machine.  There
--  is no `main` and no host; the build names `start` as the entry.
import core/text

--  The micro:bit's serial port, an nRF51 UART, and the four registers of
--  it the program uses, as offsets from its address.
uart: usize = 0x4000_2000
start_transmitter: usize = 0x008
byte_sent: usize = 0x11c
enable: usize = 0x500
transmit: usize = 0x51c

--- Write `value` to the UART's register at `offset`.
put: (offset: usize, value: u32) -> none =
    port: ptr mut u32 = ptr(uart + offset)
    compiler.register_write(port, value, compiler.normal_write,
                            compiler.write_zero, 0xffff_ffff)
end put

--- Send one byte and wait until the UART says it has gone.
send: (byte: u8) -> none =
    put(byte_sent, 0)
    put(transmit, u32(byte))
    sent: ptr u32 = ptr(uart + byte_sent)
    loop do
        break when compiler.register_read(sent, compiler.normal_read) <> 0
    end loop
end send

--- The sum of the squares of 1 to `last`.
sum_of_squares: (last: u32) -> (sum: u32) =
    sum = 0
    for n in u32(1)..last do
        sum += n * n
    end for
end sum_of_squares

--- The entry: the compiler's reset calls it once memory is ready.
start: () -> none =
    put(enable, 4)
    put(start_transmitter, 1)
    sum: u32 = sum_of_squares(10)
    mut room: [48]u8 = zeroed
    mut line := text.over(room)
    text.format(line, "sum of squares: {}\n", [any(addr sum)]) else none
    for byte in room[0..<text.length(line)] do
        send(byte)
    end for
end start
```

Building needs an Arm GCC for the link, `arm-eabi-gcc` or
`arm-none-eabi-gcc`, and running needs `qemu-system-arm`:

```sh
refine compile --target=cortex-m0 --firmware-entry=start main.ldn -o firmware.elf
qemu-system-arm -M microbit -display none -monitor none -serial stdio -kernel firmware.elf
```

It prints

```text
sum of squares: 385
```

and keeps running until you stop the emulator with Ctrl-C. The image takes
about 11 KiB of the flash; `--build-report=PATH` gives the exact figures.
[Running a firmware image under QEMU](docs/target-cortex-m.md#running-a-firmware-image-under-qemu)
says where QEMU comes from and how to read a program that prints nothing.
The project's automated tests run this example on that emulator alone,
not on the systems the others run on.

## Benchmarks Game programs

The last ten programs are direct ports of
[the Benchmarks Game](https://benchmarksgame-team.pages.debian.net/benchmarksgame/)'s
workloads, there to compare Landin with other languages.
[docs/benchmarks.md](docs/benchmarks.md) has the measurements. The ports
are longer and tuned for speed rather than for teaching.

Like the game's own programs, each takes its size as an argument or reads
its standard input. What each prints for the game's small correctness
input is the game's official output, byte for byte.

To measure one, compile it with `--optimize speed` and give it the
performance input:

```sh
refine compile --optimize speed main.ldn -o fannkuch-redux
./fannkuch-redux 12
```

## Benchmarks Game fannkuch-redux

[fannkuch-redux](https://benchmarksgame-team.pages.debian.net/benchmarksgame/description/fannkuchredux.html)
flips every permutation of the order its argument names, from one to
sixteen, through fixed arrays, and prints a checksum and the largest number
of flips. The correctness input is 7 and the performance input 12.

Fixture source: `compiler/tests/fixtures/runtime/benchmark-game-fannkuch-redux/main.ldn`.

```landin
--  A direct single-threaded implementation of the Benchmarks Game workload.
--  The order is the program's argument: seven for the correctness output,
--  twelve for the performance run, and never more than sixteen.
import core/io
import core/mem
import core/text
import hosted/blocking

bad_size: atom

score: type = struct
    checksum: i32
    maximum: u32
end score

reverse_prefix: (inout values: [16]u8) -> none =
    mut left: usize = 0
    mut right: usize = usize(values[0])
    while left < right do
        saved: u8 = values[left]
        values[left] = values[right]
        values[right] = saved
        inc left
        dec right
    end while
end reverse_prefix

fannkuch: (n: usize) -> (result: score) =
    mut order: [16]u8 = zeroed
    mut rotations: [16]usize = zeroed
    mut depth: usize = n
    mut permutation_index: u32 = 0
    first: usize = 0
    for at in first..<n do
        order[at] = u8(at)
    end for
    result = zeroed

    loop do
        while depth > 1 do
            rotations[depth - 1] = depth
            dec depth
        end while

        if order[0] <> 0 then
            mut permutation: [16]u8 = order
            mut flips: u32 = 0
            loop do
                break when permutation[0] == 0
                reverse_prefix(permutation)
                inc flips
            end loop

            if flips > result.maximum then
                result.maximum = flips
            end if
            if permutation_index % 2 == 0 then
                result.checksum += i32(flips)
            else
                result.checksum -= i32(flips)
            end if
        end if

        loop do
            if depth == n then
                return
            end if

            moved: u8 = order[0]
            mut at: usize = 0
            while at < depth do
                order[at] = order[at + 1]
                inc at
            end while
            order[depth] = moved
            dec rotations[depth]
            break when rotations[depth] > 0
            inc depth
        end loop
        inc permutation_index
    end loop
end fannkuch

--- The order named by the first argument, one to sixteen.
order_size: (host: blocking.host)
            -> (n: usize)
            ! mem.not_found | text.invalid_number | text.number_overflow
            | bad_size =
    first: usize = 0
    argument := try io.argument(host, first)
    n = try text.parse_usize(text.os_string_bytes(argument))
    fail bad_size when n < 1 or n > 16
end order_size

report: (host: blocking.host, n: usize, value: score)
        -> none ! io.io_failed | mem.out_of_memory | text.invalid_format =
    mut storage: [64]u8 = zeroed
    mut line := text.over(storage)
    try text.format(line, "{}\nPfannkuchen({}) = {}\n",
                    [any(addr value.checksum), any(addr n),
                     any(addr value.maximum)])
    try io.write(host, io.out(host), text.used(line))
end report

public main: () -> (code: i32) =
    host := blocking.new()
    code = 1
    n := order_size(host) else begin
        io.write(host, io.err(host),
                 "usage: fannkuch-redux N, where N is 1 to 16\n") else none
        return
    end

    value: score = fannkuch(n)
    report(host, n, value) else begin
        return
    end
    code = 0
end main
```

`./fannkuch-redux 7` prints

```text
228
Pfannkuchen(7) = 16
```

## Benchmarks Game Mandelbrot

[Mandelbrot](https://benchmarksgame-team.pages.debian.net/benchmarksgame/description/mandelbrot.html)
plots the Mandelbrot set as a binary PBM (portable bitmap) image whose
width and height its argument names. It packs eight pixels to a byte into a
row allocated from the hosted heap [1360] and writes each row through a
buffered writer. The correctness input is 200 and the performance input
16000.

Fixture source: `compiler/tests/fixtures/runtime/benchmark-game-mandelbrot/main.ldn`.

```landin
--  The image's size is the program's argument: 200 for the correctness
--  output, 16000 for the performance run.  Each membership bit is packed
--  most-significant first and written in binary PBM format; a row whose
--  width is not a multiple of eight pads its last byte with zero bits.
import core/io
import core/mem
import core/text
import hosted/blocking
import hosted/heap

in_set: (real_coordinate: f64, imaginary_coordinate: f64)
        -> (member: bool) =
    mut real: f64 = 0.0
    mut imaginary: f64 = 0.0
    mut real_squared: f64 = 0.0
    mut imaginary_squared: f64 = 0.0
    mut iteration: u32 = 0

    while iteration < 50
      and real_squared + imaginary_squared <= 4.0
    do
        imaginary = 2.0 * real * imaginary + imaginary_coordinate
        real = real_squared - imaginary_squared + real_coordinate
        real_squared = real * real
        imaginary_squared = imaginary * imaginary
        inc iteration
    end while
    member = real_squared + imaginary_squared <= 4.0
end in_set

--- Pack one row of the `n` by `n` image into `row`, eight pixels to a
--- byte.
pack_row: (n: usize, imaginary_coordinate: f64, row: []mut u8) -> none =
    coordinate_size: f64 = f64(n)
    first: usize = 0
    for byte_column in first..<lenof row do
        start: usize = byte_column * 8
        mut bits: usize = n - start
        if bits > 8 then
            bits = 8
        end if
        mut packed: u8 = 0
        for offset in first..<bits do
            packed <<= 1
            pixel_x: usize = start + offset
            real_coordinate: f64 = 2.0 * f64(pixel_x) / coordinate_size - 1.5
            if in_set(real_coordinate, imaginary_coordinate) then
                packed |= 1
            end if
        end for
        row[byte_column] = packed << u8(8 - bits)
    end for
end pack_row

render: (inout out: io.buffered_writer(blocking.host), n: usize, row: []mut u8)
        -> none ! io.io_failed | mem.out_of_memory | text.invalid_format =
    mut room: [48]u8 = zeroed
    mut header := text.over(room)
    try text.format(header, "P4\n{} {}\n", [any(addr n), any(addr n)])
    try io.put(out, text.used(header))

    coordinate_size: f64 = f64(n)
    first: usize = 0
    for y in first..<n do
        pack_row(n, 2.0 * f64(y) / coordinate_size - 1.0, row)
        try io.put(out, row)
    end for
end render

--- The image size named by the first argument.
image_size: (host: blocking.host)
            -> (n: usize)
            ! mem.not_found | text.invalid_number | text.number_overflow =
    first: usize = 0
    argument := try io.argument(host, first)
    n = try text.parse_usize(text.os_string_bytes(argument))
end image_size

public main: () -> (code: i32) =
    host := blocking.new()
    memory := heap.new()
    code = 1
    n := image_size(host) else begin
        io.write(host, io.err(host), "usage: mandelbrot N\n") else none
        return
    end

    mut row := mem.allocate_bytes(memory, (n + 7) / 8) else begin
        io.write(host, io.err(host), "mandelbrot: out of memory\n") else none
        return
    end
    defer mem.release_bytes(memory, row)

    mut storage: [16384]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none
    render(out, n, mem.bytes(row)) else begin
        return
    end
    io.flush(out) else begin
        return
    end
    code = 0
end main
```

`./mandelbrot 200 > mandelbrot.pbm` writes a 200 by 200 black-and-white
image of the set, 5011 bytes, which most image viewers open: the header
`P4`, the width and the height, and then one bit for each pixel.

## Benchmarks Game FASTA

[FASTA](https://benchmarksgame-team.pages.debian.net/benchmarksgame/description/fasta.html)
writes three DNA sequences, two, three and five times as long as its
argument says, the first by copying one sequence cyclically and the other
two by choosing symbols at random by weight. It lends
whole arrays to slice parameters [0570] and gathers its lines in a 16 KiB
buffered writer. The correctness input is 1000 and the performance input
25000000.

Fixture source: `compiler/tests/fixtures/runtime/benchmark-game-fasta/main.ldn`.

```landin
--  The sequence length is the program's argument: 1000 for the correctness
--  output, 25000000 for the performance run.  A symbol is chosen as the
--  Benchmarks Game's C program chooses it, by counting the cumulative
--  probabilities the random number reaches rather than stopping at the
--  first it does not, and the naïve LCG advances once for every random
--  nucleotide.
import core/io
import core/mem
import core/text
import hosted/blocking

alu: []u8 = "GGCCGGGCGCGGTGGCTCACGCCTGTAATCCCAGCACTTTGGGAGGCCGAGGCGGGCGGATCACCTGAGGTCAGGAGTTCGAGACCAGCCTGGCCAACATGGTGAAACCCCGTCTCTACTAAAAATACAAAAATTAGCCGGGCGTGGTGGCGCGCGCCTGTAATCCCAGCTACTCGGGAGGCTGAGGCAGGAGAATCGCTTGAACCCGGGAGGCGGAGGTTGCAGTGAGCCGAGATCGCGCCACTGCACTCCAGCCTGGGCGACAGAGCGAGACTCCGTCTCAAAAA"
iub_symbols: []u8 = "acgtBDHKMNRSVWY"
iub_probabilities: [15]f64 = [
    0.27, 0.12, 0.12, 0.27, 0.02,
    0.02, 0.02, 0.02, 0.02, 0.02,
    0.02, 0.02, 0.02, 0.02, 0.02
]
human_symbols: []u8 = "acgt"
human_probabilities: [4]f64 = [
    0.3029549426680, 0.1979883004921,
    0.1975473066391, 0.3015094502008
]

width_for: (remaining: usize) -> (width: usize) =
    if remaining < 60 then
        width = remaining
    else
        width = 60
    end if
end width_for

make_cumulative: (probabilities: []mut f64) -> none =
    mut total: f64 = 0.0
    first: usize = 0
    for index in first..<lenof probabilities do
        total += probabilities[index]
        probabilities[index] = total
    end for
end make_cumulative

next_random: (inout seed: u32) -> (value: f64) =
    seed = (seed * 3877 + 29573) % 139968
    value = f64(seed) / 139968.0
end next_random

--- The first of `symbols` whose cumulative probability exceeds `random`,
--- or the last.  Every comparison is made, so the loop has no exit that
--- depends on the random number.
select_symbol: (symbols: []u8, cumulative: []f64, random: f64)
               -> (selected: u8) =
    mut index: usize = 0
    first: usize = 0
    for at in first..<lenof cumulative - 1 do
        if random >= cumulative[at] then
            inc index
        end if
    end for
    selected = symbols[index]
end select_symbol

write_repeated: (inout out: io.buffered_writer(blocking.host),
                 source: []u8, count: usize) -> none ! io.io_failed =
    mut line: [61]u8 = zeroed
    mut emitted: usize = 0
    mut source_at: usize = 0
    first: usize = 0

    while emitted < count do
        width: usize = width_for(count - emitted)
        for at in first..<width do
            line[at] = source[source_at]
            inc source_at
            if source_at == lenof source then
                source_at = 0
            end if
        end for
        line[width] = 10
        try io.put(out, line[0..<width + 1])
        emitted += width
    end while
end write_repeated

write_random: (inout out: io.buffered_writer(blocking.host), symbols: []u8,
               cumulative: []f64, inout seed: u32, count: usize)
              -> none ! io.io_failed =
    mut line: [61]u8 = zeroed
    mut emitted: usize = 0
    first: usize = 0

    while emitted < count do
        width: usize = width_for(count - emitted)
        for at in first..<width do
            random: f64 = next_random(seed)
            line[at] = select_symbol(symbols, cumulative, random)
        end for
        line[width] = 10
        try io.put(out, line[0..<width + 1])
        emitted += width
    end while
end write_random

--- The three sequences for `n`, written through `out`.
fasta: (inout out: io.buffered_writer(blocking.host), n: usize)
       -> none ! io.io_failed =
    mut seed: u32 = 42
    mut iub: [15]f64 = iub_probabilities
    mut human: [4]f64 = human_probabilities
    make_cumulative(iub)
    make_cumulative(human)

    try io.put(out, ">ONE Homo sapiens alu\n")
    try write_repeated(out, alu, n * 2)
    try io.put(out, ">TWO IUB ambiguity codes\n")
    try write_random(out, iub_symbols, iub, seed, n * 3)
    try io.put(out, ">THREE Homo sapiens frequency\n")
    try write_random(out, human_symbols, human, seed, n * 5)
end fasta

--- The sequence length named by the first argument.
sequence_size: (host: blocking.host)
               -> (n: usize)
               ! mem.not_found | text.invalid_number | text.number_overflow =
    first: usize = 0
    argument := try io.argument(host, first)
    n = try text.parse_usize(text.os_string_bytes(argument))
end sequence_size

public main: () -> (code: i32) =
    host := blocking.new()
    code = 1
    n := sequence_size(host) else begin
        io.write(host, io.err(host), "usage: fasta N\n") else none
        return
    end

    mut storage: [16384]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none
    fasta(out, n) else begin
        return
    end
    io.flush(out) else begin
        return
    end
    code = 0
end main
```

`./fasta 1000 | head -5` prints

```text
>ONE Homo sapiens alu
GGCCGGGCGCGGTGGCTCACGCCTGTAATCCCAGCACTTTGGGAGGCCGAGGCGGGCGGA
TCACCTGAGGTCAGGAGTTCGAGACCAGCCTGGCCAACATGGTGAAACCCCGTCTCTACT
AAAAATACAAAAATTAGCCGGGCGTGGTGGCGCGCGCCTGTAATCCCAGCTACTCGGGAG
GCTGAGGCAGGAGAATCGCTTGAACCCGGGAGGCGGAGGTTGCAGTGAGCCGAGATCGCG
```

## Benchmarks Game reverse-complement

[reverse-complement](https://benchmarksgame-team.pages.debian.net/benchmarksgame/description/revcomp.html)
reads FASTA's output on its standard input and writes each sequence
reversed, every base replaced by its complement. A sequence may be as long
as the input, so the program gathers it in a `core/text` builder that grows
on the hosted heap [1360]. The performance input is FASTA's output for
25000000:

```sh
./fasta 25000000 | ./reverse-complement > /dev/null
```

Fixture source: `compiler/tests/fixtures/runtime/benchmark-game-reverse-complement/main.ldn`.

```landin
--  The Benchmarks Game's reverse-complement workload: read a FASTA file on
--  standard input and write each record's header line as it is, then its
--  sequence reversed, every base replaced by its IUB complement, in lines
--  of sixty.  A sequence may be as long as the input, so the whole input is
--  gathered in a builder that grows on the heap, and each sequence is then
--  read from its last byte back to its first.
import core/io
import core/mem
import core/text
import hosted/blocking
import hosted/heap

--- Each IUB code and the code it pairs with.  A lowercase code pairs
--- with the same uppercase complement as its uppercase form.
codes: []u8 = "ACGTUMRWSYKVHDBN"
pairs: []u8 = "TGCAAKYWSRMBDHVN"

--- Every byte's complement, at the byte's own index.  A byte that is no
--- IUB code is its own complement.
complements: () -> (table: [256]u8) =
    table = zeroed
    for at in usize(0)..<256 do
        table[at] = u8(at)
    end for
    for at in usize(0)..<lenof codes do
        table[usize(codes[at])] = pairs[at]
        table[usize(codes[at]) + 32] = pairs[at]
    end for
end complements

--- Write `sequence` to `out` from its last base to its first, each
--- replaced by its complement, leaving out its line breaks and breaking it
--- again into lines of sixty.
write_reversed: (inout out: io.buffered_writer(blocking.host),
                 sequence: []u8, table: [256]u8) -> none ! io.io_failed =
    mut line: [61]u8 = zeroed
    mut width: usize = 0
    mut at: usize = lenof sequence
    while at > 0 do
        dec at
        base: u8 = sequence[at]
        continue when base == 10
        line[width] = table[usize(base)]
        inc width
        if width == 60 then
            line[60] = 10
            try io.put(out, line)
            width = 0
        end if
    end while
    if width > 0 then
        line[width] = 10
        try io.put(out, line[0..<width + 1])
    end if
end write_reversed

--- Write every record of `input` to `out`: its header line, which begins
--- with `>`, as it is, and then its sequence, every line up to the next
--- header, turned around.
records: (inout out: io.buffered_writer(blocking.host), input: []u8)
         -> none ! io.io_failed =
    table: [256]u8 = complements()
    mut at: usize = 0
    while at < lenof input do
        if input[at] == 62 then
            ends: usize = at + mem.find(input[at..<lenof input], u8('\n'))
            try io.put(out, input[at..<ends])
            try io.put(out, "\n")
            at = ends
            if at < lenof input then inc at end if
        end if
        ends: usize = at + mem.find(input[at..<lenof input], u8('>'))
        try write_reversed(out, input[at..<ends], table)
        at = ends
    end while
end records

public main: () -> (code: i32) =
    host := blocking.new()
    memory := heap.new()
    mut storage: [65536]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none
    mut whole := text.growing(any(addr memory))
    defer text.release(whole)
    code = 1

    io.read_all(host, io.input(host), whole) else (problem)
        if problem == mem.out_of_memory then
            io.write(host, io.err(host), "revcomp: out of memory\n") else none
        else
            io.write(host, io.err(host), "revcomp: standard input could not be read\n")
                else none
        end if
        return
    end
    records(out, text.used(whole)) else begin
        io.write(host, io.err(host), "revcomp: standard output could not be written\n")
            else none
        return
    end
    io.flush(out) else begin
        io.write(host, io.err(host), "revcomp: standard output could not be written\n")
            else none
        return
    end
    code = 0
end main
```

`./fasta 1000 | ./reverse-complement | head -5` prints

```text
>ONE Homo sapiens alu
CGGAGTCTCGCTCTGTCGCCCAGGCTGGAGTGCAGTGGCGCGATCTCGGCTCACTGCAAC
CTCCGCCTCCCGGGTTCAAGCGATTCTCCTGCCTCAGCCTCCCGAGTAGCTGGGATTACA
GGCGCGCGCCACCACGCCCGGCTAATTTTTGTATTTTTAGTAGAGACGGGGTTTCACCAT
GTTGGCCAGGCTGGTCTCGAACTCCTGACCTCAGGTGATCCGCCCGCCTCGGCCTCCCAA
```

## Benchmarks Game binary-trees

[binary-trees](https://benchmarksgame-team.pages.debian.net/benchmarksgame/description/binarytrees.html)
builds, walks and frees many perfect binary trees. A missing child is an
atom rather than a null pointer [0480]. The nodes come from a `core/zone`
over the hosted heap. The zone takes blocks from the heap and hands out
their bytes in order. Resetting the zone gives a whole tree back in one
step and keeps the largest block for the next tree [1360]. The
correctness input is 10 and the performance input 21.

Fixture source: `compiler/tests/fixtures/runtime/benchmark-game-binary-trees/main.ldn`.

```landin
--  A direct single-threaded implementation of the Benchmarks Game workload.
--  The maximum depth is the program's argument: ten for the correctness
--  output and twenty-one for the performance run.  Every node is its own
--  allocation, made from a zone over the host heap, which takes blocks
--  from the heap and hands their bytes out in order; a tree is given back
--  by resetting its zone, which keeps the largest block for the next tree.
import core/io
import core/mem
import core/text
import core/zone
import hosted/blocking
import hosted/heap

bad_depth: atom

--- A missing child, which only a leaf has.
leaf: atom

child: type = leaf | ptr mut node

node: type = struct
    left: child
    right: child
end node

nodes_zone: type = zone.zone(heap.heap)

min_depth: usize = 4

--- A perfect tree with `depth` levels below its root.
build: (memory: nodes_zone, depth: usize)
       -> (root: ptr mut node) ! mem.out_of_memory =
    mut left: child = leaf
    mut right: child = leaf
    if depth > 0 then
        left = try build(memory, depth - 1)
        right = try build(memory, depth - 1)
    end if
    shape: node = (left: left, right: right)
    root = try mem.allocate_item(memory, shape)
end build

--- The nodes of `tree`, counted by walking all of it.
check: (tree: ptr mut node) -> (count: usize) =
    count = 1 + check_child(tree.val.left) + check_child(tree.val.right)
end check

check_child: (branch: child) -> (count: usize) =
    match branch
        leaf: count = 0
        ptr (subtree): count = check(subtree)
    end match
end check_child

--- Build a tree of `depth` in `memory`, check it and give it back.
checked_tree: (memory: nodes_zone, depth: usize)
              -> (count: usize) ! mem.out_of_memory =
    defer zone.reset(memory)
    tree: ptr mut node = try build(memory, depth)
    count = check(tree)
end checked_tree

--- Write one line of the report.
say: (host: blocking.host, template: utf8, values: []any text.formattable)
     -> none ! io.io_failed | mem.out_of_memory | text.invalid_format =
    mut storage: [96]u8 = zeroed
    mut line := text.over(storage)
    try text.format(line, template, values)
    try io.write(host, io.out(host), text.used(line))
end say

binary_trees: (host: blocking.host, n: usize)
              -> none ! mem.out_of_memory | io.io_failed
                      | text.invalid_format =
    memory := heap.new()
    max_depth: usize = if n > min_depth + 2 then n else min_depth + 2 end if

    stretch_depth: usize = max_depth + 1
    mut stretch_space: zone.space = zeroed
    stretch := zone.over(stretch_space, memory)
    stretch_check: usize = checked_tree(stretch, stretch_depth) else (problem)
        zone.release(stretch_space, memory)
        fail problem
    end
    zone.release(stretch_space, memory)
    try say(host, "stretch tree of depth {}\t check: {}\n",
            [any(addr stretch_depth), any(addr stretch_check)])

    mut long_space: zone.space = zeroed
    long_lived := zone.over(long_space, memory)
    defer zone.release(long_space, memory)
    long_tree: ptr mut node = try build(long_lived, max_depth)

    mut trees_space: zone.space = zeroed
    trees := zone.over(trees_space, memory)
    defer zone.release(trees_space, memory)

    mut depth: usize = min_depth
    while depth <= max_depth do
        iterations: usize = usize(1) << (max_depth - depth + min_depth)
        mut total: usize = 0
        mut made: usize = 0
        while made < iterations do
            total += try checked_tree(trees, depth)
            inc made
        end while
        try say(host, "{}\t trees of depth {}\t check: {}\n",
                [any(addr iterations), any(addr depth), any(addr total)])
        depth += 2
    end while

    long_check: usize = check(long_tree)
    try say(host, "long lived tree of depth {}\t check: {}\n",
            [any(addr max_depth), any(addr long_check)])
end binary_trees

--- The depth named by the first argument; above fifty-nine the nodes
--- counted at depth four would not fit in a usize.
tree_depth: (host: blocking.host)
            -> (n: usize) ! mem.not_found | text.invalid_number
                          | text.number_overflow | bad_depth =
    first: usize = 0
    argument := try io.argument(host, first)
    n = try text.parse_usize(text.os_string_bytes(argument))
    fail bad_depth when n > 59
end tree_depth

public main: () -> (code: i32) =
    host := blocking.new()
    code = 1
    n := tree_depth(host) else begin
        io.write(host, io.err(host),
                 "usage: binary-trees N, where N is 0 to 59\n") else none
        return
    end

    binary_trees(host, n) else (problem)
        return when problem <> mem.out_of_memory
        message: []u8 = "binary-trees: out of memory\n"
        io.write(host, io.err(host), message) else none
        return
    end
    code = 0
end main
```

`./binary-trees 10` prints

```text
stretch tree of depth 11	 check: 4095
1024	 trees of depth 4	 check: 31744
256	 trees of depth 6	 check: 32512
64	 trees of depth 8	 check: 32704
16	 trees of depth 10	 check: 32752
long lived tree of depth 10	 check: 2047
```

## Benchmarks Game pidigits

[pidigits](https://benchmarksgame-team.pages.debian.net/benchmarksgame/description/pidigits.html)
computes the digits of pi one at a time with Gibbons' unbounded spigot
and prints them ten to a line. The numbers grow past any machine integer,
so it computes with `core/big`'s integers rather than GMP, adding and
taking off a product by one limb in one pass as GMP's program does. Every
step writes into an integer the loop keeps, so the loop takes memory from the
heap only while its numbers grow. The correctness input is 30 and the
performance input 10,000.

Fixture source: `compiler/tests/fixtures/runtime/benchmark-game-pidigits/main.ldn`.

```landin
--  A direct single-threaded implementation of the Benchmarks Game workload,
--  Gibbons' unbounded spigot over core/big's integers rather than GMP.
--  The count of digits is the program's argument: thirty for the
--  correctness output and ten thousand for the performance run.  Each term
--  of the series widens a linear fractional transformation held as three
--  integers; a digit is final once the transformation sends both 3 and 4
--  to it, and is then taken out of the transformation.
import core/big
import core/big/limbs
import core/cmp
import core/io
import core/mem
import core/text
import hosted/blocking
import hosted/heap

memory_of: type = heap.heap

--- The spigot's state, and the scratch its steps compute into, so that
--- the loop allocates only while the numbers grow.
spigot: type = struct
    numerator: big.integer
    accumulator: big.integer
    denominator: big.integer
    product: big.integer
    sum: big.integer
    quotient: big.integer
    small: big.integer
end spigot

--- Make `into` `value` times `factor`, through `small`, which holds it.
scale: (memory: memory_of, inout into: big.integer, value: big.integer,
        inout small: big.integer, factor: u64) -> none ! mem.out_of_memory =
    try big.set_u64(small, memory, factor)
    try big.multiply(into, memory, value, small)
end scale

--- The digit the transformation sends `nth` to: the whole part of
--- (numerator * nth + accumulator) / denominator.
extract_digit: (inout state: spigot, memory: memory_of, nth: u64)
               -> (digit: u64) ! mem.out_of_memory | text.number_overflow =
    try scale(memory, state.product, state.numerator, state.small, nth)
    try big.add(state.sum, memory, state.product, state.accumulator)
    try big.quotient_truncating(state.quotient, memory,
                                state.sum, state.denominator)
    digit = try big.to_u64(state.quotient)
end extract_digit

--- Take the digit out: the accumulator less the denominator times the
--- digit, in one pass as GMP's `mpz_submul_ui`, times ten, and the
--- numerator times ten.
eliminate_digit: (inout state: spigot, memory: memory_of, digit: u64)
                 -> none ! mem.out_of_memory =
    try big.subtract_product(state.accumulator, memory, state.denominator,
                             limbs.limb(digit))
    try scale(memory, state.accumulator, state.accumulator, state.small, 10)
    try scale(memory, state.numerator, state.numerator, state.small, 10)
end eliminate_digit

--- Compose the transformation with the series' `k`th term.
next_term: (inout state: spigot, memory: memory_of, k: u64)
           -> none ! mem.out_of_memory =
    odd: u64 = k * 2 + 1
    try big.add_product(state.accumulator, memory, state.numerator, 2)
    try scale(memory, state.accumulator, state.accumulator, state.small, odd)
    try scale(memory, state.denominator, state.denominator, state.small, odd)
    try scale(memory, state.numerator, state.numerator, state.small, k)
end next_term

release_all: (inout state: spigot, memory: memory_of) -> none =
    big.release(state.numerator, memory)
    big.release(state.accumulator, memory)
    big.release(state.denominator, memory)
    big.release(state.product, memory)
    big.release(state.sum, memory)
    big.release(state.quotient, memory)
    big.release(state.small, memory)
end release_all

--- Write a line of `digits`, padded with spaces to ten, and the count.
say: (host: blocking.host, digits: []u8, count: usize)
     -> none ! io.io_failed | mem.out_of_memory | text.invalid_format =
    mut storage: [32]u8 = zeroed
    mut line := text.over(storage)
    try text.append(line, digits)
    mut pad: usize = lenof digits
    while pad < 10 do
        try text.append(line, " ")
        inc pad
    end while
    try text.format(line, "\t:{}\n", [any(addr count)])
    try io.write(host, io.out(host), text.used(line))
end say

pidigits: (host: blocking.host, n: usize)
          -> none ! mem.out_of_memory | io.io_failed | text.invalid_format
                  | text.number_overflow =
    memory := heap.new()
    mut state: spigot = (numerator: big.new(), accumulator: big.new(),
                         denominator: big.new(), product: big.new(),
                         sum: big.new(), quotient: big.new(),
                         small: big.new())
    defer release_all(state, memory)
    try big.set_u64(state.numerator, memory, 1)
    try big.set_u64(state.denominator, memory, 1)

    mut line: [10]u8 = zeroed
    mut used: usize = 0
    mut count: usize = 0
    mut k: u64 = 0
    while count < n do
        inc k
        try next_term(state, memory, k)
        --  A digit can be final only once the numerator is no larger
        --  than the accumulator.
        order := big.compare(state.numerator, state.accumulator)
        continue when order == cmp.greater
        digit: u64 = try extract_digit(state, memory, 3)
        continue when digit <> try extract_digit(state, memory, 4)
        line[used] = u8(digit) + 48
        inc used
        inc count
        if used == 10 then
            try say(host, line[0..<used], count)
            used = 0
        end if
        try eliminate_digit(state, memory, digit)
    end while
    if used > 0 then
        try say(host, line[0..<used], count)
    end if
end pidigits

--- The count named by the first argument.
digit_count: (host: blocking.host)
             -> (n: usize) ! mem.not_found | text.invalid_number
                           | text.number_overflow =
    first: usize = 0
    argument := try io.argument(host, first)
    n = try text.parse_usize(text.os_string_bytes(argument))
end digit_count

public main: () -> (code: i32) =
    host := blocking.new()
    code = 1
    n := digit_count(host) else begin
        io.write(host, io.err(host), "usage: pidigits N\n") else none
        return
    end

    pidigits(host, n) else (problem)
        return when problem <> mem.out_of_memory
        message: []u8 = "pidigits: out of memory\n"
        io.write(host, io.err(host), message) else none
        return
    end
    code = 0
end main
```

`./pidigits 30` prints

```text
3141592653	:10
5897932384	:20
6264338327	:30
```

## Benchmarks Game regex-redux

[regex-redux](https://benchmarksgame-team.pages.debian.net/benchmarksgame/description/regexredux.html)
reads FASTA's output on its standard input into a `core/text` builder that
grows on the hosted heap [1360], and removes the header lines and line
breaks with the pattern `>.*\n|\n`. It counts the matches of nine variant
patterns, each an eight-letter DNA string and its reverse complement, then
applies five IUB-code replacements one after another. It prints each
variant with its count, and then the lengths of the input, the cleaned
sequence and the replaced one. The patterns are matched with `strings/regex`,
which compiles a pattern at run time and matches in linear time.

The correctness input is FASTA's output for 1000, the file reverse-complement
reads, and the performance input is FASTA's output for 5,000,000:

```sh
./fasta 5000000 | ./regex-redux
```

Fixture source: `compiler/tests/fixtures/runtime/benchmark-game-regex-redux/main.ldn`.

```landin
--  A direct single-threaded implementation of the Benchmarks Game workload
--  over strings/regex.  FASTA on standard input has its header lines and line
--  breaks taken out by `>.*\n|\n`; each of the nine variants is then
--  counted over what is left, and the five IUB replacements are applied to
--  it in turn.  The program prints each variant and its count, then the
--  lengths of the input, of the cleaned sequence and of the sequence after
--  the replacements.
import core/io
import core/mem
import strings/regex
import core/text
import hosted/blocking
import hosted/heap

--- The nine variants of the eight-mer `agggtaaa`, each with its reverse
--- complement.
variants: [9]utf8 = [
    "agggtaaa|tttaccct", "[cgt]gggtaaa|tttaccc[acg]",
    "a[act]ggtaaa|tttacc[agt]t", "ag[act]gtaaa|tttac[agt]ct",
    "agg[act]taaa|ttta[agt]cct", "aggg[acg]aaa|ttt[cgt]ccct",
    "agggt[cgt]aa|tt[acg]accct", "agggta[cgt]a|t[acg]taccct",
    "agggtaa[cgt]|[acg]ttaccct"
]

--- The IUB replacements, applied in this order, each to what the one
--- before it left.
patterns: [5]utf8 = ["tHa[Nt]", "aND|caN|Ha[DS]|WaS", "a[NSt]|BY", "<[^>]*>",
                     "\\|[^|][^|]*\\|"]
replacements: [5]utf8 = ["<4>", "<3>", "<2>", "|", "-"]

--- How many matches of `pattern` `haystack` has.
count_of: (provider: type is mem.allocator, memory: provider, pattern: utf8,
           haystack: utf8) -> (count: usize) ! regex.compile_failure =
    count = 0
    mut compiled := try regex.compile(memory, pattern)
    defer regex.release(compiled, memory)
    for found in regex.matches(addr compiled, haystack) do
        _ = found
        inc count
    end for
end count_of

--- `source` with every match of `pattern` replaced by `template`, into
--- `into`, cleared first.
replaced: (provider: type is mem.allocator, memory: provider, pattern: utf8,
           source: utf8, template: utf8, inout into: text.builder)
          -> none ! regex.compile_failure | mem.out_of_memory =
    mut compiled := try regex.compile(memory, pattern)
    defer regex.release(compiled, memory)
    text.clear(into)
    _ = try regex.replace_all(compiled, source, template, into)
end replaced

--- The workload, its results written to `out`.
redux: (host: blocking.host, inout out: io.buffered_writer(blocking.host))
       -> none ! regex.compile_failure | io.io_failed | text.invalid_text
               | text.invalid_format =
    memory := heap.new()
    mut whole := text.growing(any(addr memory))
    defer text.release(whole)
    try io.read_all(host, io.input(host), whole)
    mut one := text.growing(any(addr memory))
    defer text.release(one)
    mut other := text.growing(any(addr memory))
    defer text.release(other)
    input: utf8 = try text.from_bytes(text.used(whole))
    try replaced(memory, ">.*\\n|\\n", input, "", one)
    input_length: usize = text.length(whole)
    clean_length: usize = text.length(one)
    sequence: utf8 = try text.from_bytes(text.used(one))
    mut storage: [64]u8 = zeroed
    mut line := text.over(storage)
    for variant in variants do
        count: usize = try count_of(memory, variant, sequence)
        text.clear(line)
        try text.format(line, "{} {}\n", [any(addr variant), any(addr count)])
        try io.put(out, text.used(line))
    end for
    --  Each replacement reads the builder the one before it wrote, so the
    --  last result, the fifth's, is in `other`.
    for pattern, index in patterns do
        if index % 2 == 0 then
            source: utf8 = try text.from_bytes(text.used(one))
            try replaced(memory, pattern, source, replacements[index], other)
        else
            source: utf8 = try text.from_bytes(text.used(other))
            try replaced(memory, pattern, source, replacements[index], one)
        end if
    end for
    final_length: usize = text.length(other)
    text.clear(line)
    try text.format(line, "\n{}\n{}\n{}\n",
                    [any(addr input_length), any(addr clean_length),
                     any(addr final_length)])
    try io.put(out, text.used(line))
end redux

public main: () -> (code: i32) =
    host := blocking.new()
    mut storage: [4096]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none
    code = 1
    redux(host, out) else (problem)
        if problem == mem.out_of_memory then
            io.write(host, io.err(host), "regex-redux: out of memory\n") else none
        elsif problem == io.io_failed then
            io.write(host, io.err(host), "regex-redux: standard input or output failed\n")
                else none
        elsif problem == text.invalid_text then
            io.write(host, io.err(host), "regex-redux: the input is not UTF-8\n")
                else none
        else
            io.write(host, io.err(host), "regex-redux: a pattern did not compile\n")
                else none
        end if
        return
    end
    io.flush(out) else begin
        io.write(host, io.err(host), "regex-redux: standard output could not be written\n")
            else none
        return
    end
    code = 0
end main
```

`./fasta 1000 | ./regex-redux` prints

```text
agggtaaa|tttaccct 1
[cgt]gggtaaa|tttaccc[acg] 0
a[act]ggtaaa|tttacc[agt]t 0
ag[act]gtaaa|tttac[agt]ct 0
agg[act]taaa|ttta[agt]cct 1
aggg[acg]aaa|ttt[cgt]ccct 0
agggt[cgt]aa|tt[acg]accct 0
agggta[cgt]a|t[acg]taccct 0
agggtaa[cgt]|[acg]ttaccct 2

10245
10000
5262
```

## Benchmarks Game k-nucleotide

[k-nucleotide](https://benchmarksgame-team.pages.debian.net/benchmarksgame/description/knucleotide.html)
reads FASTA's output on its standard input and counts every run of 1, 2,
3, 4, 6, 12 and 18 bases in the sequence named THREE, in the library's
hash map, as the game requires. A run is a word of two bits a base, a
distinct type whose hash is its own bits [0650] [1240]; the map spreads
every hash before it picks a slot. The shares are written to three
places with `{:.3}`. The performance input is FASTA's output for
25000000:

```sh
./fasta 25000000 | ./k-nucleotide
```

Fixture source: `compiler/tests/fixtures/runtime/benchmark-game-k-nucleotide/main.ldn`.

```landin
--  The Benchmarks Game's k-nucleotide workload: read a FASTA file on
--  standard input, take the sequence of the record named THREE, and count
--  every run of k bases in it in a core/map table, for k of 1, 2, 3, 4, 6,
--  12 and 18.  Each base and each pair is written with its share of all
--  the runs of its length, as a percentage to three places, most frequent
--  first; then the count of each of five given runs.
--
--  A run of up to 32 bases is a word of two bits a base, so the table's
--  key is that word, and its hash is the word itself: the game lets a
--  program give its key a hash of its own, and the map spreads every
--  hash through MurmurHash3's finalizer before it picks a slot.  The map
--  is the library's, seeded as every map is.
import core/cmp
import core/io
import core/map
import core/mem
import core/sort
import core/text
import hosted/blocking
import hosted/heap

memory_of: type = heap.heap

--- A run of bases, two bits each from A, C, G and T as 0 to 3, the first
--- base the most significant.  Runs of one length are one table's keys,
--- so the word alone tells them apart.
frame: type = distinct u64

same_frame: (left: frame, right: frame) -> (yes: bool) =
    yes = u64(left) == u64(right)
end same_frame

--- The run's own bits, unkeyed: the map spreads them before it picks a
--- slot, and these keys come from the input rather than from one who
--- could choose them against the table.
frame_hash: (value: frame, seed: cmp.hash_seed) -> (result: u64) =
    _ = seed
    result = u64(value)
end frame_hash

frame is cmp.equatable (equal: same_frame)
frame is cmp.hashable (hash: frame_hash)

counts: type = map.map(frame, u32)

--- A run and how often it occurs, ordered most frequent first and, among
--- equal counts, by its bases.
tally: type = struct
    run: frame
    count: u32
end tally

before: (left: tally, right: tally) -> (yes: bool) =
    yes = left.count > right.count
          or (left.count == right.count and u64(left.run) < u64(right.run))
end before

tally is cmp.ordered (less: before)

bases: []u8 = "ACGT"

--- Each byte's base, 0 to 3, or 4 for a byte that is none.
codes: () -> (table: [256]u8) =
    table = zeroed
    for at in usize(0)..<256 do
        table[at] = 4
    end for
    for at in usize(0)..<4 do
        table[usize(bases[at])] = u8(at)
        table[usize(bases[at]) + 32] = u8(at)
    end for
end codes

--- Whether the line at `at` of `input` begins with `wanted`.
begins: (input: []u8, at: usize, wanted: []u8) -> (yes: bool) =
    yes = false
    return when lenof input - at < lenof wanted
    for offset in usize(0)..<lenof wanted do
        return when input[at + offset] <> wanted[offset]
    end for
    yes = true
end begins

--- Append to `sequence` the bases of record THREE in `input`, each as its
--- code, from the line after its header to the end of the input.  A
--- later header line is left out, so a timing input that repeats the
--- game's file is read as one long sequence.
sequence_of: (input: []u8, inout sequence: text.builder)
             -> none ! mem.out_of_memory =
    table: [256]u8 = codes()
    mut at: usize = 0
    while at < lenof input and not begins(input, at, ">THREE") do
        at += mem.find(input[at..<lenof input], u8('\n'))
        if at < lenof input then inc at end if
    end while
    mut chunk: [4096]u8 = zeroed
    mut used: usize = 0
    mut header: bool = true
    while at < lenof input do
        byte: u8 = input[at]
        inc at
        if byte == 10 then
            header = false
        elsif byte == 62 then
            header = true
        elsif not header then
            code: u8 = table[usize(byte)]
            if code < 4 then
                chunk[used] = code
                inc used
                if used == lenof chunk then
                    try text.append(sequence, chunk)
                    used = 0
                end if
            end if
        end if
    end while
    try text.append(sequence, chunk[0..<used])
end sequence_of

--- Count every run of `length` bases in `sequence` into `table`.
count_runs: (memory: memory_of, inout table: counts, sequence: []u8,
             length: usize) -> none ! mem.out_of_memory =
    return when lenof sequence < length
    mask: u64 = (u64(1) << u64(2 * length)) - 1
    mut word: u64 = 0
    for at in usize(0)..<length - 1 do
        word = (word << 2) | u64(sequence[at])
    end for
    for at in length - 1..<lenof sequence do
        word = ((word << 2) | u64(sequence[at])) & mask
        slot: ptr mut u32 = map.at(table, frame(word)) else (problem)
            _ = problem
            try map.insert(table, memory, frame(word), u32(1))
            continue
        end
        slot.val = slot.val + 1
    end for
end count_runs

--- Write the `length` bases of `run`.
put_run: (inout out: io.buffered_writer(blocking.host), run: frame,
          length: usize) -> none ! mem.out_of_memory | io.io_failed =
    mut letters: [32]u8 = zeroed
    mut word: u64 = u64(run)
    mut at: usize = length
    while at > 0 do
        dec at
        letters[at] = bases[usize(word & 3)]
        word = word >> 2
    end while
    try io.put(out, letters[0..<length])
end put_run

--- Write every run of `length` bases with its share of them all, most
--- frequent first, and then an empty line.
frequencies: (inout out: io.buffered_writer(blocking.host), memory: memory_of,
              sequence: []u8, length: usize, seed: cmp.hash_seed)
             -> none ! mem.out_of_memory | io.io_failed | text.invalid_format =
    mut table: counts = map.new(key: frame, item: u32, seed: seed)
    defer map.release(table, memory)
    try count_runs(memory, table, sequence, length)
    mut ranked: [16]tally = zeroed
    mut found: usize = 0
    mut walk := map.entries()
    while not map.at_end(table, walk) do
        pair := map.next_entry(table, walk)
        ranked[found] = (run: pair.key, count: pair.item)
        inc found
    end while
    sort.sort(ranked[0..<found])
    total: f64 = f64(lenof sequence - length + 1)
    for at in usize(0)..<found do
        try put_run(out, ranked[at].run, length)
        share: f64 = 100.0 * f64(ranked[at].count) / total
        try io.format(out, " {:.3}\n", [any(addr share)])
    end for
    try io.put(out, "\n")
end frequencies

--- Write how often `wanted` occurs in `sequence`, a tab and `wanted`.
occurrences: (inout out: io.buffered_writer(blocking.host), memory: memory_of,
              sequence: []u8, wanted: []u8, seed: cmp.hash_seed)
             -> none ! mem.out_of_memory | io.io_failed | text.invalid_format =
    table: [256]u8 = codes()
    mut word: u64 = 0
    for letter in wanted do
        word = (word << 2) | u64(table[usize(letter)])
    end for
    mut runs: counts = map.new(key: frame, item: u32, seed: seed)
    defer map.release(runs, memory)
    try count_runs(memory, runs, sequence, lenof wanted)
    count: u32 = map.get(runs, frame(word)) else (problem)
        _ = problem
        u32(0)
    end
    try io.format(out, "{}\t", [any(addr count)])
    try io.put(out, wanted)
    try io.put(out, "\n")
end occurrences

knucleotide: (host: blocking.host, memory: memory_of)
             -> none ! mem.out_of_memory | io.io_failed | text.invalid_format =
    mut storage: [65536]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    mut whole := text.growing(any(addr memory))
    defer text.release(whole)
    try io.read_all(host, io.input(host), whole)
    mut sequence := text.growing(any(addr memory))
    defer text.release(sequence)
    try sequence_of(text.used(whole), sequence)
    text.release(whole)
    bases_of: []u8 = text.used(sequence)
    --  A constant seed, so that every run takes the same probes.
    seed := cmp.seed_from(0x6b6e75636c656f74, 0x6964652d72756e73)
    try frequencies(out, memory, bases_of, 1, seed)
    try frequencies(out, memory, bases_of, 2, seed)
    wanted: [5][]u8 = ["GGT", "GGTA", "GGTATT", "GGTATTTTAATT",
                       "GGTATTTTAATTTATAGT"]
    for run in wanted do
        try occurrences(out, memory, bases_of, run, seed)
    end for
    try io.flush(out)
end knucleotide

public main: () -> (code: i32) =
    host := blocking.new()
    memory := heap.new()
    code = 1
    knucleotide(host, memory) else (problem)
        if problem == mem.out_of_memory then
            io.write(host, io.err(host), "knucleotide: out of memory\n") else none
        elsif problem == io.io_failed then
            io.write(host, io.err(host), "knucleotide: input or output failed\n")
                else none
        end if
        return
    end
    code = 0
end main
```

`./fasta 1000 | ./k-nucleotide` prints

```text
T 31.520
A 29.600
C 19.480
G 19.400

AT 9.922
TT 9.602
TA 9.402
AA 8.402
GA 6.321
TC 6.301
TG 6.201
GT 6.041
CT 5.961
AG 5.841
CA 5.461
AC 5.441
CC 4.041
CG 4.021
GC 3.701
GG 3.341

54	GGT
24	GGTA
4	GGTATT
0	GGTATTTTAATT
0	GGTATTTTAATTTATAGT
```

## Benchmarks Game n-body

[n-body](https://benchmarksgame-team.pages.debian.net/benchmarksgame/description/nbody.html)
follows the Sun and the four Jovian planets under Newton's gravity, a
hundredth of a year at a time, about 3.65 days, and prints the system's
energy before and after to nine places. Each step works out the pull between
every pair of bodies with `core/math`'s `sqrt`, changes both bodies'
velocities, then moves every body. The five bodies are an array of structs
the program holds on its stack. The correctness input is 1,000 steps and the
performance input 50,000,000.

Fixture source: `compiler/tests/fixtures/runtime/benchmark-game-n-body/main.ldn`.

```landin
--  A direct single-threaded implementation of the Benchmarks Game workload,
--  the Jovian planets orbiting the Sun under Newton's gravity, integrated
--  by the symplectic Euler method in steps of a hundredth of a day.  The
--  count of steps is the program's argument: a thousand for the
--  correctness output and fifty million for the performance run.  It
--  prints the system's energy before and after, to nine places.
import core/io
import core/math
import core/mem
import core/text
import hosted/blocking

days_per_year: f64 = 365.24
solar_mass: f64 = 4.0 * math.pi * math.pi
body_count: usize = 5

--- A body's position in astronomical units, its velocity in astronomical
--- units a year and its mass in solar masses times four pi squared.
body: type = struct
    x: f64
    y: f64
    z: f64
    vx: f64
    vy: f64
    vz: f64
    mass: f64
end body

planet: (x: f64, y: f64, z: f64, vx: f64, vy: f64, vz: f64, mass: f64)
        -> (result: body) =
    result = (x: x, y: y, z: z, vx: vx * days_per_year,
              vy: vy * days_per_year, vz: vz * days_per_year,
              mass: mass * solar_mass)
end planet

--- The Sun, Jupiter, Saturn, Uranus and Neptune, at the game's epoch.
solar_system: () -> (bodies: [5]body) =
    bodies = [(x: 0.0, y: 0.0, z: 0.0, vx: 0.0, vy: 0.0, vz: 0.0,
               mass: solar_mass),
              planet(4.84143144246472090e+00, -1.16032004402742839e+00,
                     -1.03622044471123109e-01, 1.66007664274403694e-03,
                     7.69901118419740425e-03, -6.90460016972063023e-05,
                     9.54791938424326609e-04),
              planet(8.34336671824457987e+00, 4.12479856412430479e+00,
                     -4.03523417114321381e-01, -2.76742510726862411e-03,
                     4.99852801234917238e-03, 2.30417297573763929e-05,
                     2.85885980666130812e-04),
              planet(1.28943695621391310e+01, -1.51111514016986312e+01,
                     -2.23307578892655734e-01, 2.96460137564761618e-03,
                     2.37847173959480950e-03, -2.96589568540237556e-05,
                     4.36624404335156298e-05),
              planet(1.53796971148509165e+01, -2.59193146099879641e+01,
                     1.79258772950371181e-01, 2.68067772490389322e-03,
                     1.62824170038242295e-03, -9.51592254519715870e-05,
                     5.15138902046611451e-05)]
end solar_system

--- Give the Sun the momentum that leaves the system's total at zero.
offset_momentum: (inout bodies: [5]body) -> none =
    mut px: f64 = 0.0
    mut py: f64 = 0.0
    mut pz: f64 = 0.0
    for each in bodies do
        px += each.vx * each.mass
        py += each.vy * each.mass
        pz += each.vz * each.mass
    end for
    bodies[0].vx = -px / solar_mass
    bodies[0].vy = -py / solar_mass
    bodies[0].vz = -pz / solar_mass
end offset_momentum

--- The kinetic energy of every body less the potential of every pair.
energy: (bodies: [5]body) -> (total: f64) =
    total = 0.0
    first: usize = 0
    for i in first..<body_count do
        b := bodies[i]
        total += 0.5 * b.mass * (b.vx * b.vx + b.vy * b.vy + b.vz * b.vz)
        for j in i + 1..<body_count do
            c := bodies[j]
            dx := b.x - c.x
            dy := b.y - c.y
            dz := b.z - c.z
            total -= b.mass * c.mass / math.sqrt(dx * dx + dy * dy + dz * dz)
        end for
    end for
end energy

--- Move the system on by `dt`: every pair's pull changes both bodies'
--- velocities, then every body moves at its new velocity.
advance: (inout bodies: [5]body, dt: f64) -> none =
    first: usize = 0
    for i in first..<body_count do
        for j in i + 1..<body_count do
            dx := bodies[i].x - bodies[j].x
            dy := bodies[i].y - bodies[j].y
            dz := bodies[i].z - bodies[j].z
            distance_squared := dx * dx + dy * dy + dz * dz
            magnitude := dt / (distance_squared * math.sqrt(distance_squared))
            pull_on_i := bodies[j].mass * magnitude
            bodies[i].vx -= dx * pull_on_i
            bodies[i].vy -= dy * pull_on_i
            bodies[i].vz -= dz * pull_on_i
            pull_on_j := bodies[i].mass * magnitude
            bodies[j].vx += dx * pull_on_j
            bodies[j].vy += dy * pull_on_j
            bodies[j].vz += dz * pull_on_j
        end for
    end for
    for i in first..<body_count do
        bodies[i].x += dt * bodies[i].vx
        bodies[i].y += dt * bodies[i].vy
        bodies[i].z += dt * bodies[i].vz
    end for
end advance

--- The count of steps named by the first argument.
step_count: (host: blocking.host)
            -> (n: usize) ! mem.not_found | text.invalid_number
                          | text.number_overflow =
    first: usize = 0
    argument := try io.argument(host, first)
    n = try text.parse_usize(text.os_string_bytes(argument))
end step_count

public main: () -> (code: i32) =
    host := blocking.new()
    code = 1
    n := step_count(host) else begin
        io.write(host, io.err(host), "usage: n-body N\n") else none
        return
    end

    mut storage: [64]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none
    mut bodies := solar_system()
    offset_momentum(bodies)
    before := energy(bodies)
    io.format(out, "{:.9}\n", [any(addr before)]) else begin
        return
    end
    first: usize = 0
    for step in first..<n do
        _ = step
        advance(bodies, 0.01)
    end for
    after := energy(bodies)
    io.format(out, "{:.9}\n", [any(addr after)]) else begin
        return
    end
    io.flush(out) else begin
        return
    end
    code = 0
end main
```

`./n-body 1000` prints

```text
-0.169075164
-0.169087605
```

## Benchmarks Game spectral-norm

[spectral-norm](https://benchmarksgame-team.pages.debian.net/benchmarksgame/description/spectralnorm.html)
estimates the largest singular value of an infinite matrix whose entries
are a formula of their row and column, from its first N rows and
columns. Each of ten rounds multiplies a vector by the matrix and then
by its transpose twice, from `u` to `v` and from `v` back to `u`: the
power method, twenty such paired products in all. It prints the norm to
nine places. The
vectors are `core/vec` lists of `f64`, taken from the heap once and
lent to each product as slices. The correctness input is 100 and the
performance input 5,500.

Fixture source: `compiler/tests/fixtures/runtime/benchmark-game-spectral-norm/main.ldn`.

```landin
--  A direct single-threaded implementation of the Benchmarks Game workload,
--  the spectral norm of the infinite matrix A whose entry at row i and
--  column j is 1/((i + j)(i + j + 1)/2 + i + 1), counted from zero, by ten
--  rounds of the power method on its first n rows and columns.  The order
--  n is the program's argument: a hundred for the correctness output and
--  5,500 for the performance run.  It prints the norm to nine places.
import core/io
import core/math
import core/mem
import core/text
import core/vec
import hosted/blocking
import hosted/heap

memory_of: type = heap.heap

--- The matrix's entry at row `i` and column `j`.
entry: (i: usize, j: usize) -> (value: f64) =
    value = 1.0 / f64((i + j) * (i + j + 1) / 2 + i + 1)
end entry

--- Make `into` the product of A and `v`.
times_a: (v: []f64, into: []mut f64) -> none =
    first: usize = 0
    for i in first..<lenof into do
        mut sum: f64 = 0.0
        for j in first..<lenof v do
            sum += entry(i, j) * v[j]
        end for
        into[i] = sum
    end for
end times_a

--- Make `into` the product of A's transpose and `v`.
times_transpose: (v: []f64, into: []mut f64) -> none =
    first: usize = 0
    for i in first..<lenof into do
        mut sum: f64 = 0.0
        for j in first..<lenof v do
            sum += entry(j, i) * v[j]
        end for
        into[i] = sum
    end for
end times_transpose

--- Make `into` the product of A's transpose, A and `v`, through `scratch`.
times_both: (v: []f64, scratch: []mut f64, into: []mut f64) -> none =
    times_a(v, scratch)
    times_transpose(scratch, into)
end times_both

--- A list of `n` items, each `value`.
filled: (memory: memory_of, n: usize, value: f64)
        -> (values: vec.list(f64)) ! mem.out_of_memory =
    values = vec.new(item: f64)
    vec.reserve(values, memory, n) else (problem)
        vec.release(values, memory)
        fail problem
    end
    first: usize = 0
    for i in first..<n do
        _ = i
        try vec.push(values, memory, value)
    end for
end filled

--- The spectral norm of A's first `n` rows and columns.
spectral_norm: (memory: memory_of, n: usize)
               -> (norm: f64) ! mem.out_of_memory =
    mut u := try filled(memory, n, 1.0)
    defer vec.release(u, memory)
    mut v := try filled(memory, n, 0.0)
    defer vec.release(v, memory)
    mut scratch := try filled(memory, n, 0.0)
    defer vec.release(scratch, memory)

    for round in usize(0)..<10 do
        _ = round
        times_both(vec.used(u), vec.used(scratch), vec.used(v))
        times_both(vec.used(v), vec.used(scratch), vec.used(u))
    end for

    us := vec.used(u)
    vs := vec.used(v)
    mut v_b_v: f64 = 0.0
    mut v_v: f64 = 0.0
    first: usize = 0
    for i in first..<n do
        v_b_v += us[i] * vs[i]
        v_v += vs[i] * vs[i]
    end for
    norm = math.sqrt(v_b_v / v_v)
end spectral_norm

--- The order named by the first argument.
order: (host: blocking.host)
       -> (n: usize) ! mem.not_found | text.invalid_number
                     | text.number_overflow =
    first: usize = 0
    argument := try io.argument(host, first)
    n = try text.parse_usize(text.os_string_bytes(argument))
end order

public main: () -> (code: i32) =
    host := blocking.new()
    memory := heap.new()
    code = 1
    n := order(host) else begin
        io.write(host, io.err(host), "usage: spectral-norm N\n") else none
        return
    end

    norm := spectral_norm(memory, n) else begin
        io.write(host, io.err(host), "spectral-norm: out of memory\n") else none
        return
    end
    mut storage: [32]u8 = zeroed
    mut out := io.buffered_over(host, io.out(host), storage)
    defer io.flush(out) else none
    io.format(out, "{:.9}\n", [any(addr norm)]) else begin
        return
    end
    io.flush(out) else begin
        return
    end
    code = 0
end main
```

`./spectral-norm 100` prints

```text
1.274219991
```
