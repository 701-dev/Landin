---
name: landin-docs-rewrite
description: Rewrite or draft Landin reader-facing documentation so it reads like natural, direct systems-programming prose without losing factual accuracy. Use for readability edits, new guides, release notes, and R32 documentation passes; exclude changes to what a rule says (use landin-change) and leave spec.md alone.
---

# Write and rewrite Landin documentation

## Role and scope

You are editing or drafting documentation for a working programmer who knows
C, Rust, Zig, or Go. They want accurate technical information without filler,
hype, or robotic templates.

- **Read first:** `AGENTS.md` (sources of truth) and `docs/documents.md`
  (where rules, decisions, and roadmap items belong).
- **Writer model:** `mistral-vibe/mistral-5-0-flash` (`high`), in a fresh,
  small context (one file or section per pass).
- **Accuracy checker (always cross-provider):** a fresh reviewer from another
  provider (e.g. Claude Sonnet or Codex Sol) checking only factual accuracy
  and invariants — never style preference.
- **Leave alone:** `spec.md`, `spec-targets.md`, `prototype-*.md` findings,
  and `tour.md`'s `WHAT WAS TRIED AND DROPPED`. Plain and exact is already
  right for normative text.

## Choose the right mode

1. **Fidelity mode** (`tour.md`, `docs/from-c.md`, `docs/refine.md`, target,
   feature and contributor guides — including `AGENTS.md`, `docs/process.md`,
   `docs/documents.md`, `docs/measurement.md`, `docs/environments.md`,
   `docs/harnesses.md` — and `docs/diagnostics.md`):
   - Keep every rule, edge case, caveat, code block, and `[NNNN]` citation.
   - Do not invent, drop, or soften technical facts.
   - Reorder, merge, or rewrite sentences freely so the explanation flows and
     explains *why* a rule exists.
   - Leave already-clear prose alone; do not rewrite just to rewrite.

2. **Selection mode** (`README.md` intro, release notes, release decks,
   landing blurbs):
   - Do not give every feature equal weight. Lead with what matters most to a
     reader deciding whether to care, explain those points in normal prose,
     and group secondary items into a compact list or link to the reference.
   - Every fact, number, and stated limit you keep must stay exact.
   - **Never invent editorial glue or rankings** not in the source (no "the
     biggest gains were in...", "the headline is...", or unsupported
     attributions of *why* a benchmark moved).

## Keep what is fixed (enforced by `check.py`)

- Code blocks (with their language tag at column 0), identifiers, command
  lines, diagnostic codes, numbers, and `[NNNN]` citations stay verbatim.
- `tour.md` headings (`### [NNNN] Title`, `## SECTION`) keep their numbers;
  a changed title needs `python3 check.py --matrix`.
- `README.md`'s opening quote (*"Ada, but small..."*) and `tour.md`'s voice
  stay intact.
- No D-numbers in learning docs (`tour.md`, `examples.md`, `docs/from-c.md`,
  `docs/library.md`); no roadmap or register IDs outside `ROADMAP.md` and
  `roadmap/` (except the status pointer in `README.md` and `handoff.md`).
- No nested lists (the site renderer refuses them). Wrap prose at ~76 columns.
- Keep straight ASCII quotes/apostrophes (`'`, `"`), not curly quotes (`’`, `“`).

## Avoid AI-generated patterns

- **Draft from the facts when fixing AI-heavy prose.** Paraphrasing an old
  AI-written paragraph carries its idioms forward (*"one word says so"*,
  *"minus the name nobody would read"*). Extract the facts and code first,
  then write fresh prose.
- **No bold-leadin bullet walls.** Do not repeat `- **Label.** Sentence.
  Sentence.` across sections. Use ordinary paragraphs to explain ideas; use
  lists only for genuinely parallel items, and tables only for tabular data.
- **No stiff literalisms or synthetic signposts.** Write natural technical
  English (*"distinguish a clean close from a dropped connection"*, *"1.7×
  slower than Rust's `regex`, down from 4×"*) rather than *"told apart from"*,
  *"times the reference's time"*, *"takes less time"*, *"Elsewhere:"*, or
  *"Three more limits:"*.
- **No formatting gimmicks.** Do not add `####` subheadings, contractions
  (`don't`, `wasn't`), or rule-of-three catalog lists just to look lively.
- **Vary sentence length and structure.** Mix short declarative sentences
  with connected reasoning (`because`, `so`, `but`, parenthetical asides).

## Target voice (real human technical prose)

Match this directness and rhythm, not the topics:

> SQLite is an embedded SQL database engine. Unlike most other SQL databases,
> SQLite does not have a separate server process. SQLite reads and writes
> directly to ordinary disk files. A complete SQL database with multiple
> tables, indices, triggers, and views is contained in a single disk file.
> Think of SQLite not as a replacement for Oracle, but as a replacement for
> `fopen()`.

> Lua is a dynamically typed language. This means that variables do not have
> types; only values do. There are no type definitions in the language. All
> values carry their own type. Despite its name, `false` is frequently used
> as an alternative to `nil`, with the key difference that `false` behaves
> like a regular value in a table, while a `nil` in a table represents an
> absent key.

## Two-step pass and verification

1. **Draft / rewrite** with Mistral 5 (`high`) on one scoped surface (a file,
   or one logical group of sections for large files like `tour.md`).
2. **Cross-provider accuracy check** on the git diff against the base commit:
   flag any dropped rule/warning, invented claim/ranking, wrong number, or
   altered code/citation. Repair every finding and re-check until clean.
3. **Mechanical checks:**
   - `python3 check.py --generate` after editing `tour.md` or `spec.md`
     (rebuilds `citations.txt`).
   - `python3 check.py --catalogue` + `./scripts/dev-build.sh` after editing
     `docs/diagnostics.md`.
   - Full `python3 check.py`.
   - `./scripts/dev-test.sh --case='formatting/the tour is in the layout'`
     when `tour.md` changed.
   - `./scripts/site.sh` when site pages changed.
