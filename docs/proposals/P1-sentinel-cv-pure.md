# P1 — SENTINEL: Pure-CV, Screen-as-API, Minimal-Risk Companion Architecture

**Proposal:** SENTINEL — pure computer vision, synthetic input only
**Status:** spec-level design proposal (no code)
**Date:** 2026-12-03
**Evidence base:** builds on and cites `docs/research/01-poe1-mechanics.md` (01), `02-perception-state.md` (02), `03-architecture-decision-perf.md` (03), `04-priorart-testing-cooperation.md` (04). No research was re-done; every load-bearing number below carries its source doc + status label (`verified-fact` / `established` / `engineering-estimate` / `hypothesis` / `assumption` / `unresolved`).

---

## 0. Thesis (what this proposal argues)

SENTINEL's position: **for a *reliable conventional* architecture operating under a hard ToS precondition, pure screen-as-API perception + synthetic input is the best risk/reliability ratio available.** Not because CV is more accurate than memory reads — it is not (02 is explicit that memory is the more reliable read channel) — but because:

1. **The failure signature is better.** Memory-read failure is *silent*: a stale offset returns plausible garbage (wrong HP, wrong entity list) with **no confidence signal**. A CV read failure is *bounded and detectable*: every template match, pixel probe, OCR, and CNN output carries a confidence score. A reliable system should prefer the channel whose failures are detectable, because the whole point of the confidence-drift watchdog (below) is to convert "silent wrong" into "explicit degraded."
2. **The dependency surface is smaller.** The maintained net10 ExileCore runtime is a **compiled DLL with no clean public source** (04 §1.2 — the public source core is a 2020 .NET 4.8 fork; the modern core is `unresolved` as a source repo). Pinning a compiled, offset-structured DLL is a supply-chain and maintenance liability. SENTINEL's entire state surface is a versioned, in-repo, diff-able registry of images and ROIs. If the ExileApi ecosystem dies tomorrow, SENTINEL is unaffected.
3. **CV-only is the ToS-cleanest posture** (argument in §12). ToS clause 7 prohibits *both* unapproved input automation and anything that "interacts with the game or game files" (01 §c); memory readers sit in the "interacts with the game" category, which GGG's Developer Docs call **strictly against the ToS** for public play. CV reads pixels and sends input — the two things a player's eyes and hands do. Nothing removes the authorization precondition (input automation itself still requires prior written approval); CV only removes the *aggravating* category.
4. **Per-patch CV maintenance is real but mechanical**, and SENTINEL structures it: versioned registry + golden-frame CI + drift watchdog + a sub-hour recalibration workflow (§5.4). The cost is a per-patch *calibration task* instead of a per-patch *offset debug hunt*, and it is visible in CI rather than discovered in the field.

**Honest headline trade-off (stated up front, detailed in §12):** SENTINEL gives up exact state (HP fill instead of HP number, coarse flask "uses", angular cooldown fraction, no off-screen awareness, no exact world-grid cursor) in exchange for confidence-bounded signals, zero process coupling, no third-party compiled dependency, and the cleanest ToS posture. For a *companion* — whose job is to cooperate with a human who can see the screen — coarse-but-honest state plus an explicit degraded mode is the correct reliability trade. For an autonomous farm bot where precision and off-screen awareness dominate, the memory-primary hybrid of 02 is the better tool. **SENTINEL wins the companion's risk profile, not the precision leaderboard.**

---

## 1. Ground rules

- **Hardware:** all budgets target the stated deployment assumption (01 §a.2, 03 §0): **Windows 11, RTX 4080 Laptop 12 GB VRAM, 64 GB RAM** — an *assumption* from the brief, not verified; every budget must be re-measured on the real box before sign-off. The H200 engineering machine contributes nothing to runtime budgets.
- **World rate:** PoE1 server tick ≈ **33 ms** (03 F1) → **30 Hz is the decision ceiling; 60 Hz is burn rate** (03 §7.1). Network latency is 30 ms normal, spikes to 200–2000 ms (03 F4) → world state is **treated as stale at every tick**; decisions must be stale-tolerant and re-verified cheaply.
- **Display contract (locked at M0):** 1920×1080 **borderless windowed**, VSync off, Windows scaling 100%, primary monitor only (02 §7.8: PyAutoGUI is primary-monitor-only; DPI interplay must be pinned), graphics low-mid. The bot **refuses to start** outside this contract.
- **Input contract (defaults, verified in 01 §a.3):** LMB=move, RMB=attack+move, Shift=attack-in-place, skills 1–6 → keys 1–6, flasks 1–5 → Q/W/E/R/T, TAB=map. **SENTINEL does not hardcode these**: keybind labels are rendered on the skill-bar icons (01 b.3) and are read by the perception layer (crop OCR / glyph template) at calibration and re-verified on session start. If observed binds ≠ expected contract, the session halts.
- **Two-character topology:** AstraBot drives **its own client instance, its own character** (a real Exile, not a minion/pet/NPC); the human plays a second character in the same session. On LocalExile this is parties/P2P (04 §1.8 "Works").
- **Client versions:** live client is **3.30.0e** (01 a); the LocalExile oracle serves **3.29.3c/d** (04 §1.8). This version gap is a first-class design input (§11, §15), not a footnote.

---

## 2. Architecture overview

```
┌────────────────────────────────────────────────────────────────────────────────┐
│ P0  CAPTURE PIPELINE (30 Hz)                                                   │
│     DXGI desktop duplication (GDI BitBlt fallback) → window-rect ROI →         │
│     registry ROIs; pauses on focus loss; per-stage latency stamped             │
├────────────────────────────────────────────────────────────────────────────────┤
│ P1  PERCEPTION SERVICE (30 Hz, event-gated sub-steps)                          │
│     Registry-driven: [pixel probes] → [template match] →                        │
│     [tiny CNN on GPU, only where templates measurably fail] →                  │
│     [crop OCR for text only, dirty-ROI gated]                                  │
│     Output: PerceptionFrame = {signals: [(id, value, confidence, ts)]}         │
│     Perspective-projection calibrator: screen↔world (per zoom level)           │
├────────────────────────────────────────────────────────────────────────────────┤
│ P2  WORLDSTATE BLACKBOARD (lock-free; single writer = P1; readers = T1/T2)     │
│     Plain struct, staleness-stamped every tick; every field has confidence     │
├────────────────────────────────────────────────────────────────────────────────┤
│ T1  REACTIVE CORE — Behavior Tree, 30 Hz, ≤ 2 ms, fully deterministic          │
│     Selector order: SAFETY → HUMAN-TAKEOVER → FOLLOW → DEFEND → DUTY → IDLE    │
│     Utility-scoring node inside DUTY (explainable weights)                     │
│     Option stacks for interruptions (death > takeover > human-UI > duty)       │
├────────────────────────────────────────────────────────────────────────────────┤
│ T2  DUTY LAYER — 10 Hz + event-driven, ≤ 20 ms                                 │
│     Route/waypoint planning over revealed minimap graph; duty scripts;         │
│     target/duty arbitration; reservation table (shared resources)              │
├────────────────────────────────────────────────────────────────────────────────┤
│ T3  PLANNER INTERFACE — event-driven, seconds-scale. Day-1 impl = deterministic│
│     planner; LLM = OPTIONAL occupant, gate + async + schema-validated (§7.3)   │
├────────────────────────────────────────────────────────────────────────────────┤
│ A0  ACTUATOR — SendInput (mouse/keyboard) + human-priority arbitration +       │
│     bounded, human-like action rate and jitter                                 │
├────────────────────────────────────────────────────────────────────────────────┤
│ W0  DRIFT WATCHDOG + DEGRADED-MODE MANAGER (confidence telemetry → flags)      │
│ S0  SUPERVISOR (separate process; dead-man switch; owns recovery ladders)      │
│ L0  RECORDER/REPLAY + CALIBRATOR/REGISTRY-CI (tooling; the test oracle)        │
│ H0  HUMAN COORDINATION LAYER (hotkey listener, chat-command OCR, side HUD)     │
└────────────────────────────────────────────────────────────────────────────────┘
```

Process topology: **one bot process** (P0–A0, T1–T3, W0, L0-recorder, H0) + **one supervisor process** (S0) + **optional separate LLM process** (load-on-demand only). Guest/host split per 04 §3.5: perception/actuation side is the only side that touches the game; all decision logic is pure and unit-testable against synthetic `WorldState` (03 §7.4).

---

## 3. Components and responsibilities

| # | Component | Responsibility | What it is explicitly NOT |
|---|-----------|----------------|---------------------------|
| C1 | Capture pipeline | 30 Hz frame acquisition (DXGI `AcquireNextFrame(16 ms)`, GDI fallback), window-rect lock, ROI extraction, focus-loss pause, per-stage latency stamps | Not an "as fast as possible" grabber; not active while the game is unfocused |
| C2 | Perception service | Turns pixels into a `PerceptionFrame`: pixel probes (HP/ES/mana orb fills, flask segmented fills, flask icon presence), template match (UI masks, death screen, cooldown-sweep state, target-box presence, keybind labels), tiny CNN (entities), crop OCR (target name, minimap area label, chat commands, tooltip text) | No full-frame models, no VLM, no process-memory read, no game-file read at runtime (see §15.8 on the disk-minimap question) |
| C3 | WorldState blackboard | Single shared struct; single writer (C2), readers (T1/T2/H0); every field = `{value, confidence, ts}`; staleness stamp per tick | Not a database; not a second source of truth (pixels are the only truth) |
| C4 | Reactive core (T1) | 30 Hz behavior tree; safety-first selector; option stacks; emits `Action`s to the actuator | Not an FSM (transition explosion, 03 §2.1); no learned policy |
| C5 | Duty layer (T2) | 10 Hz + event-driven: route over revealed minimap graph, duty scripts, target/duty utility arbitration, reservation table, declares duties to the human (side HUD + chat) | Not a per-tick replanner (03 §2.1: GOAP per-tick is too expensive; replan-on-event only) |
| C6 | Planner interface (T3) | Event-driven, seconds-scale: goal in → `PlanFragment` out. Day-1 impl is deterministic; LLM may later occupy it **only** behind the evidence gate (§7.3) | Never on the hot path; never a blocking call; never trusted unvalidated |
| C7 | Actuator | SendInput mouse/keyboard; human-priority arbitration (releases held keys within one tick); bounded action rate + bounded jitter; per-action latency stamp | No input hooks, no drivers, no LLKHF injection tricks; no more input than a human hand could plausibly send |
| C8 | Drift watchdog + degraded-mode manager | Per-signal confidence telemetry; drift detection vs calibration baseline; maps degraded signals → named degraded modes (e.g. `HP_UNRELIABLE`, `ENTITY_LOST`, `MINIMAP_LOST`) → behavior restrictions; hard-stops on safety-signal loss | Not a re-calibrator (humans re-calibrate; it only degrades and alerts) |
| C9 | Supervisor (separate process) | Heartbeat dead-man switch; enforces the five recovery ladders (§9); owns restart/relogin of the bot (and of the client + LocalExile in offline mode); trusts nothing from the bot process | Not in the same process (a hung bot cannot supervise itself, 04 §2.5) |
| C10 | Recorder / replay harness | Records `(frame_index, frames, perception labels, WorldState, actions, outcome)` versioned traces; deterministic replay through perception+decision (the L1/L2 oracle, 04 §2.3) | Not a pygame simulator (challenged in 03 §7.4) |
| C11 | Calibrator + registry CI | Interactive re-calibration tool; registry versioning; golden-frame CI over pinned client patches (§5.4) | Not a runtime component (offline tooling) |
| C12 | Human coordination layer | Global hotkeys (`RegisterHotKey` — the bot's own process, zero intrusion), chat-command OCR (bounded vocabulary), side HUD window (shared-mental-model display), game-side human-activity inference | Not a low-level input hook by default (decision D10) |

---

## 4. Perception design

### 4.1 Fixed hierarchy, four tools (decision D1)

Every signal in the registry is assigned to exactly one tool, in this order of preference:

1. **Pixel probes** — a few fixed pixels or a 1D scanline: HP-orb fill fraction (bottom-left, 01 b.1), ES layer, mana orb (bottom-right), flask segmented fill (coarse "uses", 01 b.2), flask active-icon border (gold, 01 b.2), buff icons (green border, top-left, 01 b.4). Cheapest, most robust to small shifts when anchored by a template first.
2. **Template matching** — `TM_CCOEFF_NORMED` on registry ROIs (02 §2.1): death screen, character-select, UI masks (inventory/stash/map/options), skill-bar slot states (cooldown-sweep presence/absorption), target box, minimap frame. Robust to uniform lighting shift, **not** to reskin/rotation/occlusion — which is why every entry carries a confidence and belongs to the drift watchdog.
3. **Tiny GPU CNN** — used **only where templates measurably fail on the golden set** (decision D1's gate: a feature earns the CNN only after a documented A/B on recorded frames showing templates fail it, 03 §8.7). Candidate uses: enemy entity detection in the central viewport ROI (position + rough class + life-bar presence), human-character localization (the ally), ground-item detection. Model class: YOLO-tiny-scale, ≤ 8 MB, ONNX Runtime DirectML. Evidence: published benchmark on the **exact assumed GPU** (RTX 4080 Laptop 12 GB): YOLOv8n ≈ 905 FPS @ 640 (03 E3, `verified-fact` on their workload) → we budget **≤ 5 ms p95** including pre/post to stay conservative (02 §2.4's laptop-DirectML proxy is third-party). CPU-only is ~100+ ms (03 E5) → **GPU is mandatory** for this tool; the CNN is the first component evicted under VRAM pressure.
4. **Crop OCR** — text only: target monster name (rarity from name color + text, 01 b.5), minimap area label, chat commands, tooltip text (crop-first, template-match the box first then OCR the crop — 03 §3 practitioner pattern). Evidence: crop-level OCR ~2 ms (Tesseract) to ~17 ms (PP-OCR small) per crop on a modern desktop CPU (03 E4, published) → budget ≤ 20 ms/crop, ≤ 3 crops/tick, dirty-ROI gated (hash-diff the ROI before OCR). **Never full-frame OCR** (0.36 s/page class cost, 03 E4).

**Honest limits of this hierarchy (01/02 are blunt about them):**
- HP is a **fill fraction**, not a number; ES is a layered fill on top — SENTINEL treats HP as banded (`OK / LOW / CRITICAL / ZERO`) with conservative band edges: a false `LOW` costs a flask, a missed `LOW` costs death, so edges err toward `LOW`.
- Flask charges are **segmented "uses"** — the game shows no exact count in mouse+keyboard mode (01 b.2, verified). SENTINEL knows "0 uses / partial / full", not charge counts.
- Cooldowns are an **angular sweep fraction**, not remaining seconds (01 b.3). Enough to know "ready / cooling down", not exact.
- **No off-screen awareness**: SENTINEL perceives only what is rendered (02 §5). This is a real capability loss vs memory and is carried as an explicit residual risk (§14) with behavioral mitigation (leash discipline, stop-on-unknown, never assume the area is clear).

### 4.2 Click-to-move: perspective projection (decision D4)

PoE1 is **fixed-angle perspective, not 2:1 isometric** (01 a.1 — a load-bearing correction). SENTINEL therefore:
- Calibrates a **screen↔world projection model per zoom level** (a calibrated perspective transform; the nogilnick/poeai 3D-projection design is the prior art, 04 §1.3) **inside LocalExile** using fixed campaign areas with known geometry (01 b.8: campaign areas are deterministic) — the bot walks known waypoints, observes its own screen anchor + the minimap, and regresses the transform.
- **Pins zoom** to one level at session start (zoom is a session constant; the actuator never changes it).
- Keeps the **character at its default position slightly above screen center** (01 a.1) and bounds all world-coordinate work to a **self-centered local frame** re-anchored to waypoints, so cumulative error never compounds.
- Target-clicks = project(desired world point) → screen; click error budget **≤ 1 world unit at the character's current scale** (M2 gate, measured on LocalExile; residual error is an open question, §15.5).

### 4.3 The versioned template/ROI registry (mitigation M1)

A single git-versioned registry (JSON/YAML + template images in `assets/`) is the **entire perception state surface**:

```
entry := {
  id:            "hp_orb_frame" | "flask_slot_3" | "death_screen" | ...
  purpose:       "safety" | "state" | "navigation" | "coordination"
  tool:          "pixel_probe" | "template" | "cnn" | "ocr"
  roi:           {x, y, w, h}          # per display contract (1080p borderless)
  template:      "assets/hp_orb_frame.png"  # hash-verified
  method/thresh: {matchMethod, minConfidence, bands: [...]}
  expected:      shape of output value
  criticality:   "hard" (loss ⇒ hard stop) | "soft" (loss ⇒ degraded mode)
  patchTag:      "3.29.3c" | "3.30.0e" | "any"
}
```

Rules:
- **Version gate (decision D6):** the bot records the client patch at start (from the character-select/title screen via OCR + a patch fingerprint template) and **refuses to start unless the registry tag matches**. No running on an unvalidated UI.
- Every entry is covered by **golden frames** (see §11) at every supported patch tag; CI fails on any entry whose confidence distribution shifts outside the calibrated band.
- Template images are cropped by the calibrator, never hand-drawn; each crop is diff-able and reviewable in a PR. This is the auditability argument against a compiled offset DLL (04 §1.2).

### 4.4 Confidence-drift watchdog + degraded modes (mitigation M2)

- The watchdog maintains, per entry, a rolling confidence distribution and compares it to the calibration baseline recorded in the registry.
- **Drift signal:** rolling median confidence below baseline by ≥ 15%, OR a `hard` entry returning `no-match` for N consecutive ticks (N tuned per entry, e.g. death-screen anchors N=3, flask icon N=30), OR OCR returning out-of-vocabulary text where vocabulary is expected.
- **Response is graduated, never silent:**
  - `soft` degradation → named degraded mode in the blackboard (e.g. `ENTITY_LOST`, `MINIMAP_LOST`, `FLASK_UNRELIABLE`) → T1 restricts behavior (no aggro-taking if `ENTITY_LOST`; no flask-timing decisions if `FLASK_UNRELIABLE`; follow-only if `MINIMAP_LOST`) + side-HUD banner + optional chat ping to the human.
  - `hard` degradation (any safety-signal loss: HP orb, death screen, pause/hard-stop control) → **hard stop, zero input, human alerted** (decision D7: safety signals have hard floors — missing ⇒ stop, never guess).
- Design principle: **every perception failure becomes an explicit, named, logged state** — the direct answer to the memory channel's silent-garbage failure mode (§0.1).

### 4.5 Fast re-calibration workflow (mitigation M3)

Target: **under 1 hour per client patch**, fully scripted, no engineering required:
1. Pin the new client patch; launch via LocalExile.exe if within its served range, else a throwaway live session on a test account (client-select screen is the anchor frame set — the bot needs town + one combat area + character-select only).
2. Run the **calibrator** (C11): it drives the session to each anchor pose, presents each registry entry for re-crop/re-threshold, and auto-mints the new patchTag's frame set.
3. **Golden-frame CI** runs the full registry against the new patchTag frames; output is a per-entry confidence matrix. Failures are either re-cropped (minutes) or, if the UI genuinely changed, re-specified.
4. Merge the registry PR tagged with the new patch; the version gate flips the bot to the new tag.
5. Post-patch soak (M3-class, §13) before any long run.

Honest cost accounting: this is a **real recurring tax** — GGG changes the client every league (3.30 landed 2026-11-13, 01 a). The mitigation converts an *unbounded field-failure hunt* into a *bounded, visible, CI-gated calibration task*; it does not make the tax zero. Between leagues the tax is near-zero (templates are stable within a patch, as the entire ExileApi-adjacent tooling ecosystem implicitly assumes).

---

## 5. Control layer

### 5.1 T1 — 30 Hz deterministic behavior tree (decision D3)

BT spine (not FSM — 03 §2.1: FSMs scale explosively, BTs are the industry default since Halo 2 and are peer-reviewed in robotics), single-threaded, ≤ 2 ms (03 E5), fully deterministic → snapshot-replay testable (03 §3). Selector order is the authority order:

1. **SAFETY** (always first, 03 §4.6): `hard_stop` flag set? death screen detected? unknown-UI state (a UI mask matched that the bot did not open, e.g. crash dialog, trade confirmation, character-select reappeared)? → **zero input, log, alert human**. Any unrecognized state ⇒ yield, never improvise.
2. **HUMAN-TAKEOVER**: takeover condition true (§8.1) → release held keys, cancel queued input, hold follow if still applicable.
3. **FOLLOW**: leash (15–25 m in world units), catch-up when exceeded, offset position, idle if human idle 3+ s (03 §4.2). The leash is the primary compensation for no off-screen awareness.
4. **DEFEND**: HP band → defensive actions (flasks on the coarse charge state, dodge/attack-in-place via Shift+RMB contract, 01 a.3); target = human's target if any (§8.4).
5. **DUTY**: executes the current T2 `PlanFragment`; **utility-scoring node** inside for target/duty selection (explainable weights: threat × role fit × distance — 03 §2.1/§3: utility AI is the standard "which of several viable actions" tool).
6. **IDLE**: pose, wait.

**Option stacks** (03 §2.1, Dill) carry interrupted duties (death > takeover > human-UI > duty): suspension preserves state; resumption is by explicit event, not timer (Sliding Autonomy, 03 §4).

### 5.2 T2 — 10 Hz + event-driven duty layer

- Route planning over the **revealed minimap graph** (corner minimap CV + TAB overlay when needed; fog-of-war is proximity reveal, per-instance — 01 b.9). Campaign areas are deterministic and pre-mappable (01 b.8) → known-graph A* for campaign; **map areas are per-instance RNG (01 b.8) → runtime discovery by walking + minimap reveal; no fixed-layout assumption**.
- **Reservation table** (shared resources): a chest/item/entity the human is moving toward is marked `reserved_human`; the bot's utility scorer excludes it (04 §3 gap: resource arbitration — our answer: blackboard reservations + "point by behavior" observation, not in-game pings, which PoE1 lacks — 03 F7, verify §15.7).
- Replans only on events: zone change, duty complete, target dead, plan invalidation, degraded-mode change. Never per tick (03 §2.1).
- Declares each duty to the human through the side HUD and (optionally) a chat line — the duty is announced, not discovered.

### 5.3 T3 — event-driven slow-planning interface; LLM only if justified

- **Interface exists from day one** (goal in → `PlanFragment` out), implemented first by deterministic code (03 §2.3).
- An LLM occupant is permitted **only behind the evidence gate (decision D5)**: (i) a documented recurring failure class that conventional rules have failed N times to cover, with logged instances; **and** (ii) an A/B on the LocalExile oracle showing the promoted component meets budgets (04 §2.6). No evidence, no LLM.
- If ever enabled: separate process, load-on-demand, **async** (LLM latency: 3–5 s average, p95 ≈ 24 s — 03 §2.1/E8, measured), output **schema-validated** (parsing failure is the documented #1 integration bug, Aalto thesis via 03), **stale-checked** before use (apply only while temporally valid, RRARA via 03), fully logged, and its plan fragments are **advisory to T2, never direct input** — T1 executes only its own deterministic actions.
- VRAM: optional local 7B Q4 ≈ 4–5 GB (03 E8) → in a 12 GB box the LLM **must be load-on-demand and is the first thing evicted** in dense combat.

---

## 6. Actuation

- **SendInput** synthetic mouse/keyboard (03 E7, ≤ 1 ms; PyAutoGUI's Windows path is Win32 via ctypes, 02 §2.3). Keys per the observed bind contract (§1); flask 5 on T by default (01 a.3 correction), rebinds picked up from observed keybind labels, not hardcoded.
- **Human-priority arbitration (decision D9):** human input always wins. On takeover detection (§8.1), the actuator releases all held keys and cancels queued input **within one tick (< 33 ms)** — measured, not assumed (03 §8.8: validate under Windows scheduling jitter).
- **Human-like envelope:** bounded action rate (no 20 clicks/sec bursts), small bounded jitter on click position/timing, no sub-frame input bursts. Rationale: behavior stays within what a human hand plausibly produces — a property GGG's behavioral detection (01 c: enforcement is ToS + server-side behavior analysis + manual review; no kernel AC on PoE1, `engineering-estimate`) is most likely to tolerate.
- **Input contract is identical across all three competing proposals** (every PoE1 bot must send synthetic input) — so the ToS difference between SENTINEL and memory designs is **purely on the perception side**, which is exactly the side SENTINEL cleans (§12).

---

## 7. Data contracts (interfaces)

All contracts are versioned; all perception-sourced fields carry `{value, confidence, ts}`.

1. **`PerceptionFrame`** — `{patchTag, frameIndex, signals: Signal[], projection: {zoomLevel, modelHash, valid}}`; `Signal := {entryId, value, confidence, ts}`.
2. **`WorldState`** (blackboard) —
   - `self`: `{hpBand, esBand, manaBand, death: bool, flasks: [5 × {uses: 0|partial|full, active: bool}], cooldowns: [6 × {ready|cooling}], buffs: [ids], uiMask: set<UI>, hardStop: bool}`
   - `entities`: `[{screenXY, estWorldXY, estRarity (white|blue|yellow|orange|unknown), estHpBand, kind (enemy|ally|chest|item|unknown), confidence}]` (screen-bounded; no off-screen list — stated limit)
   - `human`: `{lastObservedAction, takeoverActive, target: estEntityId|none, uiOpen: bool, typing: bool}`
   - `navigation`: `{minimap: {areaLabel, revealedGraphHash, selfPos, humanPos}, route: [waypoints], reservationTable}`
   - `degradedModes: set<NamedMode>`; `staleness: {frameTs, maxAgeOk}`
3. **`Action`** — `{type: click|key|chord|sequence, screenXY? | vkCode?, tMs, priority, originNode, confidenceBudget}`; the actuator is the only component that may emit OS input, and only `Action`s that T1 produced (T2/T3 produce plans, not actions).
4. **`PlanFragment`** — `{schemaVersion, goalId, waypoints[], duties[], ttl, preconditions[], provenance (deterministic|llm), validationStatus}`; T3 output, T2 consumes, T1 executes.
5. **`HumanCommand`** — bounded enum via chat OCR (`/go /pause /resume /follow /hold /come /stop /collect /kill <none>`) **plus** physical global hotkeys (pause/resume/follow — the reliable channel; chat is best-effort, §15.7).
6. **`Heartbeat`** — `{ts, loopPeriodMs, stageLatencies{...}, degradedModes, state}` emitted by the bot to S0; **absence of heartbeat = dead-man triggers** (the watchdog trusts nothing else, 04 §2.5).
7. **`RegistryEntry`** / **`RunManifest`** — per §4.3 and 04 §2.6: every recorded/replayed run logs `{botBuild, clientPatch, registryTag, modelVersion+hash, captureResolution, seed?, scenarioId}`.
8. **`RecoveryEvent`** — `{failureClass (stuck|freeze|disconnect|death|lag), detector, ladderLevel, action, outcome}` — every recovery-ladder step is a logged, metriced event (04 §2.5).

---

## 8. Human-coordination contract (full)

Grounded in the teaming literature per 03 §4 (mixed initiative, shared mental models, variable autonomy, fast handoff, communication calibrated to coordination value).

### 8.1 Authority & takeover
- **Roles are declared, not inferred:** human = **operator** (full authority, always); bot = **collaborator** with authority only over **declared duties**. The bot never acts on anything that was not declared (03 §4.1, Levels-of-Autonomy framing).
- **Takeover is mutually exclusive** (Flip Co-op, 03 §4): exactly one controller at a time.
- **Detection (decision D10 — pure-CV-consistent, no input hook by default):**
  1. **Global hotkeys** (`RegisterHotKey`): physical keys the bot's own process receives — `Pause` (hard stop), `Resume`, `Follow`, `Stop-duties`. Zero OS surface beyond the bot's own registration.
  2. **Game-side inference:** the bot compares observed world consequences against its own last ordered actions. Character moved to a place the bot did not click; a menu appeared the bot did not open; target changed without a bot action; flask pressed without a bot action → **human-active** inferred, bot yields.
  3. Chat command `/pause` (OCR).
  - **Honest trade-off:** a low-level read-only input hook (03 §4.5 option (a)) would be more reliable but adds OS surface; SENTINEL takes the minimal-risk posture and accepts a worst-case takeover-detection latency of ~2 game ticks (≈ 66 ms), bounded by the fact that the human can also just press the physical Pause hotkey, which is instant.
- **Soft stop** (human-active inferred): release all held keys, cancel queued input, ≤ 33 ms, keep follow if applicable.
- **Hard stop** (hotkey / `/pause` / safety floor): zero input; duty state **suspended via option stack** (not lost).
- **Resume handshake (no autonomous re-grabbing, Sliding Autonomy via 03 §4.5):** resume only on explicit signal — physical Resume hotkey or `/go`. The bot never resumes on a timer alone.

### 8.2 Non-interference rules (checked in T1 *before* duty logic, every tick)
- Human has an interactive UI open (stash/vendor/map/inventory — detected by UI-mask templates) → bot suppresses **keyboard** input; mouse-follow only if the human explicitly keeps the bot in follow.
- Human chat box open / typing detected (OCR sees cursor + partial text) → **all keyboard input suppressed** (stray keys would corrupt the human's message).
- Human death / death screen → bot **soft-stops**, holds position, waits for the human's respawn choice (the resurrection choice — town/checkpoint/area-start, 01 b.6 — is the human's decision; the bot does not click it).
- Human idle in a hostile area 5+ s → bot drops to defensive/IDLE, does not hold aggro.

### 8.3 Shared mental model
- The **side HUD window** (out-of-band, a normal desktop window) renders the blackboard: hp/flask bands, current duty, target, degraded modes, confidence telemetry, takeover state, last 5 `RecoveryEvent`s. This is the "inspectable role and goal state" the teaming literature requires (03 §4.1). It doubles as the human's "what is my companion thinking and seeing" interface — which the pure-CV design makes **more** transparent than a memory design (everything is a pixel-anchored value with a confidence).
- **Declared duties are announced** (side HUD + optional chat line: "duty: collect chests in current area") before the bot acts on them.

### 8.4 Target & resource arbitration
- Precedence on `activeTarget`: **human's target (observed via target-box CV) > declared duty target > bot-selected (utility)**. The human's living target is never stolen; the bot never "fixates" on a target the human has dropped.
- **Reservations:** entity/loot the human approaches is reserved (T2 reservation table); the bot's utility scorer excludes reserved items. Conflicts resolve to the human, always.

### 8.5 Safety floor (highest priority, always first)
`hardStop` OR death screen OR unknown-UI OR `hard` degraded mode OR human death → **zero input, log, side-HUD banner, optional chat ping.** The bot's standing posture: *when in doubt, yield to the human and stand still.*

---

## 9. Five failure classes: detection & recovery

Principle (04 §2.5): the system must be able to **re-derive "where am I" from the current screen at any time** (relocalize) and every recovery step is **idempotent**. Detection is **independent of the thing watched**. The supervisor (C9, separate process) enforces the ladders via the dead-man heartbeat.

| Class | Detection (independent signal) | Recovery ladder (escalate; each step idempotent; each step logged as `RecoveryEvent`) |
|---|---|---|
| **1. Stuck** | No progress toward goal for N s: no route progress **and** repeated central-ROI frame hashes **and** no XP/loot change. Prior art: seokhohong "stuck ~once/10 min" (04 §1.4); BOT-MMORPG-AI ships real stuck-detection (04 §1.7). | 1) relocalize (minimap + area-label OCR + self-anchor) → 2) re-path to nearest waypoint → 3) move to last-known safe spot → 4) recall to waypoint/town (recall click from waypoint flow) → 5) full relogin (supervisor). |
| **2. Client freeze** | Screen-hash stall + no `WorldState` change + **input-probe confirmation**: S0 issues a no-op probe (a camera turn the bot should perform that *must* change pixels); frozen = probe issued, pixels unchanged, heartbeat alive. Distinguishes from legitimate still frames (04 §2.5). | 1) re-focus window (SetForegroundWindow) → 2) toggle window size → 3) restart client from known login state (deterministic offline restart under LocalExile) → 4) live mode: back out to character-select and re-enter. |
| **3. Disconnect** | Character-select/login-screen templates detected unexpectedly in-session; connection-lost dialog template; heartbeat present but world-static. Server keeps state ~8–15 min (01 b.7). | LocalExile: relaunch local server — deterministic, penalty-free (04 §2.5). Live: relogin within the grace window where possible, then **relocalize + resume goal from the recorded trace**, never from in-memory assumption (01 b.7: after extended disconnect the previous area is not assumed valid). |
| **4. Death** | Death-screen template (hard entry) + `hpBand=ZERO`. | 1) **zero input** (the resurrection choice is the human's — §8.2) → 2) after respawn observed: verify gear/level/zone via side-HUD-logged pre-death state vs post-respawn CV state → 3) relocalize → 4) resume goal. In LocalExile death is free and instant → **tested exhaustively at L2** (04 §2.5). |
| **5. Lag spike** | capture→act latency or capture frame time exceeds budget (p95 over a rolling window); network spikes 30→200+ ms are a *world* phenomenon (03 F4). | 1) **decimate** non-critical work (pause CNN, pause OCR queue, drop cosmetic actions) → 2) disable non-critical features (duty progress halts, follow keeps) → 3) sustained beyond hard threshold → **fail-safe state: stop moving, raise flask (if charge state reliable), no input on frames older than the staleness budget.** Never act on a stale frame (03: decisions are stale-tolerant, 04 §2.5). |

**Rules:** (i) the three distinct detectors (progress-absence vs screen-stall vs latency) are never conflated; (ii) the watchdog trusts only heartbeats; (iii) every ladder level is a metric (invocation count by class/level) so A/B can compare failure behavior, not anecdotes (04 §2.6).

---

## 10. Budgets (consumer game machine; `engineering-estimate` unless noted; every number is a **gate to re-measure** on the real box — 03 §5.4.6)

### 10.1 Per-stage (per tick)

| Stage | Budget | Cadence | Basis |
|---|---|---|---|
| Capture (DXGI 1080p window ROI; GDI fallback) | ≤ 5 ms p95 | 30 Hz | 03 E1 (independent cluster: 2.8–4.8 ms @1440p; GDI baseline ~16–55 ms → fallback is a degradation, not the path). 02 §2.2: mss numbers must be measured on-target. |
| Pixel probes + template batch (all registry ROIs) | ≤ 1 ms | 30 Hz | 03 E2 (standard CV cost on modern CPU; working PoE bots use exactly this — 03 F5). |
| Tiny CNN (central viewport ROI, 320–640 input, DirectML) | ≤ 5 ms p95 incl. pre/post | 30 Hz in combat; event-gated 15 Hz idle | 03 E3: published YOLOv8n 905 FPS @640 **on the exact assumed GPU** (their workload, `verified-fact`); budget deliberately 5× the ~1 ms figure for safety. CPU-only ~100+ ms (03 E5) → GPU mandatory; evicted first under VRAM pressure. |
| Crop OCR (template-box-first) | ≤ 20 ms/crop, ≤ 3 crops/tick, dirty-ROI gated | event | 03 E4 (published crop eval: 2–17 ms per crop on modern desktop CPU; full-page OCR 10–100× slower → crop-first only). |
| T1 BT tick + utility scoring | ≤ 2 ms | 30 Hz | 03 E5 (BT traversal ~1.2 ms/cycle class; our budget includes 20–50 predicates + 5–10 scores). |
| T2 duty layer | ≤ 20 ms per run | 10 Hz + event | 03 E6 (A* over known graph: trivial CPU). |
| T3 (if ever enabled) | 1–5 s typical, p95 ≈ 24 s; **never blocks T1/T2** | 0.1–0.5 Hz / event | 03 E8 (measured LLM latencies). |
| Actuation (SendInput) | ≤ 1 ms | per action | 03 E7. |
| **End-to-end capture→act** | **≤ 25 ms p95 at 30 Hz** | — | 03 §5.2 sum (15–24 ms p95 → 25 ms ceiling) → fits the 33 ms tick with ~25% headroom. **60 Hz rejected**: budget doesn't close and the world doesn't update faster (03 §7.1). |

### 10.2 Resources (steady state)

| Resource | Budget | Basis |
|---|---|---|
| VRAM (12 GB) | game ~3–5 GB + CNN < 1 GB + capture ~0.2 GB ≈ **≤ 2 GB for SENTINEL** | 03 §5.3; no resident LLM (optional 4–5 GB only load-on-demand, evicted first) |
| RAM (64 GB) | bot process ≤ 1.5 GB (16-frame ring @ 1080p ≈ 128 MB + registry + maps + buffers); supervisor ≤ 100 MB | `engineering-estimate` |
| CPU | ≤ 15% of one core steady; spikes ≤ 2 cores (OCR) | 03 §5.3 (OCR is the main CPU cost) |
| GPU (shared with game) | capture ≈ 1–3%, CNN bursts ≈ 5–15% of a slice at 30 Hz; game keeps ≥ 85% | 03 §5.3 — **the game's own shader-compilation/dynamic-resolution spikes are the real adversary; must profile on the real box** |
| Disk | trace logging: 1 frame/10 ticks @1080p ≈ 0.8 GB/h (JPEG) | 03 §5.3 |

### 10.3 Budget discipline
Nothing is "budgeted" until measured on the deployment machine: p50/p95/p99 per pipeline stage is a **gate in M0** (03 §5.4.6). The CNN's 15-Hz idle throttle and the OCR dirty-gate are the two designed levers when capture jitter eats the 25 ms ceiling.

---

## 11. Testing & recovery strategy (oracle: LocalExile + real-frame replay + seeded units)

### 11.1 Oracle
**Primary oracle: LocalExile** (C#/.NET 10, local offline PoE1 server on 127.0.0.1, **very active — pushed 2026-12-03**, v0.7.1-beta, 04 §1.8 `verified-fact`), pinned to its served **3.29.3c/d client** ("always start via LocalExile.exe" — client auto-update breaks it). Why it beats a pygame sim (03 §7.4, 04 §2.1):
- **Fidelity:** the *real client UI* at *real 33 ms ticks* — perception sees genuine pixels (CV's actual input), latency is real.
- **Determinism/offline:** no network nondeterminism, no live-account risk; death is free → death recovery tested exhaustively.
- **Two-character rehearsal:** parties + P2P trading are in its "Works" list → the companion's human-cooperation contract is rehearsed **offline** with a second character.
- **Honest caveats:** partial coverage (Maps/Atlas/Delve/crafting only partly done — 04 §1.8); **spawn/loot determinism is assumed, not measured** (04 §2.1 open question) → the M0 gate measures it; fallback if not deterministic: **input replay + state-hash checkpoints** instead of full golden-world replay (04 §4.3.1).

**Secondary oracle: real-frame replay (L1).** The recorder (C10) mints versioned traces; replay runs perception + decision deterministically against recorded frames — this is also the **patch-gap bridge**: live 3.30.0e frames recorded during M2/M3 sessions become the 3.30-tag golden set, so the 3.29→3.30 UI gap is closed by *measured* frames, not by hope (§15.2).

**Tertiary: seeded unit tests (L0).** The BT/utility/arbiter/reservation logic is pure; pytest + Hypothesis property-based tests (04 §2.2, `verified-fact` frameworks): e.g. "for any seeded `WorldState`, the emitted `Action` is legal, never conflicts with an active reservation, and the safety selector preempts all duties."

### 11.2 Test pyramid (04 §2.2)
| Layer | Oracle | Determinism |
|---|---|---|
| L0 unit | assertions + property-based | fully seeded |
| L1 golden-fixture | recorded real frames (LocalExile 3.29 + live 3.30) | replay |
| L2 integration | real client vs LocalExile, two-character scenarios | pinned env |
| L3 live soak | real GGG test account, authorized | non-deterministic → **metrics only, never pass/fail on one run** |

A/B comparisons run two policy/config variants on the **identical LocalExile seed + scenario** and compare clear rate, deaths, stuck-time, p95 capture→act, recovery-ladder invocations — with the full `RunManifest` (04 §2.6). This is the same machinery that gates any future LLM promotion (D5).

### 11.3 Recovery
The five-class ladders of §9 are the recovery strategy; the testable claim is that **every ladder is exercised in CI** (LocalExile makes stuck/freeze/disconnect/death all injectable offline; lag is injected by throttling the capture thread) and that **no live failure in L3 is a class outside the five** — a new class is a first-class bug that expands the contract before it is patched.

---

## 12. Why pure CV serves "reliable conventional architecture" — and the ToS argument

### 12.1 The ToS-cleanest posture (argument, stated honestly)
- ToS clause 7: *no unapproved input automation* and *no third-party interaction with client/data*; Developer Docs: apps that "interact with the game or game files" are **strictly against the ToS** for public play (01 §c, `established`).
- **Actuation is identical across all proposals** — synthetic mouse/keyboard. So the ToS *difference* between SENTINEL and a memory design is entirely in perception.
- A memory reader **opens a read handle on the game process** and reads its memory (ExileApi: "reads the memory of the client"; the community's own framing is "against the ToS, use at your own risk" + limited-user isolation "as protection against detection" — 04 §1.2, 02 §3.3). That is squarely in the "interacts with the game" category the Developer Docs flag.
- SENTINEL reads **pixels** and sends **input** — nothing else. It opens no process handle, loads no third-party compiled module into anything, reads no game memory, and (per §15.8) reads no game files at runtime. It is the minimal possible surface consistent with the project's goal, and it is the posture the prior art proves works: two independent pure-CV PoE1 bots ran on image recognition + simulated keys with **no memory access** (luceCoding/poe-bot, seokhohong — 03 F5, 04 §1.4–1.5, `verified-fact`).
- **The honest remainder:** CV-only does **not** make the input automation itself ToS-permissible — "from reading the screen are not allowed" for unapproved macros (01 §c). **Authorization from GGG remains the hard precondition for every variant; SENTINEL's claim is only that, conditional on the same input automation, it removes the memory-reading aggravator entirely**, which is where GGG's docs are most pointed ("immediate termination" language attached to game-interacting apps, 02 §3.3).

### 12.2 Reliability argument
- **Confidence is a first-class value in SENTINEL and is absent from the memory channel.** A struct read returns either right data or garbage with no way to know; a template match returns a score, OCR returns per-character confidence, the CNN returns class probabilities. The drift watchdog can therefore *prove* degradation and degrade gracefully. 02 concedes the memory channel's main risk is **silent stale-offset failure** — and its own mitigation is "cross-check against the screen (CV)." SENTINEL inverts this: CV is not the cross-check, it is the primary, and there is nothing to silently disagree with.
- **Supply-chain:** the net10 ExileCore is a compiled DLL with no clean public source (04 §1.2 — `unresolved` where the source is; plugins reference it by relative path). SENTINEL's perception surface is images + config in a git repo: diff-able, auditable, reproducible, and the ExileApi ecosystem can die without consequence.
- **Testability:** pixels are a lossless, serializable, versionable fixture format. Memory fixtures are coupled to an offset build that shifts per patch. LocalExile + golden frames (C10/C11) make perception regressions visible in CI *before* a live session (04 §2.3).
- **Patch behavior:** memory maintenance is "adopt the community's new offset build within hours-to-days" (02 §3.4) — a dependency on an external party's cadence. CV maintenance is our own, bounded, CI-gated calibration task (§4.5) — slower to perfect but **under our control and fully observable**, which is what "reliable conventional" means: every dependency is in-repo and every failure is detectable.

### 12.3 Explicit trade-offs vs the memory-reading design (honest)

| Dimension | SENTINEL (pure CV) | Memory-primary (02's recommendation) | Verdict |
|---|---|---|---|
| State precision | Coarse bands/fractions (HP band, flask uses, angular cooldown) | Exact numbers, timers, off-screen entity list | **Memory wins** — materially, for precision-hungry autonomy |
| Failure signature | Detectable (confidence), degrades to named modes | Silent (stale offsets → plausible garbage) | **SENTINEL wins** for a system whose failure must be visible to a cooperating human |
| ToS posture | Cleanest possible (pixels + input only) | "Interacts with the game" category; community flags it | **SENTINEL wins** (conditional, same authorization precondition either way) |
| Supply chain | In-repo registry; no third-party compiled dep | Compiled net10 DLL, no clean public source; offset cadence is community-borne | **SENTINEL wins** |
| Off-screen awareness | None (render-only) | Full entity list | **Memory wins** — SENTINEL compensates behaviorally (leash, stop-on-unknown) and accepts ambush-from-dark as residual risk |
| Per-patch cost | Ours: bounded calibration task, CI-gated, hours-class | Community-borne offset build + adopt-and-smoke-test, hours-to-days class | Split: memory's cost is *smaller on average* but *outside our control*; SENTINEL's is *larger on average* but *fully controlled and observable* |
| Free text / item mods | OCR: crop-level, vocabulary-limited, locale-pinned | Structured mods in memory | **Memory wins** for rich item understanding; SENTINEL does not need it for the companion milestones (combat support + navigation + cooperation) |
| Click-to-move precision | Projected world points (calibrated perspective model, measured error budget) | Exact world-grid cursor (`WorldToGrid`) | **Memory wins** on paper; SENTINEL's ≤ 1 world-unit budget (M2 gate) is adequate for click-to-move practice — click-to-move targets are forgiving (client-side pathfinding, 01 a.3) |
| Ecosystem resilience | Independent of ExileApi health | Dependent on a community-maintained C# codebase (and its forks) | **SENTINEL wins** |
| Detection surface (behavioral) | Pixels + injected input, no process handle | Same input + a visible read handle on the process | **SENTINEL wins** marginally (PoE1 has no kernel AC, 01 c/03 F6 — so this is a posture argument, not a guarantee) |

**Bottom line:** if the goal were maximum autonomous capability per patch, the 02 hybrid is the stronger engineering tool — and SENTINEL concedes that. If the goals are (a) a *reliable conventional* architecture where every failure is detectable and recoverable by design, (b) a minimal ToS/detection surface for a companion operating **with a human in the same session**, and (c) zero dependence on a community-maintained compiled binary, pure CV is the right backbone — with its known precision and off-screen limits **declared, budgeted, and compensated behaviorally** rather than papered over.

---

## 13. Milestones (bounded, gated)

**M0 — Contract & oracle lock (week 1).**
- Lock display contract (§1); stand up pinned LocalExile env (3.29.3c/d) with second-character rehearsal; build capture pipeline (C1) + recorder (C10); first registry calibration (safety-critical subset only: HP orb, death screen, UI masks, character-select, flask/skill anchors); golden-frame CI harness (C11).
- **Gates:** (g1) end-to-end capture→act **≤ 25 ms p95 measured** on the target box, 30 Hz sustained; (g2) 100% of `hard`-criticality registry entries calibrated with golden frames; (g3) LocalExile **spawn/loot determinism measured** (or fallback plan activated); (g4) projection model calibrated with measured click error.

**M1 — See, follow, yield (weeks 2–3).**
- Full perception on LocalExile frames (all four tools); T1 core (SAFETY/HUMAN-TAKEOVER/FOLLOW/IDLE + DEFEND stub); actuator with arbitration + jitter envelope; human-coordination contract complete (hotkeys, chat vocabulary, side HUD, non-interference rules); five-class detectors online (ladders may still be manual-verified).
- **Gates:** (g5) 30-minute two-character LocalExile rehearsal: zero unhandled states (any new state ⇒ stop, per safety floor), zero lost inputs; (g6) takeover ≤ 33 ms measured under Windows scheduling jitter (30 trials); (g7) every `hard` degradation triggers a hard stop in the fault-injection suite.

**M2 — Duty, drift, recovery (weeks 4–5).**
- T2 duty layer (combat support on declared target, route waypoints, chest collection, reservations); drift watchdog + degraded modes live; all five recovery ladders automated by S0; **live 3.30.0e frame capture → 3.30-tag registry** (closes the oracle gap, §15.2); A/B harness (04 §2.6).
- **Gates:** (g8) click error ≤ 1 world unit measured (both tags); (g9) each failure class injected and recovered at ladder ≤ 3 in 100% of trials (L2); (g10) A/B baseline metrics recorded for three standard scenarios; (g11) zero deaths attributable to unhandled perception failure across 10h of L2.

**M3 — Authorized live soak (weeks 6–7).**
- L3 on an authorized test account, **metrics only**; ToS posture documentation finalized (what we do, what we never do, the authorization in scope); T3 evidence-gate review (LLM promoted **only** if a documented recurring rule-uncovered failure class exists and A/B passes).
- **Gates:** (g12) 8-hour soak: all failures ∈ the five classes and recovered by the ladder; zero input-conflict incidents (bot never typed into the human's chat, never overrode the human's target); (g13) confidence telemetry flat (no undetected drift) over the soak.

---

## 14. Risks (honest, bounded)

1. **ToS/account risk (highest, shared by all variants):** all input automation requires GGG's prior written approval (01 §c); seokhohong's account was banned (04 §1.4 `verified-fact`). SENTINEL minimizes aggravators but **does not remove this risk** — authorization is a precondition, and L3 runs only on an authorized test account.
2. **CV patch fragility (structural, ours):** every UI change breaks entries; mitigation is §4.3–4.5; residual = a league-change window of hours-to-days where the bot runs degraded-mode-restricted, never silently wrong. The worst case is *bounded inaction*, not *wrong action*.
3. **Coarse-read safety edge:** acting on HP *bands* means thresholds must be conservative; a missed `CRITICAL` costs a death. Mitigation: edges err toward `LOW`, death recovery is free/tested offline, and the leash keeps the human close. This is the price of the ToS-cleanest channel — paid knowingly.
4. **Oracle version gap (3.29 vs 3.30):** everything in CI runs the 3.29 UI; live is 3.30.0e. Mitigation: 3.30-tag registry minted from **measured live frames** (M2 gate g11's precondition), version gate, and dual-tag golden CI. Residual: 3.30-only UI behavior (new elements added in 3.30) is first seen in L2-on-3.29 or L3 — caught by the safety floor, not prevented.
5. **CNN data debt:** the entity CNN needs a labeled PoE1 frame set across lighting/league visual variance; no public benchmark exists for fine-tuned mAP on PoE1 (02 §7.4, 03 §8.5 — `unresolved`). Retrain cost lands on us per major visual change. Mitigation: the CNN is additive (templates-first), and `ENTITY_LOST` degraded mode caps the blast radius of a bad model.
6. **No off-screen awareness (capability loss vs memory):** ambushes from the render fringe / behind the camera are unperceived until rendered. Behavioral mitigations (leash, stop-on-unknown, human-target precedence) reduce but do not eliminate this; it is an accepted residual for the companion role.
7. **Projection error on difficult geometry** (steep slopes, tall geometry parallax — 01 a.1): click error grows away from the calibration pose; bounded by self-centered re-anchoring + measured budget (g8); residual unknown until M2.
8. **Game-side VRAM spikes** (shader compiles, dynamic resolution — 03 F2/F3): the real adversary is the game, not our average load; mitigation: CNN eviction-first, 15 Hz idle throttle, LLM load-on-demand; re-validated on the real box (budgets are `assumption`-bound, 01 §a.2).
9. **Windows scheduling jitter** can push capture past 5 ms → the 25 ms ceiling erodes; mitigation: degradation levers (§10.3) and the lag class is a first-class failure with its own ladder (§9.5).
10. **Deployment hardware is an assumption** (Win11/4080L/64 GB — 01 finding 20): every budget re-derives if the real box differs; M0 is the gate.
11. **Chat-OCR fragility** (locale/font/width): command parsing is best-effort; the physical-hotkey channel is the reliable fallback and is sufficient for all hard-stop/resume authority.
12. **LocalExile limits:** partial coverage (Maps/Delve/crafting) means some behaviors are L3-only; GPL-2.0; local/educational use (04 §1.8).

---

## 15. Open questions

1. **Authorization scope (precondition, not engineering):** does the GGG authorization actually cover CV perception + synthetic input on our instances, on dev/test or production servers (02 §7.5)?
2. **3.29→3.30 UI delta:** exactly which registry entries changed between the oracle's served client and live 3.30.0e? (Answered empirically by the M2 dual-tag calibration — until then it is a measured unknown, not an assumption.)
3. **LocalExile determinism:** seeded spawns/loot, or input-replay + state-hash checkpoints (04 §4.3.1)? Measured in M0 (g3).
4. **Projection calibration residual:** measured click error across zoom-locked poses and area types — the 1-world-unit budget (g8) is a hypothesis until M2.
5. **Coarse-read sufficiency:** do banded HP/flask/cooldown states keep death rate within target in LocalExile combat scenarios vs a synthetic "exact" oracle? (A/B-able once T2 exists; this is the empirical core of the trade-off table §12.3.)
6. **PoE1's handling of `LLKHF_INJECTED`-flagged SendInput:** undocumented (03 §8.2); behavioral, server-side — no engineering answer available pre-authorization.
7. **Minimum in-band signaling set** (emotes/chat/side-UI) given PoE1 has no map pings (03 F7 — to be verified); and the exact reservation semantics that keep two characters from double-picking (04 §3 gaps).
8. **Disk-minimap read (out of scope by default):** 01 b.9 flags the per-instance minimap cache PNG as a "legitimate low-intrusion" read — but SENTINEL's strict screen-only posture excludes runtime game-file reads. Keeping it out is the more defensible line; promoting it requires an explicit posture decision (it is a file read, not memory).
9. **CNN dataset size/cadence:** labeled-frame count and retrain cadence for a robust tiny model under patch churn (03 §8.5 — `unresolved` industry-wide).
10. **Human-activity inference false-positive rate** under the D10 hook-free design: does game-side inference yield acceptable spurious takeovers in dense combat? (A/B-able in L2; the physical hotkey is the floor.)

---

## 16. Evidence index (cited research docs; no new research performed)

- 33 ms tick / 30 Hz ceiling; 60 Hz = burn rate; LLM 3–5 s avg, p95 ≈ 24 s; BT vs FSM literature; human-teaming literature; capture/CNN/OCR/LLM budgets E1–E8 — **03** (F1–F7, §2–§7).
- Perspective (not isometric) projection; default binds incl. flask 5 = T, Shift = attack-in-place; HP/ES orb + skill bar positions; flask segmented "uses"; rarity colors; death/disconnect semantics; area & minimap semantics (fog per-instance, campaign fixed vs maps RNG); ToS clause 7 + Developer Docs "interacts with the game" — **01** (a.1–c).
- CV technique capability (template methods, mss, PyAutoGUI); memory channel capability & v330.11 status; hybrid recommendation (which SENTINEL deliberately diverges from, §12); benchmark cluster (YOLO/OCR) — **02** (§2–§6).
- Pure-CV prior art (luceCoding, seokhohong + stuck/ban data points); LocalExile status (very active, 3.29.3c/d, parties/P2P, partial coverage, GPL-2.0); ExileCore net10 = compiled DLL, no clean public source; test pyramid, golden fixtures, five failure classes, A/B methodology, OpenTelemetry/pytest/Hypothesis grounding — **04** (§1–§4).
