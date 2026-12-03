# AstraBot — Architecture Decisions

**Status:** Phase 2 synthesis — lead-engineer decision record after three competing
proposals: **SENTINEL** (pure CV), **ORACLE** (memory-primary hybrid), **FORGE**
(dev-loop-first, adaptive). This is the decision spine that `docs/SPEC.md` and
`docs/ARCHITECTURE.md` elaborate. An independent adversarial review of these decisions
follows in `docs/review/`.

**Fact convention:** `[F]` = verified fact (primary-source-confirmed) · `[E]` =
engineering estimate · `[A]` = assumption (must be stated) · `[U]` = unresolved (needs the
named gate). Uncertainty is not disguised as confidence; every `[U]` has a resolving gate.

---

## 0. Method

1. **Phase 1 research** — four source-backed reports in `docs/research/` (PoE1 mechanics,
   perception, architecture/perf, prior-art/testing), each heavily cited (28–133 source
   URLs). Independently spot-verified against primary sources on 2026-12-03: LocalExile
   (GitHub API: pushed 2026-12-03, 9,217 commits, C#/.NET, parties/P2P in "Works") and
   ExileApi-Compiled (`v330.11`, 2026-11-29).
2. **Phase 2 proposals** — three independent, competing architecture proposals in
   `docs/proposals/`, evaluated against the nine brief criteria (reliability,
   responsiveness, computational requirements, maintainability, implementation complexity,
   testability, extensibility, human-agent cooperation, recovery from unexpected
   conditions). They were encouraged to differ; they did.
3. **Independent adversarial review** (next) — fresh agents that did not write these
   decisions attack them per the brief's Phase 9 criteria.

---

## 1. Converged decisions (all three proposals agree — high confidence)

### D-CTRL-1 — 3-tier deterministic control core
- **T1 Reactive core (30 Hz, ≤ 2 ms):** behavior tree with a safety-first selector
  order — `Safety → HumanTakeover → Follow → Defend → Duty → Idle` — plus option stacks
  for interruptions and utility-scored target/duty selection (explainable weights).
- **T2 Duty layer (10 Hz + event-driven, ≤ 20 ms):** A* over the revealed area/map graph,
  duty scripts, replan-on-invalidation, shared-resource reservation, duty declaration to
  the human.
- **T3 Planning interface (event-driven, seconds-scale):** a **deterministic
  implementation on day one**. An LLM occupant is admitted **only behind an evidence
  gate** — (i) a documented recurring failure class that conventional rules cannot cover,
  **and** (ii) an A/B on LocalExile showing it meets the budgets — and then only as
  async, separate-process, load-on-demand, schema-validated, staleness-checked,
  advisory output. **Never on the 30/10 Hz path.** `[F]` LLM-in-loop latency: seconds
  average, p95 ~24 s tails (measured in the research).
- **Cadence rationale:** 30 Hz is set by the PoE1 ~33 ms server tick `[E]` (community-
  documented, not GGG-official — re-verify if GGG publishes otherwise). 60 Hz is burn-rate
  with zero world-information gain; network latency (30 ms normal, 200–2000 ms spikes)
  makes every decision stale-tolerant and cheaply re-verified.
- **Why BT, not FSM:** flat FSMs scale poorly (transition explosion) — Dill, *Game AI Pro*;
  behavior trees are a robust, modular real-time meta-architecture now used across robotics
  (peer-reviewed 2022 BT survey; Halo-2 origin). Fully deterministic ⇒ snapshot-replay testable.

### D-ORACLE-1 — LocalExile is the primary test oracle; no mandatory from-scratch sim
- **Primary:** pinned **LocalExile** (`LocalExile/LocalExile`) — a real PoE1 client
  (3.29.3c/d) against a local offline server on 127.0.0.1, real 33 ms ticks, with
  **server-side ground truth** (the local server is our own process) and **two-character
  party rehearsal**. `[F]` Verified active and PoE-specific (commits adding 3.29 content,
  campaign ticks, player logic; parties/P2P in the "Works" list).
- **Secondary:** **real-frame replay** — recorded `(frame, state, input, outcome)` tuples
  replayed deterministically; **live 3.30.0x frames are minted into the golden set** to
  close the oracle→live gap with measured frames, not hope.
- **Tertiary:** **seeded property-based unit tests** (pytest + Hypothesis) for the pure
  decision/arbiter/reservation logic (e.g., "for any seeded WorldState, the emitted Action
  is legal and safety preempts duty").
- **The archived pygame from-scratch simulator is NOT mandatory.** `[A]` LocalExile
  spawn/loot determinism is **unmeasured** — resolved by gate **G-DET**; fallback is
  input-replay + dimension-partitioned state-hash checkpoints.
- **Rationale:** Brooks subsumption (debug each layer in the real world before the next);
  LocalExile's server-side ground truth is strictly stronger than snapshots or a fake sim
  for testing latency, input timing, recovery ladders, and co-op.

### D-TOSS-1 — GGG authorization is a hard precondition (the #1 risk)
- `[F]` GGG ToS clause 7 + Developer Docs bar unapproved **input automation** and
  **memory-reading**; apps that "interact with the game or game files" are strictly against
  the ToS. PoE1 has **no kernel anti-cheat**; enforcement is ToS + server-side/behavioral
  + manual review. A pure-CV bot's author was **banned** (verified datapoint).
- The MVP runs **only** on an authorized / throwaway test account. Every bot input is
  logged with its decision + state context as the **ToS audit file**. **Offline testing
  removes engineering risk but NOT live ban risk.**

### D-LLM-1 — LLM is evidence-gated, never hot-path (see D-CTRL-1, T3).

---

## 2. Differentiated decision (the perception fork — where the proposals genuinely disagreed)

### D-PERC-1 — CV is the required baseline; memory is an optional, gated precision upgrade

**DECISION.** The MVP's **always-on** perception channel is **PURE COMPUTER VISION**
(SENTINEL's posture). A **read-only MEMORY** channel (ORACLE's) is architected behind the
same seam as an **OPTIONAL enhancement**, **active only when BOTH** hold:
(a) GGG **written authorization explicitly covers read-only process-memory access**, **and**
(b) a **pre-registered P0 experiment** shows the memory channel passes the reliability /
latency / 60-min-stability gates on the target rig (FORGE's method).

**Why CV is the baseline (deliberate, not a deferral):**
- **Conventional + deterministic** — exactly the "reliable conventional automation
  architecture" the initial milestone calls for.
- **ToS-cleanest:** pixels + synthetic input touches nothing in GGG's "interacts with the
  game or game files" category; no process handle, no third-party compiled module.
- **Fully validatable offline** (LocalExile frames) with **no second trust decision**; a
  memory channel is only validatable against the live client's real offsets.
- **Proven on this exact client:** pure-CV PoE1 bots exist (`luceCoding/poe-bot`,
  `seokhohong/PathOfExile`).
- **Worst-case failure is bounded inaction** (detectable; degrades to named modes) vs
  memory's **silent plausible garbage** on a stale offset.

**What memory buys (why it is worth architecting in, when authorized):** exact
vitals/charges/cooldowns, **off-screen entity awareness**, **exact click-to-move**
(cursor-in-grid), sub-ms reads, and community-borne per-patch maintenance.

**Safety machinery for the memory channel (adopted from ORACLE):** a CrossChecker
(memory-vs-pixels divergence → per-field demotion → CV-only + incident pack); four startup
gates — **G0** assert ExileCore build-version == client-version, **G1** field smoke test vs
pixels, **G2** continuous on-screen cross-check, **G3** per-action input-effect
verification; per-field **confidence tiers** (`EXACT / MEMORY_ONLY / CV_APPROX / UNKNOWN`)
that drive action aggressiveness (UNKNOWN self-life → defensive floor; CV_APPROX → no
irreversible actions); and a **CV-only terminal fallback** (a runtime config, never a rewrite).

**The active channel in any deployment is a runtime config + authorization decision,
resolved empirically — never assumed.**

### D-PERC-2 — Channel-agnostic StateSource seam (adopted from FORGE/ORACLE)
- The control core compiles **only** against an abstract **StateSource / WorldState**
  contract: per-field value + confidence tier + provenance/timestamp, with explicit **null
  semantics** (`null` = the channel cannot know) and a **mandatory null-fail-safe table**
  (every BT predicate declares its safe default for `null`; property-tested at L0 over the
  whole contract space).
- **Consequence:** the perception fork is **invisible to the control layer** and
  **reversible by config** — a channel swap is a config flip + P0-lite, not a code fork.

### D-PERC-3 — Perspective projection for click-to-move (corrects the archived "isometric")
- `[F]` PoE1 is a fixed-angle **perspective** top-down camera, **not** 2:1 isometric.
  Click-to-move must model a **calibrated screen↔world transform per zoom level**
  (pitch/yaw/FOV/zoom), auto-calibrated in-loop against server-authoritative positions, with
  a **measured click-error budget** (gate **M2**: ≤ 1 world unit). Zoom is session-pinned.

---

## 3. Elevated risks & open questions — the independent review must hammer these

- **R-1 `[U → P0-GPUVM / P0-WSL / P0-IN]` INPUT TOPOLOGY (highest architectural risk) —
  structure RESOLVED 2026-12-03; final candidate gated on physical experiments.** Full spine:
  **`docs/DECISIONS-R1.md`** (lead synthesis of `docs/research/iso-01..03`, hinge verified
  against primary MS docs). Reframe: B and H play in the **same server-side area**, so the bot
  **senses H through B's own client** (no access to H's machine — resolves the review's "no
  channel to sense the human") and **drives B in its own input domain**. **Input isolation is
  solved by domain separation** (WSL2 / Hyper-V VM / separate machine) — verified by mechanism;
  the residual question is **which isolated environment renders PoE1 on the iGPU** at the
  frame-rate floor (DDA/GPU-P are *not* supported on client Win11 `[F]`; the VM path hinges on
  GPU-PV, which is **unresolved** on client Win11 → **P0-GPUVM**). Lead recommendation:
  **test C (Hyper-V VM on iGPU) first; D (separate machine) is the robust fallback; A (native
  iGPU) only if true concurrency is waived.** Same-desktop PostMessage / virtual-gamepad /
  focus-sequential remain only as the A-path mechanisms. Intersects D-PERC and the
  human-coordination contract.
- **R-2 `[A → G-DET]` LocalExile dependency.** A 7-week-old community project
  (v0.7.1-beta, 107 open issues, GPL-2.0) with **partial** coverage (Maps/Atlas/Delve/
  crafting/Labyrinth partly implemented) and **unmeasured** determinism. If it stalls or is
  nondeterministic, the oracle strategy is at risk. Mitigation: pin a release, vendoring,
  graceful degradation to input-replay + state-hash checkpoints + L3 live metrics.
- **R-3 `[A → FIDELITY]` Oracle→live client gap.** LocalExile serves **3.29.3c/d**; live is
  **3.30.0x** (~19 days, 1 content update + patches; no listed HUD overhaul — verify).
  Offline-validated perception is **not** live proof. A **FIDELITY-delta protocol**
  (template diff, feature diff, memory field audit) runs at M0 and **on every patch**;
  **live is admitted per patch, never by assumption.**
- **R-4 `[U → AUTHZ]` GGG authorization scope.** Does written approval cover (i) synthetic
  input, (ii) read-only memory access, (iii) which accounts, (iv) dev/test vs production
  servers? This gates whether the memory channel is ever active. **Precondition before any
  live running.** **Topology-invariant (DECISIONS-R1 §4):** the dominant risk — synthetic
  input (ToS 7.3) — is the same in every isolation candidate; virtualization adds only a ToS
  7.5 *interpretation* surface (hosting env as "software other than the authorized client"),
  with **no GGG public statement found**. **Separate-machine (D) is ToS-cleanest** (GGG's named
  remedy). **Hard constraint (GGG explicit): no input mirroring from H.**
- **R-5 `[E → G-BUDGET]` VRAM contention — mitigation adopted (DECISIONS-R1 §4).** Two client
  instances on a **12 GB laptop card** is solved **by construction** whenever B renders on the
  **iGPU**: the iGPU draws memory dynamically from **system RAM** (Intel FAQ `[VC]`), so the
  dGPU's 12 GB stays entirely for H. Confirm at M0 (iGPU shared-mem < 4 GB). All latency/VRAM
  budgets remain engineering estimates on a **stated-assumption** rig (Win11 / RTX 4080 Laptop
  12 GB + iGPU / 64 GB) until profiled on the real box. The H200 engineering machine contributes
  **nothing** to deployment budgets.
- **R-6 `[U]` LocalExile 3.30.x support timeline** sets the oracle ceiling; tracked against
  their releases (pace signal: v0.7.1-beta shipped the day of 3.30.0e).

---

## 4. What is NOT decided yet (honest)

1. The **concrete active perception channel** for a given deployment — D-PERC-1 gate
   (empirical: authorization + P0).
2. **PostMessage vs focus-sequential vs per-window** input — R-1 (P0-IN experiment).
3. Whether the **memory channel is ever enabled** — R-4 (authorization scope).
4. Exact **latency / VRAM budgets** — R-5 (M0 measurement on the real rig).
5. Whether **PoE1 has any in-game map-ping/marker channel** (assumed none; re-verify before
   locking the communication design) and the exact two-character **resource-arbitration**
   semantics.
