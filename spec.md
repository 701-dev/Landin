# The Landin specification

> **You probably do not want to read this.** It is the normative reference:
> grammar and rules, written to settle questions exactly, not to teach. Nobody
> reads it from the top. To learn Landin, read [the tour](tour.md); to write a
> program, copy one from [the examples](examples.md); if you know C, start
> with [Landin for C programmers](docs/from-c.md); for the library's calls,
> see [the library reference](docs/library.md).
>
> Come here with a number. The tour ends many entries with "Exact rules: spec
> [NNNN]", and a compiler message names the paragraph it enforces; follow that
> number to the one paragraph you need.

This document says what the Landin language is: the language the compiler accepts
today, not one that is intended. `tour.md` explains it by example; where the two
could be read differently, this one decides.

Each of its ten chapters opens with the rules of its subject in brief and
continues in numbered paragraphs, [1740] to [2000], which hold the exact rules and
the grammar's productions. A number in brackets is a citation anchor. It never
moves and is never given to another paragraph, so the numbers do not ascend down
the page. [0010] to [1730] are paragraphs of `tour.md`, cited here beside the rule
each teaches, for its examples. `refine explain 1880` prints a paragraph of either
document. A heading is part of its anchor and is not reworded: "the kernel" in one
is the name the language had while the compiler was being built.

For toolchain details outside these chapters, [1550] to [1675] in
[`tour.md`](tour.md) describe generated frames,
the built-in toolchain modules, assembly blocks, firmware placement and
vectors, hosted startup, panic handlers and fibre stack operations. The
rules here and in `spec-targets.md` decide any disagreement.

Three things are kept beside the rules:

- **Targets.** What a rule leaves to the selected target, C ABI or toolchain is in
  [`spec-targets.md`](spec-targets.md), this document's normative companion. A
  paragraph that continues there says so.
- **Decisions.** A paragraph ends with a `Decisions:` line naming the decisions
  its rules rest on. Each is one file under `docs/decisions/`, with its reasons,
  the alternative and the fixture that pins it, indexed in
  [`docs/decisions.md`](docs/decisions.md); `refine explain D148` prints one.
- **Diagnostics.** A `Diagnostics:` line names the codes the compiler reports for
  what its paragraph refuses; [`docs/diagnostics.md`](docs/diagnostics.md)
  explains each.

## NOTATION

The notation is ordinary: a name in lower case is a rule, a quoted word is itself,
'?' is optional, '*' is none or more, '+' is one or more, '...' between two quoted
bytes is every byte from one to the other, 'any byte' is exactly that, and
parentheses group. 'any Unicode scalar' denotes the shortest-form UTF-8 encoding
of one scalar value, subject to its stated exclusions. Nothing here is a parser
generator's input. The parser is hand written, and this is the agreement it is
written against.

The rules come in two layers. The lexical layer reads bytes. identifier, keyword
and literal each produce one token; space, line_end and comment produce no token
at all and are discarded where they are found; the rest of that layer spells out
part of one of those and produces nothing of its own. Every other rule reads the
tokens that remain, and a quoted word or sign in one of them stands for the single
token spelled that way. A quoted word is not thereby reserved: when [1760]'s
keyword rule omits it, the token is an identifier whose spelling the enclosing
production recognises. Thus 'of', 'lenof', 'offsetof', 'variant', 'caller',
'range', 'arena', 'concept', 'is', 'as', 'option', 'compiler', 'assembler',
'linker', 'c', 'layout', 'packed', 'at', 'u8', 'u16', 'u32', 'u64', 'link',
'symbol', 'align', 'section', 'region', 'keep', 'thread', 'boot_stage', 'vector',
'interrupt', 'naked', 'noreturn', 'distinct', 'out', 'into', 'held' and 'through'
remain identifier tokens everywhere their contextual productions do not meet them.
Control words are reserved in every position, including ordinary name positions
[1760]. The `packed_unsigned` production names contextual representation widths;
it does not expand the ordinary scalar family. The three tool names `compiler`,
`assembler` and `linker` are separately reserved as declaration and import
bindings [1480]; that reservation does not turn their tokens into keywords. A
token is as long as it can be, comments excepted, whose opener decides [1780]:
'inc' followed by 'x' with nothing between them is the one name 'incx', which is
why [1750] says what separates two tokens.

Decisions: D202, D225.

## 1. LEXICAL STRUCTURE

### [1750] A source file is bytes

A source file is bytes, a line ends three ways, and space separates tokens. A span
in a diagnostic names a byte, and every later stage must be able to point at the
same one, so the lexical rules are written over bytes. A line ends at LF, at CR
followed by LF, or at a CR that is not followed by LF, and a file need not end
with one at all. Text inside a literal or a comment may be any UTF-8 [0260];
nothing outside them may be. Space is a space byte, a tab, a line end or a comment
[1780], and any run of them may sit between two tokens. Two tokens whose spellings
would run together into one longer token need at least one, which is the whole of
the rule: 'mut x' is two tokens and 'mutx' is one name. Otherwise space carries no
meaning, and no rule below this layer mentions it. A line end therefore never
terminates a statement: when the token after it can continue the expression or
selection before it, it does. So no construct needs a line end, and every
construct may be written on one line [1060]. One `(` is read by where it stands: a
`(` that begins a line, and whose matching `)` is followed by `:=`, begins
[0990]'s destructuring binding rather than a call of the line above, because a
call is no place and that reading could never derive.

```landin-grammar
space       ::= " " | "\t" | line_end | comment
line_end    ::= "\n" | "\r\n" | "\r"

```

### [1760] Identifiers are lower case, and no identifier is a keyword

Every name in the language has this one shape: types, functions, bindings and
fields alike. Two rules narrow it. A word the keyword rule spells is that keyword
and never a name, so 'if' is not available as a binding; that one is the
tokeniser's. The other is in the rule itself: a name that starts with '_' needs
something after it, so the lone '_' is the discard of [1020] and nothing may be
called it. The reserved words are exactly those the keyword rule below spells. A
word joins the rule when its construct is enabled, and once reserved it is a
keyword in every program, even one that does not use that construct. Type names
are not among them: u32 and bool are predeclared names, and a program may declare
the same spelling [0120]; [1790] says which of the two a type position names.

Control words cannot name bindings, types, functions, parameters, results, fields,
atoms, import bindings or loop and block labels. In particular, `begin = 10` and
`begin: i32 = 10` are invalid; `(begin)` is not an identifier escape. A longer
spelling such as `begin_value` remains an ordinary identifier.

```landin-grammar
identifier  ::= lower (lower | digit | "_")*
              | "_" (lower | digit | "_")+
lower       ::= "a" ... "z"
digit       ::= "0" ... "9"
keyword     ::= "addr" | "alignof" | "and" | "any" | "atom" | "begin"
              | "break" | "continue" | "dec" | "defer" | "do" | "else"
              | "elsif" | "end" | "escaping" | "extern" | "fail" | "false"
              | "fixed" | "for" | "from" | "if" | "import" | "in" | "inc"
              | "inout" | "loop" | "match" | "mut" | "none" | "not" | "or"
              | "ptr" | "public" | "return" | "sink" | "sizeof" | "struct"
              | "then" | "true" | "try" | "type" | "unchecked" | "undo"
              | "uninit" | "when" | "while" | "zeroed"

```

Decisions: D225.

### [1770] The kernel's literals include characters, floats and text

The literals are integers, floats, characters, quoted text, the two booleans, and
contextual `zeroed` and `uninit`. Integer literals are untyped and take the type
of their context [0190], defaulting to i32 with none [0200]. An integer is
decimal, or hexadecimal after `0x`, octal after `0o` or binary after `0b`, and `_`
separates digits [0220]. Each integer digit run starts and ends in a digit of its
base; any internal run of underscores separates digits. A number ends where its
spelling ends: a letter, digit or underscore directly after one belongs to it, so
`1u64` or `1.5f32` is one malformed literal rather than a number and a name.
`uninit` is the restricted initializer of a private inline-array field; it
reserves storage without assigning an item image. It has no stand-alone value
type. `zeroed` has no type of its own: it is the all-bits-zero image [0540] of a
directly supplied initializer, assignment or field-label context. The contexts
that supply one are a fixed array, a scalar, a whole array field or ordinary
struct, a depth-one indexed field place, a labelled struct field or static image,
variant-bearing struct storage or a case payload, and depth-one nested ordinary
storage. It is refused where no construct supplies that context. A quoted literal
[0260] is admitted when its direct context is a read-only `[]u8`; the unescaped
source content is UTF-8 [1750], and the byte escapes [0270] are decoded into that
view. Raw text [0280] takes the same direct byte-slice context, but interprets no
escape and removes a line-leading closing delimiter's indentation. The maximal
opening quote run chooses the delimiter width; only a later run can close it.
Adjacent quotes therefore cannot encode an empty raw literal. Intervening line
endings remain content; empty text uses `""`. A quoted or raw literal also takes a
`utf8`, `utf16` or `cstring` context, and `utf8` is the contextless default. A
scalar escape is encoded as UTF-8 or UTF-16 for those views; a byte escape remains
exclusive to `[]u8`. A float literal is a decimal fraction [0210] with an optional
exponent [0220], or a hexadecimal fraction with a required binary exponent [0230].
f32 and f64 have the type-qualified values `infinity` and `nan` [0240]. A
single-quoted character [0250] is exactly one Unicode scalar value of fixed type
`u32`. A raw scalar is shortest-form UTF-8; the simple escapes [0270] and
`\u{...}` spell scalar values, while byte-only `\xNN` does not.

```landin-grammar
literal     ::= integer | float | character | text | raw
              | "true" | "false" | "zeroed" | "uninit"
character   ::= "'" (character_escape | unicode_scalar) "'"
unicode_scalar ::= any Unicode scalar except apostrophe, backslash or line_end
character_escape ::= "\\" ("n" | "r" | "t" | "e" | "\\" | "\"" | "'"
                  | "u" "{" hex_digit+ "}")
text        ::= "\"" (text_escape | text_byte)* "\""
text_byte   ::= any byte except quote, backslash or line_end
text_escape ::= "\\" ("n" | "r" | "t" | "e" | "\\" | "\"" | "'"
                  | "x" hex_digit hex_digit
                  | "u" "{" hex_digit+ "}")
raw         ::= quote_run raw_content quote_run
quote_run   ::= "\"" "\"" "\"" "\""*
raw_content ::= any byte+
integer     ::= decimal | hex | octal | binary
float       ::= decimal_fraction decimal_exponent?
              | hex_fraction binary_exponent
decimal_fraction ::= decimal_digits "." decimal_digits
decimal_exponent ::= ("e" | "E") ("+" | "-")? decimal_digits
hex_fraction ::= "0x" hex_digits "." hex_digits
binary_exponent ::= ("p" | "P") ("+" | "-")? decimal_digits
decimal_digits ::= digit ((digit | "_")* digit)?
hex_digits  ::= hex_digit ((hex_digit | "_")* hex_digit)?
decimal     ::= digit ((digit | "_")* digit)?
hex         ::= "0x" hex_digit ((hex_digit | "_")* hex_digit)?
octal       ::= "0o" octal_digit ((octal_digit | "_")* octal_digit)?
binary      ::= "0b" binary_digit ((binary_digit | "_")* binary_digit)?
hex_digit   ::= digit | "a" ... "f" | "A" ... "F"
octal_digit ::= "0" ... "7"
binary_digit ::= "0" | "1"

```

Decisions: D27, D28, D29, D30, D39, D40, D41, D42, D43, D49, D57, D58, D59, D62,
D64, D65, D66, D67, D75, D76, D87, D152, D161, D162, D163, D164, D166, D167, D181,
D245.

### [1780] A comment ends a token, and its opener says which kind it is

The three forms are the line comment [0010], the block comment [0020] and the doc
comment [0030]. Their openers share a prefix, and the longest opener decides.
'--(' opens a block comment, '---' a doc comment and '--' a line comment, and the
form so chosen decides where the comment ends rather than the rule that a token is
as long as it can be. A line or doc comment ends at the line end. A block comment
ends at its own ')--', so it may sit between two tokens on one line, and it nests:
a ')--' closing an inner one does not close it, so a region that already contains
a block comment may be commented out. One never closed runs to the end of the file
and is reported there. A comment is space [1750], so it may appear wherever a
space may.

```landin-grammar
comment       ::= block_comment | doc_comment | line_comment
block_comment ::= "--(" block_item* ")--"
block_item    ::= block_comment
                | any byte that begins neither "--(" nor ")--"
doc_comment   ::= "---" (any byte except line_end)*
line_comment  ::= "--" (any byte except line_end)*

```

## 2. GRAMMAR

The productions are written under the paragraphs whose rules they serve, in every
chapter; together they are one grammar, and `program` [1740] is its start. [1830]
says what happens to a form the grammar omits.

### [1740] A source file is an import prelude and declarations in any order

A source file is a possibly empty import prelude followed by declarations in any
order. All reached source files together are the program. Declaration order does
not affect name lookup inside a module [0130]: names are collected as a set, and a
name may be used above the line that introduces it. Active `linker.library`
directives retain canonical source/declaration order for archive resolution
[1590]. 'public' exports a declaration to other modules [0090]. It rides on a
declaration and not on a statement, so what a module exports is decided where the
module is written, never inside a body.

```landin-grammar
program     ::= import_declaration* declaration*
import_declaration ::= "import" import_path ("as" identifier)?
import_path ::= identifier ("/" identifier)*
declaration ::= "public"? (atom_declaration | binding | function
                            | external_function | machine_function | linked_binding
                            | type_declaration
                            | concept_declaration)
                | conformance_declaration
                | fixed_conditional
                | option_declaration
                | tool_directive
option_declaration ::= "option" identifier ":" type "=" expression
tool_directive ::= tool_namespace "." identifier
                   "(" (expression ("," expression)*)? ")"
tool_namespace ::= "compiler" | "assembler" | "linker"
fixed_conditional ::= "fixed" "if" expression "then" declaration*
                      ("elsif" expression "then" declaration*)*
                      ("else" declaration*)? "end" "if"
atom_declaration ::= identifier ":" "atom"
identifiers ::= identifier ("," identifier)*

```

Decisions: D202.

### [1830] What is not enabled is refused, and named

A construct `tour.md` describes and this grammar omits is refused: meeting one is
a diagnostic that names the construct's paragraph and says what the refused form
is, so a program written against the whole tour fails with a list rather than with
a parse error. The diagnostic's note says one of three things, and never names the
work that decided it.

- A source-form boundary is a disallowed shape within an implemented construct,
  and the note says it is a recorded boundary; it must not claim that the complete
  construct remains unimplemented. For example, indexing requires a named place,
  inline structs require a named type declaration, and a labelled construction
  starts with a labelled field. The constrained compositions and the shapes that
  the decisions listed below leave outside their constructs are of this kind.
- A withdrawn form is one the language no longer has, and the note says it is
  withdrawn and names what replaces it. The lexical `arena` block and the builtin
  `arena` type are withdrawn [0820], and both notes name the ordinary allocator
  replacement. `arena` is not a keyword: a declared type, parameter, local, call
  or label with that spelling remains ordinary. Only the statement shape `arena
  name do` and an otherwise-unresolved builtin type spelling receive the migration
  diagnostic. No compiler rule recognizes the module `core/mem`. `volatile ptr` is
  withdrawn as well, and its note names the explicit operations that replace it
  [0850].
- A transferred form is one a successor roadmap owns, and the note names the
  successor. u128, i128 [0150] and f16 [0170] name their transfer to Language
  evolution.

An import alias, `import a/b as c` [1430], binds the alias and not the path's
final segment; [1840] gives its scope. A selected import, `import a/b (c, d)`, is
refused, naming the whole import [1440].

Decisions: D201, D212, D233, D236, D237, D238, D241, D246, D1658.

## 3. NAMES AND SCOPES

A declaration introduces one name into one scope: left of `:` is the name, and
right of it what fills it, a type or, with `=`, a value [0110]. A name is private
to its module unless its declaration says `public` [0090].

### [1840] The kernel's scopes, outermost first

A module's names are visible whatever their order [0130], and an inner scope may
hide an outer name [0140]. These are the scopes, outermost first:

| scope | what it holds |
| --- | --- |
| program | every module reachable from the entry directory after [1420]'s ordered-root selection. This is the outer identity and the one whole-program conformance register; it is not a source namespace. |
| configuration | the global options [1530] and the implicit tool namespaces `compiler`, `assembler` and `linker` [1560], used by the closed configuration fold before ordinary resolution. It has no runtime declarations or storage. |
| module | every direct `.ldn` file in one directory [1410], a `*_test.ldn` file only under `refine test` (Tests, below). Its named declarations are shared by those files regardless of order, module-internal by default and public only when written so. Active `linker.library` directives retain source order [1590]. |
| file imports | the final segment of a plain import or the written alias in this file's prelude [1420]-[1450]. A namespace binding is not a declaration or value. This scope encloses the module scope for lookups performed from that file. |
| type declaration | the complete ordered formal list of a parameterized type [1350]. The scope encloses the declaring file's imports and is visible in every fixed formal's declared type, direct concept constraint and in the alias or struct body, regardless of formal order. It closes with that declaration: its names do not enter the module or another type declaration. A type declaration without formals opens no scope. |
| concept declaration | the complete ordered type-formal list of a concept [1230]. It encloses the declaring file's imports and is visible in every direct constraint, parent name and entry signature. Entry parameter and result labels describe signature positions and declare nothing in this scope. |
| conformance declaration | the optional complete type/fixed binder of a conformance [1250]. It encloses the declaring file's imports and is visible in every binder constraint, the target type, every labelled input or function RHS and the routine a `through` names. The conformance itself declares no module name. |
| signature | a declared routine's type/fixed formals, runtime parameters and named returns [1800]. Every binder is collected before any signature type or direct concept constraint is resolved, so its source order has no visibility meaning. Named returns are places the body assigns [0930]; all three binder kinds share one namespace, but type/fixed formals are compile-time-only and have no storage. A declared function's signature encloses its file-import scope. A written function type opens no scope and its labels declare nothing. |
| body | what a function runs; one for each arm of an `if` and its `else`; one for each loop body; one for each `match` arm; one for every bare `begin` block; and one for a call-site recovery [1810] [1030]. A statement run plus its optional final expression is a block and a block is what scopes [1090], so a name declared in one is not visible in a sibling or after the block closes. An initialized condition binding [1070] shares the scope of the one `if`, `elsif`, or `while` body it guards; its initializer is resolved in the enclosing scope, and it is absent from later conditions, sibling arms, `else`, and following statements. Match payload bindings and a recovery error name live only in their block. |

A function body's direct final expression [1800] opens no additional scope,
because an expression declares nothing. Order matters in a body; module
declaration order does not affect lookup. A module is a set of named declarations,
so a module name may be used above the line that introduces it [0130]; a block is
a sequence, so a local is visible to the statements and final expression after it.
Both its written type and initializer resolve before its name exists [0110],
including names inside pointer, slice, array and applied-type syntax. Lookup
proceeds through body and signature scopes, then this source file's imports, then
its module. An import may therefore shadow a same-named module declaration for
qualified lookup, and a parameter or local may shadow the import. A namespace
import leaves an unqualified same-named module value visible; a selected
declaration shadows the module declaration for ordinary unqualified lookup too.
Imports do not enter sibling files and are not re-exported. Lookup ends at the
module: the predeclared type names [1790] are not a further scope but what a type
position names when lookup finds no declaration.

Decisions: D135, D142, D185, D202, D218, D1260, D1363.

### [1850] One scope gives one name to one thing

Two declarations of one name in one scope are refused, and the report names both
places. An inner scope may shadow an outer name [0140], and nothing is reported
for it. The compiler's one observation about a name is a warning at a declaration
that takes a predeclared type's name: those types are in no scope, so such a
declaration hides none of the program's names, only the language's own type from
every type position it reaches [1790]. The file-import scope follows the same
rule: two imports with one final segment, including a repeated identical import,
are refused and both import sites are reported.

Decisions: D1342.

### [1860] A name that names nothing is refused

There is no implicit declaration: a name that is not in scope is a misspelling and
not a new binding or type variable [1250] [1290]. It is refused, and the report
names the use. An imported namespace whose selected member exists but is not
public is a different error: the use is refused as inaccessible and the private
declaration is related evidence. A namespace used without selecting a member names
no runtime or type value and is likewise refused.

### [2000] What a doc comment is about

A doc comment [0030] is about the declaration that follows it. Its one meaning to
a program is its summary, which `compiler.summary` gives below: a program that
never asks for one means the same with every doc comment removed. The doc comment
of a declaration is the run of doc comment lines directly above the line it begins
on, read top to bottom. Each line of the run holds nothing but blanks and one doc
comment, and the run ends at the first line above it that holds anything else, a
blank line among them, so a line comment or an empty line between a doc comment
and a declaration keeps the doc comment for nothing. A doc comment on the same
line as code, or below a declaration, is about nothing. A doc comment's text is
what follows its `---`, without one blank after it if there is one.

```landin
--- The larger of two counts.
--- Equal counts give the first.
larger: (a: u32, b: u32) -> (c: u32) =
    c = if a < b then b else a end if
end larger

--- About nothing: a blank line follows it.

total: u32 = 0
```

`compiler.name(x)` and `compiler.summary(x)` give text about one declaration as a
`utf8` view of read-only data with no origin, so it may be returned and kept
anywhere. `compiler.name` gives the declaration's spelled name. A declaration of a
module is spelled as the module asking writes it: the name its import binds, an
`as` alias included, a dot and the name, as `mem.not_found`, or the bare name
where the asking module reaches it unqualified; a local, a parameter, a named
return and a field are their own names, and an imported module is the path its
import writes, as `core/text`. `compiler.summary` gives the first paragraph of the
declaration's doc comment, its lines before the first empty one with each run of
blanks and line breaks made one space and none at either end, so rewrapping the
comment does not change it; with no doc comment, or none before an empty line, it
gives the name. A module has no doc comment, so its summary is its name.

The operand's type decides what it answers for. An operand of an atom type answers
for the atom it holds, whatever expression it is: written by name the answer is a
constant, and otherwise the operand is evaluated once and its atom found among the
atoms its type admits. Any other operand names a declaration, a routine, a type, a
concept, a type parameter, a binding, a parameter, a named return, a field
selected through a value or an imported module, or is a predeclared scalar type,
which gives its own spelling; it is not evaluated, and the answer is a constant. A
whole struct or array is named, not copied. An operand that names nothing, a
literal, arithmetic, an element or a call whose result is no atom, is refused.
Each call takes exactly one operand and cannot fail, so an `else` or a `try` on it
is refused. Only the texts some reached call can give are emitted; a module value
cannot hold one, since it is a call [1940].

```landin
--- Nothing is left to read.
---
--- A second paragraph is not the summary.
exhausted: atom
stopped: atom

reason: (problem: exhausted | stopped) -> (words: utf8) =
    words = compiler.summary(problem)
end reason
```

`reason(exhausted)` is `Nothing is left to read.` and `reason(stopped)` is
`stopped`.

Decisions: D296, D4218, D4219, D4220, D4221. Diagnostics: L0327, L0329, L0699.

## 4. TYPES AND LAYOUT

Nothing converts implicitly except a writable reference used as a read-only one
[0310] [0440] and an `any C` used as the `any` of a concept C builds on [1370].
Widening an atom into a union that holds it [1870] and a literal taking its type
from its context [1880] change no value's type and are not conversions. [1790] and
[1795] give the forms of a type, [1870] what each holds and [1880] how a literal
takes its type. The composite types follow these rules.

**Atoms and arrays.** An atom is a declared name that is its own value and its own
type; atoms compare with `==` and `<>` only and convert to no integer [0630].
`[n]t` is `n` elements stored inline; the length is part of the type, and
assignment copies the array [0520]. A zero length is a type, but no array literal
is empty. An inferred literal takes its element type from its first element
[0530]. `[n of v]`, `[of v]` and `[e1, ..., ek, of v]` repeat one value, evaluated
once, the last two taking their length from the destination's written type [0560].
A literal assigned to an existing array evaluates its elements in written order,
each reading the array as it was, and the array changes only once the whole value
is formed.

**Slices and text.** `[]t` is a base and a length and copies nothing [0570]; `[]`
has length zero and, as its base, the lowest positive address aligned for its
element type, never null [0580]. `utf8`, `utf16` and `cstring` are distinct from
one another and from their backing types [0600]. Their conversions are explicit
and are exactly these: read-only `[]u8` to `utf8` and read-only `[]u16` to
`utf16`, which validate and trap on an invalid encoding; `utf8` to read-only
`[]u8` and `utf16` to read-only `[]u16`, which change nothing; and `cstring` to
read-only `[]u8` or to `utf8`, which scan to the first NUL, the second validating.
Indexing a `utf8` gives a Unicode scalar as a `u32` value, not a place: a `usize`
index counts scalars from the start, and a `core/text.position` is a byte offset
[0610].

**Structs.** A struct is nominal, and an alias keeps the identity it names [0670].
Fields keep their declared order, with natural alignment and padding. `layout(c)`
selects the target's C record rules, `layout(c, packed)` C's byte-packed record
and `layout(packed)` a register image of bits [0750] [0730]. In a variant part
[0680], selecting a bare case writes only its tag, and selecting a case with
fields zeroes that case's fields and then writes those given; the bytes of
inactive cases and of padding are unspecified afterwards [0690]. A struct
literal's trailing `of v` fills every field the literal did not name: a fill other
than `zeroed` needs an omitted field and one exact type for all of them, and is
evaluated once, after the named values [0720].

**Zero images.** A type has a zero image when all-zero bits are one of its values
[0540]: the scalars do, an array, struct or distinct type does exactly when its
parts do, a packed struct [0730] always, and atoms, pointers, slices, `any` and
function values do not. The compiler-owned concept `zeroable` names the property,
and no program declares a conformance to it [0550]. The word `zeroed` is refused
for a named value set and for a distinct type written alone. A packed struct is a
raw image, so `zeroed` is allowed for it even where an encoded field's zero
pattern has no name: reading that field then traps, and copying the image keeps
its bits.

### [1790] A binding names one thing, and says how much it may change

A binding gives a name, a type and a value, in that order, and is immutable
[0040]. `:=` leaves the type out and takes it from the value [0050], and `mut`
makes a binding that may be assigned again [0060]. A binding with no value must be
assigned before it is read [0080]. A binding, a field and an atom declaration name
one thing each; the shared form, several names of one type, is left to parameter,
named-return and payload lists [0100]. The types are the thirteen scalar names,
atom sets, fixed arrays, pointers, slices, `any C` [1370], function types with
their complete declared error sets, and what [1795] declares from them: aliases,
named ordinary structs and named variant-bearing structs [0680]. `mut` in a
pointer or slice type records permission to write the pointee or viewed elements
[0430] [0570]; it is independent of a binding's `mut` [0070]. Runtime leaves are
scalar, atom set, reference, function, fixed array or the erased pair of an `any
C`; ordinary and variant-bearing structs compose those leaves recursively. A
pointer is one target pointer-width carrier and a slice is its non-null base plus
a `usize` length. Neither has an all-zero value [0540]. A function type is written
with [1800]'s signature syntax. Its parameter and return names describe positions
and declare nothing; only a function declaration opens [1840]'s signature scope. A
type position holds a name either way. The language predeclares the thirteen
scalar names and the three text-view names; the grammar spells these out because a
program need not declare them itself. They are in no scope of [1840] and [1760]
does not reserve them, so a program may declare the same spelling. A type position
that spells one is looked up lexically like any name, and the nearest visible
declaration of that spelling is what the position names, whatever it declares: a
type declaration or a type formal gives the position its type, and a function,
binding, parameter or any other declaration is no type, so the position is refused
as any name that is not a type is. The lookup does not continue outward past it,
as [0140] has an inner name hide an outer one. Only when nothing visible declares
the spelling does the position name the predeclared type. A call or value use of
the spelling resolves the same way: a visible function named `u8` is what `u8(v)`
calls, and `u8(v)` converts to the predeclared `u8` [0700] only when nothing
visible declares `u8`. A function named `u8` therefore cannot write `u8` in its
own signature, and no type position its name reaches can; a module that wants both
gives the function another name. An array [0520] is a type position too, and its
length is part of it. The bound expression is folded from integer literals, fixed
formals, unary `-`, the target-independent binary arithmetic `+`, `-`, `*`, `/`
and `%`, immutable module integers, compiler facts, and `sizeof` and `alignof` of
a scalar type, each at the selected target's value. A type application's fixed
actual folds the same expressions with the same refusals, so
`buf(compiler.word_size)` is a type as `[compiler.word_size]u8` is; an argument
written as a lone name is read as a type reference, and checking takes it as the
fixed formal or module integer it names when that is what it names. The element is
a type like any other. A parameterized alias or nominal struct is a type position
through its fully applied positional application. An alias application is
substituted during checking; a struct application is identified by its template
and normalized actual tuple, and its substituted field shape is then checked.

A binding, a parameter, a named return and a field declare a type, and there an
atom union [0640] may be written in place: `mode: read | write`. It is the same
structural set a type declaration of that union names, so the two are one type and
either may be written where the other is. It includes the pointer union [0480],
`absent | ptr node`, and since `ptr` binds tighter than `|`, `ptr a | b` is that
union of `ptr a` and `b`. A function type's parameters and returns are declared
too. Everywhere else a type is written, as an array's or a slice's element, as a
type argument, a `distinct` base or a conformance's target, a union needs that
declaration's name, and the one refusal says so. `sizeof`, `alignof` and a
labelled argument read `a | b` as [1820]'s alternation, and a union there is
refused the same way.

```landin-grammar
binding       ::= "mut"? identifier ":" declared_type ("=" expression)?
                | "mut"? identifier ":=" expression
declared_type ::= type | atom_union
type          ::= function_type | array_type | pointer_type | slice_type
                | any_type | type_application | scalar_name | packed_unsigned | text_name
                | declaration_reference
function_type ::= signature | c_convention c_signature
                  | machine_convention c_signature
array_type    ::= "[" expression "]" type
pointer_type  ::= "ptr" "mut"? type
slice_type    ::= "[" "]" "mut"? type
any_type      ::= "any" concept_reference
type_application ::= declaration_reference "(" type_argument
                     ("," type_argument)* ")"
type_argument ::= type | expression
scalar_name   ::= "u8" | "u16" | "u32" | "u64"
                | "i8" | "i16" | "i32" | "i64"
                | "usize" | "isize" | "f32" | "f64" | "bool"
text_name     ::= "utf8" | "utf16" | "cstring"

```

Decisions: D74, D135, D136, D137, D145, D147, D189, D216, D438, D1260, D1321,
D1340, D1656, D1663. Diagnostics: L0338.

### [1795] Type aliases and declared identities

A type is declared like any other name, with `type` as its type [0120]. A type
declaration without a body or `distinct` gives an existing type another name, and
the two are one type everywhere. `distinct` makes a new type with its base's
representation that is not the type it was written from [0650]. A struct body
[0670] has no existing type to alias and introduces the nominal type [0710]. It is
written `struct`, a field a line, and `end`: a parenthesised field list is a
parameter, result or payload list, never a type declaration, so `(` after `type =`
begins a function type and nothing has to look past its `)` to tell the two apart.
Without formals its identity is this declaration's empty-actual instance. With
formals, each fully applied normalized actual tuple is a distinct instance of this
declaration; an alias of either keeps that same identity. Every alias chain has to
reach a scalar type, atom set, fixed array, function type or struct body. A chain
that comes back to an alias in the chain reaches no type and is refused at that
declaration. A declared type name is an ordinary declared name, so one declaration
per name per scope [1850] and a name that names nothing is refused [1860] both
hold for it unchanged. A predeclared name is in no scope, so declaring its
spelling duplicates nothing; [1790] says which meaning a type position takes.
There is no range subtype: `T range a .. b` after a type declaration's base type
is refused, naming a `distinct` type over the base and a function that checks the
range [0660]. `range` stays a word [1760] does not reserve.

```landin-grammar
type_declaration ::= identifier ":" "type"
                     ("=" (encoded_union | atom_union | distinct_body | type | struct_body)
                     | type_formals "=" (encoded_union | atom_union | distinct_body | type | struct_body))
distinct_body   ::= "distinct" type
concept_declaration ::= identifier ":" "type" "=" concept_body
concept_body    ::= "concept" type_formals
                    ("is" concept_reference
                     ("," concept_reference)*)?
                    concept_entry* "end" identifier?
concept_entry   ::= identifier ":" signature
conformance_declaration ::= type_formals? conformance_target "is"
                            concept_reference
                            (conformance_entries conformance_field?
                            | conformance_field)
conformance_entries ::= "(" conformance_argument
                        ("," conformance_argument)* ")"
                      | "(" ")"
conformance_field ::= "through" identifier
conformance_target ::= array_type | pointer_type | slice_type | any_type
                     | type_application | declaration_reference
conformance_argument ::= identifier ":" argument_rhs
concept_reference ::= declaration_reference
declaration_reference ::= identifier | qualified_reference
qualified_reference ::= identifier ("." identifier)+
type_formals    ::= "(" type_formal ("," type_formal)* ")"
type_formal     ::= identifier ":" "type" constraint?
                  | "fixed" identifier ":" type
constraint      ::= "is" concept_reference
atom_union      ::= union_member "|" union_member ("|" union_member)*
union_member    ::= declaration_reference | type_application | pointer_type
encoded_union    ::= packed_unsigned? "(" encoded_member
                     ("|" encoded_member)* ")"
encoded_member   ::= declaration_reference "=" exclusion
packed_unsigned  ::= "u1" | "u2" | "u3" | "u4" | "u5" | "u6" | "u7" | "u8"
                   | "u9" | "u10" | "u11" | "u12" | "u13" | "u14" | "u15" | "u16"
                   | "u17" | "u18" | "u19" | "u20" | "u21" | "u22" | "u23" | "u24"
                   | "u25" | "u26" | "u27" | "u28" | "u29" | "u30" | "u31" | "u32"
                   | "u33" | "u34" | "u35" | "u36" | "u37" | "u38" | "u39" | "u40"
                   | "u41" | "u42" | "u43" | "u44" | "u45" | "u46" | "u47" | "u48"
                   | "u49" | "u50" | "u51" | "u52" | "u53" | "u54" | "u55" | "u56"
                   | "u57" | "u58" | "u59" | "u60" | "u61" | "u62" | "u63" | "u64"
struct_body      ::= ("layout" "(" ("c" ("," "packed")?
                     | "packed" ("," ("u8" | "u16" | "u32" | "u64"))?) ")")?
                     "struct" member+ "end" identifier?
member           ::= field | variant_part
field            ::= identifier ":" declared_type
                     ("at" expression (".." expression)?)?
variant_part     ::= identifier ":" "variant" variant_case
                   ("|" variant_case)* "end" identifier
variant_case     ::= identifier (":" "(" payload_field
                     ("," payload_field)* ")")?
payload_field    ::= identifiers ":" declared_type

```

Decisions: D15, D137, D1657, D1661. Diagnostics: L0696.

### [1870] The kernel's types, and what each of them holds

An integer type's name gives its width [0150], `usize` and `isize` have the
target's pointer width [0160], and `bool` has two values [0180]. Each type holds:

| type | what it holds |
| --- | --- |
| `u8` `u16` `u32` `u64` | every unsigned value of that many bits |
| `i8` `i16` `i32` `i64` | every signed one, two's complement |
| `usize` `isize` | the same pair, at the target's pointer width [0160] |
| `f32` `f64` | IEEE 754 binary32 and binary64 values, including signed zero, infinities and NaNs [0170] [0240] |
| `bool` | false and true [0180] |
| `ptr T`, `ptr mut T` | one non-null target address, with tracked origin unless constructed from an integer [0430] [0470] |
| `[]T`, `[]mut T` | one non-null aligned base and a `usize` length [0570] [0580] |
| `utf8` | a distinct immutable `[]u8` view of validated shortest-form UTF-8; its length counts bytes [0600] |
| `utf16` | a distinct immutable `[]u16` view of valid UTF-16; its length counts code units [0600] |
| `cstring` | a distinct immutable `ptr u8` view of NUL-terminated bytes with no length; a literal's bytes are validated UTF-8, a foreign boundary's promise only accessible backing through the first NUL [0600] |
| an atom union | exactly the declaration identities in its flattened set [0630] [0640] |

Each of the thirteen scalar names is its own type. `usize` is not `u64` on a
target whose pointer is eight bytes wide, and `sizeof usize == 8` [1510] asks what
a target does without making two names one type. f32 and f64 are neither integers
nor one another. u128 and i128 [0150] and f16 [0170] are not in this version: they
are transferred to the Language evolution successor, and the three spellings are
refused by name [1830]. The packed widths are enabled only in packed-field
positions [0730]. They are representations within an image, not new ordinary
scalar or ABI types: reading such a field gives the smallest enabled unsigned
scalar that holds its width, so a `u1` field reads as a `u8` of 0 or 1 and is not
a `bool`. An atom declaration introduces one value and its singleton type. An atom
union is structural: aliases are flattened, order and repeated members do not
change identity, and assignment or argument passing may widen a singleton or
smaller set into a set that contains it. No integer is an atom and no zero or
default atom exists. With one atom, `atom | ptr T` uses zero for the atom and
every nonzero pattern for the pointer, occupying one target pointer carrier
[0480]. A pointer union holds exactly one atom: a union that flattens to two or
more atoms beside a pointer, written in place, through an alias or by applying a
parameterized alias, is refused. [1795]'s `union_member` admits one written
pointer type beside the atom name, and a second pointer member is refused.

The union is not a pointer. `.val`, `addr` of a `.val` reached through one, an
integer conversion of one, `any` construction from one, a comparison with another
union or a pointer, and an argument or result position wanting `ptr T` are each
refused, because each would read an atom case as an address; `ptr(n)` cannot
produce one for the same reason, and `zeroed` does not name an atom case because
no zero or default atom exists. A plain `ptr T` widens into a union whose pointer
member it relaxes to, and its atom's singleton widens into it, in the direction
this paragraph already gives atom sets; neither direction reverses. A union may be
compared for equality with its atom, on either side: `u == a` and `u <> a` test
the atom case without exposing an address. `match` [1210] is the way to recover
the pointer: its cases are the union's atom name and the reserved word `ptr` with
an optional read-only binding of the plain pointer type, an `inout` binding on
that arm is refused [1220], and a case named twice, or named by neither an arm nor
`_`, is refused exactly as for an atom set. The bound pointer carries the
subject's own origin [0770] [0780], and an atom case carries none, so a union
built from a frame address still refuses an escaping use of the bound pointer. An
origin names a kind of storage, not a lifetime: "allocated" says a reference came
from an allocator, and nothing about whether that allocator has since released or
reset it [0770] [0860]. Two arenas are one origin, and a pointer stored in a field
and read back carries the field's origin. The checks here are the local ones
[0770] promises, and freeing storage under a live reference remains outside them.
Fixed arrays hold their declaration-order elements [0520], and ordinary or
variant-bearing structs hold the fields their nominal declaration gives them
[0710] [0750]. A function type holds a target code address with the complete
parameter and result signature [0870] [1000]. The signature, not the address,
decides which values may be stored together and how a call is checked.

Decisions: D162, D189, D228, D237, D429, D1659. Diagnostics: L0311, L0312, L0333,
L0335, L0338, L0696.

### [1880] Where a literal's type comes from, and what a context is

An integer literal is untyped: it takes the type of its context and is checked
against that type there [0190], and with no context it is i32 [0200]. These
positions give a literal a type:

- a binding's declared type [1790]
- the type of the place an assignment writes [1810]
- the type of the parameter an argument fills [1800], in a generic routine too
  when that type names no formal the call deduces
- the named return's type, or the complete anonymous result aggregate for a
  multiple-return expression body [0880] [0990]
- the result expected from an `if`, `match`, bare `begin`, or call-site `else`
  expression; that same complete context reaches every fallthrough answer

- the element type of a contextual array literal or repetition
- the field type of a contextual labelled struct literal
- the complete pointer type of `ptr(integer)` and the complete slice type of `[]`;
  the address integer itself takes `usize`
- the other operand's type, for a binary operator
- the other endpoint's integer type, for a range traversal
- a unary operator's own context, handed on [1820]
- a branch's or while loop's condition and an exit's 'when', all of which want a
  bool [1050] [1070] [1140] [0970] and so give an integer literal a context it
  cannot take

A call with two or more results has [0990]'s anonymous structural aggregate: its
declaration-order field names and complete field types are its value shape. That
shape supplies an inferred whole binding and every arm of a control value.

And two give none: the inferred form [0050] and a discard [1020], where an integer is
i32 [0200] and a float is f32 [0210]. A character literal [0250] is different: it
already has type `u32`, so a surrounding context must agree and an inferred binding
keeps `u32`. For a text literal [0260], those same direct positions may instead supply
a complete text view: a quoted or raw literal is a `[]u8`, a `utf8`, a `utf16` or a
`cstring`, and with no supplied context either literal defaults to `utf8`. These
identities remain distinct in a generic actual and in every reference-bearing
signature or aggregate field. For a float literal [0210], the same positions supply
f32 or f64. There is no implicit conversion from an integer literal or integer value;
with no context the float defaults to f32. The decimal spelling rounds once to the
contextual IEEE format. A finite spelling that would round to infinity is refused
rather than silently becoming the named special value [0240]. The named values
`f32.infinity`, `f64.infinity`, `f32.nan` and `f64.nan` have the type written before
the dot rather than taking one from context. Each width has one canonical quiet NaN
pattern; unary minus changes only its sign bit, as it does for infinity. With no
surrounding context, the first written answer of a control expression supplies its
scalar type, fixed-array element and extent, or nominal aggregate body; every other
answer must have that same complete shape. An untyped numeric first answer of an `if`
takes its width from a typed answer of the same class in a later arm, so `if c then 0
else j end if` is a `usize` when `j` is; with only untyped answers the literal default
holds. An edge that returns without an answer is not a second answer and does not
participate in inference. A context reaches inward through [1820]'s arithmetic,
bitwise, shift and unary levels and stops at a comparison and at the logical words.
What those give back is a bool [1890] and a bool says nothing about what was compared,
so 'r: bool = 1 | 2 == 3' compares two i32 by [0200] and not two bools. Reference
agreement includes the complete referred type and shallow permission. There is one
relaxation [0440]: `ptr mut T` satisfies `ptr T`, and `[]mut T` satisfies `[]T`;
neither direction changes bits, and the reverse is refused. It relaxes a value that
flows in: an `inout` place of reference type also flows back out, so it agrees
exactly. Function signature agreement also includes parameter conventions, `escaping`,
and each result's ordered `from` positions. [1975] additionally includes C versus
Landin convention and variadicness recursively, including function-valued fields and
nested signature parts. A literal whose value the type does not hold is refused
[0190], and the report names the literal. A unary minus over a literal is part of the
value that check reads, which is what makes 'i8 = -128' the smallest i8 rather than
128 refused and then negated. Nothing else is folded: 'u8 = 200 + 100' is two literals
a u8 holds and a sum it does not, which traps [0300] rather than being refused here.
This literal-range rule does not suppress [1975]'s separate refusal of a known null
pointer construction, whose closed expression is folded before testing its
target-width value.

Decisions: D161, D162, D164, D167, D181, D219, D243, D419, D6303. Diagnostics: L0300.

## 5. EXPRESSIONS AND OPERATORS

Evaluation order is fixed [0410]: operands and call arguments left to right; a
struct literal's fields in the order written, whatever the layout; `and` and `or`
left to right, stopping once the answer is known; and for an assignment the
destination first, then the value. Integer division truncates toward zero and the
remainder takes the dividend's sign [0290]. Integer overflow traps, and `+%`, `-%`
and `*%` wrap instead [0300]. A range, `a..b` including `b` or `a..<b` stopping
before it, is written in a `for` header or a slice selection and is not a value
[0360].

### [1820] Precedence, tightest first, and comparison does not chain

The operators are the arithmetic `+ - * / %` [0290], the wrapping forms `+% -% *%`
[0300], the bitwise set `& ^ | ~` [0330], the shifts `<< >>` [0320], the
comparisons [0350] and the logical words `and`, `or` and `not` [0340]. The grammar
below lists the levels tightest first, from the unary operators to `or`, so the
bitwise operators bind tighter than the comparisons and those tighter than the
logical words. Every binary level is left associative. Comparison takes at most
one operator, so 'a < b < c' is not a sentence of this grammar. A selection is the
ordinary member-selection syntax [0420]. The grammar retains every selected name
without deciding whether it denotes a struct field or the `val` pointee of a
pointer [0430]; that classification belongs to checking. It binds tighter than
every operator because it is part of naming a thing rather than an operation on
one, and it is left to right, so 'a.b.c' selects from what 'a.b' named. Module
resolution uses that same retained selection for a qualified declaration
reference. When its first name is this file's imported namespace, the first
selected name is public module lookup and the namespace produces no runtime value.
Otherwise the selection is the ordinary runtime form above. Later selections from
a module binding are ordinary fields of the selected value. An index or slice
selection [0570] binds the same way and for the same reason, and takes what a
selection named: `a[i]`, `a.b[i]` and `a[lower..<upper]` are all written there.
The two range spellings are retained separately so inclusive and half-open upper
bounds are checked before an address is formed. Outside [1810]'s match subject,
neither form derives from a call. Bind its result before selecting or indexing. A `[`
that begins a line after a call or a parenthesis therefore cannot continue it, and
begins what follows. A call may consume that complete selection as its callee,
which is how a function-valued field is called; the same restriction applies to its result. A conversion's callee is a name or a written type [0310]. A
written conversion remains one primary, so its result has that same restriction on
selection, indexing and another call. Named conversions still use the ordinary
call production. A written conversion's type is [1790]'s type syntax, with its
final argument list supplying exactly one value rather than type arguments. Range
selection also applies to the exact `utf8` and `utf16` identities [0600]. Both
bounds are exact `usize` code-unit offsets. They must name scalar boundaries; the
half-open upper bound may equal the code-unit length, while the inclusive upper
bound names and includes a complete scalar. The result retains the source's
immutable text identity and origin. `cstring` has no corresponding operation.
Source, lower and upper are evaluated once in that order, and an invalid ordinary
bound or encoded boundary traps. An ordinary-struct literal is a nonempty run of
labelled field values [0710], optionally followed by the contextual fill `of`
[0720], in the contexts the decisions listed below admit it. A construction [0700]
and a direct named call [0980] have one `labeled_application` syntax: the parser
retains each argument's label and neutral RHS, and resolution classifies the
callee before selecting type or expression projections. A construction may then
use the optional trailing fill; the all-fill spelling remains refused by name. A
call-site `else` followed by a parenthesised name or `_`, and not by `:=`, or by
`none`, opens that call's recovery wherever it stands, an `if` arm included. Any
other call-site `else` binds to the call except where that same token can close an
enclosing `then` or `elsif` arm: there it divides the `if`, which is the one
reading `if c then a() else b() end if` can have, and parentheses around the
recovered call, `(f() else 0)`, recover it in the arm. A refusal that meets either
reading names this rule and that route. A bare `else begin` after a call in the
middle of an arm's line, whose arm goes on past the block's `end`, is refused
there and read as the call's recovery. An `if`, exhaustive `match` or bare `begin`
block is also a primary; a loop is not. Their conditions or subject run first,
then exactly the selected block runs in source order. In a value context the final
expression of every edge that can fall through supplies the answer; an edge that
returns supplies none. [1910] gives the complete edge rule and [1880] the type
rule. `lenof` [0370] measures the primary a name begins: the name, a field or
element path through it, a slice of one, or a call's result, recovered or not. A
fixed array's length is its type's, so a name or path that names one is not
evaluated, as a measured literal's elements are not, and an index inside that path
is not evaluated either; a slice is evaluated once and its length read; a call is
evaluated whatever its result's shape, because what it does is not known from its
type. The word stays contextual: `lenof(x)` calls a routine named `lenof`, and
`lenof[i]` indexes a binding of that name. `offsetof t.field` measures where a
field of the struct type `t` begins, through nested structs, as a `usize`; it too
is contextual, and only a name followed by a dotted name makes it a measurement.
Evaluation order is left to right and fixed [0410], so the table decides what
binds, never what runs first.

```landin-grammar
primary     ::= literal | array_literal | array_repetition | struct_literal
              | empty_slice | labeled_application
              | indexed | call | address | pointer_conversion
              | any_construction | measurement | try
              | if | match | bare_block
              | "(" expression ")"
array_literal ::= "[" expression ("," expression)* "]"
array_repetition ::= "[" integer "of" expression "]"
                   | "[" "of" expression "]"
                   | "[" expression ("," expression)* "," "of" expression "]"
struct_literal ::= "(" field_value ("," field_value)*
                   ("," "of" expression)? ")"
field_value ::= identifier ":" expression
labeled_application ::= indexed "(" labeled_arguments ")" recovery?
labeled_arguments ::= (expression ",")* labeled_argument
                      ("," labeled_argument)* ("," "of" expression)?
labeled_argument ::= identifier ":" argument_rhs
argument_rhs ::= expression | type
indexed     ::= selection (index | slice_selection | ("." identifier))*
index       ::= "[" expression "]"
slice_selection ::= "[" expression (".." | "..<") expression "]"
selection   ::= identifier ("." identifier)*
call        ::= indexed "(" arguments? ")" recovery? | written_conversion
recovery    ::= "else" expression
              | "else" "none"
              | "else" "(" identifier ")" block "end"
address     ::= "addr" place
written_conversion ::= conversion_type "(" expression ")"
conversion_type ::= function_type | array_type | pointer_type | slice_type
                  | any_type | type_application
pointer_conversion ::= "ptr" "(" expression ")"
any_construction ::= "any" "(" expression ")"
empty_slice ::= "[" "]"
measurement ::= ("sizeof" | "alignof") type
              | "lenof" (call | labeled_application | indexed)
              | "lenof" "(" array_literal ")"
              | "offsetof" qualified_reference
arguments   ::= expression ("," expression)* ("," assembly_operand)*
assembly_operand ::= ("in" | "inout") identifier ":" type
                     "at" identifier "=" expression
                   | "out" identifier ":" type "at" identifier
                   | "out" "_" "at" identifier
unary       ::= ("-" | "~" | "not")* primary
product     ::= unary (("*" | "/" | "%" | "*%") unary)*
sum         ::= product (("+" | "-" | "+%" | "-%") product)*
shift       ::= sum (("<<" | ">>") sum)*
conjunction ::= shift ("&" shift)*
exclusion   ::= conjunction ("^" conjunction)*
alternation ::= exclusion ("|" exclusion)*
comparison  ::= alternation (("==" | "<>" | "<" | "<=" | ">" | ">=")
                             alternation)?
logical_and ::= comparison ("and" comparison)*
expression  ::= logical_and ("or" logical_and)*

```

Decisions: D31, D64, D65, D66, D67, D68, D69, D70, D71, D72, D124, D125, D183,
D266, D376, D411, D1651, D2172.

### [1890] What each operator takes and what it gives

Every binary operator takes two operands of one type, because nothing converts
implicitly [0310]. The numeric arithmetic rows also apply to equal-shape fixed
arrays, or to an array and its exact scalar element type [0590]; that scalar is
evaluated once and broadcast, not implicitly converted.

| operator | takes, and gives back |
| --- | --- |
| `+` `-` `*` `/` | one integer or float type, and that type back [0290] |
| `%`, and [0300]'s `+%` `-%` `*%` | one integer type, and that type back [0290] |
| `&` `^` `\|`, and the unary `~` | one integer type, and that type back [0330]; or one distinct type whose base is an unsigned integer, and that distinct type back [0650]. That distinct type also admits `&=`, `^=` and `\|=`, reaching the assigned place once [0390] |
| `<<` `>>` | an integer shifted by an integer of that same type, and that type back [0320]. The amount is not bounded by the width: an amount at or past it gives zero on every shift, a signed `>>` included, while inside the width a signed `>>` keeps the sign. |
| `==` `<>` `<` `<=` `>` `>=` | one type on both sides, and a bool back [0350]; atom sets have identity equality and inequality only, including between disjoint or overlapping sets. The type is a scalar, an atom set, a pointer or a function value; two pointers must point at one type, permission aside, and a slice, an erased value, an array or a struct has no comparison. A pointer union has none with another union or a pointer, but takes `==` and `<>` with its atom, on either side, answering whether it holds that atom [1870]. Two values of one distinct type whose base has equality, a scalar, an atom or atom set, a pointer or a function value, have `==` and `<>` [0650], and a scalar base also gives `<`, `<=`, `>` and `>=` in the base's order, IEEE's comparisons for a floating base with NaN unordered; a distinct type over a pointer union, a struct, an array or a slice has none; never with the base or another type without a conversion |
| `and` `or` `not` | bool, and a bool back [0340] |
| unary `-` | one integer or float type, and that type back |

So an integer has no logical words and a bool has no arithmetic and no bitwise
set: `and` belongs to bool and `&` to the integers, and neither reaches across.
The positions that want a bool and are not operators are a branch's or while
loop's condition [1050] [1070] [1140], and an exit's `when` [0970]. For a
condition declaration [1070] the required initializer first establishes the
binding's declared or inferred type, and that stored value is the bool being
tested.

Decisions: D13, D185, D200, D209, D427, D429.

### [1950] An operand an operation cannot take

For three operations a value of the right type [1890] is still not one the
operation can use:

| the operation | the operand it cannot take |
| --- | --- |
| integer `/` `%` | a divisor of zero [0290] |
| `<<` `>>` | a negative amount [0320] |
| `[ ]` | an index outside the length [0520] |

Indexing checks the length before it computes an address [0580] [1720]. Float
division follows IEEE 754: division by signed zero produces an infinity or NaN and
does not use this refusal or trap rule. An array index is `usize` [0520], so a
negative expression is refused by its type before this row applies. The row asks
only whether a well-typed index is below the array's length.

Such an operand is refused when it is known as the compiler reads it, and traps
otherwise, as an impossible conversion such as 'u8(300)' does [0310]. Known means
exactly this: inside a body a literal, or a unary minus over one [1880]; at module
level the whole of [1940]'s fold. So 'x / 0' is refused and 'x / y' traps, and
which of the two a program gets does not depend on how much an implementation
folds. Overflow is a different case [0300]: a valid operation whose result the
type does not hold traps inside a body, whatever is known of its operands [1880].
'a[4]' on a '[4]u8' is refused for the same reason 'x / 0' is, and 'a[i]' checks
its length at run time. A negative amount is writable only where the left operand
is signed, because [1890] gives the amount that type. No unsigned shift carries
this check, on any target. At module level a trap is not available at all: nothing
runs before the entry point [1460]. A module value whose divisor is zero is
refused there, as a sum no type holds is [1940]. The lowest value of a signed type
divided by -1 is not in the table. Its quotient is overflow [0300]: the type does
not hold it, and `/` has no wrapping form [1890]. Its remainder is 0, which the
type does hold, so nothing traps, including on the targets whose division
instruction faults on those operands. The report names the operand and not the
operator.

Decisions: D7, D18.

### [1960] A trap stops at the operation

A trap is synchronous with the operation that causes it and happens at that
operation's point in [0410]'s order. It does not return. The operation produces no
value, and no later action of the failed computation occurs; actions before it are
not undone. The selected panic handler [1670] may run its own terminal
computation; the failed computation is not resumed and its cleanup is not unwound.
How the surrounding system reports the trap is not Landin program behaviour. An
operating system's signal, exception, status or other encoding is not stable
across targets or compiler releases and a program may not depend on it. The same
no-continuation rule applies to a `return` nested in an expression. For example,
an index expression runs before the selected element is read and, on the left of
an assignment, before its right-hand expression [0410]. If that index returns,
neither later action occurs; facts from that edge do not reach a join.

The instruction a failed check ends in when no handler is selected is the
target's, in [`spec-targets.md`](spec-targets.md).

Decisions: D232.

## 6. STATEMENTS AND CONTROL FLOW

A condition has type `bool`, and no integer or pointer stands in for one [1050].
An `if`, a `match` and a bare `begin` block are expressions as well as statements
[1080]; a loop is a statement only and has no value [1170] [1190]. [1910], in the
next chapter, gives the assignment and control-flow facts.

`defer call` runs the call when its block is left, by falling off its end,
`return`, `break`, `continue` or a failure [1100]. `undo call` runs only when a
declared failure leaves its block: a `fail`, a `try` that passes one on, or one
that arrives from a deeper call and is not handled there [1110]. An entry exists
once control has reached its statement, and registering it evaluates nothing
[1200]. A block's entries run in reverse order of writing, `defer` and `undo` in
one order, inner blocks first; each evaluates its callee and then its arguments
when it runs. The block's value or failure atom is settled before they run. A trap
runs no cleanup, and a `noreturn` call that diverges unwinds none; one that fails
runs the failure cleanups as any failing call does.

### [1810] Statements do one thing each, and only exits carry 'when'

Assignment is a statement and never an expression [0390]; there is no '++', and
'inc' and 'dec' are statements too [0400]; discarding a result is written out
[1020]; the one-line form of every construct is [1060]. 'when' rides on an exit,
`return`, `fail`, `break` or `continue`, and on nothing else [0970]. `return`
carries no value. A named return is assigned like any other place and `return`
leaves [0930]. `fail` is the other early exit [0970]: it carries one payload-free
atom on the declared channel and does not read the successful named return. A
direct or selected call, with positional or named arguments, is a statement as
well as an expression, because a function returning none has nothing to bind. That
is the only call the position takes: one that hands a result back is refused
there, recovered or not, because [1020] wants a result discarded on purpose rather
than by omission, and `_ = call` is how it is written. A labelled application in
this position must resolve to a function call; the shared construction syntax
still requires its ordinary value context and does not make constructed values
standalone statements. A standalone `try call` explicitly propagates its failure
and discards any successful result, whatever its shape. `defer` and `undo` each
register one call when their statement is reached and evaluate the callee and
arguments only on applicable exits from the lexical block [1100] [1110]. They are
statements rather than expressions and so cannot supply a block's final value. A
match [1210] is an exhaustive tag selection over a variant part [0680] or an
exhaustive atom-set selection [0640]; [1870] gives the pointer union's. A variant
subject is one directly selected variant part and each case arm carries one
statement or one expression; a bare `begin` block makes a multi-statement arm. A
case arm may bind the case's payload fields by position.

A variant subject may also select a part directly from a call, as in
`match make().kind`. Evaluate the subject once, retaining a computed
struct in a temporary. Test tags from the outside in before binding any
names. A payload pattern selects all positions or omits them all. A field
list selects by name as in [0990]. A nested case always takes parentheses,
empty to ignore its payload. Each reachable combination of tags must match
exactly one arm. A name or an omitted field imposes no tag test, so an arm
for a whole case overlaps every more specific arm for that case. No variant
takes a wildcard arm. All leaves share the arm's scope. Each `inout` leaf
requires writable storage and updates it in place. Every enclosing case
must survive the leaf's last use [1910]. D433's `sink` remains confined to
the pointer union's `ptr` binding. Consumption in an arm applies on every
path from that arm until the place is assigned again.

An `if`, a `match`, and a
bare `begin` block retain their statement forms and also occupy expression
positions under [1820]. Used as a statement, one takes no value from its branches,
so a branch, an `elsif` or `else` arm, a `match` arm or the block itself, that
ends with a value is refused, as a call standing alone that hands one back is:
nothing would take the value, and [1020] drops none by omission. The refusal names
the two routes, a branch written as a statement and, where the value followed a
call's `else` that divided an `if` [1820], the recovery parenthesised or bound. A
place is [1820]'s indexed selection, so a binding, a field of a struct, or an
enabled array element is written and stepped exactly as the binding holding it is.
What may be written is [1900]'s and not this rule's: a field is writable when the
binding it belongs to is.

A compound assignment [0390] reads the selected place, applies the corresponding
[1820] binary operator to that value and the right-hand expression, then writes
the result back. The place is evaluated once before the right-hand expression
[0410], must already be assigned [1910], and needs the same write permission as
`=` [1900]. The operator keeps its ordinary type, known-operand, trapping and
wrapping rules.

The loops are `loop` [1130], `while` [1140] and `for` [1150]; [1170], [1180] and
[1190] describe how a loop is left, labelled and used to search. An unconditional
loop tests nothing; a `while` condition is evaluated before every iteration and
must be `bool`. `break` transfers to the point after its target loop and
`continue` transfers to that loop's next condition test (or next unconditional
iteration). Without a label they target the nearest loop; with one they target the
nearest enclosing loop, or labelled bare block, carrying that ordinary name. A
labelled loop or block closes with its label. A block is left only by `break`:
`continue` naming one is refused. A loop is a statement and gives no value, and a
`break` carries none: a loop written where a value belongs, a `break with`, and a
`complete` block are refused, each with the replacement named. Their optional
`when` condition is evaluated once and must be `bool`; its false edge continues
with the following statement. Both transfers leave every lexical block between the
statement and the loop edge, so [1100]'s `defer` runs and [1110]'s `undo` does
not. Every exit of a loop reaches the statement after it. After a loop, a name is
definitely assigned when it is assigned on every edge that leaves the loop: a
`while`'s false test, a `for`'s exhaustion, and every `break`. In the
integer-range form of `for`, both bounds are evaluated once, from left to right,
and have one integer type. `a..<b` visits the ascending values for which the
element is less than `b`; `a..b` also visits `b`. Either form is empty when its
first value is already beyond its last. The element binding is an immutable copy
with the range's type; an optional index is an immutable `usize` beginning at
zero. `continue` advances both before the next test, and the inclusive form
completes at its maximum integer endpoint without first overflowing it. A `for`
over a slice or a fixed array traverses its storage: the source is evaluated once,
the element binding is a place in that storage rather than a copy, and the
optional index is an immutable `usize` beginning at zero. The element is writable
over `[]mut T` and over a fixed array held in a place the body could assign; over
`[]T` and over any other array it is read-only [1160]. A body that writes the
storage by index observes the write through the element, and the reverse. Elements
that are themselves fixed arrays or slices retain their complete shape, and an
`any C` element retains its erased identity and evidence. Any other source is
traversed through the `iterable` concept [1320]: its type is a struct or `any C`,
and exactly one conformance to the `iterable` that `core/iter` declares supplies
`Cur`, `Item`, and the four exact, infallible signatures `first`, `at_end`, `item`
and `next`. The source expression is evaluated once and copied into private
traversal state. `first` is called once. Each test calls `at_end`; a false result
calls `item` before entering the body. Fallthrough and `continue` run applicable
cleanup and then call `next`; a `break` runs applicable cleanup and skips `next`.
The optional immutable `usize` index begins at zero and advances with each `next`
call. A `for` selects only that declaration: a program's own concept named
`iterable` is an ordinary concept, and a source that conforms to it alone is
refused. A traversal whose steps can fail is a `while` whose body takes each step
with `try` or a call's `else`; `try for` is refused with that replacement named.

The cursor keeps its complete type identity between calls. The element is an
immutable copy of the exact `Item` result, not an alias into the source, and
therefore carries only the origin allowed by [1320]'s source-free result. An `any
C` source and an `any C` item each retain their own erased concept and evidence
identities; neither two-cell value is ever interpreted as a slice. Missing,
ambiguous, or non-exact iterable evidence is refused. Integer ranges and
fixed-array or slice storage traversal do not go through `iterable`.

The exact `utf8`, `utf16`, and `cstring` identities are traversed through three
intrinsic conformances to the same four-operation contract [1320]. These do not
search, add, reorder, or expose a source-declared evidence table, and an ordinary
slice or pointer does not acquire them from its representation. Each uses exact
`usize` Cur and `u32` Item identities. Cur is a private physical code-unit offset:
bytes for `utf8` and `cstring`, UTF-16 code units for `utf16`. Item is an
immutable copied Unicode scalar with no reference origin. It is not an encoded
subview and is never an alias into the retained read-only source.

The source expression is evaluated once and its complete carrier and origin are
retained before conceptual `first` produces offset zero. Every test calls
`at_end`; a false result calls `item`, which decodes exactly one validated scalar
before the body. Fallthrough and `continue` run applicable cleanup and then
`next`, which advances Cur by that scalar's physical width and advances the
optional immutable `usize` loop index by one. `break` skips `next`. For `utf8` and
`utf16`, `at_end` is Cur equal to the retained code-unit length. For `cstring`, it
is the first zero byte; that terminator is not an Item, so an embedded U+0000 ends
the C string in the same way as its trailing terminator.

`unchecked begin` opens a region and `end unchecked` closes it [1120]. Both opener
words are reserved [1760]; neither can name a binding or label. The region is a
lexical block with its own scope and it is not an expression: the block forms that
also occupy expression positions are the `if`, the `match` and the bare `begin`
named above, and this is not one of them. Nesting is idempotent and there is no
counter-word. A [1100] `defer` or [1110] `undo` call is checked as its
registration is written and not as the exit that runs it, so a `return`, `break`
or `fail` inside a region keeps every edge of a cleanup registered outside one.
Inside a region, and only for what is lexically inside it, the compiler emits no
overflow check for integer `+`, `-`, `*` and unary `-`, no element-index or
slice-range check for arrays and slices, and no destination-range check for an
integer-to-integer or pointer-to-integer conversion. A removed overflow check
leaves the two's-complement wrapping result, a removed conversion check the
low-order bits of the source's representation, and a removed bound check the
access at the computed address, which nothing guarantees [0430]. Every other check
stays: a zero divisor and signed-division overflow, a negative shift amount, every
conversion to `bool`, every float conversion, a text boundary, the zero test of an
integer converted to a pointer [1975], and everything the compiler decides before
the program runs. A call made from inside a region enters a callee checked as that
callee is written.

These intrinsic providers declare no atom error. `utf8` and `utf16` views are
validated where they are made [0600], and text slices preserve that validity, so a
well-formed view of either identity does not trap during traversal. A literal
`cstring` is also valid UTF-8. A `cstring` from a foreign boundary promises only
accessible backing through the first NUL: traversal validates each scalar before
decoding and traps on malformed encoding, including inside `unchecked`. A NUL
continuation is rejected before any later byte is read. Missing terminators or
stale storage remain outside the guarantees, as every pointer's validity is
[0430], rather than a recoverable text outcome.

```landin-grammar
statement   ::= binding | destructuring_binding | assignment | increment
              | discard | call | labeled_application | defer | undo | try
              | return | fail
              | break | continue | loop | while | for | if | match
              | unchecked | bare_block | labeled_block
assignment  ::= place assignment_operator expression
assignment_operator ::= "=" | "+=" | "-=" | "*=" | "/=" | "%="
                      | "&=" | "|=" | "^=" | "<<=" | ">>="
                      | "+%=" | "-%=" | "*%="
increment   ::= ("inc" | "dec") place
discard     ::= "_" "=" expression
defer       ::= "defer" call
undo        ::= "undo" call
return      ::= "return" ("when" expression)?
fail        ::= "fail" expression ("when" expression)?
break       ::= "break" identifier? ("when" expression)?
continue    ::= "continue" identifier? ("when" expression)?
loop        ::= "loop" "do" block "end" "loop"
              | identifier ":" "loop" "do" block "end" identifier
condition   ::= expression | condition_declaration
condition_declaration ::= "mut"? identifier ":=" expression
                        | "mut"? identifier ":" declared_type "=" expression
while       ::= "while" condition "do" block "end" "while"
              | identifier ":" "while" condition "do" block
                "end" identifier
for         ::= "for" identifier ("," identifier)? "in" expression
                ((".." | "..<") expression)? "do" block "end" "for"
              | identifier ":" "for" identifier ("," identifier)?
                "in" expression ((".." | "..<") expression)? "do" block
                "end" identifier
try         ::= "try" (call | labeled_application)
if          ::= "if" condition "then" block
                ("elsif" condition "then" block)*
                ("else" block)?
                "end" "if"
match       ::= "match" match_subject match_arm+ "end" "match"
match_subject ::= expression | indexed "(" (arguments | labeled_arguments)? ")" "." identifier
match_arm   ::= (match_label | "_")
                ("(" match_binding ("," match_binding)* ")")?
                ":" (statement | expression)
              | match_label ("," match_label)+ ":" (statement | expression)
match_label ::= declaration_reference | "ptr"
match_binding ::= ("inout" | "sink")? identifier
                | "(" match_field ("," match_field)* ")"
                | declaration_reference "(" (match_binding ("," match_binding)*)? ")"
match_field ::= identifier (":" (match_binding | "_"))? | "_"
unchecked   ::= "unchecked" "begin" block "end" "unchecked"
bare_block  ::= "begin" block "end"
labeled_block ::= identifier ":" "begin" block "end" identifier
place       ::= indexed

```

Decisions: D77, D78, D159, D160, D165, D178, D179, D180, D181, D182, D183, D184,
D187, D199, D225, D234, D244, D430, D1651, D1652, D2048, D7739. Diagnostics: L0348.

### [1900] What may be written, and what may not

A place [1810] begins with a name, and the kind of name decides whether it may be
written:

| name | written? |
| --- | --- |
| a mutable binding [0060] | may be |
| a named return | may be, and must be before the function returns [0930]; it is declared as a place [1840] |
| an immutable binding | may not [0040]: it protects the value it holds [0450] |
| an `in`, `sink`, or `caller` parameter | may not be replaced |
| an `inout` parameter | may be replaced, through the caller-owned place |

An atom declaration and a recovery clause's error name are immutable values, not
places. A function declaration is not a place. Nor is a range selection [0570]: it
is a new view over its source, as a returned slice is, so an assignment, `inc` or
`dec` naming one is refused, as passing one `inout` is, while an element indexed
through it is an ordinary place. A local or module binding holding a function
value is an ordinary place: an immutable one may be called but not replaced, and a
mutable one may be replaced only by a value with the same complete signature. A
named function-valued return is a writable place; an unmarked function-valued
parameter is not. A function-valued struct field is an ordinary subobject place:
the root binding decides mutability, and replacement requires that field's
complete recursive signature. A place reached through `.val` or slice indexing
instead takes writability from the shallow `mut` in that reference type,
independently of the binding that holds it [0430] [0450]. `addr` retains that
place's writability: its result is `ptr mut T` for a writable place and `ptr T`
for a read-only place. Taking an address does not grant permission to modify
immutable storage. Nor does matching: an `inout` payload binding of a match arm
[1220] is a writable name for storage of the matched value, so the value matched
has to be a place that may be written by these same rules, and the binding is
refused where it is not. The value's type is the place's type [0310], and the
report names the place as well as the value. 'inc' and 'dec' say what 'x += 1'
says [0400], so each wants a place that may be written and an integer type.

Decisions: D250, D1085. Diagnostics: L0303.

### [1930] What may be discarded

A result is discarded on purpose or not at all [1020], and the discard is written
`_ = expression` [1810]. Anything with a type may be discarded, including a value
nobody computed for the purpose: '_ = 1 + 2' is a discard of an i32 [0200]. What
may not is a call of a function returning none [1920]. Discarding is for a result,
and that call has none. The converse holds as well: a call that does hand a result
back is not a statement on its own, so the only discard is the written one. A call
with a declared error is also refused when a discard would ignore that outcome;
`try` propagates it and call-site `else` handles it explicitly. A discard takes
every place and call, and every expression an inferred binding `x := e` takes; a
whole aggregate place is discarded where it stands, after its indexes are
evaluated and checked.

Decisions: D241, D244.

## 7. FUNCTIONS, ERRORS AND LIFETIMES

A function is declared by name and is a value of its function type, a code
address; it captures nothing [1000] [1010]. Its results are named and assigned
like any other place [0870] [0930]. `-> none` returns normally with no value and
`-> noreturn` never returns successfully: a `noreturn` body has no reachable
successful return or fallthrough, its only exits divergence and any declared
error [0940], and neither form stands in for the other in a function type [0890].
In a block that owes a value, `try` of a failing `noreturn` call ends the path
without a value [1030], and failure runs the ordinary failure cleanups [1100]. Two
or more results are one anonymous struct, taken apart by name and never by
position [0920] [0990].

A convention says what the function may do with the argument itself, never with
what it refers to [0900]. With none written the parameter is read-only; `in` is
never written. `inout` lets the function replace the value in the caller's
writable place. `sink` consumes it: the caller's place is dead until it is
assigned again [0910]. There is no `out`; outputs are named results. A parameter
is non-escaping unless marked `escaping`: the callee may use a reference it was
handed and may not keep it past its return [0780]. A result derived from a
parameter names it with `from`, and one with no `from` borrows nothing [0790].
Both are written, never inferred [0790], and checked one function at a time;
[0860] lists what the checks do not catch.

A function that can fail lists after `!` the atoms it fails with [0940], and a
call of one takes one of four forms. `try f()` runs the caller's cleanup and fails
with the same atom [0960]. `f() else value` lets the value stand in for the
result, and `f() else (e) ... end` runs a block, with the atom bound to `e`, that
ends in a value or leaves [1030]. `f() else none` does nothing on failure, and is
allowed where the call returns none or is discarded with `_ =`.

### [1800] A function is a value with a body, and its returns are named

'=' opens the body and 'end' closes it [0870]; a body that is one expression still
takes an end, and the expression fills the named return [0880]; every named return
must be assigned before the function returns [0930]. A declared routine's
parameters take the conventions `inout` and `sink` [0900], `escaping` [0780] and
`caller` [1040]; its named returns take `from` [0790]; and its formals may include
type and fixed formals [1290]. Its complete signature scope collects type/fixed
formals, runtime parameters and named returns before resolving any type; runtime
formals alone make the runtime signature. `escaping` precedes an explicitly
written convention, and both precede the parameter name. `escaping into p` names
the parameter whose storage may keep this one; `into` is a contextual word [1760]
does not reserve, a target only when a second name follows it, so a parameter may
still be called `into`. Its name is associated with a runtime parameter position
as a `from` name is, and the parameter it names may stand earlier or later in the
list. A parameter without a convention is read-only, and `in` is never written.
Each `from` name is retained in written order and associated with the
correspondingly labelled runtime parameter position. A name written `held p` says
the result is what `p` holds rather than a view of it; `held` is contextual in the
same way, the word only when a second name follows it. For every returning edge
that actually carries a tracked reference, the reference-origin pass checks its
source set against exactly that ordered list; the provably empty arm of an
optional pointer [0480] has no reference or origin to compare. Unknown, duplicate,
missing and extra sources are rejected. A generic template has no standalone
function value or IR item. A call deduces a direct type formal or an exact `[n]t`
shape from context-free runtime argument types [1300]; the concrete routine
instance is interned, and that instance is emitted rather than the template. A
nongeneric signature takes values including function values, hands one or more
named values (or none) back, and optionally declares a payload-free atom error set
[0940]. A standalone `link(symbol: text)` may precede the name of a native
function declaration, but does not change this signature or convention and does
not make its body optional [1610]. A function type reuses the nongeneric
`signature` production but has no body. Its labels are type description only and
do not declare parameters or named returns.

A function value names a declared function; there is no anonymous one. A body is
one block. Its statements run in source order and an optional final expression
fills the one named return or the complete anonymous aggregate of a multiple
return list. A final `if` or `match` whose every answer is a call that does not
return answers nothing and is a statement, whose arms assign the named returns.
One token past a leading name decides between a first statement and a direct
expression: ':' opens a binding and an assignment operator opens an assignment;
anything else means the body begins with its value. A function returning none has
no expression form, because there is no return for one to fill. An unguarded
`return` has no fallthrough edge, so it can end a statement-only block but cannot
be read as the prefix of that block's final expression. This also keeps `return 1`
the refused payload spelling [1810]. A guarded return may prefix a final
expression because its untaken edge continues.

```landin-grammar
function           ::= (link_attributes "public"?)? identifier ":"
                       declared_signature "=" body "end" identifier?
external_function  ::= (link_attributes "public"?)? c_convention link_symbol?
                       identifier ":" c_declared_signature
                       ("=" body "end" identifier?)?
machine_function   ::= (link_attributes "public"?)? machine_convention
                       link_attributes? identifier ":" declared_signature
                       "=" body "end" identifier?
linked_binding     ::= link_attributes "public"? binding
c_convention       ::= "extern" "(" "c" ")"
machine_convention ::= "extern" "(" ("interrupt" | "naked") ")"
link_symbol        ::= "link" "(" "symbol" ":" text ")"
link_attributes    ::= "link" "(" link_attribute ("," link_attribute)* ")"
link_attribute     ::= ("symbol" | "section" | "region") ":" text
                     | ("align" | "vector") ":" integer | "keep" | "thread"
                     | "boot_stage"
c_signature        ::= "(" (parameters ("," "...")?)? ")" "->" returns errors?
c_declared_signature ::= "(" (routine_formals ("," "...")?)? ")"
                         "->" returns errors?
signature          ::= "(" parameters? ")" "->" returns errors?
declared_signature ::= "(" routine_formals? ")" "->" returns errors?
routine_formals    ::= routine_formal ("," routine_formal)*
routine_formal     ::= parameter | type_formal
errors             ::= "!" (declaration_reference
                             ("|" declaration_reference)* | "...")
parameters         ::= parameter ("," parameter)*
parameter          ::= "caller" identifiers ":" declared_type
                     | ("escaping" ("into" identifier)?)? parameter_convention?
                       identifiers ":" declared_type
parameter_convention ::= "inout" | "sink"
returns     ::= "(" named_return ("," named_return)* ")" | "none" | "noreturn"
named_return ::= identifiers ":" declared_type
                 ("from" return_source ("," return_source)*)?
return_source ::= "held"? identifier
body        ::= block
block       ::= statement* | value_statement* expression
value_statement ::= binding | destructuring_binding | assignment
                  | increment | discard | call | labeled_application
                  | defer | undo | try
                  | "return" "when" expression
                  | "fail" expression "when" expression
                  | break | continue | loop | while | for
                  | if | match | bare_block | labeled_block
destructuring_binding ::= "(" destructured_field
                          ("," destructured_field)* ")" ":=" expression
destructured_field ::= identifier (":" (identifier | "_" | field_pattern))? | "_"
field_pattern ::= "(" destructured_field ("," destructured_field)* ")"

```

Decisions: D138, D140, D431, D445, D455, D1369, D1654, D1655, D6304.

### [1920] What a call means

A static `T.entry` selection requires one declaration of that entry name across
T's direct concept, represented-formal constraint and parent closure. Each concept
is visited once: a shared ancestor reached along two paths contributes one
declaration, while different declaring concepts remain ambiguous even when their
providers agree. Parent order and a direct child declaration grant no precedence.
An unused colliding closure may still be declared and conformed to. Where T names
a concrete type rather than a type parameter, the conformances of T in the
program's register [1280] take the closure's place: the one whose concept declares
the entry supplies it, and none or two is refused. Either selection is called
where it is written. No source-written parameter has a default value [0980], so a
call names every non-`caller` runtime parameter exactly once. A `caller` position
is instead filled by the compiler with the three source coordinates of the call
[1040], unless a named argument forwards another `caller` parameter into that
position. A positional prefix skips caller positions and fills the other runtime
parameters in order, before every label, a static label included, so
`fibre.group_over(runs, stacks, 2, failure_type: failures)` names its static tuple
after its runtime arguments; a named suffix may write the remaining parameters in
any order, but may not repeat one or name one the callable signature does not
have. Matching uses the labels of the static callable signature for a stored or
selected function value. Those labels are retained call-shape facts but remain
excluded from [1000]'s structural function-type identity. Each runtime argument is
synthesized and checked in written order, then its checked value is placed at the
matched formal position for the ABI. A static-role label is not a runtime argument
of a nongeneric or indirect callable. Each argument has its parameter's type
[0310], and the call has the type of the named return. [1975]'s C variadic call is
the explicit exception to fixed arity and named matching: all actuals are
positional, every fixed parameter is supplied, and the additional tail uses that
rule's restricted carriers and default promotions. An argument filling a slice
parameter `[]T`, passed `in`, may instead be an array that the call lends a slice
of whole [0570]. A fixed array place, a binding, a parameter, a named return or an
admitted array field, lends its own storage for the length of its type, and its
elements must be the slice's; a `[]mut T` parameter takes such a place only when
the place is writable, as a range slice of it would be. A nonempty array literal
is checked as an array of the slice's element type with as many elements as it
writes, formed in written order, each time the call runs, in storage the caller's
frame keeps for that call, and lent read-only: a `[]mut T` parameter never takes a
literal. A view of it stays valid in the caller's frame after the call and sees
what the call's latest run formed. Neither form is a text view, so a `utf8`
parameter takes neither. The lent slice has the origin of what it views: a
literal's is the caller's frame, so a result `from` that parameter cannot leave
the caller [0780], and a place's is the place's own. A generic routine's parameter
whose written type names no formal is such a parameter, and its argument is
checked as here. One whose element type is a formal lends a place, matched through
its element, and refuses a literal, which has no type of its own to deduce from.
An atom argument whose parameter is written as an atom set that names no formal of
the routine has nothing to deduce there, and widens into that set as [0640] lets
an ordinary call's argument widen: `net.shutdown(host, socket, net.sending)` needs
no local of the set's type first. A call of a function returning none has no
successful-result type. It is a statement [1810] and nothing else: nothing binds
it, no argument is one, and [1930] cannot discard it, because there is no result
there to discard. Its call-site `else` [1030] therefore has no result to stand in
for: it handles the error and yields nothing, and a value written there, alone or
as the last line of its block, is refused. A call with one named return has that
return's type. A call with two or more has [0990]'s anonymous structural
aggregate; its fields are selected and destructured by the return names. The
orthogonal declared error outcome is unchanged at every result count: a failing
call is still tried or recovered. A callee is a function. It may be a declared
function; a local, module, parameter or named-return binding; or a selected
ordinary or variant-payload struct field whose value has a function type. The
complete callee expression is evaluated before the arguments, and every stored
form calls the runtime code address. A function's own name away from a call is a
value of its function type [1000] [1010]. All positions retain one complete
structural signature, recursively when a parameter or result is itself a function.
Labels are not part of function signature agreement: parameter order and type,
plus the ordered result types, are. The labels do remain the field names of a
multiple-result value at its static call site. A binding of any other type is not
a function.

A whole multiple result may initialize an inferred local, be selected by field, be
assigned to a mutable inferred local of the same named structural shape, or cross
a control-expression join. A destructuring binding evaluates its source once and
selects fields by name in any written order. Its source may also be an ordinary
struct, copied once. A selected struct can itself be taken apart by name.
Each list selects visible, addressable fields at most once. All local names
in the pattern must differ. A binding cannot test a case. A bare name binds a local of
the same name; `field: local` renames it; `field: _` ignores that field; and one
bare `_` explicitly ignores every unbound field. Unmentioned fields are also
ignored, as [0990]'s one-field example requires. An unknown or repeated field and
two locals with one name are refused by the ordinary field and scope rules. The
anonymous shape is not a nominal struct type and has no type spelling of its own.
A scalar type name in front of `(` remains [0700]'s explicit conversion. The
enabled reference slice admits the two directions [0470] requires: an integer type
applied to a pointer checks that the address fits, and `ptr(integer)` takes its
complete pointer type from context and produces an untracked non-null pointer
under [1975]'s known-zero refusal and always-on converted-zero check. The scalar
conversions are an integer type applied to an integer, float or bool value; f32 or
f64 applied to a float, integer or bool value; and bool applied to an integer or
float value. A conversion no value of the destination type answers is refused when
its operand is known and traps otherwise; a float converts to an integer by
truncating toward zero, and an integer to a float by rounding, which never traps
[0310]. A bool converts to integer zero or one and to positive floating zero or
one, and never fails; bool applied to an integer answers false for zero and true
for one, and applied to a float false for either signed zero and true for exactly
positive one, and every other value is impossible. The transferred integer widths
remain refused [1830].

Decisions: D138, D168, D169, D170, D171, D172, D173, D174, D176, D192, D221, D372,
D419, D1364, D6305.

### [1980] Declared errors are an orthogonal payload-free atom outcome

A function is infallible when its signature has no `!`. A concrete `!` names a
nonempty atom set; that set is part of complete structural function-type identity,
recursively when a function value occurs in another signature. A public
declaration, a written function type and a concept entry [1260] must be concrete.
A private declared routine may write `! ...`; whole-module checking then takes the
least fixed point containing every atom it fails with and every concrete or
inferred set propagated by `try`. Mutually recursive private routines are solved
together. An inferred empty set makes the routine infallible. Generic deduction
from a recovered error waits for its complete finalized set, including through
local aliases. Only a circular key/effect dependency is refused, in which choosing
a generic instance requires the inferred effects of that same unresolved instance;
ordinary and mutual error recursion remain least-fixed-point inference.

`fail atom` leaves by the error outcome and carries no successful result. The
atom's possible set must be a subset of the routine's finalized declared set. A
fail path need not assign the named successful returns. `when` evaluates its
condition first; only the taken edge evaluates the atom and fails. `try call`
evaluates the call once and propagates its error unchanged; its success value,
including a function, fixed array, nominal aggregate or anonymous multiple-result
aggregate, has the ordinary call shape. A failing call written without `try` or
call-site `else` is refused.

Call-site `else` handles only a nonempty declared error set. Its optional name is
an immutable atom value scoped to the recovery block and typed as that complete
set. The successful call edge and every recovery edge that falls through must
supply the same complete scalar, atom, function, array, nominal aggregate or
anonymous multiple-result aggregate shape. A recovery edge may instead `return`,
`fail`, or a permitted `break` or `continue`; it then supplies no placeholder and
does not participate in the value join. Atom `match` is exhaustive over the
subject's structural set; one final `_` arm may cover all members not named
explicitly, and atom arms bind no payload.

How the compiler's intermediate representation and each target's internal
convention carry the error outcome is in [`spec-targets.md`](spec-targets.md).

Decisions: D215.

### [1910] Assigned before it is read

A binding declared with no value must be assigned before use [0080], and every
named return before the function returns [0930]. In a body those are one rule: at
every read of a name, at every `return`, and where a body ends, each applicable
name has to have been assigned by every path that arrives there. For multiple
results the question is asked independently of every named return. Aggregate
fields retain independent facts, including a function field read as the callee of
a call; the callee expression is checked before any argument expression. A written
Boolean literal fixes its `if` edge: `true` takes the arm and `false` skips it. No
other condition is believed. A name assigned in one reachable arm of `if c` and
not another is not assigned after it, even if `c` was initialized with `true`.
Only the written literal is used here. 'return when' is a return [1810], so what
the function hands back is assigned above it and not below. A control-flow edge
has independent fallthrough, successful-return, and failure consequences. A `fail`
edge never needs the successful named return; its untaken guarded edge continues.
A tried call may fail after its arguments and before any later action; a recovered
call joins its success edge only with recovery edges that fall through. A
return-compatible control-flow edge has two facts: whether it can fall through and
whether it can return. Only fallthrough states meet at an `if` or `match` join; a
returned arm neither lends nor removes assignment facts on a surviving arm. Every
reachable fallthrough edge of a control expression must reach its block's final
expression, and every such expression has the one complete type and shape from
[1880]. An early-return edge needs no joined value, but it still requires the
named return to be assigned at that edge. A guarded return has both facts: its
taken edge returns and its untaken edge continues with the incoming assignment
state. The unevaluated side of `and` or `or` is likewise a fallthrough edge: a
return from the right operand cannot erase that skip edge, and assignments made
only on the right do not survive their join. A `sink` argument follows one
binding-rooted path of ordinary fields and literal fixed-array indexes. Pointer
dereferences and slice indexes cross a reference boundary and are refused,
including a literal slice index. A slice binding, field or fixed-array element
still names its own descriptor storage and may be consumed as a whole. A module
binding named through its module, `store.state`, is the binding its own name is
[1420]: it roots a `sink` path, and a place consumed under one spelling is
consumed under the other. Callee and arguments evaluate left to right before any
place is consumed by that call. Each by-value argument captures its value when
evaluated, including an aggregate passed by `sink`; a later argument may read or
assign its original place. If evaluation transfers control before call entry, that
call consumes no places. Effects of calls actually entered while evaluating its
arguments still hold. On entry, the pending `sink` places must still be live and
become unassigned at their exact binding-rooted paths, in written argument order.
Repeated or provably overlapping sink places are refused. Every `inout` place must
remain live after these consumptions, so a provable sink/`inout` overlap is
refused in either argument order. A nested argument call that consumes a pending
place requires a subsequent assignment before the outer call can enter. This
timing is independent of argument-value capture and of the rule that one call does
not pass one place `inout` twice [0900]. A consumed place may be read only after
it has been assigned again on every arriving path where it was consumed. A part
sunk out of an `inout` parameter must be assigned again on every return edge
[0910]. Reading an enclosing aggregate reads its consumed parts too; assigning
that aggregate restores those parts. Other fields and other known array elements
remain independent. The `inout` obligation includes failure propagation:
applicable `defer` and `undo` actions run before the exit check. Unlike a
successful named result, the caller's `inout` storage remains observable after a
recovered failure. This is definite assignment of one consumed place, not
ownership; copies made before the sink remain live.

The reference-origin walk is a second local flow fact. A pointer, a slice and an
`any` each have an origin, the kind of storage they refer to: static for module
storage and literals, allocated for what an allocator handed out, and frame for a
function's locals. A value that combines origins takes the most restrictive, and a
value that holds no reference has none [0840]. `addr` of local storage and a slice
of a by-value array parameter have frame origin. An address reached through a
pointer dereference or slice index instead retains that reference's origin,
including when ordinary fields or fixed-array indices follow it. Taking the
address of the local pointer or slice descriptor itself still has frame origin;
copying a descriptor locally does not move its backing storage into the frame. A
returned value with frame origin is refused. A retained `escaping` argument must
be independent or derive only from parameters themselves declared `escaping`. A
store checks its destination's backing storage, including `inout` parameters,
pointer pointees, slice elements and reference-bearing fields or variant payloads.
Caller storage cannot retain a frame reference or a non-escaping reference from
another parameter origin. Updating storage with a reference from that same origin
is permitted; retaining another parameter requires `escaping`, or `escaping into`
naming the parameter whose storage keeps it. Such a parameter may be kept in that
storage and in no other, and its argument at a call must outlive the origin of the
argument for the named parameter, which is decided locally: it does when it is the
caller's parameter, static, allocated, or a local declared before the storage that
keeps it [0780]; afterwards the frame storage that argument reaches holds what was
kept, as a store through a known address does. A known address alias to a local
joins its writes into the local's value origins, while a pointee write does not
change the pointer descriptor's origin. Integer-created pointers are explicitly
untracked [0470]; joining one with a tracked frame or parameter reference does not
erase the tracked restriction. On each return edge, the exact `from` comparison
[0790] applies to an actual tracked reference in the returned value. A provably
empty arm of an optional pointer [0480] carries no reference and therefore no
origin to compare; it is not an `Untracked` reference. For every edge that does
return a tracked reference, the set of parameter origins is exactly the
signature's `from` set; in a generic instance, a name whose parameter is typed by
a type formal asks nothing when the instance's type for it holds no reference. One
exception keeps the exactness honest about storage that outlives the call. A
reference is static when it reaches storage no frame owns: module storage, a
reference read from module storage or reached through one, a literal, or an
independent result such as an allocation. A read-only result whose edge carries a
static reference satisfies a named source it does not derive from, because keeping
that source alive asks nothing the static storage does not already give; it must
still derive from no parameter its clause leaves out. So a concept entry written
`from self` is implemented by a provider lending storage the program or the
process keeps, as the hosted I/O provider lends the process's arguments. A
writable result gets no such exception. In addition, a result with a nonempty
`from` clause whose type carries a reachable writable reference must not carry a
known independent storage origin. The permission walk includes pointer and slice
referents, array elements, struct fields and variant payloads; a read-only outer
view does not remove a nested view's permission. An erased value conservatively
qualifies, while a function value's signature does not describe storage carried by
that code value. Aggregate value origins remain a conservative union, including
origins from read-only sibling fields. An independent alternative counts only
where a writable reference may reach it: one that arrives as a pointer, slice or
nominal aggregate whose type reaches no writable reference, or as an `any` of one,
can be no store's destination and is admitted beside the named sources. A
separately known independent alternative is retained across control joins, local
copies, calls and selection of anonymous result positions. An optional empty atom
and an empty slice literal contribute no storage destination; a constructor
containing only such empty references preserves that fact. Only the optional atom
is exempt from exact source agreement. Explicit untracked conversion alone
supplies no origin proof, and does not erase another alternative's known
independent origin. A helper which needs parameter and module alternatives passes
both as explicit arguments and names both in its `from` clause. Calls reconstruct
those written sources; no body inference is introduced. A source a generic
instance asks nothing of, one not passed `inout`, adds nothing to that
reconstruction, so the result neither derives from its argument nor is a view of
it. A live local view records the binding it derives from and the fields it
reached that binding through; an `inout` or `sink` use of that binding, or of a
field of it that holds one of those fields or lies in one, is refused when the
view is read before being replaced. A binding that holds a reference into its own
storage lends the fields able to hold that reference together. A view replaced by
the result of the `inout` call itself ends at that assignment, except where the
call's recovery can `break` or `continue` past it. A deferred call on a return or
failure edge is checked against what is live on that edge, and no later statement
is a use there. A view no name holds is in use as well, until what it was
evaluated for is done with it. The source of a `for` is in use while the loop
runs: passing what it views `inout` or `sink` in the body is refused when a path
from the call reaches another iteration, or reads the loop's element where that
names the walked storage in place [1160]. An argument is in use until its call
returns, whether it is given by value or lent `inout` or `sink`, and an `any`
call's receiver is its first argument, so what it views is passed `inout` or
`sink` neither to that call, in either order, nor to a call nested in a later
argument; an operand of any other expression is held the same way while the
operands after it are evaluated. What such a view views is the storage under it: a
binding an address or a range was taken of, an array of it lent as a slice [0570],
and for a call result what each argument its `from` names views, with the binding
that argument is rooted in when the argument is a record or an array or is passed
`inout`. A pointer, slice or `any` given by value lends what it refers to and not
the binding that holds it; a reference only read out of a binding's field has
other storage under it and holds nothing here; and an address or range of one
field holds no other field of the same binding where fields alone reach both. A
module binding named through its module, `store.cells`, is the binding its own
name is [1420], here and in the test of one place passed `inout` twice [0900].
Volatile reference paths remain exempt [0850].

A match payload alias keeps its selected storage live even when the payload is
scalar and carries no reference. Both reads and writes use that storage; a derived
address or range, pending cleanup argument, or reachable inner-loop use also
extends its lifetime. A direct retag, replacement of a containing object, or an
`inout`/`sink` call that can replace it is refused until the last use. A directly
written case is selected before its payload initializers are evaluated, so reading
an old alias in those initializers is still a live use. A whole containing
construction also requires those aliases' last use before construction starts;
copy a needed scalar first. A computed value destination is formed in a temporary
and copied back once. Known address aliases participate in this local check.
Different fields and known array elements remain independent, and a fresh match
arm on a later outer-loop iteration creates fresh aliases. A computed-value
subject is instead copied once, and its aliases refer to that temporary; a copied
scalar payload value keeps no borrow of the original. Rebinding a pointer
descriptor does not replace the payload storage its earlier match selected.

A reference-free scalar operator result carries no reference origin [0840]. This
includes a saved `lenof` result: using that number after an `inout` use of its
source does not keep a view of the source alive. Operand checks and effects still
follow each operator's evaluation rules, including short-circuit joins; The
measurement of a fixed array and of a literal's length remain unevaluated [1820].
This value rule does not erase storage provenance: an address or range formed from
a selected place still derives from that place's backing reference, even when
reading the selected scalar would copy no reference.

A `caller` position is part of the complete structural function signature. Its
type is an ordinary nominal struct with exactly three fields, in order, `file_id:
u32`, `line: u32`, `column: u32`. Aliases retain that identity; other struct
identities remain distinct even when their shapes qualify. There is no parameter
convention or `escaping` modifier. It remains an ordinary runtime ABI position
after the compiler has filled it; source calls omit it, except to forward another
`caller` parameter by a named argument [1920]. `caller` is a contextual word
[1760] does not reserve, exactly as `range` is, and it is the modifier only where
a second name follows it: a parameter of that name writes `:` next, so `caller:
utf8` and `escaping caller: ptr u8` both declare an ordinary parameter spelled
`caller`.

A module binding is not subject to pre-use definite assignment: its value is known
when the compiler reads it [1460] [1940]; reference-containing module images must
likewise supply a valid non-null static image.

Decisions: D14, D31, D76, D134, D149, D189, D192, D220, D222, D223, D290, D291,
D292, D375, D445, D455, D1042, D1084, D1371, D5658.

## 8. GENERICS AND CONCEPTS

A concept lists the operations a type must have, a conformance says which
functions supply them for one type, and a generic function or type takes the type
as a parameter. A type satisfies a concept only because a conformance says so. The
productions are [1795]'s, the scopes [1840]'s, the instance a call makes [1800]'s
and the selection of `T.entry` [1920]'s.

**Concepts.** A concept is a type declaration whose entries are complete function
signatures over its type formals, with no default bodies [1230]. An entry's error
set is written out or absent, never `! ...` [1260]. A concept may name parents
after `is`; its conformance supplies only the entries it adds, so a type conforms
to each parent separately [1340].

**Conformances.** `T is C (label: value, ...)` registers one type against one
concept [1240]. An entry's label names a declared function whose signature is
exactly the entry's with the formals replaced; any other label gives one of the
concept's further type inputs. `through field` supplies each entry the list does
not name from the conformance of that field's type, the field standing in where
the entry takes the conforming type as a parameter; a routine that takes the
holder and returns the provider may stand where the field does, for entries that
take the holder by value. A conformance for a parameterized type writes its binder
in front and targets the whole type applied to that binder in order [1250]. The
key of a conformance is its type, its concept and the concept's other type inputs,
so one type may satisfy one concept more than once [1270]. A conformance may stand
in any module and takes no `public`; two for one key are refused, with no
precedence or override; and every conformance of every reached module is collected
before any generic call is checked [1280].

**Generic functions and types.** A type formal, `t: type`, may carry one
constraint, `is C`; a fixed formal, `fixed n: T`, is an integer known before the
program runs [1290] [1520]. Neither has storage or a runtime argument, and their
order among the parameters does not matter. The body calls an entry through the
formal, `t.entry(...)`. A generic function is not a function value: only a call
selects an instance, and the body is checked for each instance a call makes. A
call deduces every type and fixed formal or names every one [1300]; deduction
matches each written parameter type against the argument's type exactly, apart
from the outermost relaxation of [0440], and uses no return type, conversion or
search of the conformances. A type declaration with formals is a template whose
applications are positional and complete [1350]; a fixed actual is whatever an
array length may be [1790]. Each fully applied instance of a struct template is
its own type, whether or not its fields use every actual, and an alias application
is the type it expands to.

**Evidence and `any`.** A generic call passes, for each conformance its body uses,
a table of the type's size, alignment and the concept's functions in declared
order; those tables are the meaning of generic code, and specialization never
changes what a program does [1310]. `any C` is a pointer to a value and a pointer
to C's table for the value's type: a copyable value that carries its pointee's
origin and never copies the pointee [1370]. `any(pointer)` builds one, taking the
concept from its context or, with none, the one concept the pointee's type
conforms to; a read-only pointer builds none whose concept has an entry taking
`self: ptr mut t` [1380]. An entry is callable on an `any C` when its first
parameter is `self`, as `ptr t`, `ptr mut t` or, for a record, `t` by value, and
the hidden type appears nowhere else in it [1390]. A by-value `self` is copied out
of the data pointer when the call is made, and the implicit `self` takes part in
the `from`, `escaping` and origin checks as a written pointer argument does. A
call through `any C` is checked even in a program with no conformance of C, where
it compiles to a trap that never runs. An `any C` converts implicitly to `any P`
for each concept P that C builds on, directly or through other concepts, wherever
an `any P` is wanted; the result has the same data pointer, pointee and origin,
and P's table for the same type. No other two `any` types convert, and a slice or
array of `any C` converts to none. An `any C` is itself a provider of C and of
those concepts. `zeroable` is supplied by the compiler alone [0550], and `for`
over a struct or an `any C` uses the `iterable` that `core/iter` declares and no
other concept of that name [1320] [1810].

## 9. MODULES AND COMPILE-TIME CONFIGURATION

**Modules.** Every `.ldn` file directly inside one directory, a test file aside, is one module, and
those files share their declarations without importing anything; a subdirectory is
another module [1410]. `import a/b` finds the directory `b` in `a` under the
import roots, searched in the order given, the first that has the directory
winning, and binds the path's last segment as a namespace in the importing file
[1420]. Each module is loaded once, so import cycles are legal. The namespace is
not a value, a type or a place: its first selection names a public declaration of
the module. `as` binds another name instead [1430]; an import binds the whole
module and never a list of its names [1440]; and imports come before every
declaration, belong to their file and are not re-exported [1450]. The library the
compiler ships with is one more root, and `core`, `numeric`, `strings`, `hosted`
and `platform` come from there alone; an import outside its target's scope is
refused by name [1480]. `compiler`, `assembler` and `linker` are always present
and cannot be declared, bound by an import or imported [1560].

**Compile time.** Nothing of a program runs while it is built [1540]. `fixed if`
selects which module-level declarations exist in a build: every arm is parsed,
except that a file of an imported module that holds, after its imports, nothing
but one arm for another system is read only to that arm's end and left out; only
the selected arm's declarations join the module, and an arm opens no scope [1500].
Its condition is a closed fold over literals, compiler facts, options, unary `-`,
integer `+ - * / %` without overflow, comparisons, `not`, `and`, `or`, and
`sizeof` and `alignof` of the predeclared scalar types.
`compiler.assert(condition)` is a module-level directive that stops the build when
its fixed condition is false [1510]. An `option` declares a `bool` or integer
build switch with a default; option names are global to the program, each declared
once, unconditionally, at module level, and read only in fixed conditions, option
defaults and assertions [1530].

**Tests.** A file named `*_test.ldn` joins its module only under `refine test`. A
test is a module-level `test_` routine of one, with no generic parameters, one `inout`
parameter and no results; a declared error it returns fails it; another shape is refused.

**Packages.** A directory, or a tree fetched from `host/owner/name`, whose `landin.package` names
it `owner/name` is that package; a root `owner/name=DIR` serves its imports alone. Its modules
import only it, the library and its `needs`; a nested manifest's directory is another package.

### [1940] A module value is known when the compiler reads it

A value at module level must be known when the compiler reads it, because nothing
runs before the entry point [1460]. Known is: a literal, 'true', 'false', an
operator of [1820] applied to those, and a name bound to a module binding whose
value is known. Not a call. There is no compile-time execution [1540], so a call
is not a value the compiler holds, and it is refused as the construct it is rather
than as a type error [1830]. A compiler fact the build holds [1500] is known as
well: a module image may read a bool or integer fact, or an atom fact compared
with one of its atoms, as the value configuration found. Ordinary integer `+`,
`-`, `*`, `/` and `%` in a module image fold in the signed range from `-(2**64 -
1)` through `2**64 - 1`, independently of the host and destination width. Every
intermediate must fit that fold range; the final image must fit its declared or
inferred integer type. Thus a module binding `value: u8 = 200 + 100 - 100` holds
200 even though its intermediate 300 does not fit u8. Its individually written
literals still need their ordinary type context. A fold beyond the kernel range or
a final image outside its destination range is refused: [0300]'s trap has no
runtime moment before entry [1460]. Inside a body ordinary arithmetic retains the
operand type's width and traps on overflow, so the same u8 addition traps before
its subtraction is reached. Wrapping arithmetic, bitwise operations, shifts and
explicit conversions keep their own type-dependent rules. An array length [1790]
and an option [1530] have folds of their own. A decimal float literal, its unary
minus, `zeroed`, and the named infinity and NaN are known as a module scalar or
aggregate-field image, and so are `+`, `-`, `*`, `/` and comparisons over
module-known f32 and f64 values, including scalar and aggregate images. The
target-neutral folder evaluates IEEE carrier bits with bounded integer work; it
does not use the compiler host's floating-point operations as language semantics.
A module is a set [0130], so one module value may name another written below it. A
chain of them that comes back to where it began is refused, and the report names
the declaration the chain came back to. A name another module exports, written
through that module's name, `limits.size`, `colours.green` or `sizeof
shapes.pair`, is the same name: resolution binds it to the declaration itself, so
it is known exactly when the unqualified name is known in its own module, in a
scalar value, an array or record image and a measurement alike, and it selects no
storage. The whole program is one set of modules, so a chain may pass through
several of them, and one that comes back to where it began is refused at each
declaration on it, in whichever module that declaration is. What has no value
before the entry point is refused whichever module it comes from, each saying why:
a field of a record image or an element of an array image reads storage, a call
runs a routine, and an address needs a data relocation no backend emits. A `mut`
module value is known by the image it starts with, here or in another module,
since nothing has written it before the entry point; inside a body it holds what
was last written and is not known. A distinct type's flags combined with `|`, `&`,
`^` and `~` [1890] fold through its base at the base's width, as its conversion
does. A declared function is a compile-time-known code address. A module function
binding may name one directly, or another module function binding whose static
chain reaches one; a chain that returns to itself is refused like any other
module-value cycle. Function code addresses have no all-zero value, so a
function-valued module binding must write an initializer. A function field in a
static struct or selected variant image is a target-neutral relocation to such a
declared routine, not an integer fold. Copying a complete module struct image
copies that relocation while retaining distinct storage. A module aggregate whose
active all-zero shape contains a function field must therefore write an explicit
static image too.

A contextual text literal is also known. A `[]u8`, `utf8` or `utf16` module image
is the base of its read-only datum and its decoded code-unit length; a `cstring`
image is the base relocation alone. Each datum has exactly one trailing zero
element excluded from a slice length. It is an address relocation rather than an
integer fold or code run before the entry point.

An atom-valued module binding must name an initializer. There is no zero atom, and
the zero carrier pattern reserved by [1980] is not a source value.

A scalar module binding with no value is known too, and what it holds is zero,
false for a bool. The assigned-before-use rule [0080] [1910] does not apply at
module level. So 'mut counter: u32' is module state a function updates, and
reading it before anything writes it reads zero rather than being refused.

Decisions: D136, D162, D167, D175, D202, D224, D302, D437.

### [1970] The first hosted path has one entry shape

A hosted program has one entry shape: a public function named `main`, with no
arguments and the one named return `code` of type `i32`. Its declaration therefore
starts `public main: () -> (code: i32) =`. The returned code is passed to the host
as the program's status through the system C ABI [1650], WASI's exit
operation or the browser entry's return value. Any other `main` is refused.
Arguments reach the program through its hosted world.
On a C host `argc` and `argv` are what
`_landin_host_initialize_arguments` hands that world [1650]. A firmware
program does not use this rule; its build description names the entry [1650]. The
hosted entry is infallible: this boundary has no host mapping for a declared
Landin error. In a rooted program, only a declaration in the designated entry
module can satisfy this shape. A reachable imported module's `public main` is an
ordinary public function and is never selected as the executable entry. Beside the
selected entry, a bodyless `extern(c) link(symbol: "main")` of `(i32, ptr ptr u8,
ptr ptr u8) -> i32` is admitted as C's view of the same symbol; it is how
`platform/linux`'s process entry calls `main` under a static Linux link, which
passes the returned code to `exit_group`. The entry may spell the link name it
has, `link(symbol: "main")`; the prefix changes nothing, and any other symbol on
it leaves the program without an entry, which is refused. A `public main` in the
entry module that is not this shape is refused when the program is checked or
emitted as assembly, as when it is linked.

Decisions: D279, D443, D1113, D6794, D6795, D6796. Diagnostics: L0502.

## 10. LOW-LEVEL AND CONCURRENCY PRIMITIVES

`ptr T` holds the address of a `T`; `addr place` takes an address and `p.val` is
the place pointed at [0430]. Permission is shallow: a read-only binding or
parameter protects the value it holds, not what that value refers to [0450]. There
is no null [0480] [1870]. `ptr(integer)` makes a pointer whose type comes from its
context, and one so made has no origin and is not tracked [0460] [0470] [0810].
Pointers have no arithmetic [0500].

A volatile access is an operation, not a pointer type, and sits outside the borrow
rules and every aliasing assumption [0850]; [1990] gives it, the atomic
operations, the barriers and the events that order two CPU execution contexts.

What each paragraph below leaves to the selected target is in
[`spec-targets.md`](spec-targets.md).

### [1975] The selected hosted C boundaries

`extern(c)` selects a function convention, not an import or a visibility. Without
a body the declaration imports a linked C routine; with `= body end` it defines a
C-convention routine in Landin. A definition may be private (for example a
callback) or `public`. A `link(symbol: "foreign_name")` annotation may follow
`extern(c)` before the declared name, or stand alone before a native function's
declared name [1610]. It selects the linker identity, not the Landin lookup name,
signature, convention or visibility. In particular, the standalone form keeps the
native Landin convention and still requires the ordinary `= body end`; `link`
never implies C. The decoded link name has the precise safe ASCII shape
`[A-Za-z_.$][A-Za-z0-9_.$]*`: its first byte is a letter, underscore, dot or
dollar, and only a later byte may additionally be a digit. Whitespace, `@`
suffixes and arbitrary assembler expressions are outside this form.

A C function type is `extern(c) (parameters) -> returns`. Convention and variadic
status are part of recursive function identity wherever a function is carried,
including nested fields, parameters, results, generic actuals, static images and
indirect calls. Neither matching machine widths nor `layout(c)` makes a Landin
function a C callback. Function values are code addresses; `ptr handler` instead
addresses a stored function value.

A known integer-to-pointer construction whose value is zero after target `usize`
conversion is refused, including a closed folded expression. A dynamic
construction tests the converted address for zero and traps before producing a
pointer; this check remains in `unchecked`. Integer construction still loses
origin, not non-nullness. Foreign nullable data pointers use a named one-atom
pointer union and exhaustive `match`. Absent allocator backing uses that same
ordinary union discipline, never a forged `ptr(0)` or `ptr(1)` allocation.
`core/mem.detach` reports `not_empty` for a nonempty prefix and `empty` for
already absent backing; a successful release clears backing to its atom.

This paragraph continues in [`spec-targets.md`](spec-targets.md): the platform's
symbol prefix, which symbols a program exports and how names that collide are
qualified; a C function value made from an address, what a C signature admits,
including which targets require fixed arity; the selected C ABIs, their
`compiler.c_*` facts,
`platform/c`'s aliases and each ABI's transport; the binding generator's contract;
and hosted start-up, foreign failure detail and the host library.

### [1990] Firmware and machine directives have explicit target contracts

`extern(interrupt)` and `extern(naked)` are distinct structural function
conventions, separate from ordinary and C functions. Definitions are nongeneric,
have exactly `() -> none`, and declare no error set. Machine conventions are also
available in function types. Values retain that exact convention through
assignment, parameters, aggregates and generic matching. Taking their function
value is allowed; converting to ordinary/C convention or calling it with ordinary
source call syntax is refused. A vector reference is a machine entry, not such a
call. Interrupt bodies may call ordinary functions and must handle any declared
failure locally. Traps still trap. There is no implicit keep attached to either
convention.

A naked body consists of one `assembler.block` statement. It has no compiler
frame, saved registers, local bindings, ordinary source calls, source branches,
cleanup or implicit return. Its text may contain labels, explicit branches and
machine return instructions; an appended trap handles fallthrough. The programmer
owns stack selection, alignment, callee saves, r9/r11 obligations, LR/EXC_RETURN
and any calls written in the assembly. A naked selected entry runs after compiler
reset initialization; it does not replace the reset loader. This is the explicit
exception to [1550]'s frame guarantee. It does not permit an ordinary routine to
omit its frame.

`assembler.block` takes a quoted or raw fixed text literal in a routine body,
optionally followed by operands [1630], and nothing else: a positional value after
the text is refused, though the grammar derives one as an ordinary argument. The
fixed text is not a runtime argument. [1820]'s `arguments` derive operands after
any call's positional arguments, because which callee a name denotes is not the
grammar's to say; the checker refuses them on every call but `assembler.block`. A
module tool directive takes expressions only.

An operand is `in name: type at register = expression`, `inout name: type at
register = expression`, `out name: type at register` or `out _ at register`. Its
name is its `{name}` template slot and, for an output, its result field; it
declares nothing any scope can see, and two operands of one block cannot share a
name. Its type is an exact enabled integer scalar no wider than one register of
the target, or `f32` or `f64`: not bool, a pointer, a distinct type or a type
formal. An integer is placed at an integer register or `general`, a float at a
float register or `float`, and a profile with no float registers refuses a float
operand. An input is evaluated once, in written order, before the block, in the
declared type's context; a narrower integer is zero- or sign-extended to the full
register as its type says, and a float occupies its register's low bits at its own
width. An output takes the low bits of its register. `inout` passes its input in
and its output out of one register, and its output has its input's type. A block
with no named output is `none`; with one, it is that output's scalar; with more,
it is the anonymous aggregate of [0990] whose fields are the named outputs in
written order. Binding, assignment, destructuring, and discard [1020] treat that
value as they treat a call's, and a block that gives a value is not a statement on
its own [1810].

The explicit memory operations [1620] are compiler members, not callable values,
and each evaluates its runtime arguments once, left to right. An atomic operation
takes a pointer to exactly `u8`, `u16`, `u32` or `u64`, a `ptr mut` when it
writes, and its orders as the fixed atoms `compiler.relaxed`, `compiler.acquire`,
`compiler.release`, `compiler.acq_rel` and `compiler.seq_cst`, written in place.
`compiler.atomic_load(p, order)` admits relaxed, acquire and seq_cst, and
`compiler.atomic_store(p, value, order)` relaxed, release and seq_cst.
`compiler.atomic_exchange(p, value, order)` and `compiler.atomic_add(p, value,
order)` give the previous value under any of the five, the stored sum wrapping
with no trap. `compiler.atomic_compare_exchange(p, expected, desired, success,
failure)` gives the observed value and stores `desired` exactly when that equals
`expected`, never failing spuriously; `success` is any order and `failure` is
relaxed, acquire or seq_cst and no stronger than it.
`compiler.thread_fence(order)` takes acquire, release, acq_rel or seq_cst;
`compiler.compiler_barrier()` orders the compiler alone and emits no required
instruction; `compiler.device_barrier()` and `compiler.completion_barrier()` are
the target's full data ordering and completion barriers. Each access needs the
natural alignment of its width and traps before the access otherwise, in
`unchecked` too. Every participant uses one width and address for an atomic
object, and an overlapping ordinary or differently sized access is not an atomic
access to it. A wrong type, permission, arity or order, and a target without the
operation, are refused; none has an error result or a library fallback.
`compiler.volatile_load(p)` and `compiler.volatile_store(p, value)` each perform
exactly one access of the scalar's width, never removed, duplicated, merged,
widened or split, and `compiler.register_read` and `compiler.register_write` one
of a register image [0740]. Each operation of this paragraph is a full compiler
memory boundary.

A CPU execution context is a thread or an interrupt handler, and within one,
evaluation order is sequenced-before. Two accesses conflict when their bytes
overlap and at least one writes; a data race is a conflicting pair in different
contexts that happens-before does not order, unless both are atomic accesses of
one object. Happens-before is the transitive closure of sequenced-before and of
these edges: a release write to an acquire read of that write, or of a
read-modify-write that follows it with no plain store between; the same through a
release fence before the write or an acquire fence after the read; successful
thread creation to the new thread's first action, and a thread's completion to the
return of its successful join; and a critical section that masks interrupts, which
orders its ordinary accesses with those of the handlers it excludes. Relaxed gives
atomicity and one coherent modification order for each object, and no edge;
acq_rel acquires and releases; a seq_cst load acquires, a seq_cst store releases,
and seq_cst operations and fences have one total order consistent with
happens-before. A fence that observes nothing, and a volatile access, synchronize
nothing. A race is outside the deterministic-value guarantee and is not undefined
behaviour: its bytes come from actual writes or the prior contents and may tear,
and it gives the optimizer no licence.

This paragraph continues in [`spec-targets.md`](spec-targets.md): the firmware
entry request, the image, its vector table, reset and exception entry on each
target; each target's register table, the rules its assembly text is held to and
the boundary a block is to the compiler; and the `link(...)` placement annotations
with what the linker is given.

Decisions: D227, D244, D248, D630, D1662. Diagnostics: L0344.

### [1995] A stack switch resumes another stack, and every frame checks its stack

Fibres are a library, `core/fibre` [1675], written over two stack builtins. This
paragraph says what the builtins do, where a fibre may give the core away, and
what a routine owes the stack it runs on.

`compiler.stack_prepare(stack, entry, argument)` takes a `[]mut u8`, a function
value of type `(argument: usize) -> noreturn` and a `usize`, and gives the `usize`
stack pointer a later switch resumes. It aligns the top of `stack` down to the
target's call alignment and lays a first frame that, when resumed, calls
`entry(argument)`, ends the frame-pointer chain and its unwind information there,
and holds the stack's limit: the slice's base plus the target's margin. A slice
too small for that frame and the margin traps `stack_exhausted`.
`compiler.stack_switch(save, resume)` takes a `ptr mut usize` and a `usize`.
It saves the callee-saved registers, frame pointer and limit, stores the stack
pointer through `save`, resumes `resume` with its limit and returns when the saved
context resumes. Both evaluate arguments once, left to right. Arguments outside
this contract and targets other than native machines and
[`wasm32-browser`](spec-targets.md#browser-execution) are refused.

A switch is a full compiler memory boundary: no ordinary access is carried across
one in a register. A fibre gives the core away only inside a call to an entry of
the provider that runs it, and a provider states which of its entries may switch;
one that does not wait never does. The fibres of one provider are one CPU
execution context, a switch is sequenced-before within it, and a fibre does not
move between threads. Threads are not a provider of `core/fibre`'s concepts.

The check every frame makes of its stack once a program prepares one, the
`stack_exhausted` trap, where each target keeps the current stack's limit, and
which stack pointer a prepared stack runs on, are in
[`spec-targets.md`](spec-targets.md).

Decisions: D227, D446, D450, D453, D472. Diagnostics: L0344.

### [1996] Each thread has its own instance of thread storage

`link(thread)` before a module binding gives it one instance in every thread
[1615]. A thread's reads and writes, its `addr` and its `inout` arguments reach
that thread's instance and no other; the instance begins zeroed when its thread
begins, so the binding is `mut`, takes no value and has a type with a zero image.
It places no routine and takes no `symbol` or `section`, which would name or place
one instance for every thread. Every name of a shared binding is placed.

An instance's address is valid while its thread runs, which is as long as any
frame of that thread lives, and the origin rules treat it as a module binding's:
it may be passed, returned and kept in the thread's frames, and in its thread
storage only as an integer, since thread storage holds no pointer. A store of it,
or of a reference the body took from it, into a module binding without
`link(thread)` is refused, since every thread reads that binding. Keeping it
anywhere else another thread reads it after the thread has ended is the program's
to avoid, as for any pointer a thread hands another.

Where each target keeps a thread's instance is in
[`spec-targets.md`](spec-targets.md).

Decisions: D496, D505, D772. Diagnostics: L0314, L0328, L0347.

## THE DECISIONS THIS DOCUMENT TOOK

A rule above transcribes the tour or decides what it left open. Each decision
under `docs/decisions/`, [indexed by subject](docs/decisions.md), gives the
prior wording, choice, reasons, alternatives and pinning fixture. Only new
evidence can close a decision. Implementation alone leaves it open.

Decisions: D6566 (CSV), D6567 (TOML), D6568 (leap seconds), D6569 (conversion).
