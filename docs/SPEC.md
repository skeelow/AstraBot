# AstraBot — Engineering Specification (Rev 1)

Autonomous companion bot for Path of Exile 1. Development and testing happen in an
offline, seeded simulator that reproduces PoE1-relevant mechanics at pixel level;
the same pipelines run against the real windowed client later.

The bot is an independently controlled **second playable character** — not a minion,
pet, or NPC. It sees the screen like a player does and acts through synthetic
mouse/keyboard input.

Fact convention: **[F]** = established fact (client/community-verified). **[H]** =
hypothesis requiring experimental validation in P0/P1. No capability claimed
here without a tool behind it.

---

## 1. Technical Feasibility Assessment

**Verdict: feasible for the MVP scope on the stated hardware, with five
assumptions requiring validation (A1–A5, §1.3).**

The bot must: perceive visually, follow the human character, navigate rooms and
obstacles, classify enemies/allies/hazards, choose abilities, manage health/resources/
cooldowns, and recover unattended.

Every one of these is achievable with deterministic algorithms, classical CV, and
small CNNs on a laptop RTX 4080. The requirement that the runtime not depend on
continuous LLM inference is satisfied: the LLM appears only as a **slow, cached
planning layer** (§4.6).

### 1.1 Established facts driving the design (PoE1)

- [F] PoE1 is an isometric 2.5D ARPG; movement is **click-to-move** with
  client-side pathfinding.
- [F] The client supports windowed mode; capture at 1080p is viable.
- [F] Rendering defaults to 60 FPS (120-capable). Input is polled per frame.
- [F] Areas are pre-generated: ~19 layout variants, each 2–4 rooms joined by
  connectors. Terrain obstacles = decor props inside rooms.
- [F] Base flask cooldown is 8 s (reduced flask cooldowns are a known modifier).
- [F] Hotkeys: skills 1–4, flasks Q/W/E/R. Four flask slots.
- [F] Death sends the character to town via town portal.
- [F] A disconnect returns the character to character selection; items stay on
  the character (PoE1 behavior).
- [F] A minimap with fog-of-war exists; explored area persists.
- [F] Lighting setting: Low / Medium / High — affects sprite brightness.
- [F] PoE1 has **no public structured game-state API**; the screen is the only
  state channel (GGG trading API + community poe.ninja are data-side only).
- [F] Prior art exists: community CV bots (Awakener, Armilla) prove the
  screen-as-API pattern works in this exact game.

### 1.2 Hypotheses to validate experimentally (do not design around these)

- [H] Minimap↔world scale mapping (minimap px ↔ in-world isometric units) must be
  calibrated by experiment, not assumed.
- [H] Detection reliability of HP/ES globe, flask bar, skill bar, buff icons at the
  chosen capture resolution (anchors TBD; community templates diverge across
  patches).
- [H] Orb detection by red/blue color signature is reliable at ≥0.9 precision on
  simulator fixtures (must be measured, not assumed).
- [H] Synthetic mouse input round-trip latency in the real client.
- [H] Buff/debuff icon positions above the character head in PoE1 (vs PoE2
  convention) — settle by fixture experiment.

### 1.3 Assumptions requiring research or experimental validation

- **A1 (validated in P0)**: real PoE1 client runs windowed with stable 60 FPS
  capture on this machine.
- **A2 (validated in P1)**: CV detection thresholds above generalize from
  simulator fixtures to the real client.
- **A3 (validated in P0)**: the simulator reproduces PoE1 mechanics (movement
  speed, flask cooldowns, monster AI, orb drops) closely enough for transfer.
- **A4 (validated in P2)**: click-to-move synthetic input is accepted with
  latency low enough for a 30 Hz action loop.
- **A5 (validated in P4)**: recovery behaviors (town portal, re-entry) are
  executable from CV state alone without human input.

### 1.4 Challenges to the requirements

- "Navigating complex environments": in PoE1 this is **2.5D isometric tile
  navigation** — rooms, connectors, decor props, dynamic mob packs. No 3D
  navmesh; a 2D occupancy grid + A* is sufficient. Do not over-engineer.
- "Visual perception": the screen is the only interface, so CV must be
  **ROI-scoped** (crop regions: minimap, character head, HUD bars) to stay
  within latency budget, not full-frame CNN inference.
- "Identifying enemies, allies, hazards": mob type (Normal/Fortune/Champion) is
  readable from the health-bar color in PoE1 — cheap and reliable; hazards =
  floor effects + terrain occlusion, read from ROI crops.
- The LLM is the **slowest** layer (plan cache), not the combat brain.

---

## 2. Existing Technologies and Libraries Worth Investigating

| Purpose | Library | Status |
|---|---|---|
| Screen capture | `mss` (DXGI, ~5–10 ms @1080p) | [F] |
| Synthetic input | `PyAutoGUI` (mouse/keyboard) | [F] |
| Classical CV | `OpenCV` (template matching, contours, color segmentation) | [F] |
| Small CNN detection | `ultralytics YOLO11-n/s`, fp16 | [F] |
| Inference runtime | `ONNX Runtime` (GPU: CUDA EP) | [F] |
| Pathfinding | `pathfinding` (pure-Python A*/D*/GreedyBest), `networkx.astar` | [F] |
| Behavior trees | `py_trees` | [F] |
| State machines | `transitions` | [F] |
| Simulator | `pygame-ce` (rendering, seeded RNG) | [F] |
| Math | `numpy`, `scipy`, `numba` (hot loops) | [F] |
| Tests | `pytest` (seeded runs, golden fixtures) | [F] |
| PoE static data | poe.ninja API, PoEDB dumps (mods/monsters) | [F] (endpoints to verify) |
| OCR (chat/log) | `pytesseract` — PoE1 bitmap chat font makes OCR a [H] | [H] |

Prior art to read before coding: **Awakener**, **Armilla** (CV PoE bots, GitHub) —
steal their ROI-anchoring tricks, skip their coupling problems.

---

## 3. System Architecture and Justification

Five layers, top = slowest, bottom = fastest:

```
[L4] LLM Planner      (seconds–minutes; cached plans only)
[L3] Task Layer       (route graph: waypoint → map → stash loops)
[L2] Decision Layer   (60 Hz: combat FSM, flask policy, follow, recovery)
[L1] Perception Layer (30 Hz: CV services → WorldState snapshot)
[L0] Actuation Layer  (synthetic input + frame/capture timing)
```

Justification:

- **Deterministic core, LLM leaves.** Real-time combat can't wait on an LLM
  (hundreds of ms per inference on the hot path is disqualifying); the LLM only
  emits cached route plans between actions. Everything on the hot path is
  FSM/A*/templates — measurable, testable, cheap.
- **WorldState snapshot object** between layers L1/L2: the single source of
  truth, immutable per tick, built by perception, consumed by decision. No
  module reaches into another module's internals.
- **Sim-first**: the simulator implements the same five layers' interfaces, so
  the exact code under test runs against pygame fixtures and later the real
  client with only adapters swapped.
- 60 Hz decision / 30 Hz perception split matches the 60 FPS client; capture
  every other frame, decide every frame.

---

## 4. Perception and Decision Pipelines

### 4.1 Perception (L1), 30 Hz, ROI-scoped

Per-tick services, in priority order (all on simulator fixtures first):

1. **Minimap reader** — fog ratio (explored %), player dot, room rectangles.
   Calibrated against the simulator's known layout (ground truth available).
2. **Player locator** — head/center template; screen position + velocity.
3. **Mob detector** — YOLO11-n on a downscaled center crop, plus color-signature
   fallback; returns mob boxes + HP-bar classification [H].
4. **Orb/hazard reader** — red/blue globe color signature; floor-effect tiles.
5. **HUD reader** — skill slots (cooldown arcs), flask bar, HP/ES globe fill.
6. **Buff bar** — active buff/debuff icon set, TTL timers (calibrated per [H]).

Cost budget per tick: minimap ≤8 ms, YOLO crop ≤6 ms, HUD crops ≤3 ms, rest ≤2 ms
→ **p95 ≤ 20 ms**, headroom to 30 Hz. All template matches emit a score; the
per-frame service gate is a config dict, no magic constants in code.

### 4.2 Decision (L2), 60 Hz

- **Follow mode**: hold target distance (melee range), re-path around blocking
  props via local A* on the occupancy grid.
- **Combat FSM**: `idle → engage(target) → rotate(abilities by cooldown+cost)
  → flinch/kite → disengage`. Skill rotation = deterministic table: per-gem
  cooldown model + mana model, no RNG.
- **Flask policy**: thresholds (HP %, on-get-hit, on-kill) fire the cheapest
  available flask; cooldown table is data, mirrored from item stats.
- **Recovery FSM** (§7) wraps all modes.

### 4.3 Navigation

- **Occupancy grid**: built from minimap fog (rooms) + local scan (props),
  resolution ~2 in-world units/cell. Rebuilt on room entry, patched live.
- **A\*** on `pathfinding` lib, local re-plan ≤5 ms; goal = portal / far corner /
  mob pack per explorer BT.
- **Area explorer**: coverage-driven — visit every room, clear the pack, find
  the exit portal. Acceptance metric: room coverage % per run.

### 4.4 Slow planning (L4)

LLM (local, on-request only) receives a compressed world digest (rooms
cleared, loot flags, death count) and emits a **waypoint plan** (list of
waypoint→area transitions). Execution is deterministic plan-cache playback;
the LLM never blocks the hot path. [H] plan quality validated by sim runs.

### 4.5 Actuation (L0)

- `mss` capture → numpy view; frame timing verified (capture p95 < 10 ms).
- Click-to-move: world→screen transform (calibrated, A2) → `PyAutoGUI` click;
  verification by player-position delta in the next tick.
- Keys: 1–4 skills, Q/W/E/R flasks, tab-target next; all input is queued, never
  spammed (detection-safe pacing).

---

## 5. Module Interfaces and Data Structures

Shared kernel: `astra/core/` pure dataclasses, zero deps.

```python
# astra/core/types.py (canonical)
@dataclass(frozen=True) class Tick:      # global frame clock
    frame: int; t_ms: float

@dataclass(frozen=True) class Mob:      # normalized screen space 0..1
    box: tuple[float,float,float,float]; hp: float; es: float
    kind: str                          # normal|fortune|champion|unique
    aggro: bool

@dataclass(frozen=True) class Player:
    sx: int; sy: int                   # screen px
    hp: float; es: float; mana: float
    pos: tuple[int,int]                # world coords (sim: ground truth;
                                      # real: minimap-calibrated)
    speed: float
    buffs: tuple[tuple[str,float],...] # (icon_id, ttl_sec)

@dataclass(frozen=True) class Hud:
    skills: tuple[float,...]           # 4 cooldown fractions 0..1
    flasks: tuple[float,...]           # 4 charges + cooldown fractions
    buff_bar: tuple[str,...]           # active icon ids

@dataclass(frozen=True) class WorldState:
    tick: Tick; player: Player; mobs: tuple[Mob,...]
    grid: OccupancyGrid; hud: Hud
    minimap: MinimapRead             # fog_ratio, rooms, exit_px
    latency: dict                    # per-service ms, for watchdog
    integrity: float                 # capture freshness score
```

Interfaces (each layer consumes the layer below only):

- `perception.read(tick) -> WorldState` — services as callables in a registry,
  cost-ranked; one service failing degrades, never crashes.
- `decision.act(ws) -> Action` — `Action` = one of `Move(pt) / Cast(slot)
  / Flask(slot) / Interact(pt) / Noop`.
- `actuate.perform(action) -> bool` — verified; `verify(action) -> ObservedDelta`.
- `sim.step(action) -> Frame` — the simulator's frame renderer returns the same
  `WorldState` it renders (ground truth for tests).
- `planner.plan(digest) -> WaypointPlan` — cached; consumed by task layer.

Config: single `astra.toml` (TOML) — all thresholds, ROI rects, cooldown
tables, seed lists. No magic numbers in modules.

---

## 6. Latency and Resource Budgets

| Stage | Budget p95 | Hardware check |
|---|---|---|
| Capture (mss) | < 10 ms | 1080p, GPU copy path |
| CV services (all) | < 20 ms | 4080 12 GB, YOLO11n fp16 ~0.4 GB VRAM |
| Decision (FSM+BT+A*) | < 4 ms | pure CPU, numpy hot loops |
| Actuate + verify next tick | < 34 ms | synthetic input queue |
| **Full loop p95** | **< 50 ms** | 60 Hz decision, 30 Hz perception |
| LLM plan (cached, off-path) | < 5 s | never on hot path |

VRAM: simulator ≤2 GB + CV stack ≤1.5 GB + YOLO ~0.5 GB → **headroom ≥7 GB** on
12 GB. System RAM 64 GB: fixtures + seeded runs ≤8 GB. Power: laptop GPU, budget
continuous ≤120 W package.

Watchdog threshold: loop p95 > 70 ms over a 120-frame window → degrade mode
(drop YOLO service, keep template services).

---

## 7. Failure Detection and Recovery Strategies

Detectors (deterministic, from WorldState alone):

- **Stuck**: player velocity < 2 px/s for 2 s while a goal is active.
- **Client freeze**: zero pixel change in a UI ROI hash for 1 s (watchdog).
- **Disconnect**: return to character-select screen detected by template.
- **Death**: town portal screen template + HP globe 0.
- **Lag spike**: capture integrity < 0.5 (frame age > 1.5 frames).

Recovery actions (FSM `astra/recovery.py`, transitions lib):

1. Stuck → click-to-move re-probe toward goal (2 attempts), then strafe jiggle.
2. Freeze → kill/restart client, re-enter character (queued, non-blocking).
3. Disconnect → re-enter character, re-enter instance at waypoint.
4. Death → town portal, re-enter via area's waypoint, resume.
5. Degrade mode → drop heavy CV, run template-only until watchdog clears.

Every recovery path is **seeded-sim-testable**: inject the fault, assert the
exit state. Median recovery < 5 s, watchdog trigger < 2/run (§8 metrics).

---

## 8. Testing and Simulation Methodology

- **Simulator = test oracle**: pygame-ce world, seeded RNG; the same
  `WorldState` the renderer draws is the ground truth for assertions.
- **Golden fixtures**: 500 labeled simulator frames (minimap, orbs, globe,
  buff bar, mob packs) → CV regression; template score ≥0.85, mAP gate on YOLO
  crop.
- **Seeded batch runs**: N=20 seeds per algorithm; report median and p95,
  identical seed → identical state hash (determinism check).
- **A/B harness**: swap one module (flask policy, explorer, rotation),
  same seeds, paired comparison, JSON report artifact.
- **Metrics suite**: room coverage %, clears/hour, deaths per 100 clears,
  flask efficiency (healed HP per flask), time-to-recovery, loop p95.
- **CI**: pytest, full suite < 5 min on the 4080, deterministic, report JSON.

---

## 9. Phased Implementation Roadmap

- **P0** Simulator core + capture harness (WP-I1, WP-B1).
- **P1** Perception services on fixtures (WP-I2, WP-B2 begins CV prep).
- **P2** Navigation + explorer (WP-I3).
- **P3** Combat loop + flask policy (WP-I4 survival, WP-B2 combat).
- **P4** Recovery FSM + hardening + metrics harness (WP-B3, WP-B4 optional).
- **P5** Sim-to-real: windowed client, ROI calibration (A1–A5), end-to-end on
  a fixed-layout farm loop; the LLM planner enters as cached waypoint playback.

Gates: each phase ships with its acceptance suite green; P5 unblocks on A1–A2
validation.

---

## 10. Independent Work Packages — Inkling 26B / Bonsai 27B

Split by interface (`astra/core/types.py`), not by file tree, so neither blocks
the other. Shared kernel is owned by **Lead** (this spec's §5) and frozen at
Rev 1.

### Inkling 26B (world + perception + nav)

- **WP-I1 Simulator core v0** — seeded area generator (rooms+connectors, 19
  variants), mobs (Normal/Fortune/Champion), orbs, player movement, `step()` +
  headless render. *Acceptance:* 20 seeds replay identical state hash;
  generator produces ≥95% coverage-capable layouts.
- **WP-I2 Perception service pack** — OpenCV ROI services per §4.1
  (minimap, player, mobs, HUD, buff bar), config-driven. *Acceptance:* on the
  500-frame golden set: template ≥0.85, YOLO crop mAP ≥0.6; service pack runs
  ≤20 ms p95 on the 4080.
- **WP-I3 Navigation** — occupancy grid from minimap+scan, A* local re-plan,
  explorer BT. *Acceptance:* 20-seed median room coverage ≥95%, median clear
  ≤90 s sim-time, stuck events <3/run.
- **WP-I4 Survival** — flask manager (cooldown/charge/threshold table), buff
  TTL tracking, recovery FSM per §7. *Acceptance:* recovery median <5 s,
  watchdog <2/run, flask policy fires within budget on all seeds.

### Bonsai 27B (harness + combat + metrics)

- **WP-B1 Capture/actuation harness** — mss capture service (frame timing,
  drop counting), PyAutoGUI input wrappers, position-delta verification.
  *Acceptance:* capture p95 <10 ms @1080p; verify round-trip <30 ms in sim.
- **WP-B2 Combat policy** — target FSM, deterministic rotation (cooldown+mana
  model), kiting thresholds, mob-kind classification from HP-bar color [H].
  *Acceptance:* seeded packs cleared; DPS efficiency ≥ hand-tuned baseline,
  deaths/100 clears below baseline.
- **WP-B3 Metrics + CI harness** — seeded pytest runner, golden fixture
  loader, A/B tooling, JSON report. *Acceptance:* suite <5 min,
  deterministic, artifact report green in CI.
- **WP-B4 (optional) Slow planner** — LLM emits waypoint plan, plan-cache
  playback executor. *Acceptance:* plan latency <5 s, 0% hot-path blocking,
  route success ≥90% on seeded runs.

**Dependency edges:** WP-I1 → (I2, I3, I4); B1 → (B2, B3). B2/B3 run against
WP-I1 fixtures from day one; packages integrate only through `astra/core`
types.
