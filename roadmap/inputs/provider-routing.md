# Provider routing from R25's cross-provider rotation

*Placed under `roadmap/inputs/` at the R25 phase gate to record how the
different model providers performed across R25's task types and cross-provider
reviews, and to tune `process.local.toml` role assignments for R26 onward.*

## Observed R25 rotation

| Item | Task type | Author | Reviewer | Outcome and findings |
|---|---|---|---|---|
| `R25.10` | Three-tier CI gate, `scripts/item.py`, process docs | Gemini 4 Neon | Claude Fable | R1 raised 8 issues across gate/process edge cases; R2 + delta approved. |
| `R25.20` | Standalone `spec.md` & `spec-targets.md` | Claude Fable | Codex Astra 6.3 (R1), Gemini 4 Neon (R2) | R1 caught 4 normative contradictions; R2 verified repairs and approved. |
| `R25.30` | Newcomer ergonomics (6 register rows, compiler + stdlib) | Codex Astra 6.3 (11 commits before 5h cap) -> Claude Opus continuation | Gemini 4 Neon | R1 requested changes: caught a real D6304 reference-checking soundness bug and a `spec.md:1047` contradiction; R2 approved. |
| `R25.40` | RV32 `ilp32` C ABI backend & corpus | Gemini 4 Neon | Codex Astra 6.3 | R1 requested changes: caught a real RV32 indirect-struct stack-alignment bug plus test, manifest and doc gaps; R2 verified all fixes and approved. |
| `R25.50` | Xtensa windowed `call8` C ABI backend & corpus | Codex Astra 6.3 | Claude Opus | R1 approved directly after verifying stack offsets with a live GCC probe. |
| `R32.10` | Docs review playbook & newcomer entry-point pass | Claude Opus (with Gemini 4 Neon newcomer audit + Codex Astra accuracy audit) | Gemini 4 Neon | Internal Codex Astra accuracy audit caught 16+8+3 meaning changes before review; Gemini 4 Neon approved R1 and delta R2. |

## What the rotation showed

- **Cross-provider review pays for itself.** Every non-trivial R25 item whose
  author and reviewer came from different providers either surfaced real
  defects that local checks missed (the D6304 soundness bug in `R25.30`, the
  RV32 indirect-struct stack-alignment bug in `R25.40`, four normative
  contradictions in `R25.20`, eight process/gate issues in `R25.10`, and 27
  accuracy findings in `R32.10`) or received an independent empirical probe
  (`R25.50`). Keeping `review` and `verdict` on a distinct `second` provider
  is justified by the defect rate alone.
- **Codex Astra 6.3** delivered high implementation throughput on compiler,
  language and backend work (`R25.30`'s 11 commits across six ergonomics rows
  and `R25.50`'s clean R1 pass on Xtensa windowed `call8`), and was the
  sharpest adversarial reviewer for normative accuracy, ABI edge cases and
  diff-against-spec audits (`R25.20`, `R25.40`, `R32.10`). Its main
  operational constraint was hitting the 5-hour usage cap mid-item on a large
  multi-row item (`R25.30`), so Codex item streams should commit cleanly at
  row boundaries so another provider can continue without rework.
- **Gemini 4 Neon** handled broad cross-cutting process/CI changes (`R25.10`)
  and backend ABI enablement (`R25.40`) reliably, and proved particularly
  effective as both a semantic/soundness reviewer (`R25.30`, `R25.20`
  re-review, `R32.10`) and a newcomer-experience auditor (`R32.10` rubric
  A–F).
- **Claude (Opus / Fable)** produced the cleanest long-form specification and
  reader-facing prose (`R25.20`, `R32.10`), picked up a mid-item compiler
  handoff cleanly (`R25.30`), gave thorough process review (`R25.10`), and
  verified ABI claims empirically against GCC (`R25.50`). Fable's tighter
  quota is best reserved for `prose` (`deep` tier) and high-stakes
  specification rewrites rather than routine item orchestration.

## Recommended `process.local.toml` routing for R26 onward

`process.toml` maps ten roles onto five host-local tiers (`standard`,
`second`, `deep`, `fast`, `small`) with `max_effort = "high"`. For `R26`
onward, configure `process.local.toml` as follows:

| `process.local.toml` tier | Roles in `process.toml` | Recommended provider / model | Notes |
|---|---|---|---|
| `standard` | `manager`, `item`, `design`, `stream` | Gemini 4 Neon (`medium`; `high` for `design` / hard ABI or lowering) or Codex Astra (`medium`) for focused compiler/backend items | Default manager and batch integrator on Gemini 4 Neon (`medium`) to avoid mid-turn 5h caps; assign heavy compiler/backend items to Codex Astra or Gemini 4 Neon depending on quota and commit per logical slice. |
| `second` | `review`, `verdict` | Always a different provider from the item's author: Codex Astra (`medium`/`high`) for Gemini/Claude items; Gemini 4 Neon (`medium`/`high`) or Claude Opus (`medium`/`high`) for Codex items | Prefer Codex Astra for spec/ABI/accuracy reviews and Gemini 4 Neon for compiler soundness, cross-file consistency and documentation reviews. |
| `deep` | `prose` | Claude Fable (`low`; `medium` for major rewrites) | Reserve for `spec.md`, `tour.md`, `README.md`, `examples.md`, diagnostics and `R32` documentation passes; pair with a Gemini newcomer audit and a Codex accuracy re-check (`landin-docs-rewrite`). |
| `fast` | `reading` | Provider's fast tier (e.g. Gemini 4 Neon `low` / Hydrogen `medium`, Codex Sol `low`, or Claude Sonnet) | Log triage, codebase scans and mechanical summaries; keep off `standard`/`deep` quota. |
| `small` | `lookup`, `sorting` | Provider's small tier (e.g. Gemini 4 Hydrogen `low`, Codex Luna `medium`, or Claude Haiku `low`) | Quick lookups, format conversion and classification. |

### Task-type pairing rules

1. **Tooling and driver (`R26` `refine test` / `refine build`):** author on
   Gemini 4 Neon or Codex Astra (`standard`, `medium`); cross-provider review
   on the other (`second`, `medium`).
2. **Standard library and cryptography (`R27`, `R28`, `R29`):** author on
   Codex Astra or Gemini 4 Neon (`medium`, `high` for constant-time /
   protocol invariants); review on the opposite provider, using Codex Astra
   for spec/wire-format accuracy audits and Claude Opus when live external
   oracle probes (e.g. wolfSSL) are part of the review.
3. **WebAssembly backend (`R30`):** author on Codex Astra or Gemini 4 Neon
   (`high` for lowering/ABI); mandatory cross-provider review (`second`,
   `high`) checking emitted code against external validators/engines.
4. **Documentation passes (`R32`):** keep the three-way split proved in
   `R32.10` — Gemini newcomer audit, Codex accuracy audit/re-check, Claude
   rewrite (`prose` tier) — and Gemini or Codex for the final diff review.
