# P3 — FORGE: Dev-Loop-First, Adaptive-Perception Architecture for AstraBot

**Proposal name:** FORGE (dev-loop-first, adaptive-perception)
**Competition slot:** P3 of 3 competing engineering proposals
**Date:** 2026-12-03
**Domain:** Path of Exile 1 companion agent — independent second playable character, windowed real client, synthetic input, authorized gameplay/testing.
**Evidence base:** `docs/research/01-poe1-mechanics.md`, `02-perception-state.md`, `03-architecture-decision-perf.md`, `04-priorart-testing-cooperation.md` (all verified 2026-12-03) plus same-day spot-checks against primary sources: LocalExile repo docs (seed system, pack seeding, CI, env vars, protocol doc index) and the official 3.29.3d→3.30.0e patch timeline. Spot-checks are cited inline as **[VC 2026-12-03]**.
**Hardware basis (stated assumption, per task brief):** Windows 11, RTX 4080 Laptop 12 GB VRAM, 64 GB RAM. All budgets are for this box, not the H200.

---

## 0. Executive summary

FORGE makes the **engineering methodology the backbone**: the LocalExile offline loop (real PoE1 client 3.29.3c/d, real 33 ms ticks, two-character party rehearsal on 127.0.0.1) + real-frame replay + deterministic seeded unit tests is the **primary system of record**. No gameplay logic ships without a loop-validated regression behind it. On top of that invariant dev loop sits a **stable 3-tier control core** (30 Hz behavior-tree reflexes / 10 Hz event-driven duty / event-driven slow-planning interface with an evidence-gated LLM slot) that is deliberately **invariant to the perception decision**.

FORGE's distinct claim: **the perception channel (CV-only vs memory vs hybrid) is not a design choice, it is a measurement.** A pre-registered P0 experiment on the actual target rig measures every required feature per channel against server-side ground truth (possible precisely because the offline server is our own process), applies pass/fail gates (latency, per-feature reliability, stability, ToS posture tier), and emits a decision via a written rule. The architecture stays correct and complete under *any* outcome of that experiment because the control core codes against an abstract **`StateSource`/`WorldState` data contract with explicit per-feature availability and null semantics**, not against pixels or against ExileApi fields.

Honest trade-offs: FORGE spends ~2 weeks of loop infrastructure before gameplay code (channel evidence, determinism verdict, fidelity baseline, 2-window input capability) and depends on a young community project (LocalExile, created 2026-10-17, pushed 2026-12-03, v0.7.1-beta) as its oracle; two-character rehearsal is **focus-sequential, not focus-concurrent**, unless a window-directed input experiment (P0-IN) proves otherwise. In exchange: the perception decision is evidence-based and reversible without a code fork, every regression class is loop-testable offline, and no live-account risk exists before M3.

---

## 1. Design pillars (methodology as backbone)

1. **Dev loop is the system of record (P1).** LocalExile + pinned client is where components are *born, validated, A/B-tested, and gated*. Snapshot replay and unit tests are supporting layers, not the primary oracle. Rationale (grounded in research/04 §1.8, §2.1): LocalExile runs the identical client UI at real ticks and, unlike any sim, its **server is our own process** — authoritative state (DB, logs, packet dumps, dev traces) is directly observable. That closes the sim→live fidelity gap and something no pygame sim or even snapshot replay can provide: *ground truth*.
2. **Perception is measured, not chosen (P2).** Channel decision = pre-registered experiment (§4), applied on the deployment rig, with the result recorded as a deployment config. The seam (§5) makes the choice reversible later (e.g., when authorization scope changes).
3. **The control core is the invariant (P3).** 3 tiers, deterministic, blackboard-shared (§6). It is written once against the contract and does not change when the channel changes. This is what makes the architecture "correct and complete regardless of which perception channel wins."
4. **Evidence-gated promotion (P4).** Anything beyond conventional code (ML detector, memory backend, LLM) earns promotion only from a documented loop-measured failure class + budget compliance (research/03 §9.8; research/04 §3.2). LLM: seconds avg, p95 ~24 s tails → async slow layer, schema-validated, never hot path (verified finding 7).
5. **Re-localize, never trust (P5).** Recovery principle (research/04 §2.5): the system can re-derive "where am I" from current observable state at any time; every recovery step is idempotent; an out-of-process watchdog trusts only heartbeats.
6. **Authorization is a precondition, not a risk to accept (P6).** GGG ToS clause 7 prohibits unapproved input automation and memory reading (verified finding 1). FORGE encodes the authorization scope as a **posture tier** that is a hard input to the channel decision rule, and keeps a 100%-ToS-baseline (pixels + synthetic input) fallback compiled in at all times.

---

## 2. The system of record: the dev loop

### 2.1 Environment (pinned manifest)

- **LocalExile** release pinned (currently v0.7.1-beta, 2026-11-29), C#/.NET 10, 127.0.0.1 ports (login 20493, gateway 6112, control 20495, patch 8080) **[VC 2026-12-03]**.
- **Client pinned to 3.29.3c or 3.29.3d** (only builds LocalExile accepts; `ClientBuilds.cs` whitelists by executable hash; any other launch can auto-update the client and break the loop) **[VC 2026-12-03]**.
- **Display contract:** 1920×1080, borderless windowed, Windows scaling 100%, VSync on, graphics low-mid; two client windows (C1 human-proxy, C2 bot) in rehearsal mode.
- **Loop-simplifying server settings (all documented LocalExile env vars) [VC 2026-12-03]:**
  - `Game_SEED=<fixed>` — one seed for every new non-town/non-hideout instance (deterministic layouts/packs; see §7).
  - `Game_RANDOM_SEEDS=0` — seed 1 everywhere, no random seeds.
  - `Game_FLASK_CHARGES=full` — kills fill all flasks (deterministic flask tests) for flask logic scenarios; unset (real rules) for behavior scenarios.
  - `Game_NPCS=0`, `Game_STASH=0` where a scenario wants a quiet town.
  - `Game_LEAGUE=standard` (hardcore league available for hardcore death-screen tests).
  - `Game_TRACE=move,latency,ticks,ai,packets` and `Game_PACKET_DUMPS=logs\packets` — **server-side ground-truth capture for every loop run**.
- **Dev/injection commands:** `/spawn_mob <monster>[@level] [friendly] [rarity] [name]`, `/despawn`, `/set_stat`, `/set_speed`, `/raw` — deterministic scenario injection (controlled mob density/rarity without depending on rolled packs) **[VC 2026-12-03]**.

### 2.2 Why this loop beats a pygame sim (and why it beats snapshot-replay-only)

| Property | pygame/abstract sim | Snapshot replay (frames only) | FORGE loop (LocalExile) |
|---|---|---|---|
| Real client UI, real 33 ms ticks | No | Yes (frozen) | **Yes (live)** |
| Ground truth for state | The sim itself (circular) | Human labels only | **Server DB/logs/packet dumps (authoritative)** |
| Two-character co-op rehearsal | Trivial but low fidelity | No | **Yes — parties, chat, P2P trade verified "Works" (research/04 §1.8)** |
| Seeded reproducibility | Yes | Yes (trivially) | **Yes for layout+packs (documented); loot = measured in DET-0 (§7)** |
| Input pipeline under real Windows timing | No | No | **Yes** |
| Death free & instant | Yes | No | **Yes — death recovery testable exhaustively** |
| Cost to keep current per patch | None | Re-record | Re-pin client + FIDELITY-Δ (§6) |

Snapshot replay survives as L1 (frame→label perception fixtures) — it is cheaper for perception regression than a full loop run — but it cannot test latency, input timing, recovery ladders, or co-op. Those are loop-resident in FORGE.

### 2.3 Test pyramid (dev-loop-resident)

| Layer | What | Oracle | Determinism | Gate role |
|---|---|---|---|---|
| **L0 unit** | BT/utility/arbitration logic vs synthetic `WorldState` | assertions + property-based (Hypothesis), fully seeded | bit-deterministic | every PR |
| **L1 fixtures** | (a) frame→perception-label; (b) seed+input-trace→checkpoint hashes | recorded loop artifacts | deterministic (b: per DET-0 verdict) | every PR |
| **L2 loop integration** | full pipeline drives C2 vs LocalExile; 2-character scenarios; recovery ladders | LocalExile + server ground truth | pinned manifest | nightly + pre-release |
| **L3 live soak** | real GGG server, authorized, throwaway account, limited duration | production | non-deterministic → **metrics-only, never pass/fail** | milestone gates M3/M4 |

Reproducibility manifest with every run: bot git build, client patch, LocalExile version+commit, perception model/template library version, seed, display contract, scenario id, network mode. Without the manifest, a result is meaningless (research/04 §2.6).

---

## 3. Components and responsibilities

| # | Component | Responsibility | Tier | Notes |
|---|---|---|---|---|
| C1 | **StateSource adapter (CV)** | Capture (DXGI duplication; GDI fallback), ROI extraction, template/pixel probes, optional tiny GPU detector, projector (§5.4), `WorldState` production | T0 | Always compiled; ToS-baseline channel |
| C2 | **StateSource adapter (MEM)** | Pinned ExileApi-Compiled (exApiTools) v330.11 build (3.30.0d line) or v329 line for 3.29.3x; field audit; `WorldState` production | T0 | Optional by posture tier; supply-chain-vendored (compiled net10 DLL, no clean public source — verified finding 6) |
| C3 | **CrossChecker** | Per-tick divergence metrics between shared features of two sources; emits `DivergenceEvent` | T0 | Active in HYB; catches silent stale-offset failures |
| C4 | **Blackboard + queues** | Immutable `WorldState` + events; lock-free SPSC between stages; one writer | all | research/03 §5.4.3 |
| C5 | **T1 reactive core (BT)** | 30 Hz; safety floor, follow, defend, duty execution, idle; option stacks; utility-scoped target/duty selection inside | T1 | Deterministic; ≤ 2 ms/tick |
| C6 | **T2 goal/duty layer** | 10 Hz / event-driven; A* over map graph, duty scripts, plan fragments, replan-on-invalidation; duty declaration to human | T2 | ≤ 20 ms/run |
| C7 | **T3 planning interface** | goal in → schema-validated plan fragment out; default impl = deterministic planner; LLM slot evidence-gated | T3 | Event-driven, seconds; never blocks T1/T2 |
| C8 | **ActionSink + input arbitration** | Maps decisions → SendInput sequences; human-priority arbitration; focus arbitration (§11); jitter; one-action-per-keypress posture | T1 | Read-only posture everywhere else |
| C9 | **Watchdog (out-of-process)** | Heartbeat/deadman switch; enforces recovery ladders; owns client relaunch in loop mode | sup | Trusts nothing from the bot process (research/04 §2.5) |
| C10 | **Recorder/Replayer harness** | Captures frames+state+inputs+server ground truth; mints L1 fixtures; replays input traces | tooling | The loop's data plane |
| C11 | **Side HUD (companion UI)** | Read-only: current duty, target, confidence, channel health, next intent; out-of-band coordination channel | UX | Awakened-PoE-Trade-style "sits over the game" pattern (research/04 §3.4) |
| C12 | **Coop manager** | Resource-claim registry, duty declarations, takeover state machine, handoff handshake | T1/T2 | The companion-specific brain (§10) |
| C13 | **Profiling/telemetry** | per-stage p50/p95/p99; traces (capture→perceive→decide→act spans); JSON structured logs; OpenTelemetry-style emission | all | research/04 §2.4 |

Process topology (guest/host split, research/04 §3.5): **game-facing process** (C1/C2/C8/C11) is separated from **decision process** (C5/C6/C7/C12) by the blackboard boundary — in L2 they may even be separate processes (loop-only), so the decision layer stays unit-testable without a game. Watchdog C9 is a third process.

---

## 4. FORGE contribution 1 — P0: the perception-channel decision experiment

**Purpose.** Empirically decide the primary state source on the target rig: CV-only vs memory vs hybrid. No prior; the experiment is pre-registered (protocol, gates, decision rule fixed before first run) to prevent post-hoc rationalization.

### 4.1 Authorization posture tiers (hard input, obtained before P0 starts)

| Tier | Covers | Channels permitted |
|---|---|---|
| **T1 (baseline)** | Pixels of the game window + synthetic input | CV-only |
| **T2** | T1 + read-only process memory of the game client | + MEM |
| **T3** | T2 + read-only local game-cache files (per-instance minimap PNG, `Config.ini` keybinds) | + file reads |

The written authorization document (precondition per verified finding 1) assigns the tier. If the scope is unknown at P0 start, P0 runs at T1 and the memory branch is scored but not eligible for selection.

### 4.2 Feature set and classes (the contract the channels must fill; §5)

| ID | Feature | Class | Why the core needs it |
|---|---|---|---|
| F1 | Self vitals (life/ES/mana) | **Safety** | defensive reflexes; death detection |
| F7 | Own position + cursor/target world grid | **Safety** | click-to-move accuracy (perspective model, §5.4) |
| F9 | UI state (panel open, death screen, menu) | **Safety** | non-interference; recovery ladders |
| F2 | Flask charges (5) | Combat | flask timing |
| F3 | Skill ready/cooldown (6) | Combat | cast gating |
| F5 | Entity list: kind, rarity, position (±σ) | Combat | targeting, kiting, aggro awareness |
| F6 | Ally (human) position + alive | Combat | follow, handoff |
| F4 | Buff/ailment active (+remaining where possible) | Planning | state awareness |
| F8 | Area/minimap layout (revealed) | Planning | pathing, re-localize |
| F10 | Chat/command channel both directions | Planning | coordination contract (§10) |

CV-only channel notes: F7 is achieved by a calibrated screen↔world **perspective projector** (verified finding 3: PoE1 is fixed-angle perspective, NOT isometric; click-to-move must model perspective + zoom — research/01 §a.1); F5 uses templates + color heuristics + one tiny GPU detector if templates measurably fail; F10 uses OCR of the chat box (crop-first, research/03 §3). Memory channel notes: F7 uses `WorldMousePositionNum.WorldToGrid()` (research/02 §3.1, verified in source); F1–F8 map to `IngameState` surfaces verified in research/02 §3.1; F10 via chat packets/`get_npc_dialog`-class surface.

### 4.3 Scenario battery (run in the loop, server ground truth available)

| # | Scenario | Exercises | Ground truth source |
|---|---|---|---|
| S1 | Town idle, both UI panels cycled | F9, F10 | server log + manual labels |
| S2 | Seeded-area wander over fixed packs (seed S) | F5, F6, F7, F8 | server entity list (packet dump) |
| S3 | Scripted combat, controlled density via `/spawn_mob` (5 / 12 / 30 entities, mixed rarity) | F1, F2, F3, F5 | server damage/HP traces (`Game_TRACE`) |
| S4 | Flask depletion → recharge cycle (`full` and real rules) | F2 | server stat updates (0x1b3-class) |
| S5 | Buff/aura application + decay (Righteous Fire — implemented per research/04 §1.8) | F4 | server buff packets (0x1c1/0x1c2) |
| S6 | Multi-entity room, movement + projectiles | F5, F7 | server positions per tick |
| S7 | Death (kill C2 with `/spawn_mob` unique) + death screen + respawn | F1, F9 | server death timestamp |
| S8 | UI suite: inventory, stash, waypoint, map (TAB), options, character panel | F9 | manual labels (server doesn't expose client UI panels — client-side truth by eye; 10 frames/panel human-annotated) |

**Runs:** N = 20 per channel per feature per scenario, unattended, on the target rig. Estimated wall time: 480 scenario runs × ~2–4 min ≈ 2–4 machine-days (parallelizable across the two client windows for independent scenarios) → **P0 total: 1–2 calendar weeks including analysis.**

### 4.4 Metrics and gates (pre-registered)

Per channel, per feature:
1. **Latency gate (reactive class F1,F2,F3,F5,F6,F7):** stage latency p95 ≤ 25 ms end-to-end (publish to blackboard); **event-awareness latency** — server truth timestamp (e.g., entity death in server log) → `WorldState` reflects it — p95 ≤ 66 ms (2 server ticks). Planning class (F4,F8,F10): p95 ≤ 200 ms. (Ceiling logic: 33 ms tick — verified finding 2; a 30 Hz loop must publish state within one tick to remain useful; research/03 §5.2.)
2. **Reliability gate:** vs server ground truth — Safety class ≥ 99.9% field accuracy **and zero safety-event misses** in 20 runs (e.g., death screen detected in 20/20 S7 runs, ≤ 1 s of server death time; HP within 1% of server value in ≥ 99.9% of ticks). Combat ≥ 97%. Planning ≥ 95%. Entity-position error (F5): mean ≤ 1 grid cell, p95 ≤ 2 cells (CV) / ≤ 0.5 cell (MEM).
3. **Stability gate:** 60-min soak per channel: availability ≥ 99.9%, zero crashes, VRAM drift ≤ 200 MB over 60 min, no unbounded growth.
4. **ToS posture gate:** the channel's mechanism fits the authorization tier (hard constraint, §4.1). Memory reading = T2; local-file reads = T3; pixels+input = T1.
5. **Maintenance index (qualitative, recorded):** measured per-patch effort for the channel — CV: count of ROIs/templates failing the 3.29.3d→3.30.0e FIDELITY-Δ (§6); MEM: community offset-build latency after the last patch (measured fact: v330.11 shipped 2026-11-29, ≤ 2 weeks after 3.30.0 launch, research/02 §3.2).

### 4.5 Decision rule (pre-registered; applied mechanically)

```
Input: authorization tier T (hard), per-channel gate results G.
If T == T1:  choose CV-only. (MEM/HYB ineligible.) Stop.
Else:
  pass(C) := every feature meets its class gate AND stability gate.
  if pass(MEM) and pass(CV):  choose HYB
  elif pass(MEM):             choose MEM; log CV-gap list; enable per-feature CV degradation
  elif pass(CV):              choose CV-only
  else:  re-run once (max total 2 runs); then choose CV-only on the passing
         feature subset; remaining features = open gaps, 2-week remediation
         budget, re-decision at M1 exit.
Tie-breaker (never expected, if two channels differ on a non-gate metric):
  lower maintenance index wins.
```

**Why HYB when both pass** (not MEM-alone): (a) the memory channel's dominant failure is *silent stale offsets* post-patch (research/02 §8) — the CV cross-check converts that silent failure into a detectable `DivergenceEvent` (§8.6); (b) HYB retains a T1-baseline degradation path without a code fork — if authorization scope later narrows, flipping a config demotes the running system to CV-only on the passing subset; (c) P0 additionally runs a **stale-offset injection test** (run MEM on an outdated build, or corrupt one memory field in the adapter): the cross-check must flag the divergence within ≤ 2 s — this proves the hybrid's safety mechanism rather than assuming it.

**P0 deliverables (all written before M1 code):** (1) channel decision + per-feature matrix + confidence; (2) DET-0 determinism verdict (§7); (3) P0-IN 2-window input verdict (§9.2); (4) FIDELITY-Δ baseline drift list (§6); (5) projector calibration report (§5.4).

---

## 5. FORGE contribution 2 — the seam: channel-agnostic correctness

### 5.1 `StateSource` interface

```
StateSource (implemented by C1-CV, C2-MEM, or a HYB wrapper):
  capabilities() -> FeatureMatrix   # per feature: available, accuracy_class, latency_class
  start(manifest) / stop()
  poll()        -> WorldState       # 30 Hz; p95 <= 15 ms (CV) / <= 5 ms (MEM)
  health()      -> { alive, p95_ms, last_divergence_age_ms }
```

### 5.2 `WorldState` data contract (the only thing the control core sees)

```
WorldState (immutable, per tick):
  tick: u64 (monotonic)          ts_capture, ts_publish
  channel: CV | MEM | HYB
  self:  { pos: GridPos(±σ) | null, life: f32|null, es: f32|null,
           mana: f32|null, alive: bool|null, death_screen: bool|null }
  skills[6]: { ready: bool|null, cd_remaining_s: f32|null, key: VkCode }
  flasks[5]: { charge: f32[0..1]|null, charge_exact: bool, active: bool|null, key: VkCode }
  buffs:   [ { id, remaining_s: f32|null } ]
  entities: [ { uid, kind: MONSTER|PLAYER|CHEST|ITEM|OTHER,
                rarity: NORMAL|MAGIC|RARE|UNIQUE|null,
                pos: GridPos(±σ), life_frac: f32|null, name: str|null } ]
  ally:    { pos: GridPos|null, alive: bool|null }
  ui:      { panel: enum|null, minimap: MinimapFrame|null, area_name: str|null }
  cursor_world: GridPos(±σ) | null
  provenance: { channel, per-field confidence, staleness_ms }
```

`GridPos = {x, y, z}` in game grid units (cells); `σ` = uncertainty radius. Keys come from the actual `Config.ini` bindings read at startup (verified finding 4: skills 1–6, flasks Q/W/E/R/T defaults, all rebindable — the bot confirms, never hardcodes).

### 5.3 Correctness invariants (what makes any channel outcome "complete")

1. **Explicit absence.** `null` = "this channel cannot know this." The BT predicate set is written with a mandatory **null-fail-safe table** (feature × null → declared safe default), e.g.: `entities.pos = null → do not kite; hold position`; `flasks.charge = null → use conservative threshold`; `cursor_world = null → aim at on-screen entity (CV fallback) or stop moving`. No predicate may implicitly assume a value the channel cannot provide. The null table is L0 property-tested (Hypothesis: for any `WorldState` in the contract space, the chosen action is legal and safe).
2. **Feature requirements declared once per tier.** T1 requires: F1 (EXACT-or-APPROX), F9, F3, F2 (COARSE acceptable), F5 (APPROX acceptable), F7. T2 adds: F6, F8. T3 consumes the full contract. The `FeatureMatrix` of the chosen channel is checked against these at startup; missing features downgrade the affected behavior via the null table — the system **degrades, never dies**.
3. **Channel swap = config + adapter.** The control core compiles against the contract only. P0's decision is recorded as a manifest flag; changing it later (authorization change, new build, patch) re-runs P0-lite (a subset) and flips the flag. No core diff.
4. **CrossChecker (HYB).** For each shared feature: per-tick divergence metric (life: |Δ| > 3% max life; entity sets: symmetric difference > 0 sustained; positions: > 1 cell). Sustained divergence ≥ 2 s → `DivergenceEvent` → supervisor **demotes that feature to the CV value** + alert + both values logged for audit. This is the mechanism that makes a hybrid *safer than either channel alone*, and it is itself loop-tested (stale-offset injection, §4.5).

### 5.4 The perspective projector (CV-channel F7; FORGE-specific calibration trick)

CV-only click-to-move needs screen↔world mapping under **fixed-angle perspective + zoom** (verified finding 3 — the "isometric" assumption is a known load-bearing error, research/01 §a.1). FORGE calibrates the projector **inside the loop**: LocalExile's server knows the authoritative grid position of the player and of placed entities (`Game_WALK_SPEED`/position estimates + packet truth), while the loop captures the corresponding pixels. A batch of (pixel, server-grid) pairs (e.g., click 40 known ground points across the visible screen, read the resulting server position) fits the projection (pitch/yaw/FOV/zoom) automatically — turning the loop's ground truth into the projector's calibration oracle, instead of hand-measuring FOV (research/01 §a.1 leaves exact FOV "an unknown to be measured"). Re-run on zoom change / resolution change / patch (FIDELITY-Δ gate).

---

## 6. FORGE contribution 3 — client-fidelity risk (oracle 3.29.3x vs live 3.30.0x)

### 6.1 The gap, quantified

- Oracle client: **3.29.3d (2026-11-10)**; live client: **3.30.0e (2026-11-29)** **[VC 2026-12-03, official patch timeline]**. Gap = **19 days, 1 content update + 5 intermediate patches** (3.30.0 launch 11-13 "Covens of Umbra — Threads replace Scarabs, Mirage becomes core"; 0b, 0c, 0d new currency items/drop scaling, 0e balance/bugfixes).
- Scale of the content delta (from the patch notes): new currency items (e.g., Foulborn orbs entering core drop pools), new map mechanics (Nightmare Maps enchantment), endgame system changes. **No HUD/framework reskin is listed** — but that is inference from patch notes, not proof.

### 6.2 What could differ, per channel (risk class + mitigation)

| Layer | 3.29.3d (oracle) | 3.30.0e (live) | What could differ | Risk class | Mitigation |
|---|---|---|---|---|---|
| HUD ROIs (life/mana orbs, flask belt, skill bar, buff row, minimap, death screen) | same UI framework | same UI framework; 3.30 = balance/content, no listed UI overhaul | pixel offsets from theme/font/league decoration; new league-adjacent UI near an ROI | **Low** (to be verified) | FIDELITY-Δ-1 template-diff gate; re-capture from live on any fail |
| Mob/item art | 3.29 mob & item set | 3.30 new content: Covens mobs, new currency items on ground | new detector classes; new ground-item templates; new minimap POI icons | **Medium** | detector/template library versioned per patch; trained on 3.29+3.30 corpora; per-patch icon delta scan |
| Memory offsets | v329 ExileApi line | v330.11 tracks 3.30.0d (2026-11-29); 0e is a hotfix-line delta over 0d | layout shift across the patch line; 0d→0e drift | **Medium** (community-borne) | startup version-match gate + field audit (research/02 §7.2) + CV cross-check as tripwire |
| Oracle coverage | LocalExile pinned to 3.29.3c/d by exe hash | live runs 3.30.0e | oracle cannot run 3.30.0e until LocalExile supports it; 3.30-specific systems (Mirage core, Threads) not offline-testable yet | **Medium (oracle lag)** | track LocalExile releases — pace signal: v0.7.1-beta shipped 2026-11-29, same day as 3.30.0e **[VC 2026-12-03]**; until parity, FIDELITY-Δ gates live admission |
| Minimap/fog semantics | per-instance reveal (verified finding in research/01 §b.9) | same | new POI marker classes for 3.30 content | Low-Medium | included in FIDELITY-Δ-2 |

**Net quantification:** for the MVP feature set (S1–S8: combat, flasks, follow, death, UI, chat), the gap risk is **Low-Medium** — the delta is content/balance, not UI-framework — but *measured, not assumed*: the loop's admission ceiling is `min(oracle patch, last FIDELITY-Δ-tested live patch)`.

### 6.3 FIDELITY-Δ protocol (the mitigation)

Run at M0 (baseline) and **on every GGG patch that moves the live client** before any L3 run:
- **Δ-1 Template diff:** for every ROI/template, capture on 3.29.3d (loop) and current live (one authorized, metrics-only session); template score on live ≥ loop score − 0.05, else re-capture from live and re-run P0-lite for that feature.
- **Δ-2 Feature diff:** same scenario battery, same CV pipeline, both clients; per-feature accuracy diff. Gate: no feature below its P0 class threshold; failures become the per-patch drift list with re-calibration cost.
- **Δ-3 Memory diff (if T2):** verify the required field set populates in the current ExileApi build on the current client (startup audit); field deltas logged.
- **Live admission rule:** live mode is admitted **per patch, never by assumption**. When LocalExile ships 3.30.x support, the oracle jumps, Δ-cost → ~0, and the loop's ceiling = live patch.

---

## 7. FORGE contribution 4 — LocalExile determinism: verdict protocol + fallback

### 7.1 What is already evidenced (no guessing)

LocalExile's own docs, verified 2026-12-03:
- `Game_SEED` = "a number = that seed for every new non-town, non-hideout instance"; `Game_RANDOM_SEEDS=0` = "seed 1 everywhere" — area **layouts** are seeded; for gateway-generated areas "it generates the layout itself from the seed" (re/011 ports the client's level generator).
- Monster packs: "The roll is seeded by (area hash, seed): the same layout gets the same packs" — **"State of 2026-10-18, verified live in The Coast (seed 1)"**; "The next connection into that instance re-creates exactly those monsters."
- Their own CI uses seeded assertions: `CampaignBossPlacementTests` "generates every act 1–10 area with Bosses at seeds 1, 2, 3 and 7 … and fails when a boss is missing."
- **Not documented as seeded:** loot rolls (drop tables exist in SQLite — `dev/drop-data-schema.md` — but roll determinism is not stated), multi-player concurrent outcomes, client-side interpolation.

**Prior:** layout+packs deterministic (strong, evidenced); combat-outcome determinism under a fixed single-player input trace (plausible: own server, fixed tick, loopback, no network jitter — unmeasured); loot determinism (unknown — the one real question).

### 7.2 DET-0 protocol (part of P0, pre-registered)

Setup: fresh server per run, `Game_SEED=S`, fixed character build, **scripted input trace** (deterministic input sequence from the harness — path through a seeded pack, kill all, pick up all; the bot is *not* in this loop, because a bot-in-loop breaks input determinism by definition). N = 10 runs per check.

- **Check A (world determinism):** on area entry, hash (a) server-side entity list from packet dump/Gateway log — *authoritative, it's our server*; (b) minimap image from disk (`My Games\Path of Exile\Minimap` per-instance cache, research/01 §b.9); (c) CV-detected entity positions from the first frame. A passes iff all three identical across all 10 runs.
- **Check B (combat determinism):** with the fixed input trace, record per-tick server HP trace, kill order, damage dealt (server truth). B passes iff identical to the last tick across runs.
- **Check C (loot determinism):** dropped item multiset (name, mods, qty) at each kill across runs. C passes iff identical.

### 7.3 Verdict rule (pre-registered)

| Verdict | Consequence for the system of record |
|---|---|
| **A+B+C deterministic** | Full seeded replay: golden fixtures = (seed, input trace) → exact state hashes; CI asserts bit-exact world state. Maximum regression power. |
| **A+B deterministic, C not** | **Dimension-partitioned checkpoints** (§7.4): exact assertions on all deterministic dimensions; loot treated as a nondeterministic leaf, asserted distributionally over M = 50 runs (drop-class frequencies within tolerance) and, for behavior tests, via **injected known items** (drop schema is SQLite-editable; `/spawn_mob` + item injection where available) so loot-dependent logic tests the *pickup/decision*, not the *roll*. |
| **A or B non-deterministic** | No seeded golden fixtures. L2 degrades to **input replay + state-hash checkpoints at world events** (area entry, each kill, each pickup, UI open): hash per dimension; deterministic dimensions exact, others distributional. Regression power drops — recorded honestly in the P0 report; loop still functions as the system of record, with property-based invariants (no stuck, no illegal input, HP consistent with server) as the assertion layer. |

### 7.4 The fallback, precisely: input replay + dimension-partitioned state-hash checkpoints

- **Input replay:** harness records `(input, t)` and feeds the identical sequence to the client window; the bot-in-loop runs are replayed at checkpoint granularity (bot may diverge in *time*, must not diverge in *state space*).
- **State-hash checkpoints:** at pre-declared world events, hash each state dimension separately from **server-side truth** (character save row in `characters.db`, entity list, XP/level, kill counter) plus (for perception) the frame hash. A regression = a hash diff on any deterministic dimension at any checkpoint.
- **Why dimension-partitioning is the honest form of the fallback:** if the world is nondeterministic in some leaf (loot), a monolithic "world hash" would differ on every run and be useless; partitioning keeps the large deterministic mass (positions, HP, kills, XP, UI state) exactly checkable while quarantining the nondeterministic leaves.
- **Client-side note:** pixel determinism is a *perception* property (fixed frame → fixed labels, always) and is tested at L1; world determinism is an *integration* property tested at L2. The loop's two deterministic axes are independent by design.

---

## 8. FORGE contribution 5 — two-character offline rehearsal (REHEARSE-2C)

### 8.1 Topology

- One LocalExile stack (127.0.0.1) + **two client instances**:
  - **C1 "HUMAN-PROXY":** real keyboard/mouse (human mode) or a scripted human-model driver (CI mode: wanders, camps, pauses, takes over at scripted moments, emits conflicting inputs on schedule).
  - **C2 "BOT":** full AstraBot pipeline — capture C2's window → perception → decision → synthetic input to C2.
- Both characters **in a party** (LocalExile multiplayer: parties, friends, chat, P2P trade — verified "Works", research/04 §1.8). `Game_CLIENT_SESSION` / Waypoint session management indicates multi-instance is a first-class LocalExile concern **[VC 2026-12-03]**.
- VRAM in rehearsal mode: 2 × ~2–3 GB (game, low-mid) + ≤ 1 GB detector ≤ ~7 GB — fits 12 GB; **local LLM excluded from rehearsal mode** (load-on-demand rule).

### 8.2 The input-concurrency problem, stated honestly (P0-IN)

Synthetic input via `SendInput` is **machine-global** (delivered to the focused window / visible to `GetAsyncKeyState` polling). With two windows, true *concurrent* driving (human on C1 while bot drives C2) is only possible if the client accepts **window-directed input** (PostMessage WM_KEYDOWN/WM_MOUSE*). Whether the PoE client processes those is **unresolved** → **P0-IN experiment** (P0 week 1, hour-scale): send window-directed events to C2 while C1 holds focus; check server-side position/HP response in C2's connection.
- **If yes:** concurrent mode; arbitration as usual.
- **If no (likely, given DX polling patterns):** **focus is the arbiter** — a clean, discoverable protocol:
  - `foreground == C2` → bot active.
  - Human clicks C1 → focus leaves C2 → bot **halts all synthetic input within ≤ 33 ms** (focus-loss is an arbitration trigger, not just a UI event) and C2 holds position/idles (safe default: no input, no wander).
  - Human clicks back to C2 (or the explicit resume signal) → resume handshake (§10).
  - While C2 is unfocused the game lowers its FPS (documented PoE behavior, research/03 §5.4.1) and the loop pauses — so rehearsal is **focus-sequential, not focus-concurrent**. This is an honest limitation, not a bug: it matches real companion usage (the human's attention *is* the concurrency resource) and it is also the safety mechanism (the bot can only type while its window is the one being watched).

### 8.3 Rehearsal modes

- **Mode A (CI, scripted):** harness drives C1's human-model + C2's bot; focus-sequenced deterministically; unattended; asserts the cooperation metric set (§8.5). This is the nightly regression.
- **Mode B (human-in-loop):** human plays C1 (or takes over C2 mid-session); bot runs C2 under the full coordination contract; session recorded → L1 fixtures + A/B variants + a structured human-cooperation log (subjective ratings, qualitative, recorded with the trace).

### 8.4 Scenario battery (cooperation-specific)

1. **Follow & leash:** human-model leads a 5-minute route; bot holds leash/offset; human stops → bot idles.
2. **Joint combat:** shared aggro pack; human attacks X; bot supports X (target arbitration: human target always primary).
3. **Takeover mid-combat:** human-model grabs C2's keys at a scripted moment; bot must halt ≤ 33 ms and resume only on explicit signal.
4. **Conflict: simultaneous item reach:** both characters route to the same ground item → claim registry resolves; exactly one pickup; loser reselects.
5. **Conflict: simultaneous heal:** both at low HP → exactly one flask-use pattern per role (no double-heal on the same resource); assert via server stat trace.
6. **Human death:** human-model's C1 dies → bot soft-stops, waits, then declares respawn intent.
7. **Chat protocol:** `/collect`, `/hold`, `/come`, `/stop`, `/go` issued to C2 (and C1→C2 party chat where supported) → intended behavior within 2 ticks.
8. **UI non-interference:** human-model opens stash on C1 → bot input suppressed (except movement) until closed.

### 8.5 Cooperation metrics (pass thresholds, loop-measured)

- Takeover latency (focus change or human input → last bot input): **≤ 100 ms p95** (target ≤ 33 ms p50).
- Action conflicts (double-pickup / double-target same entity / conflicting UI keys): **0 unrecovered; ≤ 2 recovered per 30-min session**.
- Leash violations: **0 sustained > 5 s**.
- Duty completion in scripted 30-min session: **≥ 95%**.
- Resume-after-takeover: bot re-acquires **only on explicit signal** (asserted by negative test: no resume within 10 s of human idle without signal).

---

## 9. The control core (invariant across any channel outcome)

Three tiers, blackboard-shared, deterministic first, LLM last — adopted as the invariant core (it is the consensus of research/03 §2–3 and is restated here only with FORGE deltas):

- **T0 (30 Hz, event-gated):** `StateSource.poll()` → `WorldState` (contract §5) → blackboard. CrossChecker active in HYB.
- **T1 (30 Hz, ≤ 2 ms):** behavior tree, deterministic. Root selector order: **Safety floor → Human takeover → Follow → Defend → Duty → Idle**. Safety floor first (unknown state ⇒ yield; low HP ⇒ defensive; death ⇒ stop+log; perception divergence ⇒ feature demotion). Option stacks for interruptions (death > takeover > human-UI-open > current duty). Utility-scoped target/duty selection *inside* the tree (explainable weights). Every decision = (predicate results, chosen node, action) logged — the input-replay/debug substrate.
- **T2 (10 Hz / event, ≤ 20 ms):** A* over map graph (minimap reveal + known campaign layout), duty scripts, plan fragments, replan-on-invalidation (zone change, target death, duty complete, human command, plan-invalidated). Declares duties to the human (blackboard + chat/HUD).
- **T3 (event-driven, seconds):** interface `goal → plan fragment` (schema-validated). Default impl: deterministic planner. **LLM slot: evidence-gated** — promoted only on a documented, loop-reproduced failure class that rules cannot cover *and* a measured budget fit (async, seconds, p95-tail-aware, schema-validated, cached, staleness-checked, fully logged — research/03 §3, verified finding 7). A/B in the loop (seeded) before any live enablement.

**FORGE deltas vs the research baseline:** T0 is a *pluggable seam* (not a fixed CV pipeline); T3's gate is *loop-measured evidence* (not live anecdote); every tier's inputs carry provenance/confidence and null semantics, so the same tree runs on CV, MEM, or HYB with declared degradation.

---

## 10. Human-coordination contract (full)

**Roles (declared, not inferred — research/03 §4):** human = **operator** (primary authority over C2 and own C1). Bot = **collaborator** with *declared duties only* (e.g., "support combat", "collect chests near you", "hold aggro"). Declared duties are the only things the bot does unprompted.

**Authority model:** mutual exclusivity (Flip Co-op pattern, research/03 §4): exactly one controller per character at a time. **Focus is the physical arbiter** (§8.2); explicit signals (chat `/go`, `/stop`; hotkey) are the logical arbiter. Authority transfer is a state-machine event (takeover → suspended → resume handshake), never a timing side effect.

**Input priority (checked every tick, before duty logic):**
1. Any human input on the character (real keys observed via read-only low-level input hook, or inferred: character moved/acted against the bot's last command) → **human wins; bot discards queued input**; conflict window ≥ 200 ms.
2. Focus leaves C2 → bot halts all synthetic input ≤ 33 ms (machine-global input safety).
3. Human in interactive UI (stash/vendor/map/inventory — F9) → bot input suppressed except movement-follow.
4. Chat open → all keyboard input suppressed (mouse only).
5. Human death/respawn → bot soft-stops, waits.

**Resume handshake:** bot never resumes a duty until an explicit signal (`/go`, hotkey, or human idle ≥ X s *plus* bot declares intent once via HUD/chat). No autonomous re-grab on timer alone (Sliding Autonomy, research/03 §4.5).

**Shared mental model:** the blackboard *is* the shared state, exposed read-only in the side HUD (C11): current duty, target, confidence, channel health, **"I will do X next"** — the bot declares intent before consequential actions (collect, engage, leave area). This is the visible, auditable "shared mental model" surface.

**Communication channels** (PoE1 has no map pings — research/03 §F7): (a) in-game chat commands — short, unambiguous set: `/go /stop /hold /follow /come /collect /target`; (b) out-of-band side HUD (always visible, low bandwidth); (c) emotes as coarse cues; (d) **point-by-behavior** — bot walks to/stands on the object it means (implicit guidance, research/03 §4.4).

**Resource arbitration (the companion-specific core):** shared `ClaimedResource` registry in the blackboard (items, chests, targets): first claimant holds with 2 s TTL; conflicts resolve by (distance, inventory fill); loser yields and reselects; every claim/release is a logged event (asserted in REHEARSE-2C scenarios 4–5). This prevents double-pickup/double-heal — the two conflict classes a second character uniquely creates.

**Safety floor (top of the BT):** unrecognized state (unknown UI, crash dialog, stuck beyond ladder) ⇒ **yield to human, never improvise**; hard stop + human ping. **Account-risk bounding:** test/throwaway account, default-off, full logging, human-visible status HUD, one-action-per-keypress input posture (ToS-aligned, research/01 §c).

---

## 11. Failure recovery (five classes + one channel-specific)

Principle (research/04 §2.5): re-derive "where am I" from current observable state at any time (re-localize); every step idempotent; detection independent of the thing it watches; **out-of-process watchdog** (C9) owns the deadman switch — the bot cannot detect its own hang.

| # | Failure | Detection (independent signal) | Recovery ladder (each idempotent, loop-tested) |
|---|---|---|---|
| 1 | **Stuck** | No progress N s: position unchanged AND (no XP/loot gain OR same frame hash) — prior art: seokhohong ~1/10 min stuck rate; BOT-MMORPG-AI stuck-escape (research/04 §1.4, §1.7) | 1 re-localize → 2 re-path nearest waypoint → 3 move to known safe spot → 4 waypoint/hideout recall → 5 full relogin. In loop: server-side position/XP makes the detector exact. |
| 2 | **Client freeze** | Screen-hash stall + no WorldState change, **persisting through an input probe** (no-op camera turn that should change pixels — distinguishes legit idle) | 1 re-focus window → 2 toggle window size → 3 restart client from known loop state (LocalExile: deterministic, zero penalty) / live: back out to character select. |
| 3 | **Disconnect** | Character window lost / character-select visible / LocalExile gateway connection drop / network heartbeat absence | Loop: relaunch server+client — **fully deterministic, free**. Live: relogin → re-localize → resume goal **from the trace, not from in-memory state** (server-side resume semantics, research/01 §b.7). |
| 4 | **Death** | Death screen (F9) / life = 0 (F1) | 1 recall to town/hideout (live) / spawn reset (loop — death is free and instant, so death recovery is tested **exhaustively at L2**) → 2 verify gear/level/XP against server truth → 3 resume declared duty. Softcore semantics: area resets, ground items destroyed, inventory kept (research/01 §b.6) — the planner must re-fetch area state, not assume it. |
| 5 | **Lag spike** | Capture→act latency or frame time exceeds budget (PoE network 30 ms → 200–2000 ms spikes, research/03 §F4) | 1 decimate non-critical actions (pause idle/cosmetic) → 2 disable non-critical features → 3 hard threshold: fail-safe to safe state (stop moving, flask, /hideout). **Never act on a frame older than the staleness budget** — the world is stale at every tick (33 ms tick + network). |
| 6 | **Perception divergence** (HYB-specific) | CrossChecker: sustained divergence ≥ 2 s on any shared feature (the classic silent stale-offset failure, research/02 §8) | 1 demote affected feature(s) to CV value (per-feature, not global) → 2 alert + log both values (audit) → 3 if divergence is systemic (≥ 3 features), full demotion to CV-only channel (config flip, §5.3) → 4 in loop: root-cause against the pinned build. |

Watchdog rules: heartbeat every 100 ms; 2 s silence → ladder 3 steps; 10 s → process kill + loop-state relaunch; every invocation is a metric and a log event (recovery-ladder invocations by level is a first-class telemetry channel, research/04 §2.4).

---

## 12. Budgets (consumer rig: Win11 / 4080 Laptop 12 GB / 64 GB — stated assumption)

Per-mode budgets (steady state; p95 unless noted; every number is an `engineering-estimate` from research/02–03 component data, **to be re-validated on the real rig in M0 — profiling is a gate, not an afterthought**):

| Resource | Loop mode (1 client) | Rehearsal mode (2 clients) | Live mode |
|---|---|---|---|
| Software loop (capture→act) | ≤ 25 ms p95 (CV path: cap 5 + perceive 15 + decide 2 + act 1… see research/03 §5.2); ≤ 10 ms (MEM path) | same per bot window | same |
| 30 Hz T1 tick | ≤ 2 ms | ≤ 2 ms | ≤ 2 ms |
| 10 Hz T2 run | ≤ 20 ms | ≤ 20 ms | ≤ 20 ms |
| T3 (event-driven) | 1–5 s typical, p95 ~24 s; never blocks T1/T2 (verified finding 7) | **disabled (no local LLM in rehearsal)** | same |
| VRAM | game 3–5 + detector 0.5–1 + (opt.) LLM 4–5 load-on-demand ≤ 11 GB | 2 × game 2–3 + detector 1 ≤ 7 GB (LLM excluded) | ≤ 11 GB |
| RAM | bot ≤ 3 GB + LocalExile server ~1–2 GB | bot 3 + server 1–2 + C1 client | bot ≤ 3 GB |
| CPU | ≤ 20% of one core steady; OCR spikes ≤ 2 cores | ~2× (two game clients + one bot pipeline) | ≤ 20% one core |
| GPU share | capture ~1–3%, detector 5–15% of a slice; game keeps ≥ 85% | two game instances; detector throttled to 15 Hz in rehearsal | same |
| Disk | ~0.8 GB/h (frame log at 1/10 tick) + packet dumps/trace (loop) | + C1 trace | ~0.8 GB/h |
| CI wall time | L0+L1 ≤ 10 min; L2 nightly suite ≤ 30 min on a consumer-equiv machine | REHEARSE-2C Mode A 30-min session, unattended | L3 soak: ≤ 4 h/day cap (ban-risk heuristic: <4 h/day, research/04 §1.6) |

World-side latency is outside our budget and out of our control: 33 ms tick + 30–200+ ms network — hence the stale-tolerant decision rule (decisions must remain valid if the world moved 1–2 ticks).

---

## 13. Testing & recovery strategy (consolidated)

- **System of record:** the loop (§2). **L0** seeded unit + Hypothesis property tests on the contract (null-safety invariants, arbitration invariants, "any WorldState → legal action"). **L1** fixtures: perception (frame→label) and integration (seed+trace→checkpoint hashes, per DET-0 verdict). **L2** loop integration incl. REHEARSE-2C Mode A and all six recovery ladders (triggered by scripted fault injection: kill the bot process mid-run, freeze the window, drop the gateway, spawn a lethal unique, inject a lag spike). **L3** live: authorized, throwaway account, metrics-only, ≤ 4 h/day.
- **A/B in the loop** (research/04 §2.6): any two policy/config/channel variants run against identical seed+scenario; compare clear rate, deaths, stuck-time, p95 latency, recovery invocations — **metrics, not anecdotes**. This is how "conventional vs ML/LLM" is ever answered, and how T3's evidence gate operates.
- **Fault injection is a first-class loop feature:** because the server is ours, we inject failures at the *server* level (freeze a player's packets, corrupt an entity update, delay ticks) — failure classes that no live run can reproduce on demand.
- **Recovery:** §11. **Telemetry:** per-stage p50/p95/p99 spans, JSON logs with `run_id + manifest`, every FSM transition and arbitration event logged; a stuck/frozen run is visible as a span that never completes (research/04 §2.4).
- **Auditability:** every input the bot emits, with decision + state context, is logged — this is simultaneously the debugging substrate, the A/B substrate, and the ToS-risk evidence file (what the automation actually did).

---

## 14. Milestones (bounded, gated)

| M | Weeks | Content | Exit criteria (loop-measured) |
|---|---|---|---|
| **M0** | 1–2 | Environment lock; **P0** (channel decision) + **P0-IN** (2-window input) + **DET-0** (determinism) + **FIDELITY-Δ baseline** + projector calibration | All five P0 deliverables written; decision rule applied mechanically; drift list quantified; budgets re-validated on the real rig (p50/p95/p99 per stage) |
| **M1** | 3–4 | `StateSource` seam + T1 BT core + watchdog + all 6 recovery ladders, under the M0-chosen channel | L0+L1 green; L2: bot survives 30-min combat session with 0 unhandled states; each recovery ladder triggered ≥ 1× via fault injection and recovers; null-safety property tests pass |
| **M2** | 5–6 | T2 duty layer + REHEARSE-2C **Mode A** (scripted human-proxy) + coordination contract enforced | §8.5 cooperation metrics all pass over 3× 30-min sessions; conflict registry asserts 0 unrecovered; duty completion ≥ 95% |
| **M3** | 7 | REHEARSE-2C **Mode B** (human-in-loop) + **FIDELITY-Δ vs current live patch** + one authorized live calibration session (metrics-only) | Human session logged with ≥ 5 takeover cycles, 0 conflicts unrecovered, human ratings recorded; FIDELITY-Δ gates pass for the current patch; live session = metrics only, no pass/fail |
| **M4** | 8+ | T3 evidence-gate review (LLM only on loop-documented failure class); L3 authorized live soak on throwaway account; per-patch FIDELITY-Δ routine institutionalized | T3 decision written (in/out + why); live soak meets §12 caps with watchdog clean; patch-admission procedure proven on one patch cycle |

No live-account exposure before M3. No LLM on any path in M0–M3 unless M4's gate fires.

---

## 15. Trade-offs (explicit)

**vs pure-CV design (research/03's default):**
- FORGE can *choose* MEM/HYB if the gates pass and authorization allows → exact F1/F5/F7, sub-ms reads, lower per-patch maintenance (community-borne offsets).
- Cost: ToS posture moves to the T2 tier (read-only memory = gray zone on the letter, historically unenforced for PoE1 HUDs — research/02 §3.3); supply-chain coupling to a compiled net10 ExileCore DLL with no clean public source (verified finding 6) — mitigated by pin+vendor and the always-compiled CV fallback.
- If authorization caps at T1, FORGE degrades to exactly the pure-CV design — no wasted work. This optionality is the point: the cost is P0's 1–2 weeks, paid once.

**vs memory-primary design (research/02's recommendation):**
- FORGE does not *assume* memory passes on this rig — it measures (the v330.11 build tracks 3.30.0d, live is 3.30.0e; field population is unverified in our build, research/02 §7.2). Memory-primary would commit the architecture to a channel whose reliability on *our* rig is a hypothesis; FORGE's seam makes that a measurement.
- FORGE invests more in CV than research/02's "thin cross-check" (full first-class channel, projector calibration, detector budget) — a real cost (~2 weeks of P0 + ongoing CV upkeep per patch). Justification: CV is the T1-baseline that keeps the project alive under any authorization outcome, and it is the only channel fully validatable in the offline loop without a second trust decision.

**vs snapshot-replay-primary (research/03 §7.4's verdict):**
- Research/03 challenged sim-first and made snapshot replay the oracle. FORGE agrees the pygame sim is dead-on-arrival but pushes one step further: snapshot replay is *frames without ground truth* — it cannot test latency, input timing, recovery, co-op, or the channel decision. LocalExile (discovered and verified in research/04) runs the real client with an *authoritative, ours* server — strictly stronger. Cost: dependence on a young community project (created 2026-10-17, 7 weeks old at verification; very active, pushed 2026-12-03, v0.7.1-beta; GPL-2.0) — mitigated by pinning, vendoring, and the graceful degradation path (if LocalExile stalls: the loop degrades to snapshot replay + L0 + L3 metrics; the architecture does not depend on it, the *test strength* does).

**vs a full offline simulator (Rev 1):** rejected as primary (research/03 §7.4, Brooks subsumption: debug each layer in the real world); retained only as a possible future addition if loop + replay prove insufficient for a specific regression class.

**Methodology cost, stated plainly:** M0 = 2 weeks before gameplay code. In exchange: (a) the channel decision is evidence-based and reversible without a code fork; (b) every regression class has an offline home; (c) two-character co-op is rehearsed before any live risk; (d) the patch-admission procedure (FIDELITY-Δ) makes "a new client broke us" a measured event instead of a surprise. FORGE's bet: for a *reliability-first* companion, the loop pays for itself within the first patch cycle.

---

## 16. Risks (honest register)

1. **ToS (highest; business risk).** Input automation + memory reading both prohibited without prior written GGG approval (verified finding 1). Mitigation: authorization as a hard precondition + posture tier in the decision rule; T1-baseline fallback always compiled in; throwaway test account; ≤ 4 h/day live cap; full input logging as the audit file. Offline testing removes engineering risk but **not** ban risk (seokhohong's account was banned, research/04 §1.4).
2. **Supply chain: ExileCore compiled DLL, no clean public source** (verified finding 6; research/04 §1.2). Pin a known-good build, vendor the DLLs, hash-verify, startup field audit, CV fallback so a dead upstream cannot kill the bot.
3. **LocalExile is a 7-week-old community project** (337★, 107 open issues, GPL-2.0, partial coverage: Maps/Delve/crafting/Labyrinth partly). MVP scenario battery deliberately avoids partly-implemented systems; live L3 covers the rest; degradation path to snapshot replay if it stalls.
4. **Determinism could fail (DET-0).** Fallback = dimension-partitioned checkpoints + input replay (§7.4); regression power drops but the loop remains the system of record. Verdict is pre-registered, so a failure is a *result*, not a crisis.
5. **Two-window concurrency may be infeasible** (global input polling, §8.2). Focus-sequential rehearsal is the designed fallback — a real limitation for the companion goal's "true parallel play" ambition, but it matches real human-attention concurrency and doubles as a safety mechanism.
6. **Client-fidelity drift (3.29.3x oracle vs 3.30.0e live).** Measured per patch by FIDELITY-Δ; live admitted per patch; oracle jumps when LocalExile supports 3.30.x (pace signal: v0.7.1-beta shipped the day of 3.30.0e).
7. **Memory-channel silent stale offsets** (the classic ExileApi failure, research/02 §8). CrossChecker demotes per feature; stale-offset injection test proves the tripwire at P0.
8. **VRAM contention on 12 GB** in rehearsal (2 games + detector) and live (game + detector + optional LLM). LLM load-on-demand and excluded from rehearsal; game spikes (shader compiles, dynamic resolution) are the real constraint — profiled, not assumed.
9. **Hardware is a stated assumption.** All §12 budgets re-validate on the real rig in M0; if the rig differs, budgets re-derive before sign-off.
10. **LLM non-determinism & p95 tails** (verified finding 7). T3 gate + schema validation + staleness check + full prompt/response logging; never hot-path; A/B in the loop before live.

---

## 17. Open questions (each has a named experiment that resolves it)

1. Does the PoE client process window-directed (PostMessage) input? → **P0-IN** (P0 week 1).
2. Is LocalExile loot deterministic under a fixed seed + input trace? → **DET-0-C** (P0).
3. Are combat outcomes bit-deterministic server-side under fixed input? → **DET-0-B** (P0).
4. Do two 3.29.3c/d client instances + gateway run stably in a party for ≥ 30 min? → REHEARSE-2C Mode A (M2) — expected yes (multiplayer is a first-class LocalExile feature), measured.
5. Does ExileApi v330.11 work on 3.30.0e (a hotfix-line delta over its 3.30.0d target) and populate every required field? → startup field audit (P0, if T2).
6. Does the authorization scope cover read-only process memory (T2) and local cache-file reads (T3) on our instances? → **precondition; the authorization document** (before P0 selection).
7. Do PoE1's input handlers treat `SendInput`-injected (LLKHF_INJECTED) events differently server-side? → unresolved (research/03 §8.2); logged inputs provide the evidence base; behavioral monitoring in L3.
8. Exact ROI map at 1920×1080 / 100% scaling / 3.30.0e (UI anchor stability across the 3.29→3.30 delta) → FIDELITY-Δ-1 (M0).
9. LocalExile 3.30.x support timeline → tracked against their releases (gate for oracle ceiling).

---

## 18. Evidence register (what FORGE verified same-day vs inherited)

**Inherited (verified 2026-12-03, in docs/research/01–04):** ToS clause 7 posture; 33 ms tick; fixed-angle perspective (not isometric); skills 1–6 / flasks Q/W/E/R/T; mob tiers Normal/Magic/Rare/Unique; ExileApi-Compiled v330.11 (2026-11-29) tracks 3.30.0d; net10 ExileCore compiled-DLL supply-chain risk; pure-CV bots proven (luceCoding/poe-bot, seokhohong); LLM seconds avg / p95 ~24 s; LocalExile verified active (pushed 2026-12-03, v0.7.1-beta, parties/P2P "Works", GPL-2.0, 3.29.3c/d client); death/disconnect semantics; minimap per-instance cache; hardware assumption.

**Spot-verified 2026-12-03 (primary sources, same day as this proposal):**
- LocalExile seed system: `Game_SEED` / `Game_RANDOM_SEEDS` semantics (Agents/GettingStarted.md) — seeded instances, seed 1 everywhere option.
- Monster packs: "The roll is seeded by (area hash, seed): the same layout gets the same packs" + "State of 2026-10-18, verified live in The Coast (seed 1)" + instance re-creation of exactly those monsters (Agents/docs/protocol/14-monster-packs.md).
- Seeded CI precedent: `CampaignBossPlacementTests` over seeds 1, 2, 3, 7 (14-monster-packs.md).
- Ground-truth plumbing: `Game_TRACE` (move/latency/ticks/ai/packets/all), `Game_PACKET_DUMPS`, `characters.db`/`auth.db`, `Game_FLASK_CHARGES`, `Game_LEAGUE`, `/spawn_mob` & friends, `Game_CLIENT_SESSION` (Agents/GettingStarted.md).
- Protocol doc index incl. `re/011-level-generation.md` (client generator port: "stages, RNG, topology pick, tile hash, generation traces") and `dev/editable-game-data.md` / `dev/drop-data-schema.md` (SQLite-editable game data / drop tables) (Agents/docs/README.md).
- Client build pinning: only 3.29.3c/d accepted (`ClientBuilds.cs` by exe hash) (GettingStarted.md).
- Live patch line: 3.29.3c (11-06) → 3.29.3d (11-10) → 3.30.0 (11-13) → 0b → 0c → 0d (11-19, new currency items/drop scaling) → 3.30.0e (11-29, balance/bugfixes) (official patch timeline via pathofexile.com notes mirrors).
- LocalExile release pace: v0.7.1-beta dated 2026-11-29 = same day as 3.30.0e (repo/releases).

**Deliberately not re-litigated:** the perception-paradigm literature and architecture literature (research/02–03) — FORGE builds on their verified conclusions (memory surfaces, BT spine, LLM-as-slow-layer, teaming principles) and does not re-derive them.
