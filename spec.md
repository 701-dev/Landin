# The Landin specification

> **You probably do not want to read this.** It is the normative reference:
> grammar, rules and recorded decisions, written to settle questions
> exactly, not to teach. Nobody reads it from the top. To learn Landin,
> read [the tour](tour.md); to write a program,
> copy one from [the examples](examples.md); if you know C, start with
> [Landin for C programmers](docs/from-c.md); for the library's calls, see
> [the library reference](docs/library.md).
>
> Come here with a number. The tour ends many entries with
> "Exact rules: spec [NNNN]", and a compiler message names the paragraph it
> enforces; follow that number to the one paragraph you need.

This is the normative document. `tour.md` explains the language and this
says what it is; where the two could be read differently, this one decides.
It is deliberately partial and it grows one slice at a time, so it says what
is true today rather than what is intended.

Three things are in here and the difference matters.

**The grammar of the enabled kernel**, [1740] to [1830], covers the
constructs the compiler enables today and nothing else, so that what a
program may say and what the compiler will accept are the same sentence. A
construct `tour.md` describes and this grammar omits is not enabled yet, and
the compiler says so by [1830] rather than guessing.

**The rules the tour left unsaid**, [1840] to [2000], are not about the
kernel and they will not be deleted as it grows: that a comparison yields a
bool, that an immutable binding may not be written, that a name must be
assigned before it is read. The tour teaches by example and a tutorial omits
what a reader supplies for themselves, so each of these was found by an
implementation needing a rule and finding none. Each cites the sentence it
derives from.

**The decisions this document took** are the register after them. A rule in
either part above is a transcription of something the tour already decided or
a decision taken because the tour said nothing, and a reader cannot tell the
two apart by reading one; the decisions are named in the register, each with
the alternative it was chosen over and the fixture that pins it.

All three are ordered by subject, and the numbers are not. An id is a stable
citation anchor and never moves, so [1950] sits beside [1890] because both
say what an operator takes, and D1 sits beside D233 because both say what a
declaration introduces. What is read first and what was found first stopped
being the same thing.

## THE GRAMMAR OF THE ENABLED KERNEL

The notation is ordinary: a name in lower case is a rule, a quoted word is
itself, '?' is optional, '*' is none or more, '+' is one or more, '...'
between two quoted bytes is every byte from one to the other, 'any byte' is
exactly that, and parentheses group. 'any Unicode scalar' denotes the
shortest-form UTF-8 encoding of one scalar value, subject to its stated
exclusions. Nothing here is a parser generator's input. The parser is hand written, and this is the agreement it is written
against.

The rules come in two layers, and the difference matters. The lexical layer
reads bytes. identifier, keyword and literal each produce one token; space,
line_end and comment produce no token at all and are discarded where they
are found; the rest of that layer spells out part of one of those and
produces nothing of its own. Every other rule reads the tokens that remain,
and a quoted word or sign in one of them stands for the single token
spelled that way. A quoted word is not thereby reserved: when [1760]'s
keyword rule omits it, the token is an identifier whose spelling the
enclosing production recognises. Thus 'of', 'lenof', 'offsetof', 'variant', 'caller', 'range', 'arena', 'concept',
'is', 'as', 'option', 'compiler', 'assembler', 'linker', 'c', 'layout',
'packed', 'at', 'u8', 'u16', 'u32', 'u64', 'link', 'symbol',
'align', 'section', 'region', 'keep', 'thread', 'boot_stage', 'vector',
'interrupt', 'naked',
'noreturn',
'distinct', 'out', 'into', 'held' and 'through' remain identifier tokens everywhere
their contextual productions do not meet them. D225 reserves control words
in every position, including ordinary name positions. The `packed_unsigned`
production names contextual representation widths; it does not expand the
ordinary scalar family.
D202 separately reserves the three tool names as declaration/import bindings;
that semantic reservation does not turn their tokens into keywords.
A token is as long as it can be, comments excepted, whose
opener decides [1780]: 'inc' followed by 'x' with nothing between them is
the one name 'incx', which is why [1750] says what separates two tokens.

### [1740] A source file is an import prelude and declarations in any order

A source file is a possibly empty import prelude followed by declarations in
any order. All reached source files together are the program.
Declaration order does not affect name lookup inside a module [0130]:
names are collected as a set, and a name may be used above the line that
introduces it. Active `linker.library` directives retain canonical
source/declaration order for archive resolution (D202). 'public' rides on a
declaration and not on a statement [0090]: what a module exports is decided
where the module is written, never inside a body.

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

### [1750] A source file is bytes

A source file is bytes, a line ends three ways, and space
separates tokens.
A span in a diagnostic names a byte, and every later stage must be
able to point at the same one, so the lexical rules are written
over bytes. A line ends at LF, at CR followed by LF, or at a CR
that is not followed by LF, and a file need not end with one at
all. Text inside a literal or a comment may be any UTF-8 [0260];
nothing outside them may be.
Space is a space byte, a tab, a line end or a comment [1780], and
any run of them may sit between two tokens. Two tokens whose
spellings would run together into one longer token need at least
one, which is the whole of the rule: 'mut x' is two tokens and
'mutx' is one name. Otherwise space carries no meaning, and no
rule below this layer mentions it. A line end therefore never
terminates a statement: when the token after it can continue the
expression or selection before it, it does. This is [1060]'s
one-line rule read from the other direction. One `(` is read by where it
stands: a `(` that begins a line, and whose matching `)` is followed by
`:=`, begins [0990]'s destructuring binding rather than a call of the line
above, because a call is no place and that reading could never derive.

```landin-grammar
space       ::= " " | "\t" | line_end | comment
line_end    ::= "\n" | "\r\n" | "\r"

```

### [1760] Identifiers are lower case, and no identifier is a keyword

Identifiers are lower case, and no identifier is a keyword.
Every name in the language has this one shape: types, functions,
bindings and fields alike, which is why the tour never needs to say
which case a thing is written in.
Two rules narrow it. A word the keyword rule spells is that
keyword and never a name, so 'if' is not available as a binding;
that one is the tokeniser's. The other is in the rule itself: a
name that starts with '_' needs something after it, so the lone
'_' is the discard of [1020] and nothing may be called it. The kernel
reserves fifty words; the reserved set of the whole language is larger, and each word joins it when its construct is enabled in the
language. Once reserved, it is a keyword in every program, even one that
does not use that construct. Type names are not among them: u32 and bool
are names the kernel predeclares, and a program may declare the same
spelling [0120]; [1790] says which of the two a type position names.

Control words cannot name bindings, types, functions, parameters, results,
fields, atoms, import bindings or loop and block labels. In particular, `begin = 10`
and `begin: i32 = 10` are invalid; `(begin)` is not an identifier escape.
A longer spelling such as `begin_value` remains an ordinary identifier.
D225 records the reservation and its compatibility consequence.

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

### [1770] The kernel's literals include characters, floats and text

The kernel's literals are integers, floats, characters, quoted text,
the two booleans, and contextual `zeroed` and `uninit`.
Integer literals are untyped and take
the type of their context [0190], defaulting to i32 with none [0200]; the bases
and the separator are [0220]'s. Each integer digit run starts and ends in
a digit of its base; any internal run of underscores separates digits.
A number ends where its spelling ends: a letter, digit or underscore
directly after one belongs to it, so `1u64` or `1.5f32` is one malformed
literal rather than a number and a name (D245).
`uninit` is D152's restricted private inline-array field initializer; it
reserves storage without assigning an item image. It has no stand-alone
value type. `zeroed` has no type of its own: [0540] gives it
the all-bits-zero image of a directly supplied initializer, assignment or
field-label context. D27--D30 establish fixed-array contexts, D39--D43 scalar
contexts, D49 and D57--D59 whole array-field and ordinary-struct contexts,
D62 the depth-one indexed field place, D64--D67 labelled struct fields and
static images, D75/D76 variant-bearing struct storage and case payloads, and
D87 depth-one nested ordinary storage. It remains refused
where no enabled construct supplies that context. D161 admits [0260]'s quoted
literal when its direct context is a read-only `[]u8`; the unescaped source
content is UTF-8 [1750], and [0270]'s byte escapes are decoded into that view.
Raw text [0280] takes the same direct byte-slice context by D164, but interprets
no escape and removes a line-leading closing delimiter's indentation. The
maximal opening quote run chooses the delimiter width; only a later run can
close it. Adjacent quotes therefore cannot encode an empty raw literal.
Intervening line endings remain content under D164; empty text uses `""`.
D181
adds `utf8`, `utf16` and `cstring` contexts and makes `utf8` the contextless
default. A scalar escape is encoded as UTF-8 or UTF-16 for those views; a byte
escape remains exclusive to `[]u8`. D162 admits
[0210]'s decimal float with [0220]'s optional exponent. D166 adds [0230]'s
hexadecimal fraction and required binary exponent. D167 admits [0240]'s
type-qualified `infinity` and `nan` values for f32 and f64. D163 admits
[0250]'s single-quoted character as exactly one Unicode scalar value of fixed
type `u32`. A raw scalar is shortest-form UTF-8; [0270]'s simple escapes and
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

### [1780] A comment ends a token, and its opener says which kind it is

A comment ends a token, and its opener says which kind it is.
The three forms are [0010], [0020] and [0030], and their openers
share a prefix, so length cannot tell them apart: the longest
opener decides. '--(' opens a block comment, '---' a doc comment
and '--' a line comment, and the form so chosen decides where the
comment ends rather than the rule that a token is as long as it
can be. A line or doc comment ends at the line end. A block
comment ends at its own ')--', so it may sit between two tokens on
one line, and it nests: a ')--' closing an inner one does not
close it, which is why commenting out a region that already
contains one is not a trap. One never closed runs to the end of
the file and is reported there. A comment is space [1750], so it
may appear wherever a space may.

```landin-grammar
comment       ::= block_comment | doc_comment | line_comment
block_comment ::= "--(" block_item* ")--"
block_item    ::= block_comment
                | any byte that begins neither "--(" nor ")--"
doc_comment   ::= "---" (any byte except line_end)*
line_comment  ::= "--" (any byte except line_end)*

```

### [1790] A binding names one thing, and says how much it may change

A binding names one thing, and says how much it may change.
The full form, the inferred form and the mutable form are [0040],
[0050] and [0060]; a binding with no value must be assigned before
it is read [0080]. A binding, a field and an atom declaration name one
thing each (D1656); [0100]'s shared form is left to parameter, named-return
and payload lists, which write several names of one type. The kernel's types are the thirteen scalar names, atom sets, fixed arrays,
pointers, slices, D145's `any C`, function types with their complete declared
error sets, and what [1795] declares from them: aliases, named ordinary structs and D74's named
variant-bearing structs. `mut` in a pointer or slice type records permission to
write the pointee or viewed elements [0430] [0570]; it is independent of a
binding's `mut` [0070].
Enabled runtime leaves are scalar, atom set, reference, function, fixed array or D147's
erased pair; ordinary and variant-bearing structs compose those leaves
recursively. A pointer is one
target pointer-width carrier and a slice is its non-null base plus a `usize`
length. Neither has an all-zero value [0540]. A function type is written with
[1800]'s signature syntax. Its parameter and return names describe positions and
declare nothing; only a function declaration opens [1840]'s signature scope.
The other TYPES YOU DECLARE
remain deferred. A type position holds a name either way. The kernel
predeclares the thirteen scalar names and the three text-view names; the
grammar spells these out because a program need not declare them itself.
They are in no scope of [1840] and [1760] does not reserve them, so a program
may declare the same spelling. A type position that spells one is looked up
lexically like any name, and the nearest visible declaration of that spelling
is what the position names, whatever it declares (D1260): a type declaration
or a type formal gives the position its type, and a function, binding,
parameter or any other declaration is no type, so the position is refused
with L0338 as any name that is not a type is. The lookup does not continue
outward past it, as [0140] has an inner name hide an outer one. Only when
nothing visible declares the spelling does the position name the predeclared
type. A call or value use of the spelling resolves the same way: a visible
function named `u8` is what `u8(v)` calls, and `u8(v)` converts to the
predeclared `u8` [0700] only when nothing visible declares `u8`. A function
named `u8` therefore cannot write `u8` in its own signature, and no type
position its name reaches can; a module that wants both gives the function
another name.
An array [0520] is a type position too, and its length is part
of it. D136 folds the bound expression from integer literals, fixed formals,
unary `-`, and the target-independent binary arithmetic `+`, `-`, `*`, `/`
and `%`; D438 adds immutable module integers, D1321 compiler facts and
`sizeof` of a scalar type, and D1340 `alignof` of a scalar type, each at the
selected target's value. A type application's fixed actual folds the same
expressions with the same refusals (D1663), so `buf(compiler.word_size)` is a
type as `[compiler.word_size]u8` is; an argument written as a lone name is
read as a type reference, and checking takes it as the fixed formal or module
integer it names when that is what it names.
The element is a type like any other. A parameterized alias or nominal struct
is a type position through its fully applied positional application. D135
substitutes an alias during checking; D137 interns a struct application by its
template and normalized actual tuple, then checks the substituted field shape.

A binding, a parameter, a named return and a field declare a type, and
there [0640]'s atom union may be written in place: `mode: read | write`.
It is the same structural set a type declaration of that union names, so the
two are one type and either may be written where the other is (D216). It
includes D189's pointer union, `absent | ptr node`, and since `ptr` binds
tighter than `|`, `ptr a | b` is that union of `ptr a` and `b`. A function
type's parameters and returns are declared too. Everywhere else a type is
written, as an array's or a slice's element, as a type argument, a
`distinct` base or a conformance's target, a union needs that declaration's
name, and the one refusal says so. `sizeof`, `alignof` and
a labelled argument read `a | b` as [1820]'s alternation, and a union there
is refused the same way.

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

### [1795] Type aliases and declared identities

A type declaration without a body or `distinct` names an existing type.
[0120] declares a type like any other value and [0650] writes
'distinct' to make one that is not the type it was written from.
D15 reads the second as deciding the first: without that word a
declaration gives an existing type another name and the two are
one type everywhere. A struct body [0670] has no existing type
to alias and introduces the nominal type [0710]. It is written `struct`, a
field a line, and `end` (D1657): a parenthesised field list is a parameter,
result or payload list, never a type declaration, so `(` after `type =` begins
a function type and nothing has to look past its `)` to tell the two apart.
Without formals its identity
is this declaration's empty-actual instance. With formals, D137 makes each
fully applied normalized actual tuple a distinct instance of this declaration;
an alias of either keeps that same identity. Every alias chain has to reach a scalar type, atom set, fixed array, function
type or struct body. A chain that comes back to an alias in the chain
reaches no type and is refused at that declaration.
A declared type name is an ordinary declared name, so one
declaration per name per scope [1850] and a name that names
nothing is refused [1860] both hold for it unchanged. A predeclared name is in
no scope, so declaring its spelling duplicates nothing; [1790] says which
meaning a type position takes.
There is no range subtype (D1661): `T range a .. b` after a type
declaration's base type is refused as L0696, naming a `distinct` type over
the base and a function that checks the range [0660]. `range` stays a word
[1760] does not reserve.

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

### [1800] A function is a value with a body, and its returns are named

A function is a value with a body, and its returns are named.
'=' opens the body and 'end' closes it [0870]; a body that is one
expression still takes an end, and the expression fills the named
return [0880]; every named return must be assigned before the
function returns [0930]. The parameter conventions [0900], `escaping` [0780],
`from` [0790], `caller` [1040] and generic parameters [1290] have their parser
and resolution foundation on
a declared routine. Its complete signature scope collects type/fixed formals,
runtime parameters and named returns before resolving any type; runtime
formals alone make the runtime signature. `escaping` precedes an explicitly
written convention, and both precede the parameter name (D140). `escaping into
p` names the parameter whose storage may keep this one (D445); `into` is a
contextual word [1760] does not reserve, a target only when a second name
follows it, so a parameter may still be called `into`. Its name is associated
with a runtime parameter position as a `from` name is, and the parameter it
names may stand earlier or later in the list (D455). A parameter without a
convention is read-only, and `in` is never written (D1655). Each `from` name is retained in written order and associated with
the correspondingly labelled runtime parameter position. A name written `held
p` says the result is what `p` holds rather than a view of it (D1369); `held`
is contextual in the same way, the word only when a second name follows it. For every returning
edge that actually carries a tracked reference, the reference-origin pass checks
its source set against exactly that ordered list; [0480]'s provably empty
optional arm has no reference or origin to compare. Unknown, duplicate, missing
and extra sources are rejected. A generic template has no standalone
function value or IR item. D138's first executable increment deduces a direct
type formal or exact `[n]t` shape from context-free runtime argument types,
interns the concrete routine instance, and emits that instance rather than the
template. An explicit static tuple names every compile-time formal.
Positional arguments fill runtime parameters only and precede the labels
[0980], including static labels (D6305).

The return form `noreturn` excludes every reachable successful return and
fallthrough. An ordinary Landin routine with this form may declare errors
[0940]. Its only exits are divergence and checked failure. In a block that
owes a value, `try` of such a call ends the path without supplying a value
[1030]. A recovered call continues only through its handler. Failure runs
the ordinary failure cleanups [1100] (D6304).

An enabled nongeneric signature takes values
including function values, hands one or more named values (or none) back, and
optionally declares [0940]'s payload-free atom error set. A standalone
`link(symbol: text)` may precede the name of a native function declaration, but
does not change this signature or convention and does not make its body
optional [1610]. A function type
reuses the nongeneric `signature` production but has no body. Its labels are
type description only and do not declare parameters or named returns.

A function value names a declared function; there is no anonymous one
(D1654).
A body is one block. Its statements run in source order and an optional final
expression fills the one named return or the complete anonymous aggregate of a
multiple return list. A final `if` or `match` whose every answer is a call
that does not return answers nothing and is a statement, whose arms assign
the named returns (D431). One token past
 a leading name decides
between a first statement and a direct expression: ':' opens a binding and an
assignment operator opens an assignment; anything else means the body begins
with its value. A
function returning none has no expression form, because there is no return for
one to fill.
An unguarded `return` has no fallthrough edge, so it can end a statement-only
block but cannot be read as the prefix of that block's final expression. This
also keeps `return 1` the refused payload spelling [1810]. A guarded return may
prefix a final expression because its untaken edge continues.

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
destructured_field ::= identifier (":" (identifier | "_"))? | "_"

```

### [1810] Statements do one thing each, and only exits carry 'when'

Statements do one thing each, and only exits carry 'when'.
Assignment is a statement and never an expression [0390]; there is
no '++', and 'inc' and 'dec' are statements too [0400]; discarding
a result is written out [1020]; the one-line form of every
construct is [1060]. 'when' rides on an exit and on nothing else,
which is what keeps a conditional statement from having two
spellings.
`return` carries no value. A named return is assigned like any other place and
`return` leaves [0930], which is why the kernel needs no second way to say what
a function hands back. `fail` is the other early exit [0970]: it carries one
payload-free atom on the declared channel and does not read the successful
named return.
A direct or selected call, with positional or named arguments, is a statement
as well as an expression, because a function returning none has nothing to
bind. That is the only call the position takes: one that hands a result back
is refused there, recovered or not, because [1020] wants a result discarded
on purpose rather than by omission, and `_ = call` is how it is written (D244).
A labelled application in this position must resolve to a function
call; the shared construction syntax still requires its ordinary value
context and does not make constructed values standalone statements. A
standalone `try call` explicitly propagates its failure and discards
any successful result, whatever its shape. `defer` and `undo` each register one call when their
statement is reached and evaluate the callee and arguments only on applicable
exits from the lexical block [1100] [1110]. They are statements rather than
expressions and so cannot supply a block's final value. A match is D77's
exhaustive tag selection or
[0640]'s exhaustive atom-set selection. A variant subject is one directly
selected variant part and each case arm carries one statement or one
expression; a bare `begin` block makes a multi-statement arm. D78 extends the
arm with positional payload bindings. An `if`, a `match`, and a bare `begin`
block retain their statement forms and also occupy expression positions under
[1820]. Used as a statement, one takes no value from its branches, so a
branch, an `elsif` or `else` arm, a `match` arm or the block itself, that
ends with a value is refused, as a call standing alone that hands one back
is: nothing would take the value, and [1020] drops none by omission. The
refusal names the two routes, a branch written as a statement and, where the
value followed a call's `else` that divided an `if` [1820], the recovery
parenthesised or bound.
A place is [1820]'s indexed selection, so a binding, a field of a struct, or
an enabled array element is written
and stepped exactly as the binding holding it is. What may be
written is [1900]'s and not this rule's: a field is writable when
the binding it belongs to is.

D165 enables [0390]'s compound forms. Each reads the selected place, applies
the corresponding [1820] binary operator to that value and the right-hand
expression, then writes the result back. The place is evaluated once before
the right-hand expression [0410], must already be assigned [1910], and needs
the same write permission as `=` [1900]. The operator keeps its ordinary
type, known-operand, trapping and wrapping rules.

The kernel admits the statement forms of [1130], [1140], [1170], [1180], and
[1190]. An unconditional loop tests nothing; a `while` condition
is evaluated before every iteration and must be `bool`. `break` transfers to
the point after its target loop and `continue` transfers to that loop's next
condition test (or next unconditional iteration). Without a label they target
the nearest loop; with one they target the nearest enclosing loop, or labelled
bare block, carrying that ordinary name. A labelled loop or block closes with
its label. A block is left only by `break`: `continue` naming one is refused
(D234). A loop is a statement and gives no value, and a `break` carries none
(D1651): a loop written where a value belongs, a `break with`, and a
`complete` block are refused, each with the replacement named. Their optional
`when` condition is evaluated once and must be `bool`; its false edge
continues with the following statement. Both transfers leave every lexical
block between the statement and the loop edge, so [1100]'s `defer` runs and
[1110]'s `undo` does not. Every exit of a loop reaches the statement after it.
After a loop, a name is definitely assigned when it is assigned on every edge
that leaves the loop: a `while`'s false test, a `for`'s exhaustion, and every
`break` (D430). D159 enables the
integer-range form of `for`: both bounds are evaluated once, from left to
right, and have one integer type. `a..<b` visits the ascending values for
which the element is less than `b`; `a..b` also visits `b`. Either form is
empty when its first value is already beyond its last. The element binding is
an immutable copy with the range's type; an optional index is an immutable
`usize` beginning at zero. `continue` advances both before the next test, and
the inclusive form completes at its maximum integer endpoint without first
overflowing it. D160 enables collection traversal over a slice or a fixed
array: the source is evaluated once, the element binding is a place in that
storage rather than a copy, and the optional index is an immutable `usize`
beginning at zero. The element is writable over `[]mut T` and over a fixed
array held in a place the body could assign; over `[]T` and over any other
array it is read-only [1160]. A body that writes the storage by index observes
the write through the element, and the reverse. Elements that are themselves
fixed arrays or slices retain their complete shape under D178. An `any C` element retains its erased identity
and evidence under D179. A source that would need [1320]'s iterable evidence
is enabled by D180 when its type is a struct or `any C` and exactly one
conformance to the unambiguous concept named `iterable` supplies `Cur`, `Item`, and
[1320]'s four exact, infallible signatures. The source expression is evaluated
once and copied into private traversal state. `first` is called once. Each
test calls `at_end`; a false result calls `item` before entering the body.
Fallthrough and `continue` run applicable cleanup and then call `next`; a
`break` runs applicable cleanup and skips `next`. The optional immutable
`usize` index begins at zero and advances with each `next` call.
A `for` selects only `iterable`. A traversal whose steps can fail is a `while`
whose body takes each step with `try` or a call's `else`; `try for` is refused
with that replacement named (D1652).

The cursor keeps its complete type identity between calls. The element is an
immutable copy of the exact `Item` result, not an alias into the source, and
therefore carries only the origin allowed by [1320]'s source-free result.
An `any C` source and an `any C` item each retain their own erased concept and
evidence identities; neither two-cell value is ever interpreted as a slice.
Missing or ambiguous concept identity, or missing, ambiguous, or non-exact
iterable evidence, is L0348. Integer ranges
and fixed-array or slice storage traversal retain D159--D160 and D178--D179
unchanged.

D184 admits the exact `utf8`, `utf16`, and `cstring` identities through three
intrinsic conformances to [1320]'s four-operation traversal contract. These do
not search, add, reorder, or expose a source-declared evidence table, and an
ordinary slice or pointer does not acquire them from its representation. Each
uses exact `usize` Cur and `u32` Item identities. Cur is a private physical
code-unit offset: bytes for `utf8` and `cstring`, UTF-16 code units for `utf16`.
Item is an immutable copied Unicode scalar with no reference origin. It is not
an encoded subview and is never an alias into the retained read-only source.

The source expression is evaluated once and its complete carrier and origin
are retained before conceptual `first` produces offset zero. Every test calls
`at_end`; a false result calls `item`, which decodes exactly one validated
scalar before the body. Fallthrough and `continue` run applicable cleanup and
then `next`, which advances Cur by that scalar's physical width and advances
the optional immutable `usize` loop index by one. `break` skips `next`.
For `utf8` and `utf16`, `at_end` is Cur equal to the retained code-unit length.
For `cstring`, it is the first zero byte; that terminator is not an Item, so an
embedded U+0000 ends the C string in the same way as its trailing terminator.

D187 enables [1120]'s statement form. `unchecked begin` opens a region and
`end unchecked` closes it. D225 reserves both opener words under [1760];
neither can name a binding or label. The region
is a lexical block with its own scope and it is not an expression: the block
forms that also occupy expression positions are the `if`, the `match` and the
bare `begin` named above, and this is not one of them. Nesting is idempotent
and there is no counter-word. A [1100] `defer` or [1110] `undo` call is
checked as its registration is written and not as the exit that runs it, so a
`return`, `break` or `fail` inside a region keeps every edge of a cleanup
registered outside one. Which check edges the region removes, which it
never removes, and what a removed one leaves behind are D187's.

These intrinsic providers declare no atom error. D181 validates `utf8` and
`utf16` views, and D183 preserves that validity across text slices, so a
well-formed view of either identity does not trap during traversal. A literal
`cstring` is also valid UTF-8. D199's foreign `cstring` boundary promises
only accessible backing through the first NUL: D184 validates each scalar
before decoding and traps on malformed encoding, including inside `unchecked`.
A NUL continuation is rejected before any later byte is read. Missing
terminators or stale storage remain [0430]'s pointer validity non-guarantee
rather than a recoverable text outcome. D181--D183's validation, pooling,
single trailing terminator, identities, indexing, slicing, permissions,
origins, traps and errors remain unchanged, as do D159--D160 and D178--D180
range, array, slice and declared-evidence traversal.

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
match       ::= "match" expression match_arm+ "end" "match"
match_arm   ::= (match_label | "_")
                ("(" match_binding ("," match_binding)* ")")?
                ":" (statement | expression)
              | match_label ("," match_label)+ ":" (statement | expression)
match_label ::= declaration_reference | "ptr"
match_binding ::= ("inout" | "sink")? identifier
unchecked   ::= "unchecked" "begin" block "end" "unchecked"
bare_block  ::= "begin" block "end"
labeled_block ::= identifier ":" "begin" block "end" identifier
place       ::= indexed

```

### [1820] Precedence, tightest first, and comparison does not chain

Precedence, tightest first, and comparison does not chain.
The operators are the ones OPERATORS already decided: [0290] for
arithmetic, [0300] for the wrapping forms,
[0330] for the bitwise set, [0320] for shifts, [0350] for
comparison and [0340] for the logical words. Every binary level
below is left associative, which the repetition in each rule is
what says.
Comparison takes at most one operator, so 'a < b < c' is not a
sentence in this grammar rather than a fold: a chain that read
left to right would compare a bool with a number, and [0310]
refuses that anyway.
A selection is [0420]'s ordinary member-selection syntax. The enabled
representation retains every selected name without deciding whether it denotes
a struct field or [0430]'s `val` pointee; that classification belongs to later
checking. It binds tighter than every operator because it is part of naming a
thing rather than an operation on one, and it is left to right, so 'a.b.c'
selects from what 'a.b' named.
Module resolution uses that same retained selection for a qualified declaration reference.
When its first name is this file's imported namespace, the first selected name
is public module lookup and the namespace produces no runtime value. Otherwise
the selection is the ordinary runtime form above. Later selections from a
module binding are ordinary fields of the selected value.
An index or slice selection [0570] binds the same way and for the same
reason, and takes what a selection named: `a[i]`, `a.b[i]` and
`a[lower..<upper]` are all written there. The two range spellings are
retained separately so inclusive and half-open upper bounds are checked before
an address is formed. Neither form derives from a call, because nothing
selects from one and nothing indexes one either; [1830] refuses both as a
recorded boundary and names the route, a name bound to the result. A `[` that
begins a line after a call or a parenthesis therefore cannot continue it, and
begins what follows. A call may consume that
complete selection as its callee, which is how a function-valued field is
called; the call itself still cannot be selected or indexed.
D266 extends a conversion's callee from a name to a written type. It remains
one primary, so its result has that same restriction on selection, indexing
and another call. Named conversions still use the ordinary call production.
A written conversion's type is [1790]'s type syntax, with its final argument
list supplying exactly one value rather than type arguments. D266 fixes the
split between those lists and between type prefixes and literal syntax.
D183 extends range selection to the exact `utf8` and `utf16` identities. Both
bounds are exact `usize` code-unit offsets. They must name scalar boundaries;
the half-open upper bound may equal the code-unit length, while the inclusive
upper bound names and includes a complete scalar. The result retains the
source's immutable text identity and origin. `cstring` has no corresponding
operation. Source, lower and upper are evaluated once in that order, and an
invalid ordinary bound or encoded boundary traps.
An ordinary-struct literal is [0710]'s nonempty run of labelled field values,
optionally followed by [0720]'s contextual fill. D64--D71 state the contexts
that admit it. D72's construction and [0980]'s direct named call have one
`labeled_application` syntax: the parser retains each argument's label and
neutral RHS, and resolution classifies the callee before selecting type or
expression projections. A construction may then use the optional trailing
fill; the all-fill spelling remains refused by name.
A call-site `else` followed by a parenthesised name or `_`, and not by `:=`,
or by `none` (D376), opens that call's recovery wherever it stands, an `if`
arm included. Any
other call-site `else` binds to the call except where that same token can
close an enclosing `then` or `elsif` arm: there it divides the `if`, which is
the one reading `if c then a() else b() end if` can have, and parentheses
around the recovered call, `(f() else 0)`, recover it in the arm. A refusal
that meets either reading names this rule and that route.
A bare `else begin` after a call in the middle of an arm's line, whose arm
goes on past the block's `end`, is refused there and read as the call's
recovery (D2172).
An `if`, exhaustive `match` or bare `begin` block is also a primary; a loop
is not (D1651). Their
conditions or subject run first, then exactly the selected block runs in source
order. In a value context the final expression of every edge that can fall
through supplies the answer; an edge that returns supplies none. D124 gives the
complete edge and type rule, and D125 gives its storage representation.
`lenof` [0370] measures the primary a name begins: the name, a field or
element path through it, a slice of one, or a call's result, recovered or
not. A fixed array's length is its type's, so a name or path that names one
is not evaluated, as D31's literal is not, and an index inside that path is
not evaluated either; a slice is evaluated once and its length read; a call
is evaluated whatever its result's shape, because what it does is not known
from its type. The word stays contextual: `lenof(x)` calls a routine named
`lenof`, and `lenof[i]` indexes a binding of that name. `offsetof t.field`
measures where a field of the struct type `t` begins, through nested
structs, as a `usize` (D411); it too is contextual, and only a name followed
by a dotted name makes it a measurement.
Evaluation order is left to right and fixed [0410], so the table
decides what binds, never what runs first.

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

### [1830] What is not enabled is refused, and named

What is not enabled is refused, and named.
A construct `tour.md` describes and this grammar omits is not a
guess the compiler gets to make. Meeting one is a diagnostic that
names the construct's paragraph and says what the refused form is, so a
program written against the whole tour fails with a list rather than with a
parse error. This grammar owns what is already true. The note says one of
three things, and never names the work that decided it (D246).

- A source-form boundary is a disallowed shape within an implemented
  construct, and the note says it is a recorded boundary; it must not claim
  that the complete construct remains unimplemented. For example, indexing
  requires a named place, inline structs require a named type declaration,
  and a labelled construction starts with a labelled field. D236's
  constrained compositions and the shapes D233 and D241 leave outside their
  constructs are of this kind.
- A withdrawn form is one the language no longer has, and the note says it
  is withdrawn and names what replaces it. D212 withdraws [0820]'s formerly
  promised lexical `arena` block and builtin `arena` type, and both notes name
  the ordinary allocator replacement. `arena` is not a keyword: a declared
  type, parameter, local, call or label with that spelling remains ordinary.
  Only the statement shape `arena name do` and an otherwise-unresolved builtin
  type spelling receive the migration diagnostic. No compiler rule recognizes
  the module `core/mem`. D238's `volatile ptr` names its withdrawal and the
  explicit operations that replace it.
- A transferred form is one a successor roadmap owns, and the note names the
  successor. D237's u128, i128 and f16 name their transfer to Language
  evolution.

[1430]'s import alias is enabled; D201 states its binding and visibility
rules. [1440]'s selected import is refused, naming the whole import (D1658).

## THE RULES THE TOUR LEFT UNSAID

These are the rules an implementation needed and `tour.md` does not state.
They are grouped by subject: names, scopes and what a doc comment is about,
then the types and the context a literal takes its type from, then what an
operator takes and what it refuses, then places, assignment and what may be
discarded, then calls and the declared-error channel, then module values, and
last the boundaries the compiler owns — the hosted entry, the C boundary,
the firmware and machine directives, and the switch between stacks.

### [1840] The kernel's scopes, outermost first

The kernel's scopes, outermost first.
[0130] and [0140] are two sentences about scopes and this
grammar has to say which scopes it has, because a rule about
an inner scope means nothing until the inner ones are named.

| scope | what it holds |
| --- | --- |
| program | every module reachable from the entry directory after [1420]'s ordered-root selection. This is the outer identity and the one whole-program conformance register; it is not a source namespace. |
| configuration | D202's global options and implicit tool namespaces, used by the closed configuration fold before ordinary resolution. It has no runtime declarations or storage. |
| module | every direct `.ldn` file in one directory [1410]. Its named declarations are shared by those files regardless of order, module-internal by default and public only when written so. Active `linker.library` directives retain source order (D202). |
| file imports | the final segment of a plain import or the written alias in this file's prelude [1420]-[1450]. A namespace binding is not a declaration or value. This scope encloses the module scope for lookups performed from that file. |
| type declaration | D135's complete ordered formal list. The scope encloses the declaring file's imports and is visible in every fixed formal's declared type, direct concept constraint and in the alias or struct body, regardless of formal order. It closes with that declaration: its names do not enter the module or another type declaration. A type declaration without formals opens no scope. |
| concept declaration | D142's complete ordered type-formal list. It encloses the declaring file's imports and is visible in every direct constraint, parent name and entry signature. Entry parameter and result labels describe signature positions and declare nothing in this scope. |
| conformance declaration | D142's optional complete type/fixed binder. It encloses the declaring file's imports and is visible in every binder constraint, the target type, every labelled input or function RHS and the routine a `through` names (D1363). The conformance itself declares no module name. |
| signature | a declared routine's type/fixed formals, runtime parameters and named returns [1800]. Every binder is collected before any signature type or direct concept constraint is resolved, so its source order has no visibility meaning. Named returns are places the body assigns [0930]; all three binder kinds share one namespace, but type/fixed formals are compile-time-only and have no storage. A declared function's signature encloses its file-import scope. A written function type opens no scope and its labels declare nothing. |
| body | what a function runs; one for each arm of an `if` and its `else`; one for each loop body; one for each `match` arm; one for every bare `begin` block; and one for a call-site recovery [1810] [1030]. A statement run plus its optional final expression is a block and a block is what scopes [1090], so a name declared in one is not visible in a sibling or after the block closes. D185's initialized condition binding shares the scope of the one `if`, `elsif`, or `while` body it guards; its initializer is resolved in the enclosing scope, and it is absent from later conditions, sibling arms, `else`, and following statements. Match payload bindings and a recovery error name live only in their block. |

[1800]'s direct final expression opens no additional scope inside its function
body, because an expression declares nothing.
Order matters in a body; module declaration order does not affect lookup.
[0130]'s set is a set of named declarations, so a module name may be used above
the line that introduces it; [1800]'s block is a sequence, so a local is visible
to the statements and final expression after it. Both its written type and
initializer resolve before its name exists [0110] (D218), including names
inside pointer, slice, array and applied-type syntax.
Lookup proceeds through body and signature scopes, then this source file's
imports, then its module. An import may therefore shadow a same-named module
declaration for qualified lookup, and a parameter or local may shadow the
import. A namespace import leaves an unqualified same-named module value
visible; a selected declaration shadows the module declaration for ordinary
unqualified lookup too. Imports do not enter sibling files and are not
re-exported. Lookup ends at the module: [1790]'s predeclared type names are
not a further scope but what a type position names when lookup finds no
declaration (D1260).

### [1850] One scope gives one name to one thing

One scope gives one name to one thing.
Two declarations of one name in one scope leave nothing to
choose between them: [0130] makes module name lookup independent of
declaration order, so neither is first, and [0140] licenses shadowing
between an inner scope and an outer one and not within one. So
it is refused, and the report names both places.
Shadowing is not this. An inner scope may shadow an outer name
[0140] and nothing is said about it, because a rule that
permits something does not also warn about it. The compiler's one
observation about a name is D1342's warning at a declaration that takes a
predeclared type's name: those types are in no scope, so such a
declaration hides none of the program's names, only the language's own
type from every type position it reaches [1790].
The file-import scope follows the same rule: two imports with one final segment,
including a repeated identical import, are refused and both import sites are
reported.

### [1860] A name that names nothing is refused

A name that names nothing is refused.
There is no implicit declaration in this language: a name that
is not in scope is a misspelling and not a new binding [1250].
The report names the use, because the use is where the mistake
is and the declaration that was meant is not there to point at.
An imported namespace whose selected member exists but is not public is a
different error: the use is refused as inaccessible and the private declaration
is related evidence. A namespace used without selecting a member names no
runtime or type value and is likewise refused.

### [2000] What a doc comment is about

A doc comment [0030] is about the declaration that follows it. Its one
meaning to a program is its summary, which `compiler.summary` gives below: a
program that never asks for one means the same with every doc comment
removed. The doc comment of a declaration is the run of doc comment
lines directly above the line it begins on, read top to bottom. Each line of
the run holds nothing but blanks and one doc comment, and the run ends at the
first line above it that holds anything else, a blank line among them, so a
line comment or an empty line between a doc comment and a declaration keeps
the doc comment for nothing. A doc comment on the same line as code, or
below a declaration, is about nothing. A doc comment's text is what follows
its `---`, without one blank after it if there is one.

```landin
--- The larger of two counts.
--- Equal counts give the first.
larger: (a: u32, b: u32) -> (c: u32) =
    c = if a < b then b else a end if
end larger

--- About nothing: a blank line follows it.

total: u32 = 0
```

`compiler.name(x)` and `compiler.summary(x)` give text about one declaration
as a `utf8` view of read-only data with no origin, so it may be returned and
kept anywhere (D4218). `compiler.name` gives the declaration's spelled name.
A declaration of a module is spelled as the module asking writes it: the
name its import binds, an `as` alias included, a dot and the name, as
`mem.not_found`, or the bare name where the asking module reaches it
unqualified; a local, a parameter, a named return and a field are their own
names, and an imported module is the path its import writes, as
`core/text` (D4220). `compiler.summary` gives the first paragraph of the
declaration's doc comment, its lines before the first empty one with each run
of blanks and line breaks made one space and none at either end, so
rewrapping the comment does not change it; with no doc comment, or none
before an empty line, it gives the name. A module has no doc comment, so its
summary is its name (D4221).

The operand's type decides what it answers for. An operand of an atom type
answers for the atom it holds, whatever expression it is: written by name
the answer is a constant, and otherwise the operand is evaluated once and
its atom found among the atoms its type admits (D4219). Any other operand
names a declaration, a routine, a type, a concept, a type parameter, a
binding, a parameter, a named return, a field selected through a value or
an imported module, or is a predeclared scalar type, which gives its own
spelling; it is not evaluated, and the answer is a constant. A
whole struct or array is named, not copied. An operand that names nothing,
a literal, arithmetic, an element or a call whose result is no atom, is
L0699. Each call takes one operand, L0327 otherwise, and cannot fail, so an
`else` or a `try` on it is L0329. Only the texts some reached call can give
are emitted (D296); a module value cannot hold one, since it is a call
[1940].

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

### [1870] The kernel's types, and what each of them holds

The kernel's types, and what each of them holds.
[1790] gives the kernel scalar and text spellings and nothing that
says what one of them holds, so nothing yet says whether a
u8 may be given 300. [0150] puts the width in the name,
[0160] takes usize and isize from the machine and [0180]
gives bool its two values; written out, that is:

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

Two's complement is not a new decision. [0300]'s wrapping
forms have to wrap somewhere and [0320]'s '>>' keeps a sign,
and neither means anything without it.
Each of the thirteen is its own type. usize is not u64 on a
machine whose pointer is eight bytes wide, because if it
were, [0310] would refuse a program on one target and accept
it on another for a reason no paragraph here could state.
[1510]'s 'sizeof usize == 8' asks what a machine does; it
does not say two names are one type.
D162 enables f32 and f64 without making either an integer or one another.
u128 and i128 [0150] and f16 [0170] are not in this version: D237 transfers
them to the Language evolution successor, and the checker refuses the three
spellings by name. The packed widths are enabled only in D228's packed-field
positions [0730]. They are representations within an image, not new ordinary
scalar or ABI types: reading such a field gives the smallest enabled unsigned
scalar that holds its width, so a `u1` field reads as a `u8` of 0 or 1 and is
not a `bool` (D228).
An atom declaration introduces one value and its singleton type. An atom union
is structural: aliases are flattened, order and repeated members do not change
identity, and assignment or argument passing may widen a singleton or smaller
set into a set that contains it. No integer is an atom and no zero or default
atom exists.
With one atom, `atom | ptr T` uses zero for the atom and every nonzero pattern
for the pointer, occupying one target pointer carrier [0480] (D189). A pointer
union holds exactly one atom: a union that flattens to two or more atoms beside
a pointer, written in place, through an alias or by applying a parameterized
alias, is L0696 (D1659). [1795]'s `union_member` admits one written pointer
type beside the atom name, and a second pointer member is L0338.

The union is not a pointer. `.val`, `addr` of a `.val` reached through one,
an integer conversion of one, `any` construction from one, a comparison with
another union or a pointer, and an argument or result position wanting
`ptr T` are each L0335, because each would read an atom case as an address; `ptr(n)` cannot produce
one for the same reason, and `zeroed` does not name an atom case because no
zero or default atom exists. A plain `ptr T` widens into a union whose
pointer member it relaxes to, and its atom's singleton widens into it, in the
direction this paragraph already gives atom sets; neither direction reverses
(D189). A union may be compared for equality with its atom, on either side:
`u == a` and `u <> a` test the atom case without exposing an address (D429).
`match` [1210] is the way to recover the pointer: its cases are the union's atom name and the reserved word `ptr` with an optional
read-only binding of the plain pointer type, an `inout` binding on that arm is
L0333 [1220], a case named twice is L0311, and a case named by neither an arm
nor `_` is L0312 exactly as for an atom set. The bound pointer carries the
subject's own origin [0770] [0780], and an atom case carries none, so a union
built from a frame address still refuses an escaping use of the bound
pointer.
An origin names a kind of storage, not a lifetime: "allocated" says a
reference came from an allocator, and nothing about whether that allocator
has since released or reset it [0770] [0860]. Two arenas are one origin,
and a pointer stored in a field and read back carries the field's origin.
The checks here are the local ones [0770] promises, and freeing storage
under a live reference remains outside them.
Fixed arrays hold their declaration-order elements [0520], and ordinary or
variant-bearing structs hold the fields their nominal declaration gives them
[0710] [0750]. A function type holds a target code address with the complete
parameter and result signature [0870] [1000]. The signature, not the address,
decides which values may be stored together and how a call is checked.

### [1880] Where a literal's type comes from, and what a context is

Where a literal's type comes from, and what a context is.
[0190] says an integer literal is untyped, takes the type of
its context and is checked at that point, and [0200] says it
is i32 with none. Neither says what a context is, and a
checker cannot ask for one until they are listed. In the
kernel these positions give a literal a type:

- a binding's declared type [1790]
- the type of the place an assignment writes [1810]
- the type of the parameter an argument fills [1800], in a generic routine
  too when that type names no formal the call deduces (D419)
- the named return's type, or the complete anonymous result aggregate for a
  multiple-return expression body [0880] [0990]
- the result expected from an `if`, `match`, bare `begin`, or call-site `else`
  expression; that same complete context reaches every fallthrough answer

- the element type of a contextual array literal or repetition
- the field type of a contextual labelled struct literal
- the complete pointer type of `ptr(integer)` and the complete slice type of
  `[]`; the address integer itself takes `usize`
- the other operand's type, for a binary operator
- the other endpoint's integer type, for a range traversal (D219)
- a unary operator's own context, handed on [1820]
- a branch's or while loop's condition and an exit's 'when', all of which
  want a bool [1050] [1070] [1140] [0970] and so give an integer literal
  a context it cannot take

A call with two or more results has [0990]'s anonymous structural aggregate:
its declaration-order field names and complete field types are its value shape.
That shape supplies an inferred whole binding and every arm of a control value.

And two give none: the inferred form [0050] and a discard [1020], where
[0200]'s i32 is what is left for an integer and D162's f32 for a float.
[0250]'s character literal is different: it already has type `u32`, so a
surrounding context must agree and an inferred binding keeps `u32`.
For [0260]'s text literal, those same direct positions may instead supply a
complete text view. D161 and D164 admit quoted and raw literals as `[]u8`;
D181 admits `utf8`, `utf16` and `cstring`, and with no supplied context either
literal defaults to `utf8`. These identities remain distinct in a generic
actual and in every reference-bearing signature or aggregate field.
For [0210]'s float literal, the same positions supply f32 or f64. There is no
implicit conversion from an integer literal or integer value; with no context
the float defaults to f32. The decimal spelling rounds once to the contextual
IEEE format. A finite spelling that would round to infinity is L0300 rather
than silently becoming [0240]'s named special value.
The named values `f32.infinity`, `f64.infinity`, `f32.nan` and `f64.nan` have
the type written before the dot rather than taking one from context. D167
chooses one canonical quiet NaN pattern for each width; unary minus changes
only its sign bit, as it does for infinity.
With no surrounding context, the first written answer of a control expression
supplies its scalar type, fixed-array element and extent, or nominal aggregate
body. An untyped numeric answer of an `if` can take its width from a later
arm (D6303). For example, `if c then 0 else j end if` has type `usize` when
`j` is a `usize`. An integer answer needs an integer peer and a float answer
a float peer. With only untyped numeric answers, the usual literal default
applies at an inferred binding. Every answer must fit the same complete
type and shape. An edge that returns without an answer supplies no type.
A context reaches inward through [1820]'s arithmetic,
bitwise, shift and unary levels and stops at a comparison
and at the logical words. What those give back is a bool
[1890] and a bool says nothing about what was compared, so
'r: bool = 1 | 2 == 3' compares two i32 by [0200] and not
two bools.
Reference agreement includes the complete referred type and shallow
permission. [0440] is the sole relaxation: `ptr mut T` satisfies `ptr T`, and
`[]mut T` satisfies `[]T`; neither direction changes bits, and the reverse is
refused. It relaxes a value that flows in: an `inout` place of reference type
also flows back out, so it agrees exactly, as D243 records. Function signature
agreement also includes parameter conventions, `escaping`, and each result's
ordered `from` positions; omitted and explicit
`in` have the same semantic convention. [1975] additionally includes C versus
Landin convention and variadicness recursively, including function-valued
fields and nested signature parts.
A literal whose value the type does not hold is refused
[0190], and the report names the literal.
A unary minus over a literal is part of the value that check
reads, which is what makes 'i8 = -128' the smallest i8
rather than 128 refused and then negated. Nothing else is
folded: 'u8 = 200 + 100' is two literals a u8 holds and a
sum it does not, and [0300] says that traps rather than that
it is refused here. This literal-range rule does not suppress [1975]'s
separate refusal of a known null pointer construction, whose closed expression
is folded before testing its target-width value.

### [1890] What each operator takes and what it gives

What each operator takes and what it gives.
[1820] settled what binds; this settles what agrees. Every
binary operator takes two operands of one type, because
[0310] converts nothing. D209 additionally lifts the numeric arithmetic rows
over equal-shape fixed arrays or an array and its exact scalar element type;
that scalar is evaluated once and broadcast, not implicitly converted.

| operator | takes, and gives back |
| --- | --- |
| `+` `-` `*` `/` | one integer or float type, and that type back [0290] |
| `%`, and [0300]'s `+%` `-%` `*%` | one integer type, and that type back [0290] |
| `&` `^` `\|`, and the unary `~` | one integer type, and that type back [0330]; or one distinct type whose base is an unsigned integer, and that distinct type back [0650]. That distinct type also admits `&=`, `^=` and `\|=`, reaching the assigned place once [0390] (D427) |
| `<<` `>>` | an integer shifted by an integer of that same type, and that type back [0320]. The amount is not bounded by the width: an amount at or past it gives zero on every shift, a signed `>>` included, while inside the width a signed `>>` keeps the sign (D13). |
| `==` `<>` `<` `<=` `>` `>=` | one type on both sides, and a bool back [0350]; atom sets have identity equality and inequality only, including between disjoint or overlapping sets. D200: the type is a scalar, an atom set, a pointer or a function value; two pointers must point at one type, permission aside, and a slice, an erased value, an array or a struct has no comparison. A pointer union has none with another union or a pointer, but takes `==` and `<>` with its atom, on either side, answering whether it holds that atom [1870] (D429). Two values of one distinct type whose base has equality, a scalar, an atom or atom set, a pointer or a function value, have `==` and `<>` [0650] (D427), and a scalar base also gives `<`, `<=`, `>` and `>=` in the base's order, IEEE's comparisons for a floating base with NaN unordered; a distinct type over a pointer union, a struct, an array or a slice has none; never with the base or another type without a conversion |
| `and` `or` `not` | bool, and a bool back [0340] |
| unary `-` | one integer or float type, and that type back |

So an integer has no logical words and a bool has no
arithmetic and no bitwise set: 'and' is what [0340] gave a
bool and '&' is what [0330] gave an integer, and neither
reaches across. [1820] already read the comparison rule this
way when it said a chain would compare a bool with a number
and that [0310] refuses it.
The positions that want a bool and are not operators are a branch's or while
loop's condition [1050] [1070] [1140], and an exit's `when` [0970]. For D185's
condition declaration the required initializer first establishes the binding's
declared or inferred type, and that stored value is the bool being tested.

### [1950] An operand an operation cannot take

An operand an operation cannot take.
[1890] says every binary operator takes two operands of one
type and gives that type back, and for three of them a
value of the right type is still not one the operation can
use. No paragraph of the tour says what any of the three
does.

| the operation | the operand it cannot take |
| --- | --- |
| integer `/` `%` | a divisor of zero [0290] |
| `<<` `>>` | a negative amount [0320] |
| `[ ]` | an index outside the length [0520] |

The third is not a binary operator and belongs here anyway,
because it is the same question with the same answer. [1720]
says this language checks bounds and [0580] says indexing
checks the length before it computes an address, so what was
left unsaid is only which of refusing and trapping applies
where — and that is what the rest of this paragraph already
decides for the other two.
Float division follows IEEE 754: division by signed zero produces an infinity
or NaN and does not use this refusal or trap rule.
D18 makes an array index `usize`, so a negative expression is refused by
its type before this row applies. The row asks only whether a well-typed
index is below the array's length.

This is not [0300]'s question, and the difference decides
both answers. An overflow is a good operation whose result
the type does not hold, which is why [1880] leaves it to
the trap inside a body. Here the operand is what is wrong
and there is no operation to perform at all, which is the
case [0310] already answered for 'u8(300)': known when the
compiler reads it, it is refused; otherwise it traps.
Known is [1880]'s and [1940]'s and nothing besides — inside
a body a literal, or a unary minus over one; at module
level the whole of [1940]'s fold. So 'x / 0' is refused and
'x / y' traps, and which of the two a program gets does not
move when an implementation gets better at folding, which
is the objection D7 raised against believing a condition.
'a[4]' on a '[4]u8' is refused for the same reason 'x / 0'
is, and 'a[i]' checks its length at run time.
A negative amount is writable only where the left operand
is signed, because [1890] gives the amount that type. No
unsigned shift carries this check, on any target.
At module level a trap is not available at all. [1460] says
nothing runs before the entry point, so a module value
whose divisor is zero has no moment in which to trap and no
value to stand for it, exactly as [1940] found for a sum no
type holds. Both are refused there.
The lowest value of a signed type over -1 is not in the
table, and is not a third rule. Its quotient is the case
[0300] already covers: that type does not hold it, and
[1890] gives '/' no wrapping form to opt out with. Its
remainder is 0, which the type does hold, so nothing traps
and the machines that fault on it anyway are the x86-64 and
arm64 backends' to know about.
The report names the operand and not the operator, because
the zero and the negative amount are what a reader changes.

### [1960] A trap stops at the operation

A trap is synchronous with the operation that causes it and
happens at that operation's point in [0410]'s order. It does
not return. The operation produces no value, and no later
action of the failed computation occurs; actions before it are not undone.
D232 permits the selected panic handler's terminal computation, without
resuming that failed computation or unwinding its cleanup.
How the surrounding system reports the trap is not Landin
program behaviour. An operating system's signal, exception,
status or other encoding is not stable across targets or
compiler releases and a program may not depend on it.
The same no-continuation rule applies to a `return` nested in an expression.
For example, an index expression runs before the selected element is read and,
on the left of an assignment, before its right-hand expression [0410]. If that
index returns, neither later action occurs; facts from that edge do not reach a
join.
The default Linux x86-64 handler deliberately emits `ud2`; D232
defines selected-handler dispatch. It does not inherit the accidental fault or value
of the machine instruction used for the operation.

### [1900] What may be written, and what may not

What may be written, and what may not.
[1810]'s place is a name, and of the four kinds of name the
kernel has, two may be written and two may not.

| name | written? |
| --- | --- |
| a mutable binding [0060] | may be |
| a named return | may be: [0930] says it must be, and [1840] declares it as a place for that reason |
| an immutable binding | may not: [0040] makes it immutable and [0450] says it protects the value it holds |
| an `in`, `sink`, or `caller` parameter | may not be replaced |
| an `inout` parameter | may be replaced, through the caller-owned place |

An atom declaration and a recovery clause's error name are immutable values,
not places. A function declaration is not a place. Nor is a range selection
[0570]: it is a new view over its source, as a returned slice is, so an
assignment, `inc` or `dec` naming one is refused with L0303 as `inout`
already refused it, while an element indexed through it is an ordinary
place (D250). A local or module binding holding a
function value is an ordinary place: an immutable one may be called but not
replaced, and a mutable one may be replaced only by a value with the same
complete signature. A named function-valued return is a writable place; an
unmarked function-valued parameter is not. A function-valued struct field is an
ordinary subobject place: the root binding decides mutability, and replacement
requires that field's complete recursive signature. A place reached through
`.val` or slice indexing instead takes writability from the shallow `mut` in
that reference type, independently of the binding that holds it [0430] [0450].
`addr` retains that place's writability: its result is `ptr mut T` for a
writable place and `ptr T` for a read-only place. Taking an address does not
grant permission to modify immutable storage.
Nor does matching: an `inout` payload binding of a match arm [1220] is a
writable name for storage of the matched value, so the value matched has to
be a place that may be written by these same rules, and the binding is
L0303 where it is not (D1085).
The value's type is the place's type [0310], and the report
names the place as well as the value, because which of the
two is wrong is the reader's to decide.
'inc' and 'dec' say what 'x += 1' says [0400], so each wants
a place that may be written and an integer type.

### [1910] Assigned before it is read

Assigned before it is read.
[0080] says a binding declared with no value must be
assigned before use and [0930] says every named return must
be assigned before the function returns. In a body those are
one question and this is its shape: at every read of a name,
at every `return`, and where a body ends, each applicable name has to
have been assigned by every path that arrives there. For multiple results the
question is asked independently of every named return. Aggregate fields retain
independent facts, including a function field read as the callee of a call; the
callee expression is checked before any argument expression.
A written Boolean literal fixes its `if` edge: `true` takes the arm and
`false` skips it. No other condition is believed. A name assigned in one
reachable arm of `if c` and not another is not assigned after it, even if
`c` was initialized with `true`. Only the written literal is used here;
interpreting expressions to decide their value would make legality depend
on constant folding.
'return when' is a return [1810], so what the function hands
back is assigned above it and not below.
A control-flow edge has independent fallthrough, successful-return, and
failure consequences. A `fail` edge never needs the successful named return;
its untaken guarded edge continues. A tried call may fail after its arguments
and before any later action; a recovered call joins its success edge only with
recovery edges that fall through.
A return-compatible control-flow edge has two facts: whether it can fall
through and whether it can return. Only fallthrough states meet at an `if` or `match` join;
a returned arm neither lends nor removes assignment facts on a surviving arm.
Every reachable fallthrough edge of a control expression must reach its block's
final expression, and every such expression has the one complete type and shape
from [1880]. An early-return edge needs no joined value, but it still requires
the named return to be assigned at that edge. A guarded return has both facts:
its taken edge returns and its untaken edge continues with the incoming
assignment state. The unevaluated side of `and` or `or` is likewise a
fallthrough edge: a return from the right operand cannot erase that skip edge,
and assignments made only on the right do not survive their join.
A `sink` argument follows one binding-rooted path of ordinary fields and
literal fixed-array indexes. Pointer dereferences and slice indexes cross a
reference boundary and are refused, including a literal slice index. A slice
binding, field or fixed-array element still names its own descriptor storage
and may be consumed as a whole. D220 makes this place-form boundary explicit.
A module binding named through its module, `store.state`, is the binding its
own name is [1420]: it roots a `sink` path, and a place consumed under one
spelling is consumed under the other.
Callee and arguments evaluate left to right before any place is consumed by
that call. Each by-value argument captures its value when evaluated, including
an aggregate passed by `sink`; a later argument may read or assign its original
place. If evaluation transfers control before call entry, that call consumes
no places. Effects of calls actually entered while evaluating its arguments
still hold.
On entry, the pending `sink` places must still be live and become unassigned
at their exact binding-rooted paths, in written argument order. Repeated or
provably overlapping sink places are refused. Every `inout` place must remain
live after these consumptions, so a provable sink/`inout` overlap is refused
in either argument order. A nested argument call that consumes a pending place
requires a subsequent assignment before the outer call can enter. D223 pins
this timing independently of argument-value capture and D149's `inout` rules.
A consumed place may be read only after it has been assigned again on every
arriving path where it was consumed. A part sunk out of an `inout` parameter
must be assigned again on every return edge [0910].
Reading an enclosing aggregate reads its consumed parts too; assigning that
aggregate restores those parts. Other fields and other known array elements
remain independent. The `inout` obligation includes failure propagation:
applicable `defer` and `undo` actions run before the exit check. Unlike a
successful named result, the caller's `inout` storage remains observable after
a recovered failure.
This is definite assignment of one consumed place, not ownership; copies made
before the sink remain live.

The reference-origin walk is a second local flow fact. `addr` of local storage
and a slice of a by-value array parameter have frame origin. An address reached
through a pointer dereference or slice index instead retains that reference's
origin, including when ordinary fields or fixed-array indices follow it.
Taking the address of the local pointer or slice descriptor itself still has
frame origin; copying a descriptor locally does not move its backing storage
into the frame. A returned value
with frame origin is refused. A retained `escaping` argument must be independent
or derive only from parameters themselves declared `escaping`. A store checks
its destination's backing storage, including `inout` parameters, pointer
pointees, slice elements and reference-bearing fields or variant payloads.
Caller storage cannot retain a frame reference or a non-escaping reference
from another parameter origin. Updating storage with a reference from that
same origin is permitted; retaining another parameter requires `escaping`,
or `escaping into` naming the parameter whose storage keeps it (D445). Such a
parameter may be kept in that storage and in no other, and its argument at a
call must outlive the origin of the argument for the named parameter, as D445
and D455 decide it locally; afterwards the frame storage that argument
reaches holds what was kept, as a store through a known address does.
A known address alias to a local joins its writes into the local's value
origins, while a pointee write does not change the pointer descriptor's origin.
Integer-created pointers are explicitly untracked [0470]; joining one with a
tracked frame or parameter reference does not erase the tracked restriction.
On each return edge, [0790]'s exact
`from` comparison applies to an actual tracked reference in the returned value.
A provably empty arm of [0480]'s optional pointer carries no reference and
therefore no origin to compare; it is not an `Untracked` reference. For every
edge that does return a tracked reference, the set of parameter origins is
exactly the signature's `from` set; in a generic instance, a name whose
parameter is typed by a type formal asks nothing when the instance's type for
it holds no reference (D290). One exception keeps the exactness honest about
storage that outlives the call. A reference is static when it reaches storage
no frame owns: module storage, a reference read from module storage or
reached through one, a literal, or an independent result such as an
allocation. A read-only result whose edge carries a static reference
satisfies a named source it does not derive from, because keeping that
source alive asks nothing the static storage does not already give; it must
still derive from no parameter its clause leaves out. So a concept entry
written `from self` is implemented by a provider lending storage the program
or the process keeps, as the hosted I/O provider lends the process's
arguments. A writable result gets no such exception. In addition, D222
forbids a known
independent storage origin in a result with a nonempty `from` clause when
its type carries a reachable writable reference. The permission walk includes
pointer and slice referents, array elements, struct fields and variant
payloads; a read-only outer view does not remove a nested view's permission.
An erased value conservatively qualifies, while a function value's signature
does not describe storage carried by that code value. Aggregate value origins
remain a conservative union, including origins from read-only sibling fields.
An independent alternative counts only where a writable reference may reach
it: one that arrives as a pointer, slice or nominal aggregate whose type
reaches no writable reference, or as an `any` of one, can be no store's
destination and is admitted beside the named sources (D375).
A separately known independent alternative is retained across control joins,
local copies, calls and selection of anonymous result positions. An optional
empty atom and an empty slice literal contribute no storage destination;
a constructor containing only such empty references preserves that fact.
Only the optional atom has D189's exemption from exact source agreement.
Explicit untracked conversion alone supplies no origin proof, and does not
erase another alternative's known independent origin. A helper which needs
parameter and module alternatives passes both as explicit arguments and
names both in its `from` clause. Calls reconstruct those written sources;
no body inference is introduced. A source a generic instance asks nothing
of under D290, one not passed `inout`, adds nothing to that
reconstruction, so the result neither derives from its argument nor is a
view of it (D1042). A live local view records the binding it
derives from and the fields it reached that binding through; an `inout` or
`sink` use of that binding, or of a field of it that holds one of those
fields or lies in one, is refused when the view is read before being
replaced. A binding that holds a reference into its own storage lends the
fields able to hold that reference together (D1371). A view replaced by the result of the `inout`
call itself ends at that assignment, except where the call's recovery can
`break` or `continue` past it (D291). A deferred call on a return or failure
edge is checked against what is live on that edge, and no later statement is
a use there (D292).
A view no name holds is in use as well, until what it was evaluated for is
done with it (D1084). The source of a `for` is in use while the loop runs:
passing what it views `inout` or `sink` in the body is refused when a path
from the call reaches another iteration, or reads the loop's element where
that names the walked storage in place [1160]. An argument is in use until
its call returns, whether it is given by value or lent `inout` or `sink`,
and an `any` call's receiver is its first argument (D5658), so what it
views is passed `inout` or `sink` neither to
that call, in either order, nor to a call nested in a later argument; an
operand of any other expression is held the same way while the operands
after it are evaluated. What such a view views is the storage under it: a
binding an address or a range was taken of, an array of it lent as a slice
[0570], and for a call result what each argument its `from` names views,
with the binding that argument is rooted in when the argument is a record
or an array or is passed `inout`. A pointer, slice or `any` given by value
lends what it refers to and not the binding that holds it; a reference only
read out of a binding's field has other storage under it and holds nothing
here; and an address or range of one field holds no other field of the
same binding where fields alone reach both.
A module binding named through its module, `store.cells`, is the binding
its own name is [1420], here and in D149's test of one place passed twice.
Volatile reference paths remain exempt [0850].

A match payload alias keeps its selected storage live even when the payload
is scalar and carries no reference. Both reads and writes use that storage;
a derived address or range, pending cleanup argument, or reachable inner-loop
use also extends its lifetime. A direct retag, replacement of a containing
object, or an `inout`/`sink` call that can replace it is refused until the last
use. D76 selects a directly written case before evaluating its payload
initializers, so reading an old alias in those initializers is still a live use.
A whole containing construction also requires those aliases' last use before
construction starts; copy a needed scalar first. A computed value destination
keeps D134's temporary-and-copy-back order.
Known address aliases participate in this local check. Different fields
and known array elements remain independent, and a fresh match arm on a later
outer-loop iteration creates fresh aliases. D134's copied computed-value
subject instead aliases its own temporary; a copied scalar payload value
keeps no borrow of the original. Rebinding a pointer descriptor does not
replace the payload storage its earlier match selected.

A reference-free scalar operator result carries no reference origin [0840].
This includes a saved `lenof` result: using that number after an `inout` use of
its source does not keep a view of the source alive. Operand checks and effects
still follow each operator's evaluation rules, including short-circuit joins;
D14's fixed-array measurement and D31's literal-length measurement remain
unevaluated. This value rule does not erase storage provenance: an address or
range formed from a selected place still derives from that place's backing
reference, even when reading the selected scalar would copy no reference.

A `caller` position is part of the complete structural function signature. It
has D192's ordinary nominal struct type: exactly three fields, in order,
`file_id: u32`, `line: u32`, `column: u32`. Aliases retain that identity;
other struct identities remain distinct even when their shapes qualify.
There is no parameter convention or `escaping` modifier. It remains an ordinary runtime ABI position after the
compiler has filled it; source calls omit it, except for D192's named forwarding
from another `caller` parameter. `caller` is a contextual word [1760] does not
reserve, exactly as `range` is, and it is the modifier only
where a second name follows it: a parameter of that name writes `:` next, so
`caller: utf8`, `in caller: u8` and `escaping caller: ptr u8` all declare an
ordinary parameter spelled `caller`.

A module binding is not ordinary pre-use definite assignment. [1460] says its
value is known when the compiler reads it; reference-containing module images
must likewise supply a valid non-null static image.

### [1930] What may be discarded

What may be discarded.
[1020] says a result is discarded on purpose or not at all,
and [1810] writes that '_' '=' expression. Anything with a
type may be thrown away, including a value nobody computed
for the purpose: '_ = 1 + 2' is a discard of an i32 by
[0200], because a rule about wasted work is a rule about
people and this one is about types.
What may not is a call of a function returning none [1920]. Discarding is for
a result, and that call has none. The converse holds as well: a call that
does hand a result back is not a statement on its own, so the only
discard is the written one (D244). A call with a declared error is also refused
when a discard would ignore that outcome; `try` propagates it and call-site
`else` handles it explicitly. D241 makes the rest mechanical: a discard takes
every place and call, and every expression an inferred binding `x := e`
takes; a whole aggregate place is discarded where it stands, after its
indexes are evaluated and checked.

### [1920] What a call means

What a call means.
A static `T.entry` selection requires one declaration of that entry name across
T's direct concept, represented-formal constraint and parent closure. Each
concept is visited once: a shared ancestor reached along two paths contributes
one declaration, while different declaring concepts remain ambiguous even when
their providers agree. Parent order and a direct child declaration grant no
precedence. D221 records this selection rule; an unused colliding closure may
still be declared and conformed to. Where T names a concrete type rather than
a type parameter, the conformances of T in the program's register [1280]
take the closure's place: the one whose concept declares the entry supplies
it, and none or two is refused (D1364). Either selection is called where it
is written.
[0980] gives no source-written parameter a default value, so a call names every
non-`caller` runtime parameter exactly once. A `caller` position is instead
filled by the compiler with D192's three source coordinates, unless a named argument forwards
another `caller` parameter into that position. A positional prefix skips caller
positions and fills the other runtime parameters in order; a named suffix may
write the remaining parameters in any order, but may not
repeat one or name one the callable signature does not have. Matching uses the
labels of the static callable signature for a stored or selected function value.
Those labels are retained call-shape facts but remain excluded from [1000]'s
structural function-type identity. Each runtime argument is synthesized and
checked in written order, then its checked value is placed at the matched formal
position for the ABI. A static-role label is not a runtime argument of a
nongeneric or indirect callable. Each argument has its parameter's type [0310],
and the call has the type of the named return. [1975]'s C variadic call is the
explicit exception to fixed arity and named matching: all actuals are
positional, every fixed parameter is supplied, and the additional tail uses
that rule's restricted carriers and default promotions.
An argument filling a slice parameter `[]T`, passed `in`, may instead be an
array that the call lends a slice of whole [0570]. A fixed array place, a
binding, a parameter, a named return or an admitted array field, lends its own
storage for the length of its type, and its elements must be the slice's;
a `[]mut T` parameter takes such a place only when the place is writable, as a
range slice of it would be. A nonempty array literal is checked as an array of
the slice's element type with as many elements as it writes, formed in
written order, each time the call runs, in storage the caller's frame keeps
for that call, and lent read-only: a `[]mut T` parameter never takes a
literal. A view of it stays valid in the caller's frame after the call and
sees what the call's latest run formed. Neither form is a
text view, so a `utf8` parameter takes neither. The lent slice has the
origin of what it views: a literal's is the caller's frame, so a result
`from` that parameter cannot leave the caller [0780], and a place's is the
place's own. A generic routine's parameter whose written type names no formal
is such a parameter, and its argument is checked as here (D419). One whose
element type is a formal lends a place, matched through its element (D372),
and refuses a literal, which has no type of its own to deduce from (D138).
An atom argument whose parameter is written as an atom set that names
no formal of the routine has nothing to deduce there, and widens into that
set as [0640] lets an ordinary call's argument widen: `net.shutdown(host,
socket, net.sending)` needs no local of the set's type first.
A call of a function returning none has no successful-result type. It is a
statement [1810] and nothing else: nothing binds it, no argument is one, and
[1930] cannot discard it, because there is no result there to discard. Its
call-site `else` [1030] therefore has no result to stand in for: it handles
the error and yields nothing, and a value written there, alone or as the last
line of its block, is refused. A call
with one named return has that return's type. A call with two or more has
[0990]'s anonymous structural aggregate; its fields are selected and
destructured by the return names. The orthogonal declared error outcome is
unchanged at every result count: a failing call is still tried or recovered.
A callee is a function. It may be a declared function; a local, module,
parameter or named-return binding; or a selected ordinary or variant-payload
struct field whose value has a function type. The complete callee expression is
evaluated before the arguments, and every stored form calls the runtime code
address. A function's own name and an anonymous
function away from a call are values of their function types [1000] [1010].
All positions retain one complete structural signature, recursively when a
parameter or result is itself a function. Labels are not part of function
signature agreement: parameter order and type, plus the ordered result types,
are. The labels do remain the field names of a multiple-result value at its
static call site. A binding of any other type is not a function.

A whole multiple result may initialize an inferred local, be selected by field,
be assigned to a mutable inferred local of the same named structural shape, or
cross a control-expression join. A destructuring binding evaluates its source
once and selects fields by return name in any written order. A bare name binds a
local of the same name; `field: local` renames it; `field: _` ignores that field;
and one bare `_` explicitly ignores every unbound field. Unmentioned fields are
also ignored, as [0990]'s one-field example requires. An unknown or repeated
field and two locals with one name are refused by the ordinary field and scope
rules. The anonymous shape is not a nominal struct type and has no type spelling
of its own.
A scalar type name in front of `(` remains [0700]'s explicit conversion.
The enabled reference slice admits the two directions [0470] requires: an
integer type applied to a pointer checks that the address fits, and
`ptr(integer)` takes its complete pointer type from context and produces an
untracked non-null pointer under [1975]'s known-zero refusal and always-on
converted-zero check. D168 also admits an enabled integer type applied to an
integer value. D169 admits f32 or f64 applied to a float value. Conversion
from an enabled integer to f32 or f64 is admitted by D170. D171 admits an
enabled integer type applied to a float value, and D172 admits an enabled
integer type applied to bool. D173 admits bool applied to an integer value.
D174 admits bool applied to a float value, and D176 admits f32 or f64 applied
to bool. The deferred integer widths remain refused by [1830].

### [1980] Declared errors are an orthogonal payload-free atom outcome

A function is infallible when its signature has no `!`. A concrete `!` names a
nonempty atom set; that set is part of complete structural function-type
identity, recursively when a function value occurs in another signature. A
public declaration, anonymous function, and written function type must be
concrete. A private declared routine may write `! ...`; whole-module checking
then takes the least fixed point containing every atom it fails with and every
concrete or inferred set propagated by `try`. Mutually recursive private
routines are solved together. An inferred empty set makes the routine
infallible. Generic deduction from a recovered error waits for its complete
finalized set, including through local aliases. D215 refuses only a circular
key/effect dependency in which choosing a generic instance requires the inferred
effects of that same unresolved instance; ordinary and mutual error recursion
remain least-fixed-point inference.

`fail atom` leaves by the error outcome and carries no successful result. The
atom's possible set must be a subset of the routine's finalized declared set.
A fail path need not assign the named successful returns. `when` evaluates its
condition first; only the taken edge evaluates the atom and fails. `try call`
evaluates the call once and propagates its error unchanged; its success value,
including a function, fixed array, nominal aggregate or anonymous
multiple-result aggregate, has the ordinary call shape. A failing call written
without `try` or call-site `else` is refused.

Call-site `else` handles only a nonempty declared error set. Its optional name
is an immutable atom value scoped to the recovery block and typed as that
complete set. The successful call edge and every recovery edge that falls
through must supply the same complete scalar, atom, function, array, nominal
aggregate or anonymous multiple-result aggregate shape. A recovery edge may
instead `return`, `fail`, or a permitted `break` or `continue`; it then
supplies no placeholder and does not participate in the value join. Atom
`match` is exhaustive over the subject's structural set; one final `_` arm may cover
all members not named explicitly, and atom arms bind no payload.

Neutral IR keeps successful results and errors separate. Atom constants carry
source declaration identity and atom-set metadata; slots, datums, signature
parts and values retain that structural set. A call with errors names a
separate error slot, `Failure_Test` branches on the abstract outcome, and
`Fail` is its own terminator. No inferred marker reaches IR. Verification
checks set runs, identity membership, widening stores and arguments, complete
signature equality, call failure slots, and failure subsets before a backend
sees the unit.

For the documented Linux x86-64 internal convention, ordinary atom values use
a 32-bit carrier. The backend assigns dense nonzero codes in declaration-
identity order. They use the ordinary integer argument positions and `%eax`
for a successful atom result. `%r10d` is the dedicated failure carrier for
both direct and indirect Landin calls: zero means success and a nonzero dense
atom code means failure. A successful callee clears `%r10d`; `fail` writes it.
The ordinary scalar or function result remains in `%rax`, and an aggregate
success still uses caller-owned storage, so the error carrier consumes no
source parameter, result position, or stack argument. No source atom has code
zero.

### [1940] A module value is known when the compiler reads it

A module value is known when the compiler reads it.
[1460] says values at module level must be known at compile
time and that nothing runs before the entry point, and the
kernel's version of known is short: a literal, 'true',
'false', an operator of [1820] applied to those, and a name
bound to a module binding whose value is known. Not a call.
There is no compile-time execution in this language, so a
call is not a value the compiler holds, and [1830] refuses
it as the construct it is rather than as a type error.
A compiler fact the build holds is known as well: D437 lets a module image
read a bool or integer fact, or an atom fact compared with one of its atoms,
as the value configuration found.
Ordinary integer `+`, `-`, `*`, `/` and `%` in a module image fold in the
signed range from `-(2**64 - 1)` through `2**64 - 1`, independently of the host
and destination width. Every intermediate must fit that fold range; the final
image must fit its declared or inferred integer type. Thus a module binding
`value: u8 = 200 + 100 - 100` holds 200 even though its intermediate 300 does
not fit u8. Its individually written literals still need their ordinary type
context. A fold beyond the kernel range or a final image outside its destination
range is refused: [0300]'s trap has no runtime moment before entry [1460].
Inside a body ordinary arithmetic retains the operand type's width and traps
on overflow, so the same u8 addition traps before its subtraction is reached.
Wrapping arithmetic, bitwise operations, shifts and explicit conversions keep
their own type-dependent rules. D224 records this existing module-fold boundary;
D136's fixed expressions and D202's options retain their separate contracts.
D162's first float increment admitted a decimal float literal, its unary minus,
`zeroed`, or D167's named infinity and NaN as a module scalar or
aggregate-field image. D175 admits `+`, `-`, `*`, `/` and comparisons over
module-known f32 and f64 values, including scalar and aggregate images. The
target-neutral folder evaluates IEEE carrier bits with bounded integer work;
it does not use the compiler host's floating-point operations as language
semantics.
[0130] makes a module a set, so one module value may name
another written below it. A chain of them that comes back to
where it began names nothing at all: no member of it is
first, exactly as [1850] found with two declarations of one
name. So it is refused, and the report names the declaration
the chain came back to, because that is the one place in it
the reader is standing.
A name another module exports, written through that module's name,
`limits.size`, `colours.green` or `sizeof shapes.pair`, is the same
name: resolution binds it to the declaration itself, so it is known
exactly when the unqualified name is known in its own module, in a
scalar value, an array or record image and a measurement alike, and
it selects no storage. The whole program is one set of modules, so a
chain may pass through several of them, and one that comes back to
where it began is refused at each declaration on it, in whichever
module that declaration is. What has no value before the entry point
is refused whichever module it comes from, each saying why: a field
of a record image or an element of an array image reads storage, a
call runs a routine, and an address needs a data relocation no
backend emits. A `mut` module value is known by the image it starts
with, here or in another module, since nothing has written it before
the entry point; inside a body it holds what was last written and is
not known.
A distinct type's flags combined with D302's `|`, `&`, `^` and `~` fold
through its base at the base's width, as its conversion does.
A declared or anonymous function is a compile-time-known code address. A module
function binding may name either directly, or another module function binding
whose static chain reaches one; a chain that returns to itself is refused like
any other module-value cycle. Function code addresses have no all-zero value,
so a function-valued module binding must write an initializer. A function field
in a static struct or selected variant image is a target-neutral relocation to
such a declared or anonymous routine, not an integer fold. Copying a complete
module struct image copies that relocation while retaining distinct storage.
A module aggregate whose active all-zero shape contains a function field must
therefore write an explicit static image too.

A contextual text literal is also known. A `[]u8`, `utf8` or `utf16` module
image is the base of its read-only datum and its decoded code-unit length; a
`cstring` image is the base relocation alone. Each datum has exactly one
trailing zero element excluded from a slice length. It is an address
relocation rather than an integer fold or code run before the entry point.

An atom-valued module binding must name an initializer. There is no zero atom,
and the zero carrier pattern reserved by [1980] is not a source value.

A scalar binding with no value is known too, and what it holds is
zero — false, for a bool. [0080] lets a binding carry no
value and says it must be assigned before use, and that
sentence has nothing to bite on here: [1460] says nothing
runs before the entry point, so there is no moment at
module level in which to assign one, and [1910]'s walk is
over the paths through a body and there is no body. Zero is
a value the compiler knows, which is the whole of what
[1460] asks. So 'mut counter: u32' is module state a
function updates without an initialiser that says nothing,
and reading one before anything writes it reads zero rather
than being refused, because there is nothing left to
refuse.

### [1970] The first hosted path has one entry shape

The minimal Linux x86-64 path accepts one
hosted entry shape: a public function named `main`, with no
arguments and the one named return `code` of type `i32`. Its
declaration therefore starts
`public main: () -> (code: i32) =`. The returned code is passed
to the host as the program's status through the system C ABI
[1650]. Every hosted target takes this one shape, and L0502 refuses any
other `main`: the arguments reach the program through its hosted world,
not as parameters, and C's `argc` and `argv` are what
`_landin_host_initialize_arguments` hands that world [1650]. A
freestanding program does not
use this rule; its build description names the entry [1650]. The first hosted
entry is infallible: this boundary has no host mapping for a declared Landin
error.
The hosted library offers `app.run(work, subject)` from `hosted/app` (D6301).
It takes a function of type `(blocking.host, heap.heap) -> none ! Failure`,
deducing the nonempty atom set `Failure` from `work`. After hosted startup,
it calls `work` once with handles from `blocking.new()` and `heap.new()`.
Success returns 0. Failure attempts to write `subject: summary` followed by
a newline to standard error. The summary is `compiler.summary` of the
failed atom. The runner returns 1 even if writing the report fails. The
call is an ordinary library call from the infallible entry.
In a rooted program, only a declaration in the designated entry module
can satisfy this shape. A reachable imported module's `public main` is an
ordinary public function and is never selected as the executable entry.
Beside the selected entry, a bodyless `extern(c) link(symbol: "main")` of
`(i32, ptr ptr u8, ptr ptr u8) -> i32` is admitted as C's view of the same
symbol; it is how `platform/linux`'s process entry calls `main` under a static
Linux link, which passes the returned code to `exit_group` (D279).
The entry may spell the link name it has, `link(symbol: "main")`; the prefix
changes nothing, and any other symbol on it leaves the program without an
entry, L0502 (D1113).
A `public main` in the entry module that is not this shape is refused when
the program is checked or emitted as assembly, as when it is linked (D443).

### [1975] The selected hosted C boundaries

`extern(c)` selects a function convention, not an import or a visibility.
Without a body the declaration imports a linked C routine; with `= body end`
it defines a C-convention routine in Landin. A definition may be private (for
example a callback) or `public`. A `link(symbol: "foreign_name")` annotation
may follow `extern(c)` before the declared name, or stand alone before a native
function's declared name [1610]. It selects the linker identity, not the Landin
lookup name, signature, convention or visibility. In particular, the standalone
form keeps the native Landin convention and still requires the ordinary
`= body end`; `link` never implies C. The decoded link name has the precise safe
ASCII shape `[A-Za-z_.$][A-Za-z0-9_.$]*`: its first byte is a letter,
underscore, dot or dollar, and only a later byte may additionally be a digit.
Whitespace, `@` suffixes and arbitrary assembler expressions are outside this
form. The name is a logical external identity, before the platform's symbol
prefix: ELF uses it unchanged; Darwin prepends one underscore, including when
the logical name already begins with an underscore. Thus `foreign_name` maps
to `_foreign_name` and `_foreign_name` maps to `__foreign_name` on Darwin.
This applies equally to explicit native and C link names and default external
names. It does not select a calling convention or enable a backend. Assembly
quoting follows that mapping and does not change the resulting object symbol. Compatible bodyless C declarations may share a symbol with each
other or with one definition; incompatible signatures and
multiple definitions are refused. C imports and public C definitions default to
their declared spelling. A private C definition without an override uses
collision-safe internal naming.

`public` is not an export (D415). The global symbols of a program, the names
the linker resolves against the C library and every other object, are its
hosted or firmware entry; its C imports and public C definitions under their
declared spelling; every routine and module datum with a link name, public or
not, which is how data is exported deliberately (D416); every public
definition in a machine convention, platform/linux's `_landin_start` among
them; and every Cortex-M routine or datum with [1640]'s section, alignment,
vector or `keep`. Every other routine and datum, public or private, is a
symbol local to the image under its own name: no C library or linked object
can collide with it or be replaced by it, and a debugger, a backtrace and the
symbol table name it as the source does. A C import's spelling is never
checked against the selected C library's: nothing but an export can meet it.
Exports meet each other, and a public definition in a machine convention
with no link name is held under its own spelling to the rule a link name is:
no other export may have it (L0347, D770).

Within one program two items can still want one spelling: two modules'
routines named `reset`, or a routine beside a C import of its own name, since
an assembly reference to that name would reach the local definition. Each
such item that is not an export takes its qualified spelling (D417): its
module's logical path with every `/` replaced by `.`, or `main` for the
entry module, then `.` and its name, so `core/arena`'s `reset` is
`core.arena.release` and an entry-module `read` beside C's is `main.read`. An
export keeps its spelling and never yields. An identifier cannot hold `.`,
so only an explicit link name can hold a qualified spelling as well; then,
and for every instance of one generic routine after the first, the item takes
the first of the qualified spelling followed by `.1`, `.2` and so on that no
other item holds, in item order. The qualified spelling is a function of the
declaration alone. Whether an item needs it depends on what else the
program holds, and an instance's number on which instances it holds.
A C function type is `extern(c) (parameters) -> returns`.
Convention and variadic status are part of recursive function identity wherever
a function is carried, including nested fields, parameters, results, generic
actuals, static images and indirect calls. Neither matching machine widths nor
`layout(c)` makes a Landin function a C callback. Function values are code
addresses; `ptr handler` instead addresses a stored function value.

A C function type applied to one `usize`, written in place or through an
alias, `adder(address)`, makes a C function value of the code at that
address, as a loader's symbol lookup gives one. Nothing can check that code
of that signature is there: that is the program's, as it is a C cast's. The
bits are unchanged; zero, the address of no code, traps where the value is
made, inside `unchecked` too, and a known zero is refused with L0335. The
address carries no origin [0810], so the value is not held to the life of
the object it was found in, and a `from` clause cannot name one for it,
because a function value holds no reference (L0339). Only the C convention
is made so: a native Landin function type applied to an address is refused
with L0301, since code outside the program is reached only through its C
entry points, and so are an integer of another type and a pointer, which
`usize(p)` converts first. The way back is `usize(f)` (D1343): a C function
value, written as a declared `extern(c)` function or kept in a binding of a
C function type, converts to the address of its code, the word C keeps for
that function pointer, with its bits unchanged and no origin. Only a C
function value converts, and only to `usize`; a function value in Landin's
own convention, or the conversion to another integer type, is L0301, and
the address of an interrupt or naked function is no C function's either.

The selected hosted ABIs are Linux and FreeBSD x86-64 SysV AMD64 LP64,
Darwin arm64 AAPCS64 with Apple's platform differences, both conventions with
signed plain C `char`, and Linux and FreeBSD arm64's standard AAPCS64 LP64,
whose plain `char` is unsigned, and RV64 Linux LP64D, also with unsigned
plain `char`, and Windows x86-64's x64 convention, LLP64 with a 32-bit
`long` and a signed plain `char` (D2190). Cortex-M firmware's C ABI is
AAPCS32 (D920), ILP32 with an unsigned plain `char`, at the base PCS or,
with a description's float unit, the VFP variant (D616).
`compiler.c_sysv_lp64`, `compiler.c_darwin_lp64`, `compiler.c_aapcs64_lp64`,
`compiler.c_riscv_lp64d`, `compiler.c_aapcs32` and `compiler.c_win64_llp64`
are their respective fixed bool configuration facts, each true for its own ABI
alone, not guesses from pointer width or architecture spelling.
`compiler.c_runtime` is a fixed bool configuration fact too: true when C's
runtime starts the program and its library is linked, which on Darwin and
FreeBSD is always and on Linux only for a request with `--link=libc`, and
false for every other Linux request, a check that emits nothing among
them, on Windows, which links no C runtime (D2188), and on a target with no
hosted system. A source selects C library
calls by it, so a static Linux program never reaches one. The ordinary
`platform/c` aliases assert one supported fact before exposing `c_char`, `c_schar`,
`c_uchar`, `c_short`, `c_ushort`,
`c_int`, `c_uint`, `c_long`, `c_ulong`, `c_longlong`, `c_ulonglong`, `c_size`,
`c_ptrdiff`, `c_float`, `c_double` and `c_bool`. These name existing scalar
identities: signed/unsigned 8, 16, 32 and 64-bit integers as appropriate,
`usize`/`isize`, `f32`/`f64` and `bool`; under the LP64 ABIs `long` and
`long long` are both 64-bit, and under AAPCS32 and Windows x64's LLP64
`long` is 32-bit (D921, D2190).
C `char` is the selected ABI's plain `char`, a numeric byte and not a Unicode
scalar: `i8` under SysV, Darwin and Windows x64, `u8` under standard AAPCS64,
RISC-V LP64D and AAPCS32; `c_schar` and `c_uchar` keep their signedness everywhere. A described
target's ABI identity
and widths do not imply that its C boundary is implemented. C signature,
record-layout and variadic-call capabilities are selected explicitly; neither
`platform/c` nor generated bindings may infer them from LP64 alone.

A C signature is nongeneric and infallible, takes only `in` runtime
parameters, and returns at most one value. Its admitted values are the enabled
integer scalars, bool, pointers, D189's named one-atom pointer unions, f32, f64,
fixed C function values and recursively compatible nonempty `layout(c)` structs.
D213 distinct identities over an admitted scalar, pointer, callback or C
record have their base's layout and transport, while retaining their own
Landin signature identity. A distinct identity does not make an excluded
base admissible. Such structs contain those leaves, nested C structs and
nonempty fixed arrays of
compatible fields, with the selected C field offsets, alignment and trailing
padding. A `layout(c, packed)` record (D410) and a record whose last field is
a `[0]T` flexible array member (D413) are C records too, but a C signature
takes or returns either, or a record holding one, only through a pointer
(D414). Ordinary Landin structs, variants, slices, text and `any` do not
become C records by having a similar byte count. Arrays are fields or pointees,
not by-value C array parameters or results. Pointer permission, `escaping`
and written `from` contracts remain Landin checks; a header alone establishes
none of their ownership or retention promises.

The SysV C transport classifies actual target-byte eightbytes as INTEGER or SSE,
recursively merging fields at their offsets. In this non-vector subset an
aggregate above sixteen bytes uses MEMORY. Integer/pointer and SSE argument
register banks are independent. A register aggregate is assigned wholly or
rolled back wholly to inline stack storage when either bank is exhausted;
it is not passed as the internal Landin pointer carrier. Results use the
corresponding integer/SSE return banks, or caller storage through the hidden C
result pointer, returned again by the callee. Copies and partial eightbyte
loads/stores stay inside the actual object extent. None of this changes
Landin's internal convention or [1980]'s separate failure carrier.

Darwin uses independent x0–x7 integer/pointer and v0–v7 floating argument banks.
A homogeneous aggregate of one through four f32 or one through four f64 leaves
(including nested C records and arrays) uses consecutive floating registers.
Other aggregates through sixteen bytes use integer chunks; larger aggregates
use a pointer to a caller-owned copy. A register aggregate that cannot fit its
bank goes wholly to the stack, exhausting that bank. Fixed scalar and
homogeneous floating aggregate stack arguments have their natural size and
alignment rather than a mandatory eight-byte slot; any other aggregate on the
stack occupies whole eight-byte slots aligned to at least eight, as AAPCS64's
B.5 and C.14 require.
The caller extends narrow integer arguments to at least 32 bits. Results use
x0–x1 or v0–v3; an indirect result uses caller storage addressed by x8 without
consuming an ordinary argument register. Copies stay within the object extent.
Every Landin routine preserves a frame record through x29; x18 is reserved.
These physical rules do not enter target-neutral IR or change source cleanup.

The standard AAPCS64 shares Darwin's banks, homogeneous floating aggregates,
sixteen-byte indirect bound, narrow-integer extension, results and x8. It
differs in two places. Every stack argument, scalar or aggregate, occupies its
size rounded up to whole eight-byte slots and is aligned to at least eight,
as C.16 requires. An unnamed variadic argument is assigned exactly as a named
one of its promoted type would be, to the next register of its bank and to
the stack only when that bank is exhausted. x18 stays reserved there too, so
one register rule holds wherever `compiler.arch == arm64`.

RV64 Linux uses the RISC-V LP64D psABI: little-endian, 64-bit pointers,
64-bit `long`, 32-bit `int`, 64-bit ABI floating registers and a stack kept
16-byte aligned. Scalar alignment is natural, through sixteen bytes; C
records keep natural field placement and trailing padding. Integer and
pointer arguments use a0–a7; floating scalars use fa0–fa7 while available.
A named C record flattening to one or two floating leaves, or one floating
leaf and one integer or pointer leaf, uses the corresponding independent
banks if the whole flattened value fits. Flattening includes nested C records
and arrays at their actual byte offsets. When either required bank cannot
fit, the whole value falls back to integer transport without consuming the
floating bank. Other values through sixteen bytes use one or two integer
chunks. An integer value needing two carriers can split between a7 and the
stack. Larger C records pass a pointer to a caller-owned copy. Integer
scalars narrower than 64 bits extend according to their signedness to
32 bits and then sign-extend to 64 bits, including unsigned 32-bit values.
Floating register values narrower than 64 bits are NaN-boxed. Stack
arguments occupy whole eight-byte slots, naturally aligned to at least eight
and at most sixteen. Results use the same classification in a0–a1 or
fa0–fa1. An indirect result consumes a0 as an implicit first argument; its
address need not be returned. Copies stay within the actual object extent.
Every Landin frame keeps x8 as the entry CFA, the saved return address at
CFA−8 and previous frame pointer at CFA−16. x0, x1, x2, x3, x4 and x8 are
unavailable to ordinary assembly operands; integer operands use canonical
xN names, with `general` selecting caller-clobbered registers. Named
callee-saved registers are preserved; their raw ABI aliases identify those
same registers, and only caller-clobbered floating registers may be named
without float operands. C signature, C record and outgoing
variadic-call capabilities are enabled explicitly for this ABI.

Cortex-M firmware's AAPCS32 (D920) places arguments in r0–r3 in four-byte
words and then in the outgoing area, which the caller keeps eight-byte
aligned. A scalar or `layout(c)` record takes the next words that hold it; a
record that does not fit splits between the remaining registers and the
area while nothing has gone to the area yet, and once one argument is
there every later one is. A value aligned to eight, an `i64`, `u64` or
`f64` or a record holding one, starts at an even register and at an
eight-byte offset of the area. The caller extends a narrow integer
argument to a word, and the callee a narrow result. A record result of up
to four bytes returns in r0, an eight-byte scalar in r0–r1, and a larger
record through a hidden address in r0, which takes the first argument
register. With a description's float unit the VFP variant (D616) passes an
`f32`, an `f64` and a record of one to four of one of them in s0–s15
instead, and returns one in s0–s3 or d0–d3. Copies stay within the actual
object extent.

RV32 firmware's C ABI is the RISC-V psABI's soft-float `ilp32` (D660,
D677): little-endian, 32-bit pointers, `int` and `long`, and no
floating-point registers, so `f32` is one integer word and `f64` two.
Scalar alignment is natural, an eight-byte scalar at eight, and the stack
is kept 16-byte aligned. Arguments use a0–a7 in four-byte words: a value
of up to eight bytes, scalar or C record, takes one or two, low word first,
and splits between a7 and the stack when one register is left; a larger C
record passes a pointer to a caller-owned copy, and a larger result comes
back through a hidden pointer in a0. Stack arguments occupy four-byte
words, aligned to their own alignment up to sixteen. An unnamed eight-byte
argument takes an even register pair. Every Landin frame keeps x8 as the
entry CFA, the saved return address at CFA−4 and the previous frame pointer
at CFA−8. The planner holds this convention to GCC's (D677); C signatures,
records and variadic calls stay disabled on RV32 (D920).


A final `, ...` after at least one fixed parameter marks a variadic C
signature. It is not [0960]'s `! ...`. Variadic calls use only positional
arguments, including their fixed prefix, evaluated in written order. Their
unnamed tail admits scalars, pointers (including named optional unions) and
fixed C callbacks, not aggregates, arrays, slices, atoms or erased values.
Outgoing direct and indirect calls promote unnamed f32 to f64 and bool/narrow
integers to C int; untyped integer and floating literals take i32 and f64
respectively. Other admitted tail identities remain unchanged. SysV calls
supply the ABI's SSE-register count; Darwin places every promoted unnamed
argument in an eight-byte stack slot; standard AAPCS64 assigns them as
named arguments. RISC-V LP64D assigns the promoted unnamed tail by the integer
convention, including floating-point bit patterns; after one unnamed argument
goes to the stack, all subsequent unnamed arguments go to the stack.
AAPCS32 calls no variadic function yet: a variadic C signature is refused
there, and a fixed-arity C function that makes the call is imported
instead (D922).
Fixed arguments retain their declared
types. Variadic C function values may be stored and called in Landin, but a C
callback parameter, result or record field must have a fixed signature.
A native Landin definition that
receives varargs is refused: incoming entries require a generated C adapter
with an explicit extraction schema rather than an untyped Landin `va_list`.
No declared or inferred Landin error set, exception unwinding, or `longjmp`
across Landin frames is part of this boundary.

Header processing belongs to Clang, which the deterministic binding
generator `refine bindings` asks for a header's AST (D820); no compilation
reads a header. The generator contract covers declarations
and C adapters for integer-backed enums, untagged unions, bitfields, globals,
thread-local access, nullable callbacks and schema-defined incoming varargs.
It does not introduce native C union, bitfield or TLS grammar. Policy supplies
missing nullability, origin, retention and adapter choices, not handwritten
replacement signatures. Nullable callbacks require a genuine code-pointer
adapter representation, never a pointer to a function-value cell. Selected
extended/x87 or 128-bit scalars, complex, vector, atomic or volatile types,
old-style or non-C-calling-convention functions, packed, overaligned, flexible
or zero-size by-value records, anonymous unaliased declarations, unsupported
arrays, unsafe, stale or missing policies, and unsupported `va_list` forwarding
receive explicit generator refusals rather than guessed layout or a fallback
ABI. Enums, unions, bitfields, globals and TLS, nullable callbacks and bounded
incoming-varargs schemas cannot be refused wholesale as a completion shortcut.
This rule states the generator's contract; it is not a claim that its
implementation or differential evidence is complete.

A known integer-to-pointer construction whose value is zero after target
`usize` conversion is refused, including a closed folded expression. A dynamic
construction tests the converted address for zero and traps before producing a
pointer; this check remains in `unchecked`. Integer construction still loses
origin, not non-nullness. Foreign nullable data pointers use a named one-atom
pointer union and exhaustive `match`. Absent allocator backing uses that same
ordinary union discipline, never a forged `ptr(0)` or `ptr(1)` allocation.
`core/mem.detach` reports `not_empty` for a nonempty prefix and `empty`
for already absent backing; a successful release clears backing to its atom.

Foreign failure detail is ordinary explicit state. `platform/posix` reads the
errno after a documented libc failure indication on Darwin and FreeBSD,
through `platform/libc`'s `errno_cell` before any other host call, and on
Linux takes it from the failing system call's negative result (D279); either
way it reaches `hosted/system` or a provider built over it, `hosted/blocking`,
as an atom of `posix.errno` with its number (D298). Each retains the exact
terminal value in the last-error cell the system handle names, exposed by
`system.last_errno` and `blocking.last_errno`: the process's private cell for a
handle from `system.new()` or `blocking.new()`, or a caller-declared
`system.space` for one from `system.over` or `blocking.over` (D288, D476).
Safe interrupted open/read/write attempts may retry; completed
read/write progress is never replayed. Close consumes the handle even on
failure and is never blindly retried, including EINTR. These facts neither add
payloads to error atoms nor make errno a public Landin variable.

The hosted argument root belongs to `platform/posix`, which defines the public
C-convention routine `_landin_host_initialize_arguments` with the signature
`(count: i32, escaping values: ptr ptr u8, escaping environment: ptr ptr u8)
-> none`, which C declares as
`void _landin_host_initialize_arguments(int argc, char **argv, char **envp);`
under the platform symbol prefix. When a hosted entry is
selected and the program defines a C routine with that link symbol, the
selected no-argument Landin entry calls it with the actual incoming C carriers,
`argc`, `argv` and `envp`, still in the first three argument registers, before
its source body runs; a program that defines none calls nothing. Beside
a hosted entry every declaration carrying that symbol must be exactly
`extern(c) (i32, ptr ptr u8, ptr ptr u8) -> none`, whatever its `escaping`
markers, or it is refused. The environment table is retained beside the
argument table without copying, a null table meaning an empty environment, and
an identical repeat must repeat all three carriers. A C-owned startup that drives public C-convention Landin routines
calls it explicitly before `system.new()` or `blocking.new()` can mint an argument-table
capability and before starting any thread that may do so. Merely importing
`core/io` does not perform initialization, and file, stream and heap work,
which needs no argument root, may run without it. Ordinary exports and
callbacks never initialize, replace or reset this state.

The host I/O and heap constructors are public, zero-argument library routines.
Any ordinary hosted routine can call them; hosted argument services still
require the startup described here. Constructor use is not restricted to the
entry point or to a routine that received a capability argument. A routine's
parameter list therefore records supplied capabilities, not an enforced upper
bound on host I/O or allocation in its call tree [1660] [1680].
For a call tree that uses only its supplied providers, a caller can substitute
an in-memory world or bounded allocator without changing that code. Establishing
that premise requires inspecting the called code; a signature alone cannot
establish it, including for code offered as untrusted.

The first call requires a nonnegative `argc` and non-null `argv` and retains that
exact pair as the one argument root. It allocates and copies nothing: the C
owner must keep the `argv` table and every argument it names readable for the
whole lifetime of every Landin world, view and callback derived from them. A
later call with the identical count and pointer is harmless; a negative count,
null table or attempt to replace either part of the established root traps.
`system.new()` and `blocking.new()` trap before initialization. The published user table begins
at `argv + 1`, its count is `max(argc - 1, 0)`, and indexed lookup traps on a
null entry within that count.

The compiler names no other host routine, except that a static Linux link
enters the program at `platform/linux`'s `_landin_start` (D280). The public
module `platform/libc` declares the C library beneath the hosted providers as
ordinary `extern(c)` imports: `open`, `read`, `write`, `close`, `strlen`, `malloc`, `free`, `stat`
and the calling thread's errno cell, with the constants and records whose
values differ between systems selected by `compiler.os` and the C ABI. These
are library declarations, not privileged language operations, and the
compiler reserves none of their names. On Darwin and FreeBSD, `hosted/system` and
`hosted/heap` reach the host only through them. On Linux they reach it through
the public module `platform/linux`, which declares Linux's system calls in
source as ordinary assembly blocks and owns the process entry `_landin_start`
(D279); a hosted Linux executable links statically by default, with no C
runtime or library, and `--link=libc` links C's runtime instead (D280).
`hosted/system` turns descriptors and pointer-and-length
argument views into ordinary values and maps foreseeable host failures onto
declared atoms; it opens and closes files and names the streams but reads and
writes none, so it is no world (D476). `hosted/blocking`, built over a system
handle, reads and writes, and threads its `world(provider)` concept as the
authority for opening files and touching streams [1660] [1680]. The required `world.write_some` reports counted
progress for one attempt, with no transfer on failure and no host call for an
empty slice. `io.write_text` takes a provider of `io.writer`, a file and an
`utf8` value. It delegates to `io.write` with the text's existing byte view
and reports the same `io.io_failed`, which may follow partial output (D6302).
`world.same_file` follows path aliases and compares file identity
before any destructive output open; a missing output returns false, while
failed input lookup or other output lookup failures refuse. It assumes stable
names, rather than providing race-safe output opening. D153 states these
ordinary library contracts and their provider obligations, and D276 the
boundary that replaced its compiler-emitted bridge.

### [1990] Firmware and machine directives have explicit target contracts

D229 enables the constrained Cortex-M0 firmware path. The request selects
`--target=cortex-m0 --firmware-entry=NAME` and an assembly or executable output.
NAME is a source declaration in the entry module, not a linker symbol or a
hosted `main` convention. It must identify one defined, nongeneric ordinary
`() -> none` or `() -> noreturn` routine, or a naked `() -> none` routine,
with no declared error outcome. Source duplicate
names, missing entries, invalid signatures and duplicate request options are
errors. Entry selection does not require `public`. A different explicit
`link(symbol: text)` does not change which source declaration is selected.
Hosted entry and linkage rules remain [1970]/[1975].

The image follows the profile the program's device description selects
(D542, D543): its regions, where each part of the image is placed, its stack
and its vector table. A program that imports no description is given the
constrained reference profile, `platform/cortex_m/reference`: 32 KiB flash at
zero and 16 KiB RAM at `0x20000000`, the initial SP `0x20004000`, aligned to
eight bytes, the upper 4 KiB of RAM reserved for stacks, so static RAM ends no
later than `0x20003000`. That is a constrained test profile, not permission
to use a board's larger flash. The firmware request refuses a compiler-framed
routine when its known frame alone, including saved registers and reserved
homes, exceeds the selected stack reservation. This does not bound total stack
use across calls or interrupts; those paths remain programmer obligations.
The compiler creates the profile's vector image, as many words as its
description counts, aligned to its length rounded up to a power of two and
no less than 128 bytes, at its boot address (D545). An `rp2040-boot2` image
begins instead with the description's second stage, the naked routine it
marks `link(boot_stage)`, assembled into the 256 bytes before the table and
sealed with the boot ROM's checksum in their last four (D587, D588). An
`rp2350-image-block` image's table is followed directly by the IMAGE_DEF
block its boot ROM searches the first 4 KiB of flash for (D637, D638). Its first two words are
the initial SP and compiler reset function. The slots a handler may take are
the profile's (D544): its core's architectural exceptions and 16 + IRQ for
each interrupt its description names; every other slot is zero, which in the
reference is core slots 4–10 and 12–13 and slots 21 and 42–47 of its 48.
Other unspecified handlers enter the compiler's terminal unhandled-exception
loop. There is no VTOR relocation, exclusive-access primitive or priority
grouping. A Thumb-2 level selects its own instructions: hardware division
(D255), the long multiply (D605) and, at `armv8-m.main`, acquiring loads
and releasing stores (D606). With a float unit (D615) an exception taken in
a float context stacks the extended frame (D618), and a fibre's context
holds d8-d15 and FPSCR (D620); without one there is no FPU frame.

On `rv32` (D660) the image begins instead with its entry word,
`_landin_firmware_entry`, a jump to compiler reset, and the table follows
at the first address its alignment allows, one jump per slot (D662,
D686). Reset clears mstatus.MIE, writes mtvec as the core's interrupt
model needs, sets sp to the stack's top, copies and clears as below,
fences, sets MIE and calls the entry. A handler is entered through
compiler-owned code (D680): a stub saves ra, t0-t6 and a0-a7 and calls an
`extern(interrupt)` routine, which is an ordinary routine, and its unwind
rules return to mepc; a naked routine is jumped to from a slot the
hardware enters and owns its `mret`; there is no nesting. The unhandled
loop first records mcause, mepc, mtval, the interrupted sp and a count in
`_landin_firmware_trap_*` cells a probe reads as memory (D656). A description's
stage runs from the entry word, before reset (D684), and an `esp-app-image`
profile's executable is followed by the image its ROM loads, `OUT.bin`
(D683, D685).

Reset masks configurable interrupts, initializes reserved r9 and the root
r11 to zero, and, when the description has a float unit (D615), gives CP10
and CP11 full access in CPACR followed by DSB and ISB, before anything can
execute a float instruction, leaving lazy stacking at its reset default
(D618). It then copies text and read-only data a description places in
RAM (D1359), then initialized RAM data and RAM code, each from its load
address, skipping a copy whose source is already its destination, and
clears BSS. `--firmware-layout=ram` derives an in-place SRAM image instead
of the default boot image (D900); a debugger establishes the core and
device state before entering its startup. DSB and ISB precede unmasking and transfer to the
selected entry. It does not call user module initializers [1460]/[1940],
construct a hosted environment, allocate memory or run a scheduler. This reset
contract assumes execution through the hardware reset vector, with no NMI or
fault during initialization; a custom NMI/HardFault handler cannot assume
initialized storage before reset has completed it, nor, where reset copies
the text, that its own code is there yet. D232 routes ordinary entry return and failed language checks to the selected
panic handler, or the terminal default. Naked fallthrough retains its
undefined-instruction guard. Hardware faults retain hardware fault dispatch;
no failure is returned to a nonexistent hosted caller. `none` remains absence of a result, not the
distinct `noreturn` return form (D231).

`extern(interrupt)` and `extern(naked)` are distinct structural function
conventions, separate from ordinary and C functions. Definitions are
nongeneric, have exactly `() -> none`, and declare no error set. Machine
conventions are also available in function types. Values retain that exact
convention through assignment, parameters, aggregates and generic matching.
Taking their function value is allowed; converting to ordinary/C convention
or calling it with ordinary source call syntax is refused. A vector reference
is a machine entry, not such a call. Interrupt bodies may call ordinary
functions and must handle any declared failure locally. Traps still trap.
There is no implicit keep attached to either convention.

On exception entry ARMv6-M saves r0–r3, r12, incoming LR, return PC and xPSR
on the interrupted stack, adding the architectural alignment word when needed.
With a float unit, an exception that interrupts a context with an active
float state stacks ARMv7-M's extended frame, s0–s15, FPSCR and a reserved
word as well, whose space is reserved and filled lazily (D618).
Handler mode uses MSP; thread mode may use MSP or programmer-established PSP.
Ordinary and interrupt routines preserve each r4–r7 register their emitted
instructions use, and with a float unit d8–d15, which only an assembly block
can name, so a framed routine that holds one saves all eight (D617). An ordinary routine with no calls, no inline assembly, and no transient
stack changes may use SP-relative homes, leave r11 and LR untouched, and save only
the low registers it uses. Other routines construct a previous-r11/incoming-LR
eight-byte record before publishing r11; they also save the low register used
to carry r11 and round the low save area for eight-byte call alignment. r8 and
r10 are untouched, r9 remains reserved, and a published r11 is restored.
Incoming LR in an interrupt record is EXC_RETURN, not a code address.
The epilogue uses BX LR; the hardware restores volatile state,
flags and the interrupted stack. `0xfffffff1`, `0xfffffff9` and `0xfffffffd`
are respectively supported returns to a handler, a thread using MSP, and a
thread using PSP; with a float unit `0xffffffe1`, `0xffffffe9` and
`0xffffffed` are the same three returns from an extended frame, and the
epilogue's BX LR takes either. The NVIC implements four programmable priority levels (the upper two
priority bits), with fixed NMI/HardFault priorities and no priority grouping.
Higher-priority interrupts may nest; same/lower priority ones remain pending. PRIMASK masks configurable exceptions, not NMI/HardFault
or DMA. The compiler adds no interrupt masking around source memory events.
Eight-byte alignment at ordinary calls, callee saves, no red zone and the
private r12 zero-success/nonzero-failure outcome are unchanged. Zero is not
added to any ordinary source atom domain.

A naked body consists of one `assembler.block` statement. It has no compiler
frame, saved registers, local bindings, ordinary source calls, source branches,
cleanup or implicit return. Its text may contain labels, explicit branches
and machine return instructions; an appended trap handles fallthrough. The
programmer owns stack selection, alignment, callee saves, r9/r11 obligations,
LR/EXC_RETURN and any calls written in the assembly. A naked selected entry
runs after compiler reset initialization; it does not replace the reset
loader. This is the explicit exception to [1550]'s frame guarantee. It does
not permit an ordinary routine to omit its frame.

`assembler.block` takes a quoted or raw fixed text literal in a routine body,
optionally followed by operands [1630], and nothing else: D1662 removed the
positional value that once followed the text, and the parser refuses one,
which the grammar derives as an ordinary argument. The fixed text is not a
runtime argument. D248 records the operand form.
[1820]'s `arguments` derive operands after any call's positional arguments,
because which callee a name denotes is not the grammar's to say; the checker
refuses them on every call but `assembler.block`. A module tool directive
takes expressions only.

An operand is `in name: type at register = expression`,
`inout name: type at register = expression`, `out name: type at register`
or `out _ at register`. Its name is its `{name}` template slot and, for an
output, its result field; it declares nothing any scope can see, and two
operands of one block cannot share a name. Its type is an exact enabled
integer scalar no wider than one register of the target, or `f32` or `f64`
(D630): not bool, a pointer, a distinct type or a type
formal. An integer is placed at an integer register or `general`, a float
at a float register or `float`, and a profile with no float registers
refuses a float operand. An input is evaluated
once, in written order, before the block, in the declared type's context;
a narrower integer is zero- or sign-extended to the full register as its
type says, and a float occupies its register's low bits at its own width.
An output takes the low bits of its register. `inout` passes its input
in and its output out of one register, and its output has its input's type.
A block with no named output is `none`; with one, it is that output's
scalar; with more, it is the anonymous aggregate of [0990] whose fields are
the named outputs in written order. Binding, assignment, destructuring,
discard [1020] and D244 treat that value as they treat a call's.

A register is a name the selected target's table answers for, never text:

| | Cortex-M0 | Hosted x86-64 | Hosted arm64 | RV64 Linux | RV32 |
| --- | --- | --- | --- | --- | --- |
| instruction text | ARMv6-M unified | AT&T | GNU or Apple arm64 | GNU RISC-V | GNU RISC-V |
| integer operand registers | `r0`–`r7` | `rax` `rbx` `rcx` `rdx` `rsi` `rdi` `r8`–`r15` | `x0`–`x17`, `x19`–`x28` | `x5`–`x7`, `x9`–`x31` | `x5`–`x7`, `x9`–`x31` |
| `general` chooses from | `r0`–`r7` | `rax` `rcx` `rdx` `rsi` `rdi` `r8`–`r11` | `x0`–`x17` | `x5`–`x7`, `x10`–`x17`, `x28`–`x31` | `x5`–`x7`, `x10`–`x17`, `x28`–`x31` |
| float operand registers | `d0`–`d15` with an FPv5-D16 unit (D615), else none | `xmm0`–`xmm15` | `v0`–`v31` | `f0`–`f31` | none |
| `float` chooses from | `d0`–`d7` with the unit | `xmm0`–`xmm15` | `v0`–`v7`, `v16`–`v31` | `f0`–`f7`, `f10`–`f17`, `f28`–`f31` | none |
| every ordinary block overwrites | `r0`–`r7`, flags, and with the unit the `float` row and FPSCR's flags | the `general` and `float` rows, flags | the `general` and `float` rows, flags | the `general` and `float` rows | the `general` row |
| saved by the routine when a block names one | `d8`–`d15` with the unit | `rbx`, `r12`–`r15` | `x19`–`x28`, `v8`–`v15` | `x9`, `x18`–`x27`, `f8`, `f9`, `f18`–`f27` | `x9`, `x18`–`x27` |
| never named | `r8`–`r15` and their aliases, `sp`, `lr`, `pc`, `msp`, `psp`, `control` | `rsp`, `rbp`, `rip` | `sp`, `fp`, `lr`, `x18`, `x29`, `x30` | `x1`–`x4`, `x8` and their aliases; `x0` by an operand | `x1`–`x4`, `x8` and their aliases; `x0` by an operand |

A fixed register is its full-width name; `general` and `float` are the two
classes, spelled the same on every target, and each asks the compiler to
choose a register of its row it does not otherwise name in the block. Every
register an operand names is distinct from every other, and a block cannot
ask a class for more registers than it has left once its fixed registers and
every register its text names are set aside; the two classes count apart. Every ordinary
block may overwrite the overwritten row; a register the routine saves must be
declared, as an operand or as `out _ at register`, which is what makes the
routine save and restore it. A discarded output names one fixed register.
The text writes `{name}` where an operand's register belongs, spelled at the
width its type selects (`%eax` or `%rax`, `w9` or `x9`, `r3`; RV64 and RV32
use their full-width `xN` name for every enabled integer width; a float register
is `%xmm3` at both widths, `s3` or `d3` on arm64, `f3` on RV64, and on a
Cortex-M float unit `s6` for an `f32` at `d3` and `d3` for an `f64`); `{{`
and `}}` are literal braces. Every `{name}` must name an operand, every `general`
operand must be written in the text, and every register the text names at
any width must be declared or overwritten and never be one no block names.
Frame pointers, stack pointers, link registers, the platform register and
Cortex-M0's reserved r9 are therefore never named, and no register is
reserved by the language beyond them. RISC-V's `x0`, `zero`, reads as zero
and discards every write, so an ordinary block's text may name it as a
source or a destination, as in `sw zero, 4(t0)` or `csrrw zero, mscratch,
zero`; no operand names it, since an input there would be lost and an
output would read zero (D1320). arm64's `v8`–`v15`, whose low halves
AAPCS64 preserves, and RV64's `f8`, `f9` and `f18`–`f27` (`fs0`–`fs11`)
are declared as the saved integer registers are, at whatever width the text
names them: `d8`, `s8` and `q8` are all `v8`, x86-64's `ymm3` and `zmm3`
are `xmm3`, and on a Cortex-M float unit `s16` and `s17` are the halves of
`d8`, one of the eight its routine saves. RV64 and RV32 operands use canonical `xN` and `fN` names, while raw text
may use the ABI's `a`, `t` and `s` aliases and their float `fa`, `ft` and
`fs` forms. An alias identifies the same register for declaration checks
and exclusion from a class, so naming `s1` requires declaring `x9` and
naming `fs0` requires declaring `f8`. The private failure registers are
overwritten: a failure outcome is copied out as its call returns and is never
live across a block.

Every block is a conservative read/write, call and trap boundary in IR, on
every target: memory knowledge is invalidated and memory operations cannot be
moved across it, and it runs exactly once each time it is reached, never
removed, duplicated or merged, in order with other blocks, volatile accesses,
atomics, barriers and calls. The memory effect is fixed; no block declares a
narrower one (D248). This compiler boundary alone issues no hardware barrier
and establishes neither device completion nor cache coherence. D227's
external-writer obligations remain.

The text is at most 4096 decoded ASCII bytes, or 32768 in a naked Xtensa
body (D903), using LF, horizontal tabs and printable characters. Every
rule below reads a line without the blanks and tabs around it (D1054). A
line may end in the selected target's own line
comment, from its marker to the end of the line: `@` on Cortex-M0, `//` on
arm64 and `#` on x86-64, RV64, RV32 and Xtensa, the spelling that target's GNU or Apple
assembler reads (D597). In an ordinary and a naked block alike the comment
is removed before any other rule reads the text, so nothing in it is an
instruction, a register, a label or a `{name}` slot, and the emitted assembly
does not hold it. Every other comment form is refused, naming the target's
own: `/*`, another target's marker, and on Cortex-M0 and arm64 a line that
begins with `#`. A number is the assembler's syntax and takes no digit
separator; the refusal names the number to write. Directives, statement
separators, labels and symbol assignments
are refused in an ordinary block, which is straight-line: it cannot branch,
call, return or change control mode, on x86-64 behind an instruction prefix
or in a far form either (D1117), except that Cortex-M0 `svc` enters the
SVC exception handler at vector 11. That handler decides whether execution
resumes after `svc`; this exception does not admit other control transfers
in an ordinary block. At the default `armv6-m` level the
accepted spelling is a bounded subset of ARMv6-M unified assembly; its
instruction allowlist is an implementation limit, pinned by the machine
checks. At the Thumb-2 levels, `armv7-m`, `armv7e-m` and `armv8-m.main`, the
checker retains the text and straight-line restrictions, and the assembler enforces the selected
architecture's instruction set. `UDF` and `BKPT` are refused in ordinary
blocks at every level because they enter exception handling. Naked blocks
additionally admit labels, branches, BL/BLX/BX, PUSH/POP, UDF and the
MSP/PSP/CONTROL system registers, and take no operands. CPS changes
PRIMASK at every level and may change FAULTMASK at a Thumb-2 level;
barrier operands are `sy` or omitted. BASEPRI and FAULTMASK system registers
are available at those higher levels. Unsupported system registers remain
refused. On hosted x86-64, arm64 and RV64 the checker refuses control transfer
by mnemonic and leaves which instructions exist to the platform assembler.
The system call, x86-64 `syscall`, arm64 `svc` and RV64 `ecall`, returns to
the next instruction and is not a control transfer there (D281). RV32
reads RV64's rule, except that firmware's `wfi` resumes at the next
instruction and is admitted, and its `ecall`, an exception that enters the
unhandled loop, is refused (D670). Unencodable operands and instructions remain explicit assembler
failures under the pinned flags, never a target upgrade. Assembly must not
overwrite compiler spill or frame storage, saved registers or immutable
source storage through an indirect address, leave the stack pointer changed,
on x86-64 leave the direction flag set, or leave a float unit's rounding
mode or exception flags other than it found them: x86-64's MXCSR, arm64's
FPCR and FPSR, RV64's `fcsr` and a Cortex-M float unit's FPSCR (D630). An instruction's implicit register
effects are the programmer's to declare, as `cpuid`'s write of `rbx` is.
Arbitrary machine text cannot prove those obligations.

This compiler lowers ordinary assembly on every implemented architecture.
The shorthand form retains its Cortex-M contract, and naked routines retain
theirs on Cortex-M. Naked routines are admitted on hosted x86-64, arm64 and
RV64 as well: their text is verbatim, keeps the uniform text rules but may
transfer control, takes no operands and is followed by a trap (D279).
The synthetic target has no registers and refuses assembly outright.

Placement is a declaration annotation:
`link(section: text, align: integer, vector: integer, keep, symbol: text,
region: text)`.
Only supplied attributes apply, and duplicate attributes/annotations are
errors. Section names are at most 80 ASCII letters, digits, underscores or
dots, with a nonempty suffix. Functions select `.text.*` (flash) or
`.ramtext.*` (RAM execution with a flash load image, in a region code runs
in, D688); immutable data selects
`.rodata.*`, mutable data `.data.*` or `.bss.*`. An explicit BSS initializer
must be `zeroed` or the integer literal `0`. Compiler `.landin_` section names
are reserved. Alignment is a decimal power of two from 1 through 256 and is
a minimum placement alignment; type layout and `alignof` do not change.
Alignment and vector indexes use decimal integer literals, with the ordinary
digit separators allowed; nondecimal prefixes and computed expressions refuse.
Without a section annotation every datum/routine has its own input section;
mutable zero images use BSS and immutable images use flash.

`keep` marks the containing input section as a retention root. Naming the
same section deliberately coalesces its objects, and keep on any of them
retains that section. Relocations from retained sections retain their targets.
Unreferenced sections are garbage-collected. Symbol linkage does not itself
retain a section. Cortex module data may give one explicit ASCII identifier
as its symbol; symbols cannot collide with other explicit declarations or
compiler startup/private Arm helpers. Function symbol spelling retains
[1975]'s existing rules. Ordinary and C aggregate layout do not change.

`vector: N` associates a defined interrupt/naked routine with one unique
exception slot the selected profile implements (D544): in the constrained
reference 2, 3, 11, 14, 15, 16–20 or 22–41. Slots are absolute vector indexes,
not IRQ numbers; external IRQ n is slot 16 + n. `region: text` places the
declaration in a region of the selected description (D547), and
`boot_stage` marks a description's second-stage boot routine, which its boot
kind places (D587). Zero, reset, reserved slots, duplicates and
ordinary/C routines are refused. Emitting such an annotation requires an
explicit firmware-entry request. The compiler-owned kept vector image carries
a relocation to the handler; an unreferenced interrupt routine without keep
can still disappear. Thumb function relocations retain bit zero; data
addresses are not tagged as code. Linker-defined startup addresses distinguish
load from execution locations. Existing static function/text-address images
remain relocations, not calls or user-code initialization. The compiler does
not enable an arbitrary source initializer referring to a linker symbol;
fixed assembly can name the documented `_landin_firmware_*` startup symbols.

Executable emission retains assembly, object, compiler-generated linker
script, ELF and map as explicit outputs; `--linker-script=FILE` links with a
developer's script instead, held to D546's contract. The driver passes each host effect
through `Landin.Platform`, checks output/source aliases before writes, uses
ARMv6-M Thumb/AAPCS soft-float assembler flags with fatal warnings, and links
with no hosted startup, default libraries or libc. Only the selected private
`thumb/v6-m/nofp/libgcc.a` helper closure is admitted. This does not enable the
general C source surface. The derived script checks flash bounds, static RAM/stack
overlap and the vector address/size; unresolved symbols and relocation or
encoding failures remain reported tool failures. Before emission the
program's static images are held to the selected profile's capacities
(D537): every written image, including one section GC would drop, to the
region text is placed in, 32 KiB in the reference, or the vectors' when
reset copies the text (D1359), and every mutable written
image to the data region, 16 KiB in the reference. The linker stays the
authority for the map itself.
Hosted placement annotations, arbitrary section addresses,
weak symbols, inline hints and general tool directives remain explicit
refusals. No request is silently ignored.

### [1995] A stack switch resumes another stack, and every frame checks its stack

[1675] teaches fibres through `core/fibre` and leaves unsaid what the two
stack builtins under it do, where a fibre may lose the core and what a
routine owes the stack it runs on.

`compiler.stack_prepare(stack, entry, argument)` takes a `[]mut u8`, a
function value of type `(argument: usize) -> noreturn` and a `usize`, and
gives the `usize` stack pointer a later switch resumes. It aligns the top
of `stack` down to the target's call alignment and lays a first frame
that, when resumed, calls `entry(argument)`, ends the frame-pointer chain
and its unwind information there, and holds the stack's limit: the slice's
base plus the target's margin. A slice too small for that frame and the
margin traps `stack_exhausted`. `compiler.stack_switch(save, resume)`
takes a `ptr mut usize` and a `usize`. It saves the callee-saved registers,
the frame pointer and the current stack's limit on the current stack,
stores the stack pointer through `save`, resumes the context `resume`
names with its limit, and returns when something resumes the saved one.
Each evaluates its arguments once, left to right (D450, D472). On
Cortex-M0 a prepared stack runs on the process stack pointer and the
saved context records which stack pointer it resumes (D460). Both are
admitted on every target with a native backend and on no other; an
argument outside this contract, or a target that does not admit them, is
L0344 (D453).

A switch is a full compiler memory boundary: no ordinary access is
carried across one in a register. A fibre gives the core away only inside
a call to an entry of the provider that runs it, and a provider states
which of its entries may switch; one that does not wait never does. The
fibres of one provider are one CPU execution context in D227's sense, a
switch is sequenced-before within it, and a fibre does not move between
threads. Threads are not a provider of `core/fibre`'s concepts (D446).

In a program whose whole program holds a `compiler.stack_prepare`, every
ordinary routine compares the stack pointer less its frame with the
current stack's limit after its frame record and before it reserves its
frame, and below it traps `stack_exhausted` at its declaration's site,
with nothing of its frame written; a call area larger than the target's
unchecked figure is checked the same way. The stack the program started on
has no limit. A call-free routine whose frame is within the unchecked
figure, a naked routine, the selected panic handler and, on Cortex-M0, an
interrupt handler are not checked; the margin pays for what runs below a
checked frame (D471, D472). A program with no `compiler.stack_prepare` has
no check, and its code is unchanged. `stack_exhausted` is `core/panic`'s
fifth kind, and D232's handler takes the five-atom domain (D451).

The current stack's limit is the running thread's: on Linux and FreeBSD a
word of its thread storage [1996], on Darwin the slot of a pthread key the
program makes before Landin code runs and reads directly, and on firmware
one cell (D497, D506). A thread whose limit is zero, the one the program
started on and a C thread calling into Landin, never traps until a switch
installs a prepared stack's. On static Linux the routines that make the
first thread's storage, platform/linux's `_landin_start...`, run before the
thread has a thread pointer and are not checked (D504). Off Linux, the
default report claims one latch before it moves to the report stack that
every thread shares, and a thread that finds the latch claimed writes
nothing and waits for the process to end (D498, D507).

### [1996] Each thread has its own instance of thread storage

[1610] and [1640] say what a link annotation names and places, and nothing
of threads. `link(thread)` before a module binding gives it one instance in
every thread (D496). A thread's reads and writes, its `addr` and its
`inout` arguments reach that thread's instance and no other; the instance
begins zeroed when its thread begins, so the binding is `mut`, takes no
value and has a type with a zero image (L0347, L0328). It places no
routine and takes no `symbol` or `section`, which would name or place one
instance for every thread (L0347). Every name of a shared binding is
placed. On a hosted target the instance is in the system's thread storage:
ELF thread-local storage in the local-exec model on Linux and FreeBSD, laid
by platform/linux's start in a static Linux program and by the C library
otherwise, and Darwin's thread-local variables. On firmware it is ordinary
module storage, which interrupt handlers share as they share any.

An instance's address is valid while its thread runs, which is as long as
any frame of that thread lives, and the origin rules treat it as a module
binding's: it may be passed, returned and kept in the thread's frames, and
in its thread storage only as an integer, since thread storage holds no
pointer (L0328). A store of it, or of a reference the body took from it,
into a module binding without `link(thread)` is refused, since every thread
reads that binding (L0314, D772). Keeping it anywhere else another thread
reads it after the thread has ended is the program's to avoid, as for any
pointer a thread hands another (D505).

## Standard library contracts

### Command-line argument relationships

A `core/args` row can name other rows of its own command using
`args.requires` and `args.conflicts` (D6300). Each call sets the
corresponding list on the returned row, which lends that list. Names
are the long names of options and flags without dashes, or the names
of positional arguments. A command table with an unknown name or a
self-reference is refused with `invalid_table`.

When a row is explicitly given, all rows it requires must also be
explicitly given, and none of the rows it conflicts with may be given.
Defaults do not participate. The order of the words does not affect
the relationship. A requirement goes in one direction, and a single
conflict declaration excludes the pair. Both `parse` and
`parse_process` enforce these rules when finishing the command, and
`explain` names both rows on `missing_requirement` or
`conflicting_arguments`.

## THE DECISIONS THIS DOCUMENT TOOK

A rule above is one of two things, and a reader cannot tell them apart by
reading it: a transcription of something `tour.md` already decided, or a
decision taken because the tour said nothing and an implementation could not
proceed without one. The decisions are listed here with what the tour said
before, what was chosen, and what a competent reader could have chosen
instead — because a decision written in the same voice as a transcription
looks like it was always there, and [1050] was missed twice by a reader who
assumed exactly that.

A decision leaves this register only when new evidence closes it: a program
that cannot be written, a target that cannot be reached, or a paragraph of the
tour that turns out to have settled it after all. Completed implementation
does not remove a decision, because its alternative and fixture remain useful
review evidence. The history records the delivered vertical slice; this
register does not repeat its implementation diary.

The register is the fourteen sections that follow, and they are the subjects
`tour.md` teaches, in the order it teaches them, so a question about arrays is
answered in one place whichever document it is asked of. It was chronological
until the documents were reorganised by subject, which is why the numbers now
run out of order: D1 and D2 are scope decisions and sit beside D233, which was
taken far later. Within a section, too, related decisions sit together
whatever their numbers. A heading is a stable citation target,
and nothing that cites one has to know where it sits.

The individual decisions now live one per file under `docs/decisions/` and are indexed by subject in [`docs/decisions.md`](docs/decisions.md).
