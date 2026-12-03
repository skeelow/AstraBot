# AstraBot — HANDOFF / STATUS

> **Single source of truth for resuming after a context reset.** Read this first.
> Everything referenced is in the repo (branch `dev/reinit`, pushed to
> `github.com/skeelow/AstraBot`). **Recovery = `git pull` then read this file.**
>
> Last updated: 2026-12-03 (pre-compact). Lead: Lizzy (lead engineer).

## Phase status
| Phase | Status | Where |
|---|---|---|
| 0 · Repo reset | ✅ done | `dev/reinit` clean; prior work in `archive/legacy-v1` + tag `archive/pre-reinit-2026-12-03` |
| 1 · Research (4 areas) | ✅ done + verified | `docs/research/01..04-*.md` |
| 2 · Competing proposals (3) | ✅ done | `docs/proposals/P1..P3-*.md` |
| 2 · Decision synthesis | ✅ done | `docs/DECISIONS.md` |
| 2 · Adversarial review (3 fresh agents) | ✅ done | `docs/review/REVIEW-2026-12-03.md` + `R1-architecture-control.json` |
| 2 · **R-1 input-isolation spine** | ✅ research done + spine written | `docs/research/iso-01..03` → **`docs/DECISIONS-R1.md`**; final choice gated on `docs/P0-EXPERIMENTS.md` (user's T0–T6) |
| 3 · Full spec + 12 deliverable docs | ⏳ not started | — |
| 9 · Independent final review of spec | ⏳ not started | — |
| Final engineering report | ⏳ not started | — |

## ⭐ THE KEY REALIZATION (drives R-1) — do not lose this
The companion character **B** and the human's character **H** are in the **same PoE
area** (same party/instance). Therefore:
1. **Sensing:** the bot senses H through **B's OWN client's viewport** — H is just a
   rendered entity there (position, name, HP bar, death). Sensing H needs **no access to
   H's machine**. This resolves the review's "no channel to sense the human" finding.
2. **Input isolation:** if B's client runs in an **isolated input domain** (its own
   desktop session / WSL2 X display / VM / 2nd machine), the bot's synthetic input can
   **never** reach H's client → solves the R-1 cross-window-leakage problem.
3. **Concurrency:** B's isolated env stays active **while H plays** → true concurrency
   (the focus-sequential "bot frozen while human plays" problem disappears).
4. **VRAM:** B's client can run on the **integrated GPU (iGPU)** at low res
   (640×480 / 800×600 / 1280×720, minimum) → frees the RTX 4080 (12 GB) for H →
   likely solves R-5.

So **environment-level input isolation** (WSL2+Proton, Docker/WSL2, Hyper-V VM, separate
machine) is the leading R-1 solution under investigation. **It is NOT assumed superior** —
it is being tested. Commercial claims (e.g. FollowBot "unfocused controller input") are
treated as **unverified** until a physical experiment proves them.

## In-flight / next work
- **Isolation research: ✅ COMPLETE (2026-12-03).** All three reports landed and were read +
  synthesized by the lead: `docs/research/iso-01..03` → **`docs/DECISIONS-R1.md`** (the R-1
  spine). Key: input isolation is **solved by domain separation** (WSL2 / VM / separate-
  machine); the decision reduces to "which isolated env renders PoE1 on the iGPU." Hinge
  verified against MS docs: **DDA/GPU-P not on client Win11; the VM (C) hinges on GPU-PV
  (unresolved → P0-GPUVM).** Lead rec: **C first (P0-GPUVM), D (separate machine) robust
  fallback, A (native) only if concurrency waived.**
- **NEXT — user's physical experiments** (`docs/P0-EXPERIMENTS.md`) on the target rig. Run
  order: **T0** (census — identify the iGPU SKU first) → **T4/P0-GPUVM** (decides C) →
  **T1/P0-GPU + T2** (iGPU native render + dual-instance VRAM; decide A) → **T5/P0-IN**
  (input-isolation make-or-break on the chosen env) → **T6** (same-area sensing). The
  **final R-1 choice** plugs straight into `DECISIONS-R1.md` §5's decision rule once measured.
  **R-4 (GGG authorization) is a hard precondition before any live running.**

## Decisions made (`docs/DECISIONS.md`)
- **D-CTRL-1:** 3-tier deterministic core — 30 Hz behavior-tree reactive (safety-first) /
  10 Hz + event-driven duty / event-driven planner. **LLM evidence-gated, never hot-path.**
- **D-ORACLE-1:** **LocalExile** = primary test oracle (real client, offline, server-side
  ground truth, 2-char rehearsal). **No mandatory from-scratch simulator.**
- **D-TOSS-1:** GGG authorization = **hard precondition** (#1 risk); run only on an
  authorized/throwaway account; every input logged as the ToS audit file.
- **D-PERC-1:** **CV = required always-on baseline**; memory = optional, **authorization- +
  experiment-gated** precision upgrade.
- **D-PERC-2:** channel-agnostic **StateSource/WorldState** seam. *(Review finding: this is
  asserted, not specified — 3 different schemas exist; must designate one canonical = P3's
  sigma/nullable.)*
- **D-PERC-3:** **perspective** projection for click-to-move (not isometric); calibrated
  per zoom; measured click-error budget (M2 gate ≤1 world unit).

## Top open risks
- **R-1 input isolation** — TOP; now expanded to environment-level isolation + iGPU.
  Resolve via T0–T6 (esp. T5) + iso-01/02/03. *(In flight.)*
- **R-2 LocalExile dependency** — young (7 weeks), partial coverage, determinism unmeasured.
- **R-3 3.29→3.30 client-fidelity gap** — FIDELITY-delta gate; live admitted per patch.
- **R-4 GGG authorization scope** — esp. whether it covers read-only memory access.
- **R-5 VRAM** — 2 instances on a 12 GB dGPU is tight; iGPU idea likely resolves it.

## Review findings still to RESOLVE (before Phase 3)
Full detail: `docs/review/REVIEW-2026-12-03.md`. High-severity, still open:
- Canonical **WorldState** schema (3 exist; P2's not CV-fillable) → designate P3's.
- **CNN/GPU budget** rests on a benchmark my own research docs contradict → re-source on rig.
- **LocalExile = model ground-truth, not live** → add FIDELITY-LOCAL gate.
- **Production memory↔CV cross-check not independent** (CV regression demotes good memory).
- **R-1 input topology** → being addressed by the isolation investigation.
- **Human-coop contract assumes concurrency the topology may forbid** → same-area sensing +
  isolated input domain are the fix; re-spec after P0.
- **P1/P2 actuation has no pre-input focus gate** → "no OS input unless B's window
  foreground" as a hard invariant.
- **No small-model (Inkling/Bonsai) work-package decomposition yet** (BRIEF requirement).

## Next steps (in order)
1. Incorporate iso-01/02/03 research **+** user's T0–T6 measurements → **resolve R-1** →
   update `DECISIONS.md` + `docs/P0-EXPERIMENTS.md` (extend, don't restart).
2. Resolve the remaining high-severity review findings at the decision level.
3. Write the full spec + deliverable docs: `README, RESEARCH, REQUIREMENTS, ARCHITECTURE,
   SPEC, INTERFACES, PERFORMANCE, TESTING, ROADMAP, DECISIONS(expand), RISKS, REFERENCES`.
4. Phase 9: independent final review of the spec (fresh agents).
5. Final engineering report + commit.

## Pointers
- Charter: `docs/BRIEF.md` · Research: `docs/research/01..04` + `iso-01..03` ·
  Proposals: `docs/proposals/P1..P3` · Decisions: `docs/DECISIONS.md` ·
  P0 experiments: `docs/P0-EXPERIMENTS.md` · Review: `docs/review/`

## Standing conventions
- **Commit + save OFTEN** (small verified commits on `dev/reinit`, pushed) for fast recovery.
- **Verify agent work myself** (spot-check sources; never trust a self-report).
- Fact labels: **[F]** verified / **[E]** estimate / **[A]** assumption / **[U]** unresolved.
- H200 = engineering machine only; deployment = Win11 / RTX 4080 Laptop 12 GB **+ iGPU** /
  64 GB RAM (stated assumption).
- Lead engineer: **select on evidence, not suggestions.**
