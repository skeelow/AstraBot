# 03 — Architecture & Decision Layer (Systems Architect Report)

AstraBot — companion character for Path of Exile 1 (real, windowed client, second playable character)
Status: REV 2 candidate architecture. REV 1 (5-layer LLM planner / CV+YOLO+FSM / 60Hz decision / 30Hz perception / pygame sim-first oracle) is treated as a **strawman** and challenged in §7.

---

## 0. Ground rules: two machines, one budget

> **HARDWARE DISTINCTION (applies to every budget in this document).**
> - **H200 / 262k environment = ENGINEERING machine only.** Used for model development, dataset tooling, profiling code, offline LLM experiments. It contributes **nothing** to the latency/resource budgets below.
> - **AstraBot DEPLOYS on the consumer game machine** running the PoE1 client: stated assumption **Windows 11, NVIDIA RTX 4080 Laptop (12 GB VRAM), 64 GB RAM** (exact deployment hardware is a *stated assumption* from the mission, not a verified fact — verify before any component sign-off).
> - Every latency and resource number below is budgeted for the **consumer game machine**. If a number was measured on different hardware, the source hardware is stated explicitly.

**Evidence status labels used throughout:**
`verified-fact` = directly observed in a published/peer-reviewed source (paper, benchmark, repo, doc).
`established` = widely documented, community/industry consensus, no single authoritative primary doc.
`engineering-estimate` = our derivation/sum of component measurements; plausible, needs on-target-machine confirmation.
`hypothesis` = reasoned claim, untested.
`assumption` = taken as given from the mission or pending verification.
`unresolved` = no reliable answer found.

---

## 1. Reference real-time model for a pixel-bound PoE1 agent

AstraBot is a **vision-to-action agent**: it sees pixels (no memory access, per the project direction), and acts via simulated input. The loop is:

```
CAPTURE frame (DXGI) → PERCEIVE (CV/OCR/detector → WorldState) → DECIDE (policy → Action) → ACT (SendInput)
        ↑                                                                              │
        └──────────────────────── game + server (33 ms tick, 30–200+ ms network) ←──────┘
```

PoE1 facts that shape the architecture (with status):

| # | Fact | Status | Source |
|---|------|--------|--------|
| F1 | PoE1 server tick = **33 ms**; cooldowns/effects quantize to ticks (PoE2 runs ~100 ms ticks) | `established` (community wiki + forum; not GGG-official) | https://www.poewiki.net/wiki/Tincture ; https://www.pathofexile.com/forum/view-thread/3419792 ; PoE2 100 ms: https://www.pathofexile.com/forum/view-thread/3696262 |
| F2 | PoE1 runs **variable FPS with no frame cap**; display mode (windowed / borderless / fullscreen) is configurable; community guidance: VSync **off** to reduce input lag, config via `production_Config.ini` | `verified-fact` (community wiki, PCGamingWiki) | https://www.pcgamingwiki.com/wiki/Path_of_Exile |
| F3 | One user reports **higher FPS in windowed** than fullscreen on the same machine (~220 → ~290 FPS); PoE1 UI scales relative to resolution (fixed-aspect quirk exists at 16:10) | `engineering-estimate` (single user reports) / `established` (UI scaling) | https://www.pathofexile.com/forum/view-thread/3711733 ; https://www.pathofexile.com/forum/view-thread/3535202 |
| F4 | Server/network latency is **unstable**: normal 30 ms, spikes to 200–2000 ms reported; client offers **lockstep vs predictive** network mode | `engineering-estimate` (community reports) / `verified-fact` (modes exist) | https://www.pathofexile.com/forum/view-thread/3902355 ; https://www.poewiki.net/wiki/Guide:Frequently_asked_questions |
| F5 | **CV-only PoE1 bots exist and work** without memory reads (image recognition + simulated keypresses) | `verified-fact` (public repos) | https://github.com/luceCoding/poe-bot ; https://github.com/seokhohong/PathOfExile |
| F6 | PoE1 has **no kernel-level anti-cheat**; GGG relies on server-side/behavioral detection. PoE2 uses Easy Anti-Cheat. GGG's stated ToS position: no third-party software in relation to PoE | `established` (community + GGG forum statements) | https://www.onarm.net/anti-cheat ; https://www.pathofexile.com/forum/view-thread/3886186 |
| F7 | PoE1 has **no in-game map ping/marker system** (introduced with PoE2); human↔bot coordination channels are chat, emotes, proximity, and out-of-band cues | `established` (community knowledge — **verify** before relying) | https://github.com/luther-rotmg/POE2GPS (PoE2 pings context) |

**Consequence F1+F4 (the core architectural insight):** the dominant latency in the loop is **not** our software — it is 33 ms server tick + 30–200+ ms network. A 60 Hz decision layer (Rev 1) is therefore not responsiveness, it is burn rate. The correct target is a **30 Hz (≈33 ms) reactive core** whose decisions are *stale-tolerant*, plus event-triggered slow layers. Every budget in §6 follows from this.

---

## 2. (a) Candidate real-time companion-agent architectures

Candidates evaluated: (1) flat layered tick loop (monolithic sense-think-act), (2) FSM/HFSM, (3) behavior tree (BT), (4) utility/goal-based AI, (5) plan-execute with replanning (GOAP/HTN), (6) hierarchical control (BT + planner + reflexes, subsumption-style), (7) deterministic core + optional slow LLM planning layer.

### 2.1 What the authoritative literature says

- **FSMs** "were once the most popular game AI architecture, but have been largely replaced by behavior trees"; flat FSMs scale poorly because **the number of transitions grows explosively with state count**, while utility AI / rule-based options scale by *adding an option*. **Behavior trees are a meta-architecture**: "an architecture that can contain other architectures" — any reasoner (rules, utility, planner) can sit inside a BT selector. Standard tricks: hierarchy to split decisions, **option stacks** (suspend/resume an option without losing state), blackboards for shared state. — Kevin Dill, *Structural Architecture: Common Tricks of the Trade* (Game AI Pro, AK Peters/CRC Press, 2013). **`established`** — http://www.gameaipro.com/papers/structural-architecture-tricks-of-the-trade.html
- **BTs** were invented for Halo 2 (Isla, GDC 2005) and are now a **peer-reviewed robotics architecture** with a 2022 survey (Robotics and Autonomous Systems): they were adopted because FSMs "scaled poorly and were difficult to extend, adapt and reuse". **`verified-fact`** — https://dl.acm.org/doi/10.1016/J.ROBOT.2022.104096 ; Isla 2005: http://www.gamasutra.com/view/feature/130663/gdc_2005_proceeding_handling_.php
- **Reactive game AI evaluates the situation "very frequently (often every frame) and decides what is the best thing to do right at that moment"**; greater plans may guide it but reactivity is the property that lets it respond to change. **`established`** — Dill (URL above).
- **Subsumption architecture** (Brooks, *Intelligence without representation*, AI 1991): decompose behavior into **parallel layers of task-achieving AFSMs**, build **bottom-up, testing each layer in the real world before adding the next**; higher layers suppress/inhibit lower ones. This is the canonical argument *against* sim-first for real-time systems: "the world is its own best model". **`verified-fact`** (published paper) — https://www.cs.ucf.edu/~lboloni/Teaching/CAP5636_Fall2023/homeworks/1987-Rodney%20Brooks-Intelligence%20without%20representation.pdf
- **Hybrid deliberative/reactive** is the established robotics pattern: fast instinctive loop + long-horizon reasoning **computed outside the main loop** (e.g., ThinkEngine, IEEE CoG 2022 — declarative plans computed off the game loop, selected by priority; AAAI 2020 unified behavior framework — behaviors composed by utility, reactive leaves under deliberative nodes). **`verified-fact`** (published papers) — https://ieee-cog.org/2022/assets/papers/paper_119.pdf ; https://cdn.aaai.org/ojs/12964/12964-52-16481-1-2-20201228.pdf
- **LLM-in-the-loop game AI is only viable as a slow/asynchronous layer.** Aalto 2025 master's thesis (*The Mind and the Body*, implemented in Unreal 5, MicroFeel): measured **GPT-4o API latency averaging 3–5 s, 10–40 s under RAG load**, and found **JSON output parsing a recurring failure point**; the architecture that worked is LLM "mind" (async, seconds) + FSM/BT "body" (frame-locked), with the body masking all LLM delay. **`verified-fact`** (published thesis; measurement is of their system, i.e. one data point — treat as `engineering-estimate` for our stack) — https://aaltodoc.aalto.fi/server/api/core/bitstreams/59c4055a-625f-4ff0-bb9f-09897fcc5851/content
- **PORTAL** (arXiv 2503.13356, 3D game agents): LLM generates behavior trees **offline** in a DSL, compiled to an executable policy; a policy scheduler selects among pre-generated BTs at runtime; all planning is offline, execution real-time. Evidence that LLM value is in *authoring/stratification*, not tick-time. **`verified-fact`** (published paper) — https://arxiv.org/html/2503.13356v1
- **Reflex-first / async-reflect** (RRARA, arXiv 2506.07223): execute an immediate low-latency reflex action; a slow reflector (LLM) validates/corrects only while still temporally valid. **`verified-fact`** (published paper) — https://arxiv.org/html/2506.07223v2
- **Measured LLM planning latency** on mixed serving: p50 ≈ 2.5 s but **p95 ≈ 24 s** (70B class) — i.e. LLM calls have fat tails that blow any hard real-time budget. **`verified-fact`** (published measurement; specific models/endpoints) — https://arxiv.org/pdf/2608.04265v1
- BT evaluation cost is tiny in practice: one comparative engineering report (Unity, 30 agents) measured BT traversal ~1.2 ms per decision cycle vs FSM ~0.9 ms vs GOAP ~12.4 ms. **`engineering-estimate`** (blog benchmark, unverified methodology) — https://dredyson.com/i-tested-every-solution-for-released-utility-intelligence-go-v3-utility-ai-framework-heres-what-actually-works-a-complete-comparative-analysis-of-utility-ai-vs-bts-fsms-and-goap-for-unity-game/
- GOAP produces genuine multi-step tactics (F.E.A.R. 2005) but **search cost makes per-tick replanning too expensive for real-time**; use at slow cadence over a small abstract action space. **`established`** — Dill; adaptive-AI whitepaper comparison: https://github.com/shreymusician/adaptive-ai-games/blob/main/ADAPTIVE_AI_ENGINE_WHITEPAPER.md

### 2.2 Comparison matrix

Axes: R=reliability, Resp=responsiveness, C=compute, M=maintainability, I=implementation complexity (high = more effort), T=testability, E=extensibility, Rec=recovery from unexpected conditions. Ratings: +/~/– (our `engineering-estimate` judgments grounded in the sources above).

| Arch | R | Resp | C | M | I | T | E | Rec | Notes for AstraBot |
|---|---|---|---|---|---|---|---|---|---|
| Flat tick loop (monolithic) | – | ++ | + | – | low | – | – | – | One function owns everything; every bug is global; untestable; dies at first surprise (death screen, stash open, zone transition). Only viable for the *prototype* spike. |
| FSM (flat) | ~ | ++ | + | ~ | low | ~ | – | – | Transition explosion (Dill); ~4–8 top-level *modes* is fine; more than ~10 states becomes spaghetti. Fine as a *mode controller* only. |
| FSM (hierarchical) | ~ | ++ | + | ~ | medium | ~ | ~ | ~ | Tames explosion by scoping; still hand-authored, brittle at edges (adaptive-AI whitepaper). |
| **Behavior tree** | + | ++ | + | + | medium | ++ | + | ++ | Industry default since Halo 2; peer-reviewed in robotics; composites (selector/sequence/decorator) give interruption/resumption natively; blackboard shared state. **Best fit for the reactive core.** |
| Utility / goal-scoring AI | ~ | ++ | + | ~ | medium | ~ | + | + | Scores every option per tick — ideal for **target/duty selection** among several viable actions; harder to author/debug curves (Dill; zenn.dev comparison, `engineering-estimate`). Best as a *selector inside* a BT, not the whole spine. |
| Plan-execute (GOAP/HTN) + replan | ~ | – (search cost) | ~ (slow cadence OK) | ~ | high | ~ | ~ | + | Genuinely multi-step (F.E.A.R.); per-tick replan too expensive; replan-on-change is the correct usage. Use at **10 Hz or event-driven** over a small abstract action space. |
| Hierarchical control (reflexes / BT / planner, subsumption-style) | ++ | ++ | + | + | high | ++ | ++ | ++ | Brooks: bottom-up, each layer debugged in the world before the next; higher layers suppress lower. This is the standard shape of any serious real-time agent. |
| Deterministic core + slow LLM layer | ++ | ++ (if async) | ~ (LLM optional) | + | high | ++ | + | ++ | All LLM-in-loop evidence (§2.1) says: LLM only async, seconds-scale, with parsing hardening, and **never blocking the reactive core**. |

### 2.3 Verdict

**Recommended: candidate 6+7 fused — a 3-tier hybrid, deterministic first, LLM last:**

```
T0  CAPTURE/PERCEIVE PIPELINE      30 Hz, event-driven dirty-ROIs        (CV/OCR/detector)
T1  REACTIVE CORE (BT, 30 Hz)     reflexes: stay-alive, follow, input    (deterministic; the "body")
T2  GOAL/DUTY LAYER (10 Hz)       BT subtrees + utility scoring for       (deterministic; plan fragments,
                                  target/duty selection, route waypoints   waypoints, role state)
T3  PLANNING LAYER (event-driven, seconds)  OPTIONAL: LLM or offline
                                  plan authoring (e.g. PORTAL-style)      (the "mind"; may be pure code)
```

- T1 is a **behavior tree** (not FSM) with **utility-scored target/duty selection** inside it, **option stacks** for interruptions (death > interrupted > human-takeover > current duty), and a **blackboard** `WorldState` shared by all tiers.
- T2 replans only on events (zone change, duty completion, target death, plan invalidation) — never per tick.
- T3 exists as an *interface* (goal in → plan fragment out) from day one, implemented first with deterministic code; an LLM may be plugged in later **only if** evidence (§5) shows conventional rules can't cover a real recurring case.

**Why this beats the Rev-1 strawman:** 5 fixed layers with an LLM planner at the top implies the LLM is on the decision path; every published LLM-in-loop result shows it must be asynchronous and non-blocking. A flat FSM under a 5-layer stack reintroduces the transition explosion the BT was invented to remove. 60 Hz decision adds cost without benefit against a 33 ms tick. Details in §7.

---

## 3. (b) Conventional programming vs ML vs LLM, per layer

| Layer | Conventional (rules/CV/OCR) | ML (classical/DL) | LLM | Where each earns its place (our `engineering-estimate`/`hypothesis`, grounded in sources) |
|---|---|---|---|---|
| **Capture** | DXGI duplication; GDI fallback | — | — | Conventional only. Measured: DXGI ~1–5 ms vs GDI ~10–55 ms (§6, E1). |
| **Perception — UI (bars, flasks, cooldowns, menus)** | Template matching / pixel probes / color histograms on fixed ROIs at 1080p. This is what every working PoE bot does (poe-bot: pure image recognition; 2013 Java bot: "basic filtering, thresholding, statistical analysis"). | YOLO **only if** template matching measurably fails (patch churn, variable positions). YOLOv8n ≈ 905 FPS @640 on the assumed deployment GPU (published benchmark, E4). | **Overkill** for the hot path. VLMs on full frames are 1–1.8 s/box in published measurements and misplace boxes (scoresight eval, E6). A Reddit practitioner reached the same conclusion: OCR+VLM "too resource-intensive" for tooltip crops; template-matched crop + small OCR wins. |
| **Perception — entities (enemies, players, chests)** | Color/shape heuristics where possible | **YOLOv8n/11n on GPU is justified** — published benchmarks on the assumed RTX 4080 Laptop put tiny models at ~1–3 ms/frame @640 (E4); CPU-only is 100–140 ms (E5) → GPU is *required*, and a 12 GB card has the headroom. Train on PoE1 clips; treat as a replaceable module. | Overkill per-tick. |
| **Perception — text (minimap label, tooltips, HP, chat)** | Small-crop OCR: Tesseract ~2 ms/crop, PP-OCR tiny ~3.5 ms, small ~17 ms on a modern desktop CPU (published, E6). Template-match the box first, OCR the crop (practitioner pattern, Reddit, E7). | OCR is ML but fixed-shape; fine. | **Never** in the 30 Hz path. |
| **World model / state** | Conventional: blackboard `WorldState` struct (entity list, self HP/mana/flasks, route index, human intent, duty state). Map data from community parsers (PathOfBuilding/poe-tooling ecosystem) + minimap OCR localization. | — | LLM can *author* map knowledge offline; not at runtime. |
| **Decision — reactive (T1)** | **BT + reflexes, pure code.** Determinism is a feature: reproducible debugging, no retraining, survives patches. | Tiny learned policies (e.g., kiting) only if a data pipeline from logging exists — *future* option, not milestone-1. | **Overkill** — seconds of latency vs 33 ms world steps (E8, E9). |
| **Decision — target/duty (T2)** | **Utility scoring** (deterministic weights, explainable) — the standard pick for "which of several viable actions" (Dill). | — | — |
| **Planning (T3)** | Deterministic planners (A* over known map graph, duty scripts) — the default. | — | **Earns its place only if:** (i) a recurring situation can't be covered by rules after N attempts, or (ii) offline plan *authoring* (PORTAL-style) or offline map/task knowledge generation. At runtime: local 7B Q4 ≈ 100–150 tok/s on this GPU class (E10) → a ~100-token plan fragment ≈ 1–2 s + p95 tails (E9); remote API ≈ 3–5 s avg (E8). Both fine at **0.1–0.5 Hz event-driven**, useless per tick. |
| **Actuation** | SendInput (mouse/keyboard) with human-like variance/jitter; PoE1 bots operate this way (F5). PoE1 has no kernel AC (F6) — but see risks. | — | — |
| **Debug/test** | Deterministic core = snapshot-replay testability (every decision reproducible from recorded frames + state). | — | LLM outputs non-deterministic → isolate to T3, log full prompts/responses. |

**One-line rule:** *conventional code owns everything that must be right within 100 ms; ML owns pattern recognition where templates fail; LLM owns knowledge/plan authoring at seconds-to-hours timescales. Anything LLM on the hot path is overkill by at least two orders of magnitude of latency (3–5 s vs 33 ms — E8 vs F1).*

---

## 4. (c) Human-agent cooperation in the decision layer

Design principles from the human-AI teaming / shared-autonomy literature (`verified-fact`, published): **mixed initiative** (either party may seize/yield control), **shared mental models** (explicit, inspectable role and goal state), **variable autonomy** (authority allocated per function, not globally), **human override with fast handoff**, **communication calibrated to coordination value, not volume**.
- Human-AI teaming review (PMC 2025): teaming works best with explicit coordination support, adjustable autonomy, and transparency cues. https://pmc.ncbi.nlm.nih.gov/articles/PMC13189778/
- Flip Co-op (arXiv 2509.09281): **takeovers are mutually exclusive** — only one controller at a time; authority transfer must be a principled mechanism, not ad hoc. https://arxiv.org/html/2509.09281
- Sliding Autonomy (RSS 2006, Heger et al.): allocate **subtasks** (not the whole robot) to human or agent; failure → re-allocate. https://www.roboticsproceedings.org/rss02/p03.pdf
- Levels of Autonomy for AI Agents (arXiv 2506.12469): the user occupies one of **operator / collaborator / consultant / approver / observer** roles — name the role explicitly. https://arxiv.org/html/2506.12469v1
- Falcone (AAAI, *Robots Autonomy: Some Technical Challenges*): autonomy = authority sharing; decide *which decision function* each agent holds at *which time*. https://cdn.aaai.org/ocs/10224/10224-45245-1-PB.pdf

**AstraBot concrete design (our `engineering-estimate`/`hypothesis` built on the above):**

1. **Explicit contract, not inference.** Roles are declared (e.g., human = *operator/approver*, bot = *collaborator* on declared duties: "collect chests", "hold aggro on target", "stay behind and shield"). Declared duties are the *only* things the bot does unprompted. Shared state is the blackboard itself — inspectable in a debug HUD; this *is* the shared-mental-model interface.
2. **Following the human** — a BT node `FollowHuman`: leash radius (e.g., 15–25 m), catch-up when exceeded, offset position (behind/left of human), re-pathing to the *human's current waypoint* (route index + position from minimap). Classic companion/leash behavior (standard in game-AI practice — `established`). If the human stops for 3+ s, bot stops (idle posture), never wanders off the leash.
3. **Non-interference rules** (deterministic, checked every tick in the T1 reflex stack, *before* duty logic):
   - Human is in an **interactive UI** (stash, vendor, map, inventory — detected by UI templates) → bot input suppressed except movement-follow.
   - Human's last input within **200 ms** in a conflicting region (e.g., human casting in the bot's target direction, or human clicking where bot wants to click) → **human wins; bot yields** for the conflict window. (Mutual-exclusivity principle, Flip Co-op.)
   - Human chat window open (chat is text-sensitive to stray keys) → **all keyboard input suppressed** (mouse allowed).
   - Human death/respawn → bot soft-stops, waits for human.
4. **Target/duty coordination** — utility-scorer arbitration over a single `activeTarget` blackboard slot:
   - Precedence: `human's targeted/casting-on entity` > `declared duty target` > `bot-selected target` (utility: threat × role fit × distance).
   - The human's target is **always** primary; the bot may attack the human's target without permission (duty = combat support) but may only change *its own* target if the human's is dead/leashed.
   - Since PoE1 has **no map pings** (F7, verify), coordination cues are: chat text commands (`/collect`, `/hold`, `/come`), emotes, and *procedural* cues (bot points at a chest by standing on it / walking to it — "point by behavior", per the teaming literature's implicit-guidance findings). **Assumption**: chat parsing via OCR of the chat box is reliable enough; fallback is a 2nd-monitor hotkey layer.
5. **Human takeover** (the critical path; must be faster than one game tick ≈ 33 ms — F1):
   - **Soft stop** (human's first input detected, ~10 ms): bot releases all held keys, cancels queued inputs, keeps moving-follow if still applicable.
   - **Hard stop** (hotkey or "take over" chat command or 2+ s of sustained human control of the character's actions): bot pauses all input; blackboard records handoff reason; duty state is *suspended*, not lost (option-stack semantics — Dill).
   - **Resume handshake**: bot never resumes a duty until an explicit signal (`/go`, hotkey, or human idle for X s + bot pings once via chat). No autonomous re-grabbing (Sliding Autonomy: re-allocation on explicit event, not on timer alone).
   - **Detection method**: the bot is the *only* synthetic input source on the machine, so "human is active" = (a) input events not emitted by the bot, observed via a low-level input *hook* (read-only, no filtering — no kernel driver, no AC interaction, F6), or (b) fallback: game-side inference (character moved away from bot-commanded position, action started that bot didn't order). **`hypothesis`**: (a) is cleanest; validate that a read-only LL hook is acceptable to the ToS posture (§8).
6. **Safety floor** (highest-priority BT selector, always first): bot HP < threshold → defensive (shield/dodge/heal flasks); death screen detected → stop input, log, wait for human; "character is being controlled by unexpected state" (unknown UI, crash dialog) → hard stop + human ping. This is the recovery tier: **any unrecognized state ⇒ yield to human, never improvise.**

---

## 5. (d) Latency & resource budgets — consumer game machine only

> **Budget basis: Windows 11, RTX 4080 Laptop 12 GB VRAM, 64 GB RAM (stated assumption).** H200 figures are excluded everywhere. Each component budget carries its evidence type; the **end-to-end number is an `engineering-estimate`** that must be confirmed by profiling on the actual deployment machine before sign-off.

### 5.1 Component budgets (per frame / per tick)

| # | Component | Budget | Hz | Evidence & status |
|---|-----------|--------|----|--------------------|
| E1 | **Capture** (DXGI desktop duplication → 1080p window ROI) | **≤ 5 ms p95** | 30 | Multiple independent measurements: 2.8–4.8 ms @1440p (https://sudarsan.net.in/blog/directx-dxgi-screen-capture-vs-virtual-display-drivers-benchmarks), 2.8 ms @800×600 read-back (https://github.com/go-mswin/screencapture/blob/main/testdata/artifacts/PROOF-2026-08-25.txt), 0.5–2 ms GPU-side copy claim (https://github.com/wojciechowskiapp/Kaption). GDI BitBlt baseline is ~16 ms @1080p (https://learn.microsoft.com/en-us/answers/questions/1634399/bitblt-is-too-slow) and 32–55 ms in the 1440p benchmark above. → **`engineering-estimate`** (cluster of independent measurements; vendor blog + OSS test suites, not peer-reviewed). |
| E2 | **Perception — template/pixel probes** (fixed 1080p ROIs: bars, flasks, cooldown icons, UI anchors) | **≤ 1 ms** per ROI batch | 30 | OpenCV template match on 10–50 small ROIs is sub-ms to a few ms on any modern CPU. **`engineering-estimate`** (standard CV cost; confirm on target). Working PoE bots use exactly this pattern (F5). |
| E3 | **Perception — YOLOv8n/11n entity detection @640** | **≤ 5 ms** p95 (incl. pre/post) | 30 (event-throttled to 15 Hz OK) | **Published benchmark on the assumed deployment GPU**: YOLOv5n 1018.4 FPS, YOLOv8n 905.2 FPS @ RTX 4080 Laptop 12 GB (https://link.springer.com/article/10.1007/s11220-026-00898-1). YOLO11n 2.2 ms total on RTX 4090 (https://arxiv.org/html/2411.00201v1) — `verified-fact` (their workload). **CPU-only is 100–140 ms** (i7, https://pmc.ncbi.nlm.nih.gov/articles/PMC12764837/table/Tab5/) → GPU mandatory. |
| E4 | **Perception — small-crop OCR** (minimap label, tooltips, chat) | **≤ 20 ms** per crop, ≤ 3 crops/tick | 30 | Published crop-level (i9-14900K, 1 thread): Tesseract ~2 ms, PP-OCR tiny 3.5 ms, small 17 ms (https://royshil.github.io/scoresight/development/ocr-eval.html). Full-page OCR is 10–100× slower (0.36 s/page Tesseract, https://www.koncile.ai/en/ressources/paddleocr-analyse-avantages-alternatives-open-source) → **crop-first, never full-frame**. |
| E5 | **Decision — BT tick + utility scoring** | **≤ 2 ms** | 30 | BT traversal is microsecond-class; comparative Unity report ~1.2 ms/cycle for 30 agents (`engineering-estimate`, unverified blog, §2.1). Our budget includes 20–50 predicates + 5–10 utility scores. **`engineering-estimate`**. |
| E6 | **Slow goal/duty layer** | **≤ 20 ms** per run | 10 / event | A* over a known map graph + duty-script evaluation: trivial on CPU. **`engineering-estimate`**. |
| E7 | **Actuation** (SendInput) | **≤ 1 ms** | per action | SendInput is a user-mode call completing in sub-ms; the *game* processes it at its own tick. **`engineering-estimate`**. |
| E8 | **Planning LLM (optional T3)** | **1–5 s** typical, p95 up to ~24 s; **never blocks T1/T2** | 0.1–0.5 Hz / event | Remote API: GPT-4o measured 3–5 s avg, 10–40 s with RAG (Aalto thesis, E8 above); p50 2.5 s / p95 23.7 s on 70B mixed serving (https://arxiv.org/pdf/2608.04265v1). Local 7B Q4 on RTX 4080 *desktop*: ~140–150 tok/s, ~3.6–5.5 GB VRAM (https://github.com/ggml-org/llama.cpp/discussions/15013, https://specpicks.com/benchmarks/nvidia-geforce-rtx-4080) → 4080 **Laptop** ≈ 100–150 tok/s, ~1–2 s per 100-token plan. **`verified-fact`** (their measurements) → **`engineering-estimate`** for laptop extrapolation. |

### 5.2 End-to-end round trip (consumer machine)

```
capture 5 + perceive (template 1 + YOLO 5 + OCR 10 max) + decide 2 + act 1
≈ 15–24 ms p95  →  30 Hz closed loop with 33 ms period: 10–40% headroom.
```
**End-to-end capture→act ≤ 25 ms p95 at 30 Hz: `engineering-estimate`** (sum of E1–E7). This is *our* software budget; the *world* round trip is additionally 33 ms (F1) + 30–200+ ms network (F4) — the architecture must treat world state as **stale at every tick** (assume-last-known, re-verify cheaply).

**Rev-1's 60 Hz decision is not met and is not needed**: at 60 Hz the budget halves to ~16 ms, forcing GDI-class capture or dropping YOLO; the extra 30 decisions/sec change nothing against a 33 ms server tick. **Recommendation: 30 Hz.**

### 5.3 Resource budgets (steady-state, consumer machine, `engineering-estimate` unless noted)

| Resource | Budget | Basis |
|---|---|---|
| VRAM (12 GB) | PoE1 ~3–5 GB (F2/F3, low-mid settings) + YOLO tiny ~0.5–1 GB + **optional** local LLM 7B Q4 ~4–5 GB (published VRAM, E8) ≈ **≤ 11 GB** | YOLO VRAM: `engineering-estimate` (model size 7–30 MB, https://arxiv.org/html/2411.00201v1); LLM VRAM: published (E8). **LLM must be load-on-demand** — in dense combat the game spikes VRAM; the LLM is the first thing evicted. |
| RAM (64 GB) | Process ≤ 3 GB (frame ring buffer 16×8 MB + maps + data) | `engineering-estimate` |
| CPU | ≤ 15–20% of one core steady; spikes ≤ 2 cores (OCR) | `engineering-estimate` — OCR is the main CPU cost (E4) |
| GPU (shared with the game) | Capture ≈ 1–3% (E1); YOLO ≈ 5–15% of one SM slice at 30 Hz (E3); game keeps ≥ 85% | `engineering-estimate` — **must profile on the actual machine**: the game's own spikes (shader compilation, dynamic resolution — F2/F3 forum reports) are the real constraint, not our average load |
| Disk I/O | Logging: 1 frame every 10th tick @1080p ≈ 0.8 GB/h (JPEG ~300 KB) | `engineering-estimate` |

### 5.4 How to hit the budgets (concrete measures)

1. **Capture**: DXGI desktop duplication in a dedicated thread; request frames at 30 Hz (not as-fast-as-possible — `AcquireNextFrame(16 ms)`); ROI-extract the 1920×1080 game window rect, then small sub-ROIs (minimap top-left, bar row bottom, target box, chat). GDI BitBlt as fallback for window-only quirks. Never capture while the game is alt-tabbed-out (PoE lowers FPS when unfocused — F2 forum report; pause the loop instead).
2. **Perception**: dirty-ROI gating (only OCR a crop when the ROI changed, hash-diffed); YOLO pre/post on pinned CUDA memory; templates cached; no per-frame allocations (ring buffers); OCR on ≤ 3 crops/tick, queued.
3. **Decision**: single-threaded BT tick, lock-free SPSC queues between pipeline stages (capture→perceive→decide→act); blackboard is a plain struct with one writer (perceive) and readers (decide); all tiers deterministic → snapshot-replay testability.
4. **Slow layer**: event queue (zone change, duty done, plan invalid, human command), 10 Hz heartbeat max.
5. **LLM (if ever enabled)**: separate process, load-on-demand, response validated against a strict schema (Aalto: parsing failure is the #1 LLM integration bug — §2.1), results cached, staleness-checked before use (RRARA: apply only while temporally valid), full prompt/response logging.
6. **Profiling gate**: nothing is "budgeted" until measured on the deployment machine with the game at its target settings; measure p50/p95/p99 of each stage in the first two dev weeks (the F1–F7 facts make the *game's* jitter the real adversary).

---

## 6. Recommended architecture (consolidated)

```
┌────────────────────────────────────────────────────────────────────────────┐
│ T0 PIPELINE (30 Hz)  DXGI capture → ROI extract → [templates | YOLO(GPU)   │
│                       | crop-OCR] → Blackboard WorldState (lock-free)      │
├────────────────────────────────────────────────────────────────────────────┤
│ T1 REACTIVE CORE — Behavior Tree (30 Hz, ≤ 2 ms), deterministic           │
│  Selector "Safety":     death/unknown-UI/human-takeover → hard stop        │
│  Selector "Follow":     leash-follow, offset, catch-up (human intent)      │
│  Selector "Defend":     HP/flask/reflexes, target-on-human-target          │
│  Selector "Duty":       executes current T2 plan fragment (option stack)   │
│  Selector "Idle":       pose, wait                                        │
│  Utility scorer inside: target & duty selection (weights = explainable)   │
├────────────────────────────────────────────────────────────────────────────┤
│ T2 GOAL/DUTY (10 Hz / event, ≤ 20 ms): A* over map graph, duty scripts,   │
│  replan-on-invalid; declares duties to human (blackboard + chat)          │
├────────────────────────────────────────────────────────────────────────────┤
│ T3 PLANNING (event-driven, seconds) — INTERFACE ONLY in milestone 1:      │
│  impl #1 = deterministic planner; impl #2 (optional, later) = LLM          │
│  (local 7B or API), async, schema-validated, cached, stale-checked        │
└────────────────────────────────────────────────────────────────────────────┘
        Actuation: SendInput + human-priority input arbitration + jitter
        Human contract: roles declared; human input always wins; takeover < 33 ms
        Test oracle: snapshot replay (real recorded frames + state injection)
                     + scripted real-client scenarios. NOT a full pygame sim.
```

---

## 7. Challenging the Rev-1 strawman (5-layer / 60-30 Hz / sim-first)

1. **"60 Hz decision / 30 Hz perception split" — rejected.** The decision rate is set by the *world's* update rate: 33 ms server tick (F1) + 30–200 ms network (F4). Doubling decision rate doubles cost for zero world-information gain, and at 60 Hz our 25 ms software budget (E1–E7) doesn't close. **30 Hz decision, 30 Hz perception (event-gated), 10 Hz goals, event-driven planning.**
2. **"LLM planner as top layer of the stack" — demoted.** Every published LLM-in-loop result (Aalto: 3–5 s API, parsing failures; p95 ≈ 24 s planning tails; PORTAL: planning offline; RRARA: reflexes first) shows the LLM must be **async and off the decision path**. Rev-1's stack implies it *is* on the path. Fix: T3 is an *interface* first, deterministic first; LLM is a later, optional, evidence-gated occupant.
3. **"CV + YOLO + FSM" — direction right, spine wrong.** FSM as the main spine re-creates the transition explosion BTs exist to solve (Dill; ACM robotics survey). Keep CV+YOLO (they are exactly what working PoE bots use — F5), but make the spine a **BT with utility-scored selection** and option stacks for the companion/interruption problem, which a flat FSM handles badly.
4. **"Sim-first with an offline pygame simulator as test oracle" — challenged, not mandated.** The highest-risk components in AstraBot are *empirical and physical*: capture latency on the real OS compositor, CV robustness against real PoE1 frames (which shift every patch), input timing against a live client, and network-induced desync. A pygame sim validates **none** of these — it only validates decision logic, which is the *cheapest* and *most testable* part (a deterministic BT is unit-testable against synthetic `WorldState` without any sim at all). Brooks's subsumption argument is explicit: build bottom-up and **debug each layer in the real world** before adding the next (https://www.cs.ucf.edu/~lboloni/Teaching/CAP5636_Fall2023/homeworks/1987-Rodney%20Brooks-Intelligence%20without%20representation.pdf). The Aalto thesis likewise validated logic in a cheap sandbox *first* but concluded the architecture had to be stress-tested in the real-time engine (their §3–4). **Verdict: the simulator is NOT mandatory.** Use instead: (a) **snapshot replay** — record real 1080p frames + blackboard state from the live client; replay deterministically through perception+decision; this is a *real-data oracle*, far stronger than a pygame sim; (b) a handful of **scripted real-client scenarios** (combat, death, stash, zone change, human takeover) run manually; (c) pure unit tests for BT/utility logic against synthetic state. A pygame-style sim can be revisited *only if* snapshot replay + real scenarios prove insufficient for a specific regression class. **`hypothesis`** (architectural judgment, well-grounded but untested on this project).

---

## 8. Open questions

1. **ToS posture**: GGG's stated position is "no third-party software in relation to PoE" (F6). What is the acceptable risk boundary for a *companion* character on live PoE1 accounts, and does read-only input-hook usage (human-activity detection, §4.5) change the profile? → needs a product/legal decision, not an engineering one.
2. **PoE1 input pipeline details**: does GGG's server-side detection treat `SendInput`-injected (LLKHF_INJECTED-flagged) input differently? PoE2 uses EAC (which does inspect injection flags — https://github.com/EntityRealm/EACKernelReversal/blob/main/EAC_Kernel_Driver_Complete_Analysis.md); PoE1's behavior is undocumented → **unresolved**.
3. **Fixed-ROI assumption**: does PoE1 at 1920×1080 windowed-fullscreen + default UI scale keep all UI anchors at stable pixels across patches? 16:10 scaling bugs exist (F3) → verify empirically on the deployment machine (assumption until then).
4. **F7 verification**: confirm PoE1 has no map-ping/marker channel; if not, chat-OCR command parsing must be the coordination channel (and its reliability measured).
5. **Dataset for YOLO**: how many labeled PoE1 frames (across lighting/build/league visual changes) are needed for a robust tiny model, and how often does patch churn invalidate it? (No public benchmark found → **unresolved**.)
6. **Deployment machine FPS**: what does the game actually sustain in dense combat on the *actual* deployment rig at target settings (forum reports show wild variance, F2/F3)? This gates the capture-ROI and YOLO-Hz decisions.
7. **Template-vs-detector split**: which perception features empirically need YOLO vs templates? (Decide by A/B on real frames, not by preference.)
8. **Human-activity detection latency**: can the input hook + arbitration deliver < 33 ms takeover reliably under Windows scheduling jitter?

---

## 9. Recommendations (milestone-1, ordered)

1. **Adopt the 3-tier hybrid** (§6): 30 Hz deterministic BT core / 10 Hz goal layer / event-driven planning interface. No LLM on any hot path in milestone 1; T3 implemented with deterministic code first.
2. **Build the snapshot-replay harness before most gameplay logic**: recorder (real frames + blackboard dump + input log) → deterministic replay. This is the test oracle that replaces the pygame sim (Rev-1 challenge §7.4).
3. **Lock the deployment contract first**: 1920×1080 windowed-fullscreen, VSync off, target FPS, low-mid graphics; capture the full ROI map; validate §8.3/§8.6 on the real machine in week 1.
4. **Perception stack**: templates + pixel probes by default; YOLOv8n/11n (GPU, ≤ 5 ms) added per feature only where templates measurably fail; crop-OCR (≤ 20 ms) for text; dirty-ROI gating throughout.
5. **Human-coordination contract**: declare roles; human-priority input arbitration; soft/hard stop + resume handshake (§4); "unknown state ⇒ yield" safety floor first in the BT.
6. **Budget discipline**: pin every number to the consumer machine; p50/p95/p99 profiling of each pipeline stage is a *gate* before any component sign-off; VRAM ceiling 11 GB with LLM load-on-demand.
7. **Log everything from day 1** (frame + state + decision + action): replay debugging, ToS-risk auditability, and the dataset that would later justify ML/LLM components.
8. **Revisit ML/LLM only with evidence**: a component earns promotion only after a documented failure class that conventional code cannot cover (and an A/B measurement showing the promotion meets the §5 budget).

---

## 10. Risks & caveats

- **ToS/account risk (highest)**: GGG states no third-party software (F6). PoE1 has no kernel AC, so detection is server-side/behavioral and *undocumented* — injected input is OS-visible (`LLKHF_INJECTED`). Long-run ban risk: **unresolved**; mitigate with authorized testing posture, default-off, and full logging.
- **All consumer-machine performance numbers are extrapolated** from benchmarks on similar (often desktop) hardware until profiled on the actual deployment rig (E1–E8). The single exception is the YOLO benchmark *on the exact assumed GPU* (E3, published).
- **CV brittleness**: every client patch can shift textures/positions → need drift detection (template-confidence watchdog) and a fast template-update workflow.
- **LLM non-determinism**: parsing failures and multi-second p95 tails are documented (Aalto; arXiv 2608.04265) — LLM output must never be trusted without schema validation + staleness check, and never on the hot path.
- **VRAM contention in 12 GB**: game + YOLO + optional LLM is tight in worst case (dense combat + shader compiles); LLM must evict gracefully.
- **Network instability** (F4, 30 → 200+ ms observed): any assumption that "my decision took effect" can be wrong; the architecture treats the world as stale every tick and re-verifies.
- **33 ms tick is community-documented, not GGG-official** (F1) — treat as high-confidence but re-verify if GGG publishes otherwise.
- **PoE1 UI scaling quirks** (F3, 16:10 bugs) may break fixed ROIs on some displays.
- **Deployment hardware is a stated assumption** (Win11 / 4080L / 64 GB); if the actual rig differs, §5 budgets must be re-derived before sign-off.

---

## 11. Source register (status summary)

Authoritative architecture/robotics: Dill (Game AI Pro ch.5) http://www.gameaipro.com/papers/structural-architecture-tricks-of-the-trade.html · ACM BT survey https://dl.acm.org/doi/10.1016/J.ROBOT.2022.104096 · Isla 2005 http://www.gamasutra.com/view/feature/130663/gdc_2005_proceeding_handling_.php · Brooks 1991 https://www.cs.ucf.edu/~lboloni/Teaching/CAP5636_Fall2023/homeworks/1987-Rodney%20Brooks-Intelligence%20without%20representation.pdf · ThinkEngine https://ieee-cog.org/2022/assets/papers/paper_119.pdf · AAAI unified behavior framework https://cdn.aaai.org/ojs/12964/12964-52-16481-1-2-20201228.pdf · AAAI behavior multi-queues https://cdn.aaai.org/ojs/12350/12350-52-15878-1-2-20201228.pdf · Game Programming Gems 7 (AI section) https://gaoyichao.com/Xiaotu//papers/Game%20Programming%20Gems%207.pdf
LLM-in-loop: Aalto thesis https://aaltodoc.aalto.fi/server/api/core/bitstreams/59c4055a-625f-4ff0-bb9f-09897fcc5851/content · PORTAL https://arxiv.org/html/2503.13356v1 · RRARA https://arxiv.org/html/2506.07223v2 · LLM planning latency study https://arxiv.org/pdf/2608.04265v1 · plan-and-execute pattern https://www.genaipatterns.dev/patterns/agents/plan-and-execute
Human-agent teaming: PMC teaming review https://pmc.ncbi.nlm.nih.gov/articles/PMC13189778/ · Flip Co-op https://arxiv.org/html/2509.09281 · Sliding Autonomy https://www.roboticsproceedings.org/rss02/p03.pdf · Levels of Autonomy https://arxiv.org/html/2506.12469v1 · Falcone https://cdn.aaai.org/ocs/10224/10224-45245-1-PB.pdf
PoE1 facts: PCGamingWiki https://www.pcgamingwiki.com/wiki/Path_of_Exile · PoE Wiki FAQ https://www.poewiki.net/wiki/Guide:Frequently_asked_questions · PoE Wiki Tincture (tick) https://www.poewiki.net/wiki/Tincture · forum tick thread https://www.pathofexile.com/forum/view-thread/3419792 · forum windowed FPS https://www.pathofexile.com/forum/view-thread/3711733 · forum latency https://www.pathofexile.com/forum/view-thread/3902355 · forum ToS/AC https://www.pathofexile.com/forum/view-thread/3886186 · OnARM AC landscape https://www.onarm.net/anti-cheat · PoE bots https://github.com/luceCoding/poe-bot · https://github.com/seokhohong/PathOfExile · https://nicholastsmith.wordpress.com/2017/07/08/a-deep-learning-based-ai-for-path-of-exile-a-series/ · minimap/A* ecosystem (PoE2, pattern evidence) https://github.com/RYAN4237/D4 · https://github.com/FurkanCodes/POE2Radar · map tooling https://github.com/PathOfBuilding/poe-tooling
Performance: capture https://sudarsan.net.in/blog/directx-dxgi-screen-capture-vs-virtual-display-drivers-benchmarks · https://github.com/go-mswin/screencapture/blob/main/testdata/artifacts/PROOF-2026-08-25.txt · https://learn.microsoft.com/en-us/answers/questions/1634399/bitblt-is-too-slow · https://github.com/wojciechowskiapp/Kaption/blob/6d2115c9/GI-Subtitles/Services/Capture/DxgiScreenCapture.cs · YOLO-on-4080-Laptop https://link.springer.com/article/10.1007/s11220-026-00898-1 · YOLO11 benchmark https://arxiv.org/html/2411.00201v1 · YOLO device comparison https://pmc.ncbi.nlm.nih.gov/articles/PMC12764837/table/Tab5/ · OCR crops https://royshil.github.io/scoresight/development/ocr-eval.html · OCR CPU https://www.koncile.ai/en/ressources/paddleocr-analyse-avantages-alternatives-open-source · local LLM https://github.com/ggml-org/llama.cpp/discussions/15013 · https://specpicks.com/benchmarks/nvidia-geforce-rtx-4080 · https://localai.computer/leaderboard
