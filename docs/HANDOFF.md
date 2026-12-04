# AstraBot — HANDOFF / STATUS

> **Single source of truth for resuming after a context reset.** Read this first.
> Everything referenced is in the repo (branch `dev/reinit`, pushed to
> `github.com/skeelow/AstraBot`). **Recovery = `git pull` then read this file.**
>
> Last updated: 2026-12-04 (direction change → reduced standalone MVP). Lead: Lizzy (lead engineer).

## ⭐ DIRECTION CHANGE (2026-12-04) — REDUCE TO A STANDALONE MVP
**Chris-endorsed directive (relayed from GPT):** build a **functional, standalone,
single-client, native-Windows AstraBot MVP first.** The companion (B-sensing-H,
concurrency, input isolation) is **deferred — preserved, not deleted** — and re-enters
only after the standalone autonomous loop is proven. Working software > theoretical
architecture; simplicity > sophistication; proven tech; no unapproved scope creep.

**This supersedes the Phase-3 "12 deliverable docs" plan.** Plan of record is now
`docs/PLAN-MVP.md` (milestones M0–M7). The R-1 / isolation / WSL2 / Xephyr thread below
is **parked, not abandoned** — `DECISIONS-R1.md` + `P0-EXPERIMENTS.md` +
`research/iso-01..03` are the companion re-entry point.

**Test-bed facts [F] (2026-12-04):** build/run rig = this Windows 11 machine
(RTX 4080 Laptop, native, no WSL/X). **Python 3.12** (`.python-version`) + repo-local
venv (`.venv/`) with numpy/mss/opencv/pytest — **run it with `PYTHONPATH` cleared**
(Hermes leaks its own site-packages onto PYTHONPATH; full note in PLAN-MVP §2). Real
PoE1 client **installed, 3.30.0e** (GOG). **No legacy code** to reuse → clean slate.

**LocalExile (offline oracle) — installed, PARTIAL:** server cloned
(`C:/Users/sk33l/LocalExile` @ `669e8003`), built, 69.7 GB client copied, server DBs +
local account `astrabot` present; servers **demonstrably run** (patch handshake + gateway
on `127.0.0.1:6112`). Verified by subagent; **spot-checked by Lizzy** (clone SHA, build
artifacts, ports free, and the client-build blocker via SHA-256). **⚠ BLOCKER: LocalExile
hard-requires client 3.29.3c/d; our GOG client is 3.30.0e** (exe SHA-256 `1569091b…` not
in the allowed list — reproduced). **Needs Chris:** a 3.29.3c/d client (easiest via
**Waypoint** + his Steam) into `C:/Users/sk33l/LocalExile/Client/`, then the runbook in
`docs/LOCAL-EXILE.md` §5 completes the offline loop. **Discovery:** LocalExile has a
headless **Frida-RPC agent mode** (`client_control.py`: `game:frames` for perception,
command dispatch for action — no GPU/focus/OS-input) → candidate offline-oracle actuation,
pending verification once a supported client runs.

**Status:** M0 done. **M1 perception DONE** (5/5, `4b4bb33`). Env → Python 3.12 + isolated
(`90d3cbd`). Next: M2 state recognizer → M3 actuation. **Live-account actuation is gated
on R-4** (D-TOSS-1); perception is read-only (no auth).

## Phase status
| Phase | Status | Where |
|---|---|---|
| 0 · Repo reset | ✅ done | `dev/reinit` clean; prior work in `archive/legacy-v1` + tag `archive/pre-reinit-2026-12-03` |
| 1 · Research (4 areas) | ✅ done + verified | `docs/research/01..04-*.md` |
| 2 · Competing proposals (3) | ✅ done | `docs/proposals/P1..P3-*.md` |
| 2 · Decision synthesis | ✅ done | `docs/DECISIONS.md` |
| 2 · Adversarial review (3 fresh agents) | ✅ done | `docs/review/REVIEW-2026-12-03.md` + `R1-architecture-control.json` |
| 2 · **R-1 input-isolation spine** | ⏸ **DEFERRED** (companion phase) — B (WSL2) lead, C out (Home) | `docs/DECISIONS-R1.md` + `docs/P0-EXPERIMENTS.md`; next was Xephyr + 4-criteria test. **Resumes after the standalone MVP loop is proven** (PLAN-MVP.md → companion re-entry) |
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

## ⭐ R-1 STATE (updated 2026-12-03 evening) — READ THIS FIRST
**The recommendation flipped from "C first" to "B (WSL2) is the lead."** Why:

- **B (WSL2 + Wine 10 + Mesa Dozen) now RUNS PoE1 on the iGPU** — ~40–45 FPS @ ~1080p
  (1080×768), NVIDIA 4080 stays **idle**. `[F]` measured by user 2026-12-03. Runs on
  **Home** (no Pro needed). iGPU pin explicit/reproducible:
  `MESA_VK_DEVICE_SELECT=8086:a7a0` + `MESA_VK_DEVICE_SELECT_FORCE_DEFAULT_DEVICE=1`.
  Depends on **local Mesa/Dozen patches** (in hand, author in-house, upstream pending) —
  `~/poe-work/CHANGES.md` + `~/poe-launch.sh` on the rig.
- **C (Hyper-V VM) is OUT** — **Home has no Hyper-V management stack**
  (`Get-VMHostPartitionableGpu` / `Add-VMGpuPartitionAdapter` unavailable). `[F]`
- **D (separate machine)** = robust fallback, ToS-cleanest. **A (native iGPU)** = only if
  concurrency waived.

**Input isolation — IN PROGRESS, NOT closed.** Game is **X11 via XWayland** (not native
Wayland; `winex11.drv/.so` loaded), window discoverable via xdotool (WM_NAME "Path of Exile").

| Input method | Result |
|---|---|
| ydotool / uinput | No delivery |
| XTEST, foreground focus | **WORKS** |
| XTEST, background X11 focus | No delivery |
| XSendEvent direct to window | No delivery |

**Key finding:** WSLg delivers XTEST **only to the foreground/active window** → plain XTEST
can't give true concurrency (B must be foreground). No-leak (Windows Notepad clean) is
structurally expected but **not yet proven** via the 4-criteria test. **R-1 = partially
validated, not closed.**

**4-criteria isolation test (all must pass):** (A) synthetic input reaches the Linux app ·
(B) **Windows retains its foreground window throughout** · (C) physical Windows input stays
independent · (D) no synthetic input reaches the Windows app.

**DECISION — next experiment + gate (Lizzy + Astra agree):**
- Try a **nested GPU-capable X server (Xephyr)** to give B its own focus domain (decouples
  B's focus from Windows foreground). Favored over Wine-internal input (weaker bet — Wine's
  winex11 gets input *from* X focus, no clean bypass). Rendering (Vulkan/iGPU) is below the
  X layer → should survive; **verify, don't assume.**
- **Decisive experiment:** game under Xephyr (own display) → measure (1) XTEST delivery while
  the game is **background** on the outer display, (2) **iGPU rendering held** (≥30 FPS,
  adapter = iGPU, not software/WARP).
- **GATE:** both pass → **B wins** (concurrency + iGPU + no extra HW + structural isolation).
  Either fails → **stop, pivot to D (separate machine).** Bounded effort.

**Collaboration / relay discipline (important for a fresh session):**
- User relays other agents' output **verbatim, often unattributed.** Not every pasted line is
  a user directive — attribute agent pastes to their source. (Skill: `multi-agent-relay`.)
- **Astra = ChatGPT** (user's first AI partner) — WSL2 hands-on (Mesa patches, input tests).
  **Lizzy = lead engineer** — architecture / decisions / reviews. Claude Code = hardware/WSL.
  User = Chris (sk33l); wife = Kris.
- **R-4 (GGG auth):** user's posture — **goal is live**, LocalExile fine for offline testing.
  (Do NOT re-import an agent's "keep offline / no live automation" as a user rule.)

**Obsolete assumptions (now invalid):** "C hinges on GPU-PV / is primary" (OUT, Home) ·
"B weakest on GPU grounds" (B renders 40–45 FPS on iGPU — resolved) · "Pro assumed" (Home is
the hard constraint) · "xdotool can't reach the game (Wayland)" (game is X11 via XWayland).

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
- **R-1 input isolation** — TOP. **B (WSL2) is the lead** (PoE1 renders on iGPU ~40–45 FPS);
  **C out (Home)**. Open blocker: WSLg delivers XTEST only to the **foreground** window → true
  concurrency unproven. Next: **Xephyr** experiment (own focus domain) + 4-criteria isolation
  test; gate to **D** if it fails. *(In flight.)*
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
**PRIMARY PATH (2026-12-04, reduced MVP — `docs/PLAN-MVP.md`):** M1 perception → M2 state
recognizer → M3 actuation (SendInput) → M4 decision tree → M5 loop on oracle → M6 recovery +
soak → M7 R-4 gate + live run → then companion re-entry. Perception is read-only (no auth);
live-account actuation is gated on **R-4** (D-TOSS-1). LocalExile (offline oracle) is being
installed in parallel by a subagent → will land in `docs/LOCAL-EXILE.md`.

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
