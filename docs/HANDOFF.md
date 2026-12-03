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
| 2 · **R-1 input-isolation expansion** | 🔄 **IN FLIGHT** | `docs/research/iso-01..03-*.md` (3 agents) + `docs/P0-EXPERIMENTS.md` |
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

## In-flight work (may not have completed at compact time)
- **3 isolation research agents** (delegation `deleg_da367610`) writing to:
  - `docs/research/iso-01-wine-wsl2.md` — PoE1 under Wine/Proton; WSL2/WSLg graphics; is
    WSL2 X input isolated from the Windows desktop? (gates the WSL2/Docker path)
  - `docs/research/iso-02-vm-igpu-separatemachine.md` — Hyper-V VM on the iGPU;
    GPU feasibility on a laptop; the separate-physical-machine model.
  - `docs/research/iso-03-igpu-lowres-tos-training.md` — iGPU low-res D3D render (per-app
    GPU pin, iGPU VRAM from system RAM); resource/latency/ToS profile; offline-training.
  - **If these files exist with content → research completed: read + incorporate. If
    missing/incomplete → read the transcripts under
    `AppData/Local/hermes/profiles/liquid/cache/delegation/live/deleg_da367610/` or
    re-dispatch the same three briefs.**
- **User physical experiments** (`docs/P0-EXPERIMENTS.md`): **T0–T2** (hardware census,
  iGPU native render, dual-instance VRAM isolation) are immediately runnable; T3–T6
  (WSL2/Proton, VM, input-isolation make-or-break, same-area sensing) follow the research.
  The user offered to run these on the target machine. **T5 is the measurement that
  decides R-1.**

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
