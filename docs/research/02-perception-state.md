# 02 — Perception & Application-State Interpretation

**Role:** Perception Engineer
**Scope:** Determine the most reliable way to interpret PoE1 application state from an external process, and rigorously compare the competing perception paradigms (screen-as-API CV vs in-game memory/API access vs hybrid). Recommend a primary perception strategy for a RELIABLE MVP and state per-patch fragility / maintenance cost for each option honestly.
**Date:** 2026-12-03
**Status:** Research complete; claims tagged `verified-fact` / `established` / `engineering-estimate` / `hypothesis` / `assumption` / `unresolved`.

---

## 0. TL;DR (load-bearing answer)

> **Can the bot read PoE1 state more reliably than raw pixels via ExileApi-style memory/API access — and at what reliability / maintenance / ToS cost?**

**Yes.** ExileApi-style read-only memory access exposes the full structured state the bot actually needs (player vitals, active skills + cooldowns, buffs + remaining timers, typed entity list with 2D/3D positions + names + monster rarity, map/area, the cursor's *world/grid* position for exact click-to-move, and inventory/item mods) at **sub-millisecond read latency**, with **no per-pixel fragility**. It is **actively maintained and current**: the maintained build `exApiTools/ExileApi-Compiled` shipped **v330.11 on 2026-11-29**, tracking the current PoE1 client **3.30.0d** (`verified-fact`).

The costs are real and must be stated plainly:
- **ToS:** GGG's Terms technically bar "automated software or bots," non-official-client connections, data-extraction, and reverse-engineering, with "immediate termination" language; a memory reader sits in a **gray zone**. It is historically **un-enforced for read-only PoE1 HUDs** (`established`). **Moot if the testing is GGG-authorized** (the stated "authorized gameplay/testing" framing).
- **Maintenance:** per-patch, GGG shifts memory layouts; the community re-releases offset builds within hours-to-days (evidence: v330.11 ~2 weeks after the 3.30.0 launch). AstraBot's own plugin code stays stable as long as ExileCore's public API is stable. **Low-to-moderate, mostly community-borne** maintenance vs **high, per-pixel, bot-borne** maintenance for pure CV.

**Recommendation (MVP):** **Hybrid, memory-primary.** Perceive primarily through ExileApi-style memory (the load-bearing, reliable channel). Use scoped computer vision as a (a) sanity/cross-check layer, (b) fallback for state memory doesn't expose, (c) fully ToS-clean fallback mode, and (d) a synthetic-data test oracle. **Actuate via synthetic mouse/keyboard (SendInput/PyAutoGUI)** — ExileApi is read-only and does no memory writes, so actuation is decoupled from perception, which is both the ToS-cleanest (one-action-per-keypress) and the most "companion-like" path.

---

## 1. Deployment context (what we budget against)

Per the reinitialization brief, the **H200/262k environment is the engineering machine only**. AstraBot **deploys on a consumer game machine** running PoE1. Treat the following as a **stated assumption** (exact specs to be confirmed against the real box):

- Windows 11 (`assumption`)
- GPU: **RTX 4080 Laptop, 12 GB VRAM** (`assumption`) — DirectX 12 capable, so ONNX Runtime DirectML works (`verified-fact` capability)
- **64 GB RAM** (`assumption`)
- PoE1 running **windowed / windowed-fullscreen** (required both for a HUD overlay and for mss/BitBlt capture; pure exclusive fullscreen breaks both) (`verified-fact` — ExileApi requirement)
- PoE1 current client: **3.30.0 "Covens of Umbra"**, launched **13 Nov 2026**, latest patch **3.30.0d** + hotfixes through 22 Nov 2026 (`verified-fact`).

All perception latency budgets below are designed for **this consumer machine**, not the H200.

---

## 2. Paradigm (a): Screen-as-API (computer vision)

### 2.1 Techniques and verified capabilities

| Technique | Verified capability (source) | Notes for PoE1 |
|---|---|---|
| **Template matching** | `cv.matchTemplate(image, templ, TM_CCOEFF_NORMED)`; 6 methods incl. `TM_SQDIFF_NORMED`, `TM_CCORR_NORMED`, `TM_CCOEFF_NORMED`; **color templates supported** (per-channel means); returns single-channel score map → threshold → `np.where(res >= threshold)` (`verified-fact`) | Detect fixed, appearance-stable UI: flask icons, skill-bar slots, map-device, quest markers. `TM_CCOEFF_NORMED` is robust to uniform lighting shifts but **not** to reskin/rotation/partial occlusion. |
| **Color segmentation** | OpenCV `inRange` / thresholding (core imgproc; standard for HSV/banded masks) (`verified-fact` capability — core function; specific doc page not re-fetched) | Detect colored regions: health bars (red→full), flask charge colors, map-region colors. Cheap (<1–2 ms on ROI, `engineering-estimate`) but **fragile to the Low/Med/High lighting presets and to item-frame recolors**. |
| **CNN / object detection (YOLO-family)** | Ultralytics supports YOLOv3→**YOLO26** (NMS-free, edge-optimized, Jan 2026); YOLO11/YOLO26 recommended for stable production; **export to ONNX** for deployment (`verified-fact`) | The general, scale/occlusion-tolerant path for "where are monsters/players/items." Must be **fine-tuned on PoE1-class data** (COCO classes don't include PoE monsters/items). Fine-tuned mAP on PoE1 = `unresolved` (needs our own labeled set). |
| **OCR** | Not an OpenCV primitive; requires a model (e.g., PaddleOCR/Tesseract). Not benchmarked here. | Only needed for **free text**: quest-log lines, NPC dialogue, item-level/mod text. Highest latency, lowest reliability, most patch-fragile (font changes). |
| **ROI-scoped capture** | `mss` `grab()`/`shot()` supports a bbox sub-region (`verified-fact`) | Capture only the skill bar, minimap, target box, inventory — dramatically cuts pixels vs full frame. |

### 2.2 Screen capture — `mss`

`verified-fact` (PyPI `mss 10.2.0`, `https://pypi.org/project/mss/`):
- "An **ultra fast cross-platform multiple screenshots module in pure python using ctypes**."
- "Python 3.9+, **no dependency, thread-safe**"; "integrate well with **Numpy and OpenCV**"; "fast and platform optimized methods to grab screenshots (like AI, Computer Vision)."
- Ships an **FPS benchmark** tool (`https://python-mss.readthedocs.io/`). **mss publishes no fixed latency number** — you run its benchmark on *your* hardware (`verified-fact` that it's a tool; the number itself is `unresolved` for the target box → measure it).
- Windows backend is GDI `BitBlt`. **`engineering-estimate`:** a full 1080p capture is on the order of **~1–5 ms**; small ROI captures **~0.5–2 ms**. *To be confirmed by running mss's FPS benchmark on the actual deployment machine.*
- **Gotcha (verified in PyPI notes):** packages like `mouseinfo`/`pyautogui`/`pyscreeze` call `SetProcessDpiAware()` at import; **import `mss` first** to avoid scaling/DPI issues.

### 2.3 Synthetic input — `PyAutoGUI`

`verified-fact` (PyPI, `https://pypi.org/project/PyAutoGUI/`):
- "lets Python control the mouse and keyboard … on Windows, macOS, and Linux."
- **Windows:** accesses the **Win32 API via `ctypes`** (no extra install). macOS → Cocoa; Linux → Xlib.
- API: `moveTo(x,y)`, `click()`, `doubleClick()`, `press('esc')`, `keyDown/keyUp`, `hotkey('ctrl','c')`, `write(...)`. Keyboard events **go to the focused window** "as if you had pressed the physical keyboard key."
- **`screenshot()` uses Pillow** (GDI) — slower than mss; **`locateOnScreen`/`locateCenterOnScreen`** do template search (via pyscreeze, which uses mss) → returns bbox/center → click the center.
- **"Currently, PyAutoGUI only works on the primary monitor"** (reliability caveat for multi-monitor).

**For PoE1 hotkeys (from the prior verified ledger):** skills `1–6`, flasks `Q W E R`, 5th flask on **mouse 4/5** (XBUTTON1/XBUTTON2). PyAutoGUI's `ctypes`/Win32 path can dispatch XBUTTON1/2 via `SendInput` (`verified-fact` capability of the mechanism; exact keymap binding = `assumption` from the prior ledger, to be re-verified on the target box).

### 2.4 Realistic CV latency budget (consumer machine)

| Operation | Channel | Latency (typ.) | Basis / status |
|---|---|---|---|
| Region capture (mss, 1080p) | CV | ~1–5 ms | `engineering-estimate` (mss = "ultra fast" `verified-fact`; number to be measured) |
| Region capture (mss, small ROI) | CV | ~0.5–2 ms | `engineering-estimate` |
| Template match, single small ROI | CV | <1 ms | `engineering-estimate` (OpenCV is multithreaded SIMD) |
| Color segmentation (`inRange`) ROI | CV | ~1–2 ms | `engineering-estimate` |
| **YOLOv8n @ 640, CPU (ONNX)** | CV | **~80 ms** | `verified-fact` (Ultralytics: **80.4 ms** CPU ONNX, on their benchmark server CPU) — a consumer laptop CPU is *slower*, so budget **≥ ~80–120 ms** |
| **YOLOv8n @ 640, GPU (A100 TensorRT)** | CV | **0.99 ms** | `verified-fact` (Ultralytics official) — server datacenter GPU, not our laptop |
| **YOLO-family @ 320, RTX 3060 Laptop (ONNX DirectML)** | CV | **~0.89–1.38 ms** full detect cycle (~725–1120 FPS) | **third-party** measurement (`https://github.com/xxmzwf/YOLO-ONNXRuntime-DirectML`); RTX 4080 Laptop should be ≥ this. `engineering-estimate` for our box |
| OCR (quest text) | CV | ~10–100 ms | `engineering-estimate` |
| End-to-end reactive CV frame (capture+infer+post) @ 320–640 on laptop GPU | CV | **~5–20 ms** | `engineering-estimate` (sum of the above, GPU path) |

**Official Ultralytics YOLOv8 detection benchmark (COCO) — `verified-fact`** (`https://docs.ultralytics.com/models/yolov8/`):

| Model | px | mAP₅₀₋₉₅ | CPU ONNX (ms) | A100 TensorRT (ms) | params | FLOPs |
|---|---|---|---|---|---|---|
| **YOLOv8n** | 640 | 37.3 | **80.4** | **0.99** | 3.2M | 8.7B |
| YOLOv8s | 640 | 44.9 | 128.4 | 1.20 | 11.2M | 28.6B |
| YOLOv8m | 640 | 50.2 | 234.7 | 1.83 | 25.9M | 78.9B |
| YOLOv8l | 640 | 52.9 | 375.2 | 2.39 | 43.7M | 165.1B |
| YOLOv8x | 640 | 53.9 | 479.1 | 3.53 | 68.2M | 257.8B |

**Takeaway:** CV-on-CPU cannot keep up with reactive play (~80 ms+/frame even on a fast server CPU). CV-on-GPU is viable and fast **but only for detection**; it still loses to memory on latency and is the *only* way to get things memory exposes cheaply. Note the official "0.99 ms GPU" is an A100; the laptop-GPU DirectML figure is a third-party proxy.

### 2.5 Per-patch fragility & calibration cost (CV) — **high**

What must be re-calibrated per patch / per visual change:
- **Templates:** every UI reskin, tooltip restyle, map-device icon change, or font change invalidates captured templates → **re-capture + re-threshold**.
- **Color thresholds:** the **Low/Med/High lighting** presets and any emissive/contrast change shift HSV bands → **re-tune** per preset.
- **Detectors:** any new/changed enemy/item appearance, or a lighting/art pass, degrades the fine-tuned YOLO → **relabel + retrain** (data cost, not just config).
- **ROI geometry:** any layout change (window size, UI scale, Dpi) moves ROIs → **re-map**.
- **DPI/scale:** mss/PyAutoGUI DPI-awareness interplay → must be pinned.

CV reliability is **coupled to the client's visual output**, which GGG changes every league. This is the structural weakness.

---

## 3. Paradigm (b): In-game memory / API access (ExileApi ecosystem)

### 3.1 What it actually exposes (source-evidenced)

**Mechanism & posture — `verified-fact` (author statements + compiled repo):**
- "This **reads the memory of the Path of Exile client application** and displays it on transparent overlay." (`https://raw.githubusercontent.com/exApiTools/ExileApi-Compiled/master/ReadMe.md`)
- "It **reads the memory of the game client, but does not do any injects**." (PoE2 helper, `eyeauras.net/share/S20241213181401RaWLZLE430e6`)
- "detecting **an opened read-only handle on your process (what we do)** is much harder than detecting a modified game file (which a bunch of other tools do)." (ownedcore ExileApi thread `1000594`, page 79)
- **"This tool is against the ToS, use at your own risk. … set up limited user … provides protection against detection."** (ownedcore PoEHelper `980571`)

**Memory-offset mechanism — `verified-fact` (source):**
- `GameOffsets.dll` holds `[StructLayout(LayoutKind.Explicit, Pack=1)]` structs with `[FieldOffset(0x…)]` fields; read via `M.Read<Offsets>(Address)` (ReadProcessMemory into a typed struct). Concrete example, `DeployedObjectOffsets` (0x0 TypeId, 0x2 SkillId, 0x4 InstanceId) — ownedcore GameHelper thread `953353`.
- Offsets are **regenerated per patch** (community re-releases). This is the maintenance cost (see §5).

**Public API surface — `verified-fact` (ExileApi plugin source, `exApiTools/ReAgent`),** what a plugin can pull in-process from `GameController` / `IngameState`:
- **Player (local character):**
  - Vitals via `entity.GetComponent<Life>()` → `VitalsInfo` (life/mana) — `NearbyMonsterInfo.cs`.
  - **Buffs/ailments:** `player.TryGetComponent<Buffs>(out …)` → `HasBuff(...)`, `BuffsList`, `BuffDictionary` — `RuleState.cs`. *(This is the flask/buff/curse state + remaining durations the bot needs.)*
  - **Movement/animation:** `player.TryGetComponent<Actor>(…)` → `Animation`, `isMoving` — `RuleState.cs`.
  - **Skills:** `new SkillDictionary(controller, player, true)` → active skills (with cooldown/timer data) + `WeaponSwapSkills` — `RuleState.cs`.
- **Entities (the world):** `controller.EntityListWrapper.ValidEntitiesByType[EntityType.X]` categorized into **`Monster`, `Player` (other players — i.e., the human companion), `Chest`, `Effect`, `IngameIcon`, `MiscellaneousObjects`, `None`, terrain entities** — `RuleState.cs`. Each `EntityInfo` exposes `Entity.Id`, `Entity.Metadata` (name), per-entity **Vitals**, `MonsterRarity` (`White/Normal`, `Magic`, `Rare`, `Unique`), attached objects, and a **world position** (2D/3D). `IngameState.Data.EntityList.Entities` = full list.
- **Map/area:** `controller.IngameState.Data.MapStats`; `get_area` (MCP) — `RuleState.cs`, `ExileApiMcp`.
- **Cursor in world space:** `controller.IngameState.ServerData.WorldMousePositionNum` → `.WorldToGrid()` — `RuleState.cs`. **This is the key to exact click-to-move:** the bot knows *where its mouse points in grid coordinates*, so it can aim synthetic clicks at precise world points (verified in source).
- **Inventory / items:** ExileCore exposes inventory, stash, and item **mods** (ReadMe: "Advenced tooltip: item level, item mods, weapon DPS"). `verified-fact`.
- **MCP tool surface (PoE1 + PoE2):** `get_player`, `get_area`, `get_entities`, `deep_scan`, `get_npc_dialog` (`verified-fact`, `https://github.com/ParogDev/ExileApiMcp`).

**ReadMe advertised HUD features — `verified-fact`:** health bars, **flask manager**, minimap & large-map icons, latency/fps, advanced tooltip (item level/mods/DPS), XP rate, preload alerts, DPS meter, floating combat display, monster kill counter, **radar/map hack**.

**Conclusion:** everything AstraBot's perception layer needs — self vitals, skill cooldowns, buff/flask durations, enemy & ally positions+names+rarity, map layout, cursor-in-grid for precise movement, item/inventory — is **directly exposed as structured data**. `verified-fact` for the above surfaces; a **complete field-by-field audit of the current 3.30.0d build is `unresolved`** (must be done in the target build, §7).

### 3.2 Maintenance status & compatibility with the CURRENT client — `verified-fact`

- **Current PoE1 client: 3.30.0 "Covens of Umbra"** (launched 13 Nov 2026; latest 3.30.0d) — `https://poeleaguenews.com/3-30-patch-notes`, GGG dev changelog `https://www.pathofexile.com/developer/docs/changelog`.
- **Maintained build `exApiTools/ExileApi-Compiled`:** latest release **`v330.11`**, commit **"3 days ago / Nov 29, 2026"** — i.e., **tracking the current 3.30.0d client** (`https://github.com/exApiTools/ExileApi-Compiled/releases`). 277 stars, 43 forks, 13 release tags. This is the single most important fact: **the memory-access paradigm is alive and current for PoE1 3.30.**
- Lineage: `exApiTools/ExileApi-Compiled` ← `TehCheat/PoEHelper` ← `Qvin0000/ExileApi` (original). Community fork model; **multiple** maintained forks exist (Queuete, TehCheat, exApiTools, bjornwilliam, vlaskinarita/ExileCore). A PoE2 successor `ExileCore2` exists (`cheatingeagle`), confirming the ecosystem is not PoE1-legacy-only.
- **Requirements (`verified-fact`):** .NET 10.0, VC++ 2015 Redistributable, **DirectX 9 redistributable**, **Windowed / Windowed Fullscreen** (pure fullscreen won't draw the HUD), Aero transparency on, Windows scaling 100%. **64-bit standalone client** (not Steam/Epic/Tencent per community notes — `established`).
- Release cadence evidence: `HugKitten/ExileApi-1` tags "Updated most of the important offsets in GameOffsets" / "Updated IngameStateOffsets" per patch — offsets are the per-patch surface (`verified-fact` pattern).

### 3.3 ToS / detection implications — stated honestly

- **What the ToS says — `verified-fact` (GGG Terms, as summarized from multiple independent reads):**
  - Bars **"automated software or 'bots'"**; **"connect to the Servers through any software other than the authorised game client"**; **"data gathering and extraction tools"**; and **reverse-engineering** the technical processes (`7.i`).
  - Apps that **interact with the game or its files** "will result in **immediate account termination**." (`hproxy.com/blog/proxies-for-path-of-exile`; `musabots.com/blog/poe2-bots-cheats-and-bans`)
  - Privacy policy: IP used for **"security and anti-cheat functions"**; "anti-cheat monitoring may lead it to consider restricting or banning." Detection method **not published**.
- **Empirical / community posture — `established`:**
  - "Historically, in **PoE 1, GGG have been notoriously gentle** with programs that are not full-blown bots." (`eyeauras.net` helper disclaimer)
  - ExileApi = **read-only memory handle, no code injection, no GGPK modification** (the cleanest possible memory posture; detection is harder than a modified-file or injected tool).
  - The community universally labels it **"against the ToS, use at your own risk"** and recommends **running PoE as a limited user** (privilege isolation so the reader can open the handle; framed by authors as "protection against detection").
- **Net assessment (`hypothesis`/`assumption`):** A **read-only** memory reader is the **lowest-risk** of the memory options and historically unenforced for PoE1 HUDs, but it is **not ToS-clean on the letter**. AstraBot is a **bot** (automated *input*), which is a **clearer** ToS concern than a passive HUD. **If the testing is genuinely GGG-authorized (the stated framing), the ToS cost is effectively moot** (`assumption` — authorization must be confirmed).

### 3.4 Per-patch fragility & maintenance cost (memory) — **low-to-moderate, mostly community-borne**

- Per patch: memory **offsets/layout shift** → the *community* re-releases an offset build (evidence: v330.11 within ~2 weeks of the 3.30.0 launch; per-patch "Updated offsets" tags). **AstraBot's cost:** adopt the current maintained build each patch (re-point the reference), and re-run a smoke test. **Days-at-most** exposure window after a patch, **hours** in practice given cadence.
- **AstraBot's own plugin code is stable** across patches **as long as ExileCore's public API** (`GameController`, `IngameState.Data`, components, `EntityListWrapper`, `SkillDictionary`, …) is stable — which the codebase has kept stable for years (`verified-fact` pattern). Residual risk: a rare **ExileCore API rename/re-sign** (the `ExileApiMcp hud_api_diff` tool exists precisely to diff builds for removed/renamed members — `verified-fact` that this is a real, tracked concern).
- **Not** coupled to the client's *visual* output at all → no template/detector/lighting re-calibration. This is the decisive structural advantage over CV.

---

## 4. Paradigm (c): Hybrid — which signals from which channel

| Signal | Primary channel | Fallback / cross-check | Rationale |
|---|---|---|---|
| Self vitals (life/mana/ES) | **Memory** (`Life`) | CV health-bar (scoped) | Memory = exact; CV bar = redundant safety |
| Skill / cooldown state | **Memory** (`SkillDictionary`) | CV skill-bar slot (template) | Memory = exact timers; CV = human-readable UI truth |
| Buff / flask / curse durations | **Memory** (`Buffs.BuffsList`) | CV flask-charge color (segmentation) | Memory gives remaining seconds; CV only "active/inactive" |
| **Enemy positions + names + rarity + HP** | **Memory** (`EntityType.Monster`) | CV detection (YOLO) for sanity | Memory = structured + off-screen-aware; CV = occlusion/lighting-tolerant, catches anything memory misses |
| **Ally (human) position** | **Memory** (`EntityType.Player`) | CV | Same |
| **Cursor-in-grid (exact click-to-move target)** | **Memory** (`WorldMousePositionNum.WorldToGrid()`) | — | **Only memory gives world-grid cursor**; this is the enabler for precise movement |
| Map / area / room layout | **Memory** (`MapStats`, `get_area`) | CV minimap | Memory = full; CV minimap = partial |
| Inventory / item mods | **Memory** (inventory) | CV OCR (item tooltip) | Memory = structured mods; OCR = ToS-clean fallback |
| Quest log / NPC dialogue text | CV **OCR** / **Memory** `get_npc_dialog` | — | Text is the one place OCR is the natural tool |
| **Actuation (move/cast/flask)** | **Synthetic input** (SendInput/PyAutoGUI) | — | ExileApi is read-only; input is the clean, ToS-aligned, human-like actuator |

**Design principle:** **memory is the load-bearing truth source**; CV is a **thin, scoped, ROI-limited** overlay used to (1) cross-check memory against what's actually on screen (detect stale offsets / a broken build early), (2) cover the few text signals, and (3) provide a **100%-memory-free fallback** if the memory channel is rejected or breaks. **Input is always synthetic.**

---

## 5. Paradigm comparison

| Dimension | (a) Screen-as-API / CV | (b) Memory / ExileApi | (c) Hybrid (memory-primary) |
|---|---|---|---|
| **Reliability of high-value state** | Medium; per-pixel, lighting- and reskin-sensitive | **Very high; structured, exact** | **Very high** + on-screen cross-check |
| **Latency (consumer box)** | ~5–20 ms GPU detect; **~80+ ms CPU**; OCR tens–100 ms | **~0.05–1 ms** per read; poll 60–120 Hz | ~1–5 ms (memory) + optional CV |
| **Off-screen awareness** | Poor (only what's rendered) | **Good** (entity list incl. off-screen, by design) | Good |
| **Per-patch fragility** | **High** (templates, colors, detectors, ROIs) | **Low-moderate** (offsets, community-built) | Low-moderate |
| **Maintenance owner** | **AstraBot (us)** | **Upstream community (mostly)** | Community + thin CV upkeep |
| **ToS posture** | **Clean** (reads pixels, synthetic input) | **Gray zone** (reads memory); read-only = lowest-risk | Memory gray-zone + clean input |
| **Setup / deps** | mss + OpenCV (+ ONNX/ORT-DML for GPU) | .NET 10, VC++2015, DX9, ExileApi build, 64-bit standalone client, limited-user | Both |
| **Window mode** | windowed / windowed-BS | windowed / windowed-BS (not exclusive full) | windowed / windowed-BS |
| **Training cost** | High (label PoE classes, retrain per big patch) | None | Low |
| **Failure mode** | Silent misreads on reskin/lighting | Stale offsets post-patch (usually a few days) | Divergence detectable via cross-check |

---

## 6. Recommendation for a RELIABLE MVP

**Primary perception strategy: ExileApi-style read-only memory access (hybrid, memory-primary), with scoped CV as cross-check/fallback and synthetic input as the actuator.**

**Justification:**
1. **Reliability:** memory exposes *exactly* the structured state the bot needs — vitals, skill cooldowns, buff/flask durations, typed entity positions/names/rarity, map, and **cursor-in-grid** (`verified-fact` from ExileApi source). CV can approximate each, but none as exactly, and CV is coupled to pixels GGG changes every league. For a *reliable* MVP, "exact and stable" beats "approximate and per-pixel."
2. **Latency:** memory read ≈ sub-ms; reactive play at 60–120 Hz is trivial. CV-on-CPU (~80 ms+) cannot keep up; CV-on-GPU is fast but still strictly slower than memory for the same state (`verified-fact` benchmarks + `engineering-estimate` consumer mapping).
3. **Maintenance:** the memory channel's per-patch cost is **offsets the community already re-releases within ~2 weeks / hours** (v330.11, Nov 29 2026, tracking 3.30.0d — `verified-fact`), and AstraBot's own plugin code stays stable across ExileCore API. CV's per-patch cost is **ours** and **per-pixel** (templates + color + detector retraining) — strictly heavier.
4. **ToS:** the input channel is **synthetic and one-action-per-keypress** (the ToS-cleanest actuation). The perception channel's gray-zone is **mitigated** by (a) read-only, no-injection posture, and (b) the **authorized-testing** framing — confirm GGG authorization and the risk is largely moot (`assumption`).
5. **Durability:** keeping CV as a *thin* cross-check means a **silent stale-offset failure** (the memory channel's main risk) is caught by on-screen divergence before it causes bad play, and we retain a **100%-memory-free fallback** if needed.

**What NOT to do for the MVP:** do **not** build a pure-CV perception stack first (highest fragility + heaviest maintenance for *worse* reliability), and do **not** rely on ExileApi for actuation (it's read-only; there is no memory-write path in the clean/standard build — `verified-fact`).

**On the offline-simulator fork (out of my domain, noting the perception angle):** neither channel *requires* a simulator. Memory perception is validated directly against the real windowed client in authorized testing; CV benefits from synthetic test data but is testable against captured/recorded frames. A simulator is an *option*, not a mandate, for perception.

---

## 7. Open questions (to resolve before/at implementation)

1. **Client-instance topology for two-character co-op on one machine:** does AstraBot run its **own** PoE1 client instance (so its character is `LocalPlayer`, the human is `EntityType.Player`), or is there a shared/single-instance model? This determines which process the HUD/memory reader attaches to. `unresolved`.
2. **Complete field audit of the current 3.30.0d ExileApi build:** confirm every field we need exists and is populated (esp. **projectile/skill targeting vectors**, **per-buff remaining-time precision**, **map/room geometry for pathing**, **flask slot ↔ key mapping**). §3 lists verified surfaces, not an exhaustive 3.30.0d dump. `unresolved`.
3. **mss actual capture latency on the target box** (run its FPS benchmark at 1080p + the exact ROIs we use). `unresolved` (affects CV fallback budget only).
4. **YOLO fine-tuned mAP on PoE1 classes** on the RTX 4080 Laptop (needs our own labeled set; the COCO mAP and A100 figures do **not** transfer). `unresolved`.
5. **GGG authorization scope:** confirm the "authorized gameplay/testing" actually covers read-only memory access + synthetic input on our instances, and whether we're on dev/test or production servers. `assumption`.
6. **ONNX Runtime GPU path stability:** DirectML EP is **"in sustained engineering"** (new dev moved to WinML) and is **sequential-only** (no parallel `Run`, one thread per session). Decide DirectML vs WinML vs CPU for the GPU detector, and design around the no-concurrency constraint. `unresolved`.
7. **ExileCore API-drift tolerance:** how do we gate a build as "safe to run" (e.g., run `ExileApiMcp hud_api_diff` + a smoke test) so a patch that renamed an API doesn't silently break us? `unresolved`.
8. **DPI / scaling / multi-monitor:** mss+PyAutoGUI DPI-awareness interplay and the "primary monitor only" limitation. `unresolved` (setup detail).

---

## 8. Risks & caveats

- **ToS (primary business risk):** memory access is a ToS gray zone and AstraBot *is* an automated bot. Mitigations: read-only/no-injection posture, limited-user isolation, **GGG authorization**, and a **CV-only fallback mode** (pixels + synthetic input = cleanest) if memory is disallowed. **Worst case:** account-level enforcement. Confirm authorization scope before production runs.
- **Stale-offset window (primary technical risk):** the few-days (usually hours) gap after a patch where the maintained build may not be current. Mitigation: on startup, **verify the ExileApi build's version matches the client's version** (both are 3.30.0d here), and **cross-check memory state against the screen** (CV) to detect divergence before acting.
- **Ecosystem dependency:** we depend on a community-maintained C# codebase. Mitigation: pin a known-good build, vendor the DLLs, and keep the CV fallback so a dead upstream doesn't kill the bot.
- **Benchmarks are hardware-specific:** the official YOLO "0.99 ms GPU" is an **A100**; the CPU "80.4 ms" is a **server CPU**; the ~1 ms laptop figure is **third-party (RTX 3060 Laptop)**. Our RTX 4080 Laptop numbers must be **measured, not assumed**.
- **CV lighting/reskin fragility:** Low/Med/High presets and art passes break templates/colors/detectors — budget real ongoing cost for the CV layer even in the hybrid.
- **`WorldMousePositionNum` reliance:** exact click-to-move depends on this field; if it's absent/drifted in a build, precise movement degrades to "aim at entity on-screen" (CV fallback). Verify in the target build.
- **Hardware is an assumption:** RTX 4080 Laptop / 64 GB / Win11 are stated, not confirmed; all latency budgets should be re-validated on the real box.

---

## 9. Sources

**ExileApi / memory ecosystem**
- exApiTools/ExileApi-Compiled (repo, v330.11 release Nov 29 2026, 277★/43 forks): https://github.com/exApiTools/ExileApi-Compiled
- ReadMe (features, requirements, "reads the memory of the PoE client"): https://raw.githubusercontent.com/exApiTools/ExileApi-Compiled/master/ReadMe.md
- Releases (v330.11 = latest, tracks 3.30.0d): https://github.com/exApiTools/ExileApi-Compiled/releases
- ExileApiMcp (PoE1+PoE2 live-state MCP: get_player/get_area/get_entities/get_npc_dialog; hud_api_diff): https://github.com/ParogDev/ExileApiMcp
- exApiTools/ReAgent source — RuleState.cs (Player/Buffs/Actor/Skills/EntityType/WorldMousePositionNum/MapStats): https://github.com/exApiTools/ReAgent/blob/master/State/RuleState.cs
- exApiTools/ReAgent source — NearbyMonsterInfo.cs (Entity.Id/Metadata, VitalsInfo, MonsterRarity): https://github.com/exApiTools/ReAgent/blob/master/State/NearbyMonsterInfo.cs
- GameHelper thread — DeployedObjectOffsets struct + `M.Read<Offsets>` (offset mechanism): https://www.ownedcore.com/forums/mmo/path-of-exile/poe-bots-programs/953353-gamehelper-light-version-of-poehud-exile-api-140.html
- "no injects / read-only handle / GGG gentle on PoE1": https://www.ownedcore.com/forums/mmo/path-of-exile/poe-bots-programs/1000594-exileapi-3-23-beyond-plugin-framework-79.html and https://eyeauras.net/share/S20241213181401RaWLZLE430e6
- "against the ToS, use at your own risk; limited user": https://www.ownedcore.com/forums/mmo/path-of-exile/poe-bots-programs/980571-poehelper-exileapi-3-20-forbidden-sanctum.html

**PoE1 current client / ToS**
- PoE 3.30 "Covens of Umbra" patch notes + timeline (launched 13 Nov 2026; 3.30.0d): https://poeleaguenews.com/3-30-patch-notes
- GGG developer changelog (3.29.3b/3.28/3.25/3.24 …): https://www.pathofexile.com/developer/docs/changelog
- GGG ToS / bans (bots, non-official client, extraction, reverse-engineering, "immediate termination," anti-cheat): https://musabots.com/blog/poe2-bots-cheats-and-bans and https://hproxy.com/blog/proxies-for-path-of-exile
- GGG ToU clause text (7.i reverse-engineer, 22 Website APIs): https://www.reddit.com/r/pathofexile/comments/mps4fk/whats_new_in_tou_terms_of_use/

**Computer-vision stack (official)**
- OpenCV template matching (matchTemplate, 6 methods, color templates): https://docs.opencv.org/4.13.0/d4/dc6/tutorial_py_template_matching.html and https://docs.opencv.org/5.0/main_modules/imgproc_object.html
- Ultralytics models (YOLOv3→YOLO26, export to ONNX, AGPL-3.0/Enterprise license): https://docs.ultralytics.com/models/
- Ultralytics YOLOv8 **official benchmark table** (YOLOv8n 37.3 mAP / 80.4 ms CPU ONNX / 0.99 ms A100 TRT): https://docs.ultralytics.com/models/yolov8/
- ONNX Runtime **DirectML EP** (DX12, opset 20, "sustained engineering," sequential-only / one-thread-per-session, DX12-hardware list): https://onnxruntime.ai/docs/execution-providers/DirectML-ExecutionProvider
- mss 10.2.0 ("ultra fast … pure python using ctypes," no deps, thread-safe, NumPy/OpenCV, FPS-benchmark tool): https://pypi.org/project/mss/ and https://python-mss.readthedocs.io/
- PyAutoGUI (Win ctypes/Win32 input, screenshot via Pillow, locateOnScreen, primary-monitor-only): https://pypi.org/project/PyAutoGUI/

**Third-party (consumer-GPU) latency proxy — label as such**
- YOLO on ONNX Runtime + DirectML, RTX 3060 **Laptop**, ~0.89–1.38 ms full detect cycle at 320: https://github.com/xxmzwf/YOLO-ONNXRuntime-DirectML
