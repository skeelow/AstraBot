# P2 — ORACLE: Reliability-First, Memory-Primary Hybrid

**Proposal for AstraBot's conventional automation architecture (competing proposal, 2026-12-03)**
**Status:** SPEC-LEVEL DESIGN (no code). Evidence base: `docs/research/01-poe1-mechanics.md`, `02-perception-state.md`, `03-architecture-decision-perf.md`, `04-priorart-testing-cooperation.md` (all verified 2026-12-03; cited below as [01]–[04]). Evidence labels carried from the research: `verified-fact` / `established` / `engineering-estimate` / `hypothesis` / `assumption` / `unresolved`.

---

## 0. One-paragraph thesis

ORACLE perceives PoE1 through an **abstract `StateSource` perception contract** with **two interchangeable implementations**: (A) a **read-only ExileApi-style memory backend as PRIMARY** — exact vitals, flask charges, skill cooldowns, a typed entity list (names, rarity, world positions), the human companion as an `EntityType.Player` entity, and the **cursor-in-grid** field that enables *exact* click-to-move — and (B) a **thin CV backend as cross-check, text channel, and degraded mode**. A **Fuser/CrossChecker** arbitrates per-field and **demotes any field whose memory and pixels disagree**, so the memory channel's signature failure (silent, plausible garbage from stale offsets) is detected *on screen, before it causes bad play*. The control layer is the evidence-backed 3-tier stack from [03]: **30 Hz behavior-tree core / 10 Hz duty layer / event-driven planner** (LLM slot evidence-gated, never hot). Every startup passes a **four-gate safety protocol** (version assert → field smoke test → on-screen memory-vs-pixels cross-check → input-effect verification) before the bot may act. Testing is anchored on **LocalExile** (real 3.29.3c/d client, offline, deterministic, two-character capable [04 §1.8]) plus frame replay and seeded unit tests — and the memory-vs-pixels cross-check runs **continuously in production as a live invariant** (the "oracle" in ORACLE).

**What ORACLE buys vs pure CV, and what it pays:** exact state, sub-ms reads, off-screen awareness, exact click-to-move, community-borne per-patch offset maintenance — in exchange for **higher ToS surface** (memory-reading is more exposed than pixels), **supply-chain trust in a compiled C# DLL with no clean public net10 source**, and a **version-pinned dependency** that breaks between patches (hours-to-days gap). All three costs are treated as first-class, with concrete mitigations in §5 (ToS), §6 (dependency), §7 (gates), and a **first-class CV-only degraded mode** so the memory dependency is *never fatal*.

---

## 1. Deployment facts and constraints (carried, not re-derived)

| Fact | Value | Source |
|---|---|---|
| Server tick | **33 ms** → 30 Hz decision ceiling; decisions must be stale-tolerant | [03] F1 (`established`), [00] verified-finding (2) |
| Projection | Fixed-angle **perspective** top-down, zoomable — *not* isometric; screen↔world mapping needs a calibrated perspective model + probes | [01] a.1, verified-finding (3) |
| Client (live) | **3.30.0x** "Covens of Umbra" (3.30.0e per [01]) | [01], verified-finding (5) |
| LocalExile | Serves **3.29.3c/d** client, 127.0.0.1, .NET 10, VERY active (pushed 2026-12-03), parties/multiplayer in "Works" | [04] §1.8, verified-finding (5) |
| ExileCore (memory) | `exApiTools/ExileApi-Compiled` **v330.11 (2026-11-29)** tracks 3.30.0d; .NET 10, windowed/borderless required; **compiled DLL, no clean public source** | [02] §3.2, [04] §1.2, verified-finding (6) |
| Input model | LMB=move, RMB=attack, Shift=attack-in-place, skills **1–6**, flasks **Q/W/E/R/T** (defaults; rebindable — read live config) | [01] a.3, verified-finding (4) |
| Mob tiers | **Normal / Magic / Rare / Unique** | verified-finding (4) |
| LLM latency | seconds avg, **p95 ≈ 24 s** tails → async slow layer only, schema-validated | verified-finding (7), [03] §2.1 |
| Deployment hardware (stated ASSUMPTION) | **Windows 11, RTX 4080 Laptop 12 GB VRAM, 64 GB RAM** — budgets are for THIS box, not the H200 | verified-finding (8) |
| ToS | Clause 7 bars **unapproved input automation AND memory-reading**; authorization is a hard precondition; PoE1 has no kernel AC, enforcement = ToS + behavioral + manual review | verified-finding (1), [01] (c), [03] F6 |
| Two characters | PoE1 plays **one character per client instance** → second playable character = **a second client process**; LocalExile parties make this rehearseable offline | `established` + [04] §1.8 |

**Topology decision (resolves [02] §7 Q1):** AstraBot's character runs in its **own client instance** (Process A). The memory reader attaches **only** to that instance. The human's character appears in A's memory as an `EntityType.Player` entity (position/name exposed [02] §3.1). Consequences: (a) AstraBot code never touches the human's client — the human plays vanilla; (b) input injection goes only to A's window; (c) one crash doesn't take down the human. Cost: **two client instances ≈ 6–10 GB VRAM combined** (low-mid 1080p) — tight on 12 GB but fits (§9). This is the only topology that satisfies "independent second playable character."

---

## 2. Architecture overview

```
┌────────────────────────────────────────────────────────────────────────────────┐
│ PROCESS A — game instance (AstraBot's character)                                │
│   PoE1 client (pinned patch) + vendored ExileCore overlay (pinned, checksummed) │
│   └── AstraBot Adapter plugin (OUR C# source, ~500 LOC) → localhost JSON IPC    │
├────────────────────────────────────────────────────────────────────────────────┤
│ PROCESS B — AstraBot core (Python)                                              │
│  PERCEPTION                                                                        │
│   StateSource contract ←┬── MemoryBackend (A): 30 Hz snapshots, exact fields    │
│                         └── CVBackend (B): mss ROI probes (10 Hz), OCR,         │
│                                           optional YOLO (off by default)        │
│   Fuser/CrossChecker: per-field confidence tiers, divergence detection,         │
│   arbitration  →  WorldSnapshot{..., confidence per field}  (lock-free blackboard)│
│  CONTROL (all deterministic; input = WorldSnapshot; output = ActionCommand)     │
│   GateKeeper: G0–G3 safety gates (startup + continuous)                          │
│   DecisionCore: BT @ 30 Hz ≤ 2 ms (Safety/Follow/Defend/Duty/Idle + utility     │
│   scorer; option stacks)                                                         │
│   DutyPlanner @ 10 Hz / event ≤ 20 ms (A* over area graph, duty scripts)        │
│   EventPlanner @ event, seconds (deterministic impl #1; LLM impl #2 gated)      │
│  ACTUATION                                                                        │
│   Actuator: SendInput + human-priority arbitration + jitter + G3 input-effect   │
│   verification                                                                    │
│  HUMAN CONTRACT                                                                   │
│   InputHook (read-only LL hook), takeover soft/hard stop, comms (chat OCR +     │
│   side UI), resource reservation table                                           │
│  OBSERVABILITY: OTel traces/metrics/JSON logs, run manifest, frame ring recorder │
├────────────────────────────────────────────────────────────────────────────────┤
│ PROCESS C — Watchdog (out-of-process deadman switch; trusts only heartbeats)    │
├────────────────────────────────────────────────────────────────────────────────┤
│ TEST ORACLE: LocalExile (pinned 3.29.3c/d, offline, two-char) + frame replay    │
│ + seeded unit tests + LIVE memory-vs-pixels cross-check invariant (in prod)     │
└────────────────────────────────────────────────────────────────────────────────┘
```

Process split follows the guest/host pattern validated in prior art ([04] §3.5, `verified-fact`): the game-touching side (A) is isolated from the pure, testable decision side (B).

---

## 3. Perception contract (the load-bearing abstraction)

### 3.1 `StateSource` interface

Both backends implement **the same interface** and emit **the same typed snapshot**. The control layer is written once and runs identically on memory-primary, CV-degraded, or CV-only. This is the single decision that makes the ToS cost of memory *reversible* at runtime.

```
StateSource:
  name() -> str                                  # "memory-v330.11" | "cv-v1"
  snapshot() -> WorldSnapshot                    # best-effort, ≤ 1 ms (A) / ≤ 5 ms (B)
  health() -> ChannelHealth                      # age_ms, last_error, divergence_count
  capability() -> CapabilityMask                 # which fields this source can fill
  calibrate() -> CalibReport                     # startup probes (projection, anchors)
```

### 3.2 `WorldSnapshot` data contract (versioned, schema-pinned)

```
WorldSnapshot {
  schema_version: u8
  ts: int64                      # wall clock, ns
  source: SourceId               # memory | cv | fused
  age_ms: int

  self: SelfState {
    life, max_life, es, max_es, mana, max_mana: int
    position_grid: (int, int)    # world grid (exact via memory)
    dead: bool
    flasks[5]: { slot, key, charges, max_charges, active_effect_remaining_s }
    skills[6]: { slot, key, name, cooldown_remaining_s, mana_cost, ready: bool }
    buffs: [ { name, remaining_s } ]
    ailments: [ { name, remaining_s } ]
  }
  human: Entity | null           # the companion — type=Player
  entities: [ Entity ]           # monsters, players, chests in view
  cursor: CursorState { screen_px: (int,int), grid: (int,int) }   # exact click-to-move enabler
  area: AreaState { name, instance_id, area_level }
  minimap: MinimapState { revealed_blob: bytes | null, markers: [...] }  # disk cache or memory
  keybinds: Keymap               # read once from live config ([01] a.3), not hardcoded
}

Entity {
  id: int
  type: EntityType               # Monster | Player | Chest | Effect | ...
  name: str
  rarity: Rarity                 # Normal | Magic | Rare | Unique
  pos_grid: (int, int)
  screen_px: (int, int) | null   # filled by CV; memory gives grid, projection fills px
  hp_frac: float | null          # memory exact; CV coarse
  dead: bool
}
```

**Confidence model (ORACLE's key mechanism).** Every field carries a tier, maintained by the CrossChecker, not by the source:

| Tier | Meaning | Action policy |
|---|---|---|
| `EXACT` | Memory value, **cross-checked against pixels** (or input-verified) within tolerance | Full aggression (combat, kiting, flask timing) |
| `MEMORY_ONLY` | Memory value, no pixel corroboration available (e.g. off-screen entity, buff remaining-seconds) | Full aggression for self-safety; conservative for world assumptions |
| `CV_APPROX` | Memory disagreed (demoted) or memory absent; CV value within its own error bars | Reduced aggression; no irreversible actions (loot decisions, portal commits) |
| `UNKNOWN` | Neither source confident | No action on this field; if it's self-life → defensive floor engages |

Per-field tolerance table (calibrated at M0, stored in config): HP orb fill ± 3%; flask segment fill ± 1 segment; skill-bar sweep ± 150 ms; cursor grid ± 1 unit at 1080p; entity-count-in-view ± 20%.

### 3.3 Backend A — Memory (PRIMARY)

- **What it reads** (all `verified-fact` surfaces from [02] §3.1): local-player vitals (`Life` component), `Buffs.BuffsList` (durations), `SkillDictionary` (cooldowns/timers), `controller.EntityListWrapper.ValidEntitiesByType` (positions, names, `MonsterRarity`), `IngameState.ServerData.WorldMousePositionNum.WorldToGrid()` (cursor grid — *only memory provides this*), `MapStats`/`get_area`. A complete 3.30.0x field audit is **`unresolved`** and is M0 work (§11 M0).
- **Latency:** sub-ms reads; 30 Hz snapshot push over localhost IPC ≤ 0.5 ms/message. 100× cheaper than CV for the same state ([02] §5: ~0.05–1 ms vs ~5–20 ms).
- **Off-screen awareness:** entity list includes off-screen entities by design — the pure-CV proposal is structurally blind to them.
- **Exact click-to-move (the capability that justifies the whole proposal):** PoE1 click-to-move is client-side pathfinding to a world point; projection is perspective + zoom ([01] a.1). ORACLE does **not** need to *solve* the projection blindly: it **calibrates screen↔grid empirically at startup** — move the synthetic cursor to N=8 known screen points (grid corners/mid-edges), read `cursor.grid` from memory at each, and fit a piecewise mapping (affine per region; residuals must be ≤ 1 world unit, else re-probe). Target→pixel is the inverse of this measured map; it is re-fitted on any zoom change (zoom is a known event) or cursor-grid discontinuity. Each move is then **verified by G3** (self `position_grid` actually moves toward the target). CV fallback: aim at the entity's screen centroid (less exact, no pathfinding to a precise grid point).
- **Human companion:** read as an `EntityType.Player` entity — position, name, alive/dead. Leash-following and non-interference use *exact* positions, not CV estimates. Two-character assertion at startup (G1) confirms the human is visible as `Player` — a capability no single-instance CV-only design has.

### 3.4 Backend B — CV (cross-check, text, degraded mode)

Deliberately **thin** because memory carries the load:
- **ROI probes (10 Hz, dirty-gated):** HP/ES orb fill (bottom-left [01] b.1), mana orb, skill-bar cooldown sweeps + slots, flask belt segmented fill, buff row (top-left), minimap markers, death/character-select screen detection. Template + pixel/segmentation, per [01] b.1–b.5. All anchors pinned to a fixed resolution/scale deployment contract (1920×1080, windowed, UI scale fixed; 16:10 quirk noted [03] F3).
- **Text channel (OCR ≤ 20 ms/crop, ≤ 3 crops/tick, only when ROI hash changes):** chat box (commands + human messages), area label, item tooltips if ever needed. Memory can't do free text; CV *must* — this is CV's irreplaceable role.
- **Optional detector (YOLO tiny, GPU, ≤ 5 ms, OFF by default in M1–M2):** entity sanity-count cross-check. Promoted only if the divergence monitor shows memory entity counts untrustworthy in a specific scenario, or if the CV-only degraded mode needs entity localization. Evidence-gated, like the LLM.
- **No memory in this backend:** pixels only, mss capture (import mss first for DPI [02] §2.2).

### 3.5 Fuser / CrossChecker (continuous divergence detection)

At 10 Hz (and on every action): compare memory vs pixels per field against the tolerance table.
- 1 divergence → log, field tier unchanged (noise floor exists — calibrated at M0).
- 3 consecutive on a field → field demoted to `CV_APPROX`; divergence record minted (frame + both values).
- 10 consecutive or 2 fields demoted → **channel-suspect**: self-safety fields stay memory (with CV floor), world fields go CV; human alerted via side UI.
- Suspect persists 30 s or any self-safety field demoted → **channel-degraded**: full CV-only mode; combat duty suspended; bot idles defensively; incident pack auto-saved.
**Why this is the core reliability device:** stale offsets produce *plausible* numbers (wrong but in-range) — the single worst failure mode of memory, and the one CV-only designs never have. The cross-check turns it into a *detectable* divergence before the bot acts on it. It is the same invariant that runs in production: the live cross-check IS a continuous test (the "oracle").

---

## 4. Control layer (deterministic core; LLM last, evidence-gated)

Adopts the verified 3-tier shape from [03] §2.3 (BT spine — `verified-fact` industry/robotics consensus; 30 Hz set by the 33 ms tick; utility scoring inside the BT; option stacks for interruptions).

- **DecisionCore (30 Hz, ≤ 2 ms, single-threaded, lock-free blackboard reads):** BT selector order:
  1. `Safety` (hard stop / unknown-UI / death / channel-degraded / lag-spike floor)
  2. `HumanTakeover` (soft/hard stop state machine, §8)
  3. `Follow` (leash 15–25 m using exact `human.pos_grid`, offset, catch-up; human idle 3 s → bot idle)
  4. `Defend` (life<30% → flask/dodge reflex; life<60% → kite-or-hold; flask charges drive preemptive use — **exact** charges make this 5× more precise than CV's segmented estimate)
  5. `Duty` (executes current `PlanFragment`; option-stack suspension/resumption)
  6. `Idle` (pose, wait, emit heartbeat)
  Utility scorer (deterministic weights, explainable) selects target: threat × role-fit × distance; **target arbitration precedence: human's target > duty target > bot-selected** (§8.6).
- **DutyPlanner (10 Hz max, event-triggered replans, ≤ 20 ms):** A* over the area graph (campaign = fixed, pre-mappable [01] b.8; maps = per-instance discovery), duty scripts (route farming, chest clearing, boss hold-position). Emits `PlanFragment` = ordered waypoints + role tags, never raw inputs.
- **EventPlanner (event-driven, seconds):** interface first, **deterministic implementation #1** (rules + scripted fragments). **LLM implementation #2 exists only if the evidence gate opens** (§11 M4 gate): (i) a documented recurring case that rules failed N times to cover, and (ii) an A/B on LocalExile showing the LLM variant beats the deterministic variant on clear-rate/deaths/stuck-time within the 1–5 s typical / p95 ≤ 25 s budget ([03] §2.1: Aalto thesis 3–5 s API + parsing failures; arXiv 2608.04265 p95 ≈ 24 s). Contract: `PlanningContext` in → `PlanFragment` out, **schema-validated (Aalto: JSON parsing is the #1 LLM integration bug), staleness-checked (RRARA: apply only while temporally valid), cached, fully logged**, async in a separate process, load-on-demand (VRAM), **never on the 30 Hz / 10 Hz path**. "Closing M4 with the deterministic planner" is a *valid, expected* outcome, not a failure.

**Decision input discipline:** the control layer consumes only the `WorldSnapshot` with confidence tiers — never a backend directly. `UNKNOWN` self-life → defensive floor; `CV_APPROX` world → no irreversible actions. This is how the perception fork stays invisible to the decision layer.

---

## 5. ToS surface — stated ruthlessly

1. **Memory-reading is the more exposed channel.** GGG Developer Docs classify "executable apps that interact with the game or game files" as strictly against ToS (7b/7c/7i); ToS clause 7 bars automated software without prior written approval; GGG's documented position is that "cursor move + click" automation is botting, and memory extraction is one step beyond reading pixels ([01] (c); verified-finding (1)). **Honest framing: ORACLE's memory channel is a *clearer* ToS concern than any CV-only proposal's pixels; the input automation is a concern for *all* proposals equally.**
2. **Authorization is a hard precondition, not a mitigation.** No milestone after M1 runs on live GGG servers without confirmed written authorization scope covering (a) read-only process memory access on our instance, (b) synthetic input on our instance, (c) which account(s). If authorization covers **only** pixels+input, ORACLE operates in **CV-only degraded mode** — the same code path, same architecture, reduced field tiers (§3.2). The abstraction exists precisely so this decision is a *runtime config*, not a re-architecture.
3. **Posture minimization (evidence-based, not vibes):** read-only handle, no code injection, no GGPK modification, no writes to the game process (the cleanest memory posture; community-documented as harder to detect than modified-file tools [02] §3.3 `established`). The M0 behavioral audit (§6.3) verifies the vendored DLL's actual handle rights are `PROCESS_VM_READ|PROCESS_QUERY_INFORMATION` only — a *measured* claim, logged into the run manifest.
4. **Instance isolation:** the reader touches only AstraBot's test character's process; the human's client is untouched.
5. **Ban risk ≠ engineering risk** ([04] §2.7 R-D): seokhohong's account was banned (2014, CV-only!) [04] §1.4. Offline testing removes engineering risk; it does not remove ban risk. Full logging from day 1 provides the audit trail for any ToS review.

---

## 6. The ExileCore dependency — solved concretely (layered)

The problem, stated precisely: the modern net10 ExileCore runtime is a **compiled DLL with no clean public source** [04] §1.2, §4.3 Q2; the clean public source repo (`Qvin0000/ExileApi`) is a 2020 .NET 4.8 fork, stale [04] §1.2; the maintained build (`exApiTools/ExileApi-Compiled` v330.11) is a release artifact we would have to trust as a binary.

**Solution: four layers, each with an explicit trigger for descending to the next.**

### L1 — Vendor + pin + checksum (default, from day one)
- Commit `vendor/exilecore/` into the repo: `ExileCore.dll`, `GameOffsets.dll`, and the minimal transitive DLL set, taken from the **exact tagged release** (v330.11), plus `SHA256SUMS` and `VENDORING.md` (upstream URL, release tag, commit, fetch date, fetcher).
- **No auto-update, no runtime network fetch.** Any binary swap fails checksum and refuses to start. The bot's supply chain is: *our git repo → our vendored files → the adapter*.
- Pinned **as data, version-keyed**: `vendor/exilecore/manifest.json` maps `{client_version: "3.30.0d", core_version: "v330.11", sha256: {...}}`. A new patch = a *reviewed PR* adding a new pinned set, never an in-place mutation.

### L2 — Adapter isolation (thin, ours, in-repo, the *only* ExileCore-typed code)
- Our own C# plugin DLL, **source in the repo** (`src/adapter/`, target ≤ 500 LOC, .NET 10), compiled against the pinned DLLs. It exposes *exactly* the `WorldSnapshot` fields over a **localhost named pipe, JSON, schema-versioned** (pinned `schema_version` both ends; mismatch → refuse).
- ExileCore **API drift** (renames/re-signs — a real, tracked concern; `ExileApiMcp hud_api_diff` exists precisely for it [02] §3.2) can then break only this one small file. Per-patch update workflow: drop the new pinned DLLs → `hud_api_diff` the API surface → compile the adapter → run G1/G2 gates → ship. Cost of a typical patch: *minutes of mechanical work*, not a rebuild.
- The adapter is auditable (source-visible, small, reproducible build) even though ExileCore is not. **We bound our un-auditable surface to one vendored binary and keep every decision we make on its data inside code we control.**

### L3 — Behavioral audit of the vendored binary (M0, evidence)
- Static import inventory of `ExileCore.dll`: assert the expected read surface (`ReadProcessMemory`, `OpenProcess`) and the **absence** of `WriteProcessMemory`/process-modifying imports and of network endpoints (any network import is a finding to document, not a silent accept).
- Runtime: at each startup the GateKeeper verifies the process handle rights actually held (query the handle's access mask) == `PROCESS_VM_READ|PROCESS_QUERY_INFORMATION`.
- Result is recorded per run in the manifest: *"vendored v330.11 opened a read-only handle on pid X; no writes observed."* The trust claim becomes **measured and logged**, which is what a ToS review or an independent reviewer (BRIEF §9) can actually check.

### L4 — Minimal in-repo memory reader (last resort, SPEC'D now, built only on trigger)
- A small .NET console host, source in repo, using only `ReadProcessMemory` + a **version-keyed offset table as data** (`data/offsets/3.30.0x.json`). Scope is deliberately narrow — *only the WorldSnapshot fields* (self vitals, flask charges, skill cooldowns, cursor grid, in-view entity list with name/rarity/grid, area) — not a full ExileCore reimplementation.
- **Offset verification protocol** (the expensive part, stated honestly): in an authorized environment, anchor-follow pattern scans on the pinned client; every field validated against the **same G1/G2 cross-check gates** (memory-vs-pixels) before it may drive actions. Offsets are community data either way (GameOffsets *is* that) — this fallback frees us from the *community build*, not from offset labor.
- **Trigger (objective):** exApiTools release is >30 days behind the current client with no activity, or upstream abandonment is declared, or L1/L2 fail a security review. Until then, L4 is a spec + the offset-table *schema*, not code.
- **L5 (terminal fallback): CV-only mode.** If the memory channel is disallowed by authorization, fails audit, or is deemed untrustworthy: everything runs on Backend B with reduced tiers. Same decision code, documented degraded guarantees (no exact click-to-move → centroid-aimed clicks; flask charges coarse; no off-screen awareness). This layer is what makes the entire memory dependency **non-fatal** — and it is what a competing CV-only proposal offers as its *only* mode.

**Honest cost statement:** L1/L2 mean we ship a binary we cannot fully source-audit. That is a real, standing supply-chain risk; the mitigations (checksum pin, import inventory, runtime handle-rights assert, small auditable adapter, two independent fallbacks) make it *bounded and reviewable*, not eliminated.

---

## 7. Per-patch fragility — the four startup gates (G0–G3)

Per-patch, GGG shifts memory layouts; the community re-releases offset builds within **hours-to-days** ([02] §3.4; v330.11 shipped 2026-11-29, tracking 3.30.0d). During that gap, ORACLE must *refuse to act on memory it cannot verify*. Every startup — live or LocalExile — runs:

- **G0 — Version gate (assert before attach).** Client version (client file version info + LocalExile pin where applicable) **==** the pinned ExileCore build's expected client version (from `manifest.json`). Mismatch → memory channel **refused**; bot proceeds CV-only (config: `refuse` | `cv-only` | `halt`; default `cv-only` on live, `halt` in tests). This gate makes the post-patch gap **visible** instead of silent: the bot announces "memory channel offline: client 3.30.0f, core build is 3.30.0d" instead of guessing.
- **G1 — Field smoke test (before first combat action).** In a safe area: assert ≥ K fields with *independent* corroboration — self life ∈ (0, max] **and** matches CV HP-orb fill within 3%; mana ≥ 0; each flask charge ∈ [0, max] **and** belt segment fill matches within 1 segment; each skill cooldown ∈ [0, known-max] **and** skill-bar sweep matches within 150 ms; cursor grid moves in the expected direction for a synthetic cursor move (proves `WorldMousePositionNum` is live — the click-to-move enabler [02] §8); entity list non-empty when mobs are present; **human visible as `EntityType.Player`** (two-char assertion). Any failure → specific field(s) excluded from `EXACT`; two self-safety failures → memory channel demoted for the session.
- **G2 — On-screen cross-check (continuous, from first frame).** §3.5 divergence monitor running at 10 Hz *before and after* any action. First 30 s of a session are a heightened window (fresh offsets are most likely to be subtly wrong): any self-safety divergence in the first 30 s = immediate demotion.
- **G3 — Input-effect verification (per action, not just perception).** Every `ActionCommand` carries a verification predicate: move → `position_grid` delta toward target within 1.5 s; skill key → cooldown starts **and** mana drops by cost; flask key → charges decrement. Two consecutive predicate failures → **input-suspect**: re-focus window, re-localize (memory gives exact position + area name — relocalization is *exact*, not screen-inferred), suppress non-safe actions. This catches the failure classes the perception gates structurally cannot: focus loss, a modal UI we didn't detect, window not foreground, an input the game silently dropped.

**Staleness:** any snapshot older than 100 ms is stale; adapter IPC drop → safe state (stop + flask-ready + idle + human ping) within 200 ms, enforced by the watchdog, not by the core.

---

## 8. Human-coordination contract (complete)

Grounded in the teaming literature verified in [03] §4 (mixed initiative; explicit roles; human override < one tick; re-allocation only on explicit event).

1. **Roles (declared, inspectable).** Human = **Operator + Approver**; bot = **Collaborator** on a declared duty list. Declared duties are the *only* things the bot does unprompted. Role/duty state is readable in a side UI and the debug HUD — the blackboard *is* the shared-mental-model interface.
2. **Leash follow.** Radius 15–25 m on **exact** grid distance; offset position (behind/left); catch-up re-path when exceeded; human idle 3 s → bot idle. Never wanders off-leash.
3. **Non-interference (checked every tick, before duty logic):** human in an interactive UI (stash/vendor/map/inventory — detected by screen templates on *the human's* visible state in A's instance where possible, else by bot-instance UI templates) → bot input suppressed except movement-follow; **human input within 200 ms in a conflicting region → human wins** for the conflict window (mutual exclusivity, Flip Co-op [03] §4); chat box open → all bot *keyboard* input suppressed (mouse allowed); human death/respawn → bot soft-stops and waits.
4. **Target arbitration.** Single `activeTarget` slot; precedence: **human's targeted/casting-on entity > declared duty target > bot-selected** (utility: threat × role-fit × distance). Bot may attack the human's target without asking (duty = combat support); it changes *its own* target only when the human's is dead or off-leash.
5. **Resource reservation.** Pickups/chests go through a reservation table in the blackboard: first declared wins, the other yields; prevents both characters grabbing the same item (the gap [04] §3 flagged as `unresolved` — here resolved by a deterministic claim protocol, not by LLM negotiation).
6. **Takeover (the critical path, < 33 ms):**
   - **Soft stop** (~10 ms): human's first input detected → bot releases all held keys, cancels queued inputs; follow may continue if still applicable.
   - **Hard stop:** hotkey, `/take` chat command, or 2 s of sustained human control of actions → all bot input paused; blackboard records handoff reason; duty is **suspended, not lost** (option-stack semantics [03] §2.1).
   - **Resume handshake:** the bot resumes only on an **explicit signal** (`/go`, hotkey, or human idle for X s *plus* one bot ping in chat). No autonomous re-grab (Sliding Autonomy [03] §4).
   - **Detection:** read-only low-level input hook (no filtering, no driver) is primary; fallback = game-side inference (character moved/acted without a bot-ordered command). Latency budget < 33 ms p95 (measured at M2; [03] §8 Q8).
7. **Communication channels.** In-band: a small fixed chat-command set (OCR-parsed, ≤ 20 ms/crop): `/go /hold /collect /take /come /wait`; emote conventions (hold-position, regroup). Out-of-band: side UI (duty state, pause, takeover button, config, live cross-check health). **No in-game map pings in PoE1** ([03] F7, `established`, to be re-verified); "point by behavior" (bot walks to/stands on a chest) is the in-band pointing convention.
8. **Safety floor (highest-priority BT node).** Unrecognized state ⇒ **yield to human, never improvise**: unknown UI, crash dialog, channel-degraded, death screen, watchdog trip → stop input, log, ping human. The bot's only irreversible actions (portal commit, stash dump) require either a declared duty covering them or an explicit human command.

---

## 9. Resource & latency budgets (consumer machine only: Win11 / 4080 Laptop 12 GB / 64 GB)

> H200 excluded everywhere. All numbers are `engineering-estimate` until profiled on the actual deployment box (M0 gate per [03] §5.4); sources cited.

| # | Component | Budget | Rate | Basis |
|---|---|---|---|---|
| B1 | Memory snapshot (adapter IPC push) | ≤ 1 ms p95 read; ≤ 0.5 ms/message | 30 Hz | [02] §5: ~0.05–1 ms per read, poll 60–120 Hz |
| B2 | CV capture (mss, 1080p + ROIs) | ≤ 5 ms p95 | 10 Hz (dirty-gated) | [02] §2.2: ~1–5 ms full frame `est`, measure at M0 |
| B3 | CV ROI probes (templates/segmentation) | ≤ 2 ms/batch | 10 Hz | [03] E2 |
| B4 | OCR (chat/label, dirty-gated) | ≤ 20 ms/crop, ≤ 3 crops/tick | event | [03] E4 (published crop benchmarks) |
| B5 | Optional YOLO tiny (off by default) | ≤ 5 ms p95 | 10 Hz | [03] E3 (published 4080-Laptop-class benchmark) |
| B6 | BT tick + utility scoring | ≤ 2 ms | 30 Hz | [03] E5 |
| B7 | DutyPlanner run | ≤ 20 ms | 10 Hz / event | [03] E6 |
| B8 | Actuation (SendInput) | ≤ 1 ms | per action | [03] E7 |
| B9 | **End-to-end capture→act (memory path)** | **≤ 10 ms p95** | 30 Hz | B1+B3+B6+B8 sum + margin; 33 ms period ⇒ 70% headroom |
| B10 | End-to-end (CV-degraded path) | ≤ 25 ms p95 | 30 Hz | B2+B3+B4(≤1)+B6+B8; still within one tick |
| B11 | Planner (event) | 1–5 s typical, p95 ≤ 25 s; never blocks B6/B7 | event | [03] E8 (verified measurements) |
| B12 | VRAM | **≤ 11 GB**: 2× PoE1 instance 3–5 GB each (low-mid 1080p) + YOLO ≤ 1 GB + LLM 0 (load-on-demand ≤ 5 GB, evicted first in combat) | steady | [03] §5.3 basis; **two-instance cost is the honest delta vs single-instance proposals** |
| B13 | RAM | ≤ 2 GB (core + adapter + frame ring); ExileCore overlay ~0.5 GB | steady | `est` |
| B14 | CPU | ≤ 10% of one core steady; ≤ 2 cores spikes (OCR) | steady | memory-primary is strictly lighter than CV-primary (`est`; [03] §5.3 CV baseline) |
| B15 | Disk logging | frame every 10th tick ≈ 0.8 GB/h + JSON traces | steady | [03] §5.3 |

**Budget note (honest):** the two-client-instance topology (mandatory for a second *playable* character) makes VRAM the tight resource; mitigation ladder = 1080p low-mid → disable YOLO → LLM never resident. If the deployment box proves tighter than assumed (hardware is a stated assumption, verified-finding (8)), the ladder is the response — and CV-only degraded mode costs *less* (no adapter, no overlay), so the fallback also *relieves* VRAM.

---

## 10. Testing, validation & failure recovery

### 10.1 Test oracle — why LocalExile (the "oracle" in ORACLE)

LocalExile is a from-scratch **local server for the real 3.29.3c/d client** on 127.0.0.1: real client UI, real rendering, real input pipeline, offline, deterministic, **parties + multi-character in "Works"** [04] §1.8 (`verified-fact`; spawn determinism `hypothesis` → measured at M0). It closes the sim-fidelity gap of any pure simulator for *exactly* the risks that matter here (perception against real pixels, input against a real client, latency under real load). Two pinned **version pairs** run in parallel:

- **VP-LOCAL:** LocalExile + client 3.29.3c/d + ExileCore build for 3.29.3c/d (exApiTools has 13 release tags; a 3.29.x tag is expected but **`unresolved` — verified at M0**; if absent, LocalExile L2 runs the decision stack on CV-only snapshots + memory *injection* from the test harness, which the abstract contract explicitly supports — tests of the *decision* layer need no memory backend at all).
- **VP-LIVE:** real client 3.30.0x + v330.11 (L3 only, metrics-only, authorized).

**Version-gap honesty:** memory fields verified on 3.29.3c/d are *not* proof for 3.30.0x — that is exactly what the G0/G1 gates at every live startup cover, and why the live cross-check invariant runs in production.

### 10.2 Test pyramid

| Layer | What | Oracle | Determinism |
|---|---|---|---|
| L0 | Decision logic (BT, scorer, gates, arbitration) against **synthetic `WorldSnapshot`** — the abstract contract means the *entire control layer* is testable with zero game dependency | assertions + property-based (Hypothesis: "for any WorldSnapshot, the chosen action is legal and never leaves a solvable map stuck") | fully seeded |
| L1 | **Frame replay:** recorded `(frame, memory_snapshot, cv_labels, action, outcome)` tuples replayed deterministically through perception + decision | recorded from VP-LOCAL | seeded/replay |
| L2 | Drive real client vs LocalExile; assert `WorldSnapshot`, G-gate outcomes, **two-character rehearsal with a human** | VP-LOCAL | pinned env |
| L3 | Live soak (3.30.0x, authorized): **metrics only** — never pass/fail on one flaky live run | VP-LIVE | non-det → metrics |

**Frame replay** = the recorder (frame ring + snapshot stream + action log at 30 Hz, versioned manifest: bot build, client patch, core version, adapter schema, seed) + deterministic re-execution. A perception regression (patch shifts a UI element) shows up as a label diff on a fixed frame at L1 with zero network; a decision regression as an action diff on a fixed snapshot at L0/L1.

**Live invariant (production test):** the G2 memory-vs-pixels cross-check runs *always* on live runs — every production hour is also a test hour. Divergence rate, demotion count, and incident packs are L3's primary metrics. This is what makes ORACLE "reliability-first" operational rather than aspirational: the system *continuously measures its own perception against an independent channel*.

**A/B protocol** ([04] §2.6): any claim that variant X beats Y (e.g., LLM planner vs deterministic, or ORACLE vs a CV-only run of the same decision code) is made on identical seed/scenario with a full run manifest and compared on clear-rate, deaths, stuck-time, p95 capture→act, recovery-ladder invocations. "LLM only where justified" is *testable*, not a slogan.

### 10.3 Five failure classes — detection (independent signal) + recovery ladder (idempotent, escalating)

| Class | Detection (independent of the thing watched) | Ladder |
|---|---|---|
| **Stuck** | `position_grid` unchanged for N s **and** no XP/loot progress (memory gives *exact* position — a stronger signal than any frame-hash) | 1) relocalize (exact position + area name from memory) 2) re-path to nearest waypoint 3) move to known safe spot 4) waypoint/hideout recall 5) full relogin. Level invocations = metrics. |
| **Client freeze** | Screen-hash stall + no `WorldSnapshot` change + stall persists through an input probe that *should* change pixels (distinguishes legit idle) | 1) refocus window 2) toggle window size 3) restart client from known state (VP-LOCAL: deterministic relaunch; live: back out to character-select) 4) relogin + resume from trace. |
| **Disconnect** | Character window lost / character-select detected / (VP-LOCAL) local connection drop | VP-LOCAL: relaunch local server (free, instant). Live: relogin → **relocalize + resume goal from the trace, never from in-memory state**; portal/area state assumed reset until re-verified (server persists state ~8–15 min [01] b.7 — do not assume the old area is valid). |
| **Death** | Memory `dead` flag (exact, instant) or death-screen CV | 1) town/hideout recall 2) verify gear/level intact (memory) 3) resume goal. **Death is free and instant in LocalExile → death-recovery is tested exhaustively at L2**, where it costs nothing. |
| **Lag spike** | capture→act latency or frame-time beyond budget (network 30→200+ ms spikes [03] F4) | 1) decimate non-critical actions 2) disable non-critical features 3) sustained → fail-safe to safe state (stop, flask-ready, hideout). **Never act on a snapshot older than the 100 ms staleness budget.** |

**Channel-specific failures (memory's own classes, mapped onto the same machinery):**
- **Silent offset rot (plausible garbage):** G2 divergence → per-field demotion → channel-degraded → CV-only + incident pack (§3.5, §7). This is the failure CV-only designs cannot have, and the one ORACLE is built to catch.
- **Backend crash (adapter/ExileCore dies):** IPC drop → safe state ≤ 200 ms; watchdog restarts the overlay; if it can't, session continues CV-only.
- **Input ignored (focus/UI/foreground):** G3 predicate failures ×2 → input-suspect ladder (§7).
- **Version mismatch (patch landed overnight):** G0 refuses memory at startup → CV-only or halt (explicit, loud, logged).

**Watchdog:** out-of-process (Process C), trusts only heartbeats, deadman switch — the guard against the core hanging, which the core cannot detect about itself ([04] §2.5, `established`).

---

## 11. Milestones (each with an exit gate; nothing is "done" on declaration)

- **M0 — Foundations & verification (wk 1–2).** Pin VP-LOCAL (LocalExile + 3.29.3c/d); verify a 3.29.x ExileCore release exists (or commit to harness-injected snapshots for VP-LOCAL); vendor v330.11 (checksums, `VENDORING.md`); run L3 behavioral audit; **field audit** of every `WorldSnapshot` field in both builds (flask charges, buff remaining-seconds precision, cursor grid, map geometry, flask-slot↔key mapping — [02] §7 Q2); measure mss latency on the real box; measure LocalExile spawn determinism; calibrate screen↔grid projection on both clients. **Exit:** G0–G3 implemented and *passing* on VP-LOCAL and VP-LIVE (startup-only); all `unresolved` field-audit items resolved.
- **M1 — Perception + actuation (wk 2–4).** Both backends, CrossChecker, Actuator with G3, observability, recorder. No gameplay logic beyond scripted waypoints in a town. **Exit:** 4 h VP-LOCAL soak, zero unexplained actions; divergence noise floor characterized (baseline for §3.5 thresholds); B1–B10 measured on the real box.
- **M2 — Decision core + human contract (wk 4–6).** BT (Safety/Follow/Defend/Idle + utility), non-interference, target & resource arbitration, full takeover path, chat commands, side UI. **Two-character offline rehearsal with a human on LocalExile.** **Exit:** takeover < 33 ms p95; 20 h rehearsal, zero input conflicts, zero unauthorized actions; five failure classes exercised via scripted scenarios at L2 (including 50 scripted deaths — free in LocalExile).
- **M3 — Duties, combat, recovery at scale (wk 6–8).** DutyPlanner, kiting/flask/priority combat duty, full recovery ladders, watchdog. **Exit:** A/B vs "dumb follow" baseline shows measured improvement (clear-rate, deaths, stuck-time) at VP-LOCAL; 10 h authorized VP-LIVE soak, metrics-only, cross-check divergence rate within M1 baseline.
- **M4 — LLM event-planner slot (wk 8+, gated).** Evidence gate: documented rule-failure class + A/B win within budget, or **close with the deterministic planner** (a valid outcome). **Exit:** gate decision recorded with the A/B evidence, or explicit closure.

---

## 12. Risks (honest, ranked)

1. **ToS/account termination (highest; business risk).** Memory + synthetic input is squarely in clause 7 without written approval; memory is the *more* exposed half. PoE1 enforcement is ToS + behavioral + manual review with no published kernel AC [01] (c); a CV-only bot's author was still banned in 2014 [04] §1.4. Mitigations: authorization as a hard precondition (§5), CV-only mode available by config, read-only audited posture, instance isolation, full logging. **This risk is not eliminable by engineering; it is gated by authorization.**
2. **Supply chain: compiled ExileCore, no clean net10 source.** Bounded by §6 (checksum pin, import inventory, runtime handle-rights assert, small auditable adapter, two independent fallbacks). Residual: a malicious or broken vendor drop is caught *at startup* (checksum + gates) but not in the repo between drops — the mitigation is process (drops are reviewed PRs), not fully technical.
3. **Silent offset rot.** Plausible-garbage reads are memory's signature failure; caught by G1/G2/G3 and the per-field confidence tiers; worst case degrades to CV-only, which is documented and bounded.
4. **Version gap (LocalExile 3.29.3c/d vs live 3.30.0x).** Offline-validated perception is not proof for live; covered by G0/G1 at every live startup + the continuous live cross-check; some Live-3.30-only UI changes only surface in L3.
5. **VRAM contention (two instances, 12 GB).** Tight in dense combat (game spikes: shader compiles, dynamic resolution [03] F2); ladder: 1080p low-mid → YOLO off → LLM never resident; CV-only mode relieves.
6. **LLM tails/parsing** (if M4 ever opens): seconds-scale p95 ≈ 24 s; async, schema-validated, staleness-checked, load-on-demand; never hot.
7. **Deployment hardware is a stated assumption** — all budgets re-derived if the real box differs.
8. **Human-activity detection via input hook** — ToS posture of a read-only LL hook is `unresolved` ([03] §8 Q1); fallback is game-side inference with a slightly higher takeover latency (measured, not assumed).
9. **LocalExile partial coverage** (Maps/Atlas/Delve/crafting partly implemented [04] §1.8) and **unmeasured spawn determinism** — those scenarios fall to L3 or to harness-injected snapshots; M0 measures determinism before any golden-fixture reliance.

---

## 13. Trade-offs vs pure CV (explicit, both directions)

**Where memory wins (and why ORACLE is reliability-first):**
- *Exactness:* exact vitals/charges/cooldowns vs segmented-fill and sweep estimates — flask-timing and cooldown management are ~5× more precise; `UNKNOWN` self-life never happens.
- *Off-screen awareness:* entity list includes off-screen entities; CV is structurally blind.
- *Exact click-to-move:* `cursor.grid` + measured projection → pathfinding to a precise grid point with G3 verification; CV degrades to centroid-aimed clicks.
- *Robustness to visuals:* no lighting/reskin/template fragility — the per-pixel maintenance that [02] §2.5 rates **high** for CV is **low-to-moderate and community-borne** for memory ([02] §5).
- *Latency:* sub-ms vs ~5–20 ms (CV) — 70% headroom at 30 Hz.
- *Recovery signal quality:* exact position for relocalization; exact death flag; exact area name.

**Where memory loses (stated, not footnoted):**
- *ToS surface:* higher exposure than pixels; authorization dependency is heavier; a CV-only design's compliance story is simpler on the letter of the macro rules ("reading the screen are not allowed" — but pixels+input is the least-automation-possible posture, and if authorization covers *only* that, ORACLE's answer is "run CV-only," at a documented reliability cost).
- *Silent-failure mode:* stale offsets can produce plausible garbage (worst-case failure is quiet); CV misreads usually look implausible. Mitigated, not eliminated (§7).
- *Supply chain:* a compiled, unauditable-in-source binary enters the trust boundary; CV-only trusts only our code + OpenCV/mss (source-visible).
- *Version coupling:* the perception layer is pinned to a client patch; there is an hours-to-days dead zone after every patch (CV has no such zone — its "patch pain" is gradual and visual).
- *Version gap:* offline oracle runs one patch behind live (3.29.3c/d vs 3.30.0x) — a structural test-coverage gap CV-only designs don't have *from the oracle side*, though CV-only pays it from the *maintenance* side instead.
- *Resource:* two instances + overlay vs two instances + capture (overlay is small; VRAM delta is minor; CPU delta favors memory).

**Net judgment:** for the *stated goal — a reliable companion that must not die, not desync, and not act on a misread while a human is next to it* — the exact-state + off-screen + verified-input properties of memory are worth the ToS/supply-chain/version costs, **provided** (a) authorization is secured, and (b) the CV fallback is first-class (it is, by construction — one contract, two backends). If the authorization decision excludes memory, the same architecture is the answer at reduced tiers; if the ExileCore ecosystem dies, the same architecture survives via L4/L5. That survivability across *both* risk axes is the proposal's core claim.

---

## 14. Open questions (each with a resolution path and owner-milestone)

1. Does a 3.29.3c/d-compatible ExileCore release exist in exApiTools' tag list for VP-LOCAL? (verify at **M0**; fallback: harness-injected snapshots for VP-LOCAL decision tests — the contract supports it.)
2. Field-audit completeness: do flask charges, per-buff remaining-seconds, `WorldMousePositionNum`, and area geometry all exist and populate in **v330.11** and the 3.29.x build? (**M0**; [02] §7 Q2.)
3. Is LocalExile's spawn/loot deterministic enough for golden fixtures, or do we need input-replay + state-hash checkpoints? (**M0** measurement; [04] §2.1.)
4. Does a read-only low-level input hook fit the ToS posture, and does it deliver < 33 ms p95 takeover under Windows scheduling jitter? (**M2**; [03] §8 Q8.)
5. Are PoE1 UI anchors stable at the pinned 1920×1080 deployment contract across 3.29.3c/d → 3.30.0x? (**M0** measurement on both builds; [03] §8 Q3.)
6. ExileCore behavioral audit findings (actual imports, handle rights, any network surface)? (**M0**; L3 of §6.)
7. Two-client-instance sustained FPS/VRAM on the real deployment box in dense combat? (**M0** measurement; gates B12.)
8. GGG authorization scope: memory + input on our instances, which accounts, dev/test vs production? (Product/legal decision, **pre-M3**; [02] §7 Q5.)
9. PoE1 "no map pings" confirmation (coordination channel design assumes it) — re-verify before M2 comms lock-in ([03] F7).
10. Offset-derivation feasibility for the L4 minimal reader (if ever triggered) — how much labor per patch? (Defer; spec'd in §6 L4; measure only on trigger.)

---

## 15. Interfaces & data contracts (summary register)

1. `StateSource` interface (§3.1) — `snapshot()`, `health()`, `capability()`, `calibrate()`.
2. `WorldSnapshot` v1 (§3.2) — versioned, schema-pinned; per-field confidence tiers maintained by CrossChecker.
3. Adapter IPC — localhost named pipe, JSON, schema-versioned both ends; 30 Hz snapshot push; version mismatch → refuse.
4. `ActionCommand` — `{kind: move_grid|cast_key|flask_key|ui_key, target, required_tier, ttl_ms, verify_predicate}`; Actuator verifies per G3.
5. `PlanFragment` — ordered waypoints + role tags + declared duty id (EventPlanner → DutyPlanner → BT).
6. `PlanningContext / PlanFragment` LLM contract — schema-validated out, staleness-checked, async, separate process (M4 only).
7. Heartbeat/watchdog contract — heartbeat every 1 s; 3 missed → deadman switch.
8. Event bus — zone change, death, duty complete, plan invalidated, human command, divergence/demotion, input-suspect (all logged with run manifest).
9. Run manifest — bot build, client patch, core version+sha256, adapter schema, seed, capture resolution, gate results, L3 audit result.
10. Chat command set (in-band) + side-UI contract (§8.7).

---

*Cross-references: [01] `docs/research/01-poe1-mechanics.md` · [02] `docs/research/02-perception-state.md` · [03] `docs/research/03-architecture-decision-perf.md` · [04] `docs/research/04-priorart-testing-cooperation.md`. Verified findings (1)–(8) per task context, all independently confirmed vs primary sources 2026-12-03.*
