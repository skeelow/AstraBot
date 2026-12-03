# 04 — Prior Art, Testing / Instrumentation / Observability / Failure Recovery (QA & Adversarial Reviewer Report)

AstraBot — companion character for Path of Exile 1 (real, windowed client, second playable character)
Status: prior-art scout + QA/adversarial review. Scope: (a) current-state verification of every shortlisted open-source project, (b) a testable / observable / recoverable automation strategy, (c) companion-behavior patterns worth borrowing.

> **Method (all external, verified 2026-12-03).** For every project I pulled the actual repository via the GitHub REST API: repo metadata (stars, open issues, created/pushed dates, fork/parent), the commit-history tail, the release list, open issues, and the README (and, where it mattered, the `.csproj`/file tree). I did **not** rely on one-line descriptions or memory. All dates are UTC from the GitHub API.

> **HARDWARE DISTINCTION (carried from 03, §0).** H200/262k = **engineering machine only**. AstraBot **deploys on the consumer game machine**: stated assumption **Windows 11, RTX 4080 Laptop (12 GB VRAM), 64 GB RAM** — treat as a *stated assumption*, not a verified fact. Every "runs where AstraBot runs" claim below is budgeted for the consumer machine unless labeled otherwise.

**Evidence status labels** (same scheme as 02/03):
`verified-fact` = observed directly in a repo/doc/API this session. `established` = community/industry consensus. `engineering-estimate` = our derivation, needs on-target confirmation. `hypothesis` = reasoned, untested. `assumption` = taken as given / pending verification. `unresolved` = no reliable answer found.

---

## 1. (a) Prior art — project-by-project

### 1.1 Maintenance verdicts (summary table)

"Last activity" = last commit to the default branch (GitHub `pushed_at`). "Verdict" is a QA judgment, not the maintainer's.

| Project | Lang | Stars | Last commit | Releases | Open issues | PoE | Verdict | Source |
|---|---|---|---|---|---|---|---|---|
| ExileApi (core, Qvin0000) | C# | 135 | 2020-03-14 | stopped 2019 (v0.3.1-alpha) | 48 | 1 | **Core stale; ecosystem active** | github.com/Qvin0000/ExileApi |
| ExileApi 2026 plugin ecosystem | C# | (many) | 2026-11/12 | n/a | n/a | 1 | **Active (via plugins)** | github.com/SquirrelRat/* |
| nogilnick/poeai | Python/TF | 210 | 2019-02-02 | none | 0 | 1 | **Abandoned (2019)** | github.com/nogilnick/poeai |
| seokhohong/PathOfExile | Java/AHK/C | 6 | 2014-01-30 | none | 0 | 1 | **Abandoned (2014); historical** | github.com/seokhohong/PathOfExile |
| luceCoding/poe-bot | Python/OpenCV | 1 | code 2020-07; README 2025-12-02 | none | 0 | 1 | **Abandoned (code 2020); self-declared** | github.com/luceCoding/poe-bot |
| tachikoma-av/poe_bot | Python/ExileApi | 72 | 2025-02-21 | none | 1 | 2 (PoE1 remnants) | **WIP, stalled ~2025-02** | github.com/tachikoma-av/poe_bot |
| ruslanmv/BOT-MMORPG-AI | Python/PyTorch | 328 | 2026-09-24 | v0.2.9 (2026-09-24) | 15 | general | **Actively maintained** | github.com/ruslanmv/BOT-MMORPG-AI |
| LocalExile/LocalExile | C#/.NET 10 | 337 | 2026-12-03 | v0.7.1-beta (2026-11-29) | 107 | **1** | **Very active, high-value** | github.com/LocalExile/LocalExile |
| SnosMe/awakened-poe-trade | TS/Electron | 2641 | 2026-11-30 | v3.30.103 (2026-11-30) | 349 | 1 | **Actively maintained** | github.com/SnosMe/awakened-poe-trade |
| Lailloken/Exile-UI | AutoHotkey | 1.4k | within ~1 week | n/a | n/a | 1+2 | **Actively maintained** | github.com/Lailloken/Exile-UI |
| awdq/POE-TradeScript · ExR/ExileRacer | — | — | — | — | — | — | **UNRESOLVED — not locatable** | (see 1.12) |
| Awakener | — | — | — | — | — | 1? | **UNRESOLVED — no public repo found** | (see 1.12) |
| Armilla | — | — | — | — | — | 1? | **UNRESOLVED — no PoE repo found** | (see 1.12) |

**Headline finding (adversarial):** the prior-work ledger's shortlist is **partly unverifiable against public GitHub as of 2026-12-03.** `awdq/POE-TradeScript` and `ExR/ExileRacer` resolve to a user with **0 public repos**, a **404 org**, and **zero** search hits (see §1.12). "Awakener" and "Armilla" surfaced no public PoE repository. This is not a verdict that they don't exist — it is a verdict that **the ledger cited artifacts that no longer resolve to public, verifiable repos**, which is itself a QA finding that must be carried into the risk register.

---

### 1.2 ExileApi (C# memory-reading overlay framework)

- **What it does:** the dominant PoE1 automation substrate. A C# overlay that **reads game memory** (offsets), exposes structured game state (player, monsters, items, positions, map), and renders UI via Dear ImGui; third-party **plugins** hook into it. This is the framework nearly every serious PoE1 overlay/bot is built on. **`verified-fact`.**
- **Architecture/stack:** C#/.NET, reads memory via `ExileCore.dll` + `GameOffsets.dll`, renders with `Hexa.NET.ImGui.dll`, JSON via Newtonsoft. Plugins are compiled C# DLLs loaded by the core.
- **Maintenance — the nuanced verdict:**
  - The **public source core** I can pin to, `Qvin0000/ExileApi`, is **"private fork of PoeHud," .NET 4.8, DX11**, last commit **2020-03-14** ("Current status note"), **releases stopped at v0.3.1-alpha (2019-09-12)**, **48 open issues**, and its own README concedes *"Current version can lag and crash because i didn't test that a lot time."* → **the canonical source core is stale/unmaintained.** **`verified-fact`.**
  - **But** the ecosystem is clearly **alive in 2026**: `SquirrelRat` alone has ~25 ExileApi plugins pushed **2026-11/12** (e.g. `SyndicateHelper` ⭐11, `IncursionHelper` ⭐7, `GemShopper`, `FlaskHelper`, `DelveMapOverlay`); also `i16xaNe/*` (2026-11-27), `poplug/Beasts` (2025-11-02), `Vociferate/itemalert` (2026-10-07). These compile to **`net10.0-windows`** (current .NET 10) and reference `ExileCore.dll`/`GameOffsets.dll` via a relative `..\..\..\ExileCore.dll` path. **`verified-fact`.**
  - **Reconciliation (QA judgment):** the modern **net10 `ExileCore` runtime is distributed as a compiled DLL/release**, maintained through the plugin ecosystem, whereas the **clean public source repo is the 2020 .NET 4.8 fork.** I could **not** locate a single clean public source repo for the net10 core. So: **framework = maintained via ecosystem; the source core you would pin to is old.** Mark the "modern maintained core repo" as **`unresolved`** (it exists — plugins depend on it — but the canonical source is not cleanly findable).
- **PoE1 vs PoE2:** primarily **PoE1**; a small number of PoE2 plugins exist (e.g. `JamesCrumble/POE-2-Radar`, 2025-01-30).
- **What's genuinely reusable:** the **concept of a structured, low-latency "state layer"** (positions, HP, items, map) instead of per-frame CV; the `GameOffsets`/`ImGui` pattern; and individual plugin logic (e.g. `SyndicateHelper` strategy code). 
- **Limitations:** **memory-reading** (breaks every patch on offset changes; higher detection surface than CV-only — cross-ref 03 §F6); C#/.NET (not Python); the public source is a "dirty" fork; no clean net10 source to build/test against in-repo.
- **Verdict:** `verified-fact` (facts) / `established` (its centrality). **High relevance but high coupling** to memory offsets. Good reference; risky to depend on directly.

### 1.3 nogilnick/poeai — "Path of Exile Deep-Learning AI"

- **What it does:** an early **Python + TensorFlow** PoE1 bot. **`verified-fact`** (README + file tree).
- **Architecture/stack (from file tree):** `Bot.py` (main loop), `ScreenViewer.py` (**Windows API screen capture**), `ProjMap.py` (**3D↔2D conversion via a calibrated projection matrix**), `MovementMap.py` (**internal 3D world map** — dict of `(x,y,z)`→label {open, obstacle, item}), `TargetingSystem.py` (classifies image regions → obstacles/enemies/items/**lightning warp** for movement), `TFModel/` (pre-trained TF models). Built on the author's own `CNNC` neural-network lib (`pythonml`).
- **Maintenance:** created 2017, last commit **2019-02-02**, 0 releases, 0 open issues. **Abandoned 2019.** **`verified-fact`.**
- **PoE1.** 
- **Reusable:** the **3D-world-representation + projection-matrix** design, the clean module split (capture / project / world-map / target), and the author's **blog series** (design rationale). 
- **Limitations:** depends on the author's now-dead `CNNC` lib (README warns you must "refactor TargetingSystem"); TF v1-era; single-player farming; no live maintenance.
- **Verdict:** `verified-fact`. **Useful as a design reference** (esp. the 3D world map + projection idea); **not** usable as a running dependency.

### 1.4 seokhohong/PathOfExile — CV-only PoE1 bot (2013)

- **What it does:** ~20k-LOC **Java + AutoHotkey + C (JNI)** bot, **pure computer vision** — explicitly **no binary injection**, only screenshots + simulated mouse/keyboard. Combat in several arenas (Forest, Crossroads, Twilight Strands), navigation of the first three home bases (sell/bank/navigate). **`verified-fact`** (README).
- **Maintenance:** Apr–Jul 2013, last commit **2014-01-30**. **Abandoned.** **`verified-fact`.**
- **PoE1.**
- **Reusable / important for QA:** (1) the **CV-only, no-injection philosophy** (lowest detection surface; cross-ref 03 §F6); (2) an early **reliability datapoint** — the author reports *"got stuck perhaps once every ten minutes, forcing the bot to log out and thereby reset its location"*; (3) a **ban-risk datapoint** — *"the bot started to perform a bit too effectively and was caught by the administrators… resulting in the loss of my accounts."*
- **Limitations:** 2013 (pre-many-UI-changes), Java, effectively obsolete; author discontinued after a ban.
- **Verdict:** `verified-fact`. **Historical.** Its value is the **stuck-rate + ban data points**, which directly motivate §2's stuck-detection and detection-surface sections.

### 1.5 luceCoding/poe-bot — OpenCV + Tesseract, PoE1 route farmer

- **What it does:** a minimal **pure-CV + simulated-keypress** PoE1 farmer: moves around town → drops items at stash if inventory is full → waypoint to a farm route → farms in a **circular rotation**, picking up configured items → repeats. *"Originally a side project used to learn OpenCV and Tesseract. It is no longer maintained."* **`verified-fact`** (README).
- **Maintenance:** created 2020; last **code** commit **2020-07** (inventory/char-select), but README/setup.py touched **2025-06/2025-12**. 0 stars-ish (⭐1), 0 open issues. So: **functionally abandoned (2020), docs touched in 2025.** **`verified-fact`.**
- **PoE1.**
- **Reusable:** the **no-memory approach** (image recognition + keypresses only — *"does not read memory or inject/manipulate memory at all"*); the **route-farm loop** structure; a compact reference for OpenCV/Tesseract wiring.
- **Limitations:** tiny, single fixed route, OCR-based (fragile to UI/locale), one developer, unmaintained.
- **Verdict:** `verified-fact`. **Low value as code; confirms the CV-only pattern is viable** (cross-ref 03 §F5).

### 1.6 tachikoma-av/poe_bot — ExileApi-based, PoE2 focus

- **What it does:** *"leftovers from poe1 adapted to run for poe2… used to bot maps in poe1."* Built on **ExileApi** with the logic split into **`0_guest` / `1_host` / `hud` plugins** communicating over **TCP sockets** ("hud plugin to a tcp sockets… thx to zimmflo"). Map-botting + quest logic. **`verified-fact`** (README).
- **Maintenance:** created 2024-12-11, last commit **2025-02-21** ("some guest functions are back"), 0 releases, **1 open issue**. → **WIP, stalled ~2025-02** (last substantive work Feb 2025). **`verified-fact`.**
- **PoE2** (with a `readmes/poe1.md` for the PoE1 origins).
- **Reusable:** the **guest/host split over TCP** (game-side ExileApi plugin "host" vs. logic-side "guest") — a clean process-boundary pattern; the README's **ban-risk heuristic**: *"poe1: if <4 hours a day, ok 100%, more hours need to be tested… poe2: safe 24/7 atm."*
- **Limitations:** PoE2-first; WIP; single author; and one open issue (#12, 2025-08-29) is a bare low-effort **"scammmmmmmmm"** accusation with **no substance** — I flag it as an **unverified community concern**, not a verified scam (do not treat as disqualifying without evidence).
- **Verdict:** `verified-fact` (facts) / `hypothesis` (the "scam" concern). **Relevant for the guest/host TCP architecture and the ban heuristic**, not for the code itself.

### 1.7 ruslanmv/BOT-MMORPG-AI — active general MMORPG "watch-and-learn" bot

- **What it does:** a general **AI MMORPG bot** that **"watches how YOU play, learns from your gameplay, and then takes over"** repetitive tasks. Workflow: **record ~15 min of your screen → train a model → run the bot.** Primary target **Genshin Impact**; also New World, WoW, GW2, FFXIV, ESO. **`verified-fact`** (README).
- **Architecture/stack:** Python 3.10+, **PyTorch 2.0+**, Apache-2.0; desktop UI (Rust optional). Feature set includes Auto-Farming, Smart Navigation (A→B "without getting stuck"), Combat AI, **"Learns From You: mimics YOUR style,"** **Path Recognition (computer vision),** and — critically for us — **"Stuck Detection: Automatically escapes when trapped."** Also Gamepad-API integration and optional GPU PyTorch. **`verified-fact`** (README feature list).
- **Maintenance:** created 2021, last commit **2026-09-24**, **releases v0.2.7 → v0.2.9 (2026-08/09)**, 15 open issues. → **actively maintained (2026).** **`verified-fact`.**
- **PoE1 vs PoE2:** neither specifically — it's **general**; PoE is not in the stated primary list.
- **Reusable:** the **record-human → train → act pipeline** (the core "companion mimics the human" pattern — §3); a real, working **stuck-detection + auto-escape** mechanism (feeds §2.5); the "adaptive, gets smarter with training" framing.
- **Limitations:** Genshin-first, **not PoE-specific** (no PoE knowledge baked in); **heavy** (PyTorch training — better on the H200 engineering box than the 12 GB game machine); Windows-only; requires **human data collection** to train.
- **Verdict:** `verified-fact`. **The most relevant ACTIVE general framework** — a proof that "watch-and-learn + stuck recovery" works as a product. Do **not** assume it handles PoE out of the box.

### 1.8 LocalExile/LocalExile — from-scratch LOCAL PoE1 server (the key test-oracle finding)

- **What it does:** **a local, from-scratch server for the Path of Exile 3.29.3c / 3.29.3d client**, written in **C# (.NET 10)**, run on **127.0.0.1** — you play the **real client** against a **local, offline** server. *"It contains no game files, keys or game data. You need your own installed copy of the client."* Explicitly *"intended for local-gameplay with no internet, much like MMO Solutions (TrinityCore, AzerothCore, MangOS)."* **`verified-fact`** (README).
- **Maintenance:** created **2026-10-17**, last commit **2026-12-03** (today), **releases v0.6.0 → v0.7.1-beta (2026-11)**, ⭐337, **107 open issues**, PR #1841 in-flight. *"Built by a community of contributors working with AI agents (such as Claude Opus 5.5)."* **Very active.** **`verified-fact`.**
- **PoE1:** unambiguously **PoE1** — client 3.29.x (PoE2 uses 0.x versioning; cross-ref Awakened PoE Trade at v3.30.x confirms PoE1 is at the 3.30 patch line). **`verified-fact`.**
- **Feature coverage (from README "What works" / "Partly implemented"):** **Works** — account login/character creation/select, movement/area transitions/waypoints/portals/area instances, monster packs/magic/rare + attacks/spells/damage/loot, full stat model (life/mana/ES/resistances/armour/evasion/block/auras), progression (XP/levels/**passive skill tree**/masteries/jewels/**skill-gem XP + level-up + requirements**), item pickup/equip/move/stack/rarity/mods, flasks, NPC dialogue + vendor buy/sell, **multiplayer (parties, friends, chat, P2P trading)**, stash + hideouts. **Partly** — quest chains Acts 1–10 + Epilogue, special gem mechanics, crafting + bench, **Maps/Atlas, Labyrinth, Ascendancy, Pantheon, Delve**. **`verified-fact`.**
- **Engineering-discipline note (directly reusable):** it ships a **per-area `Status.md`** with strict **"Works / Partly working / Not working yet"** sections and a **Roadmap**, plus **explicit rules for how to update status** (one line per feature, no dates, "verified with the real client"). This is a **ready-made model for AstraBot's own coverage/acceptance documentation.** **`verified-fact`.**
- **License/ToS:** **GPL-2.0**; *"not an official GGG product… does not sponsor illegal public servers… for fun and education only."* **`verified-fact`.**
- **Reusable (this is the headline):** a **deterministic, offline, reproducible test oracle** that runs the **identical client UI** AstraBot would drive in production — i.e., it closes the simulator-fidelity gap from Rev 1. It enables **offline multi-character testing** (parties, P2P). **`verified-fact`** that it works; **`hypothesis`** (mine) that it is the best available oracle for AstraBot specifically.
- **Limitations:** (1) it is a **partial reimplementation** — Maps/Atlas/Delve/crafting are only partly done, so coverage is not 100%; (2) it **requires pinning an exact client patch** (*"Always start the game with LocalExile.exe: any other way can update the client, which breaks the setup"*); (3) **GPL-2.0**; (4) not GGG-official (fine for local/testing, but do not run as a public GGG-facing server).
- **Verdict:** `verified-fact`. **Highest-value reusable component found in this pass.** (Detail in §2.)

### 1.9 SnosMe/awakened-poe-trade — active PoE1 trade/overlay macro

- **What it does:** the canonical **PoE1 price-check / trade / chat-macro overlay** (Electron). On **Ctrl+C** it copies the item text under the cursor to the clipboard, parses it, and shows pricing; plus trade whispers, stash bulk-listing, OCR calibration, hotkeys, league/language config. **`verified-fact`** (README + official docs).
- **Maintenance:** created 2020, last commit **2026-11-30**, **releases v3.30.101 → v3.30.103 (2026-11)**, ⭐2641, **812 forks**, 349 open issues. **Actively maintained, very popular.** **`verified-fact`.**
- **PoE1.**
- **Reusable:** **windowed-client integration**, the **OCR pipeline + first-time calibration wizard** (window bounds, display scale 100%), **hotkey/chat-macro layer**, and a strong **ToS-compliance posture** (chat macros framed as "polite invites/thank-yous," no gameplay automation). The "overlay that sits over the game" UX is a useful companion-app pattern.
- **Limitations:** a **trade macro, not a gameplay bot** — it does not control movement/combat; item reading is via **clipboard/OCR**, not memory.
- **Verdict:** `verified-fact`. **High reference value for windowed-client + OCR + compliance**, not for bot logic.

### 1.10 Lailloken/Exile-UI — active PoE1+2 QoL overlay

- **What it does:** an **AutoHotkey QoL/UI overlay** for PoE1 and PoE2 (mini-maps, overlays, automation helpers). **`verified-fact`** (topic listing + repo).
- **Maintenance:** ⭐1.4k, **updated within ~1 week** (active). **`established`.**
- **PoE1 + PoE2.**
- **Reusable:** AHK overlay/window-capture patterns, the fact that a large active PoE overlay ecosystem is AHK-based (context for the PoE automation substrate).
- **Limitations:** not a bot; AHK v1.
- **Verdict:** `established`. **Context, not a dependency.**

### 1.11 Other current frameworks found (beyond the shortlist)

- **Sidekick-Poe/Sidekick** — ⭐519, companion **trade** tool for **PoE1 + PoE2** (active). `verified-fact` (topic). Reusable: read-only companion UX.
- **PoE-TradeMacro/POE-TradeMacro** — ⭐917, **AHK** price-check macro (PoE1). `verified-fact`.
- **PoB "AI agent" cluster** (read-only, **LLM/MCP**, PoE1/PoE2): `exilemoulei/pob4agents` (⭐167), `lifan-builds/poe2brain` (⭐180, PoE2), `urbanvcode/pob-agent-edition` (PoB fork + **MCP server, 27 tools**, GPL-3.0). These are **build-planner assistants** — LLM reasoning over Path of Building, **offline, slow, read-only**. They are the best **concrete evidence for "LLM only where justified"** (cross-ref 03 §2: LLM = slow async layer). `verified-fact` (repo listings).
- **Read-only PoE1 "companion apps"** that "sit over the game": `muirch/exile-companion` (⭐4, *"knows your build… answers questions… walks you through the ten acts"*), `nickolusliquori/exile-companion` (PoE1 3.30, *"Read-only toward the game"*). `verified-fact`. These are **informational companions**, not a second controllable character — important for calibrating what "companion" means in the wild (see §3).

### 1.12 The three unresolvable ledger entries (adversarial finding)

I attempted genuine resolution (GitHub user API, repo name-search, full-text search, org lookup, and web search) and could **not** locate public, verifiable repos for these:

- **`awdq/POE-TradeScript` and `ExR/ExileRacer`:** the `awdq` account exists (created 2018-12-14) but has **0 public repos and 0 followers**; the `ExR` org **404s**; `name:tradescript` and `name:exilera` searches return **nothing**; full-text "ExileRacer"/"POE-TradeScript" return **nothing**. → **`unresolved`: the ledger's specific repo paths no longer resolve to public GitHub.** (Possibilities: renamed account, made private, deleted, or imprecise ledger paths — I cannot distinguish which.) **`verified-fact`** that they are not currently public.
- **Awakener:** web + GitHub search surfaced **only** the distinct, well-known **"Awakened PoE Trade"** (SnosMe) — a **different** project (a trade macro). No public PoE bot repository named "Awakener" was found. → **`unresolved`.** I am **not** asserting Awakener is closed-source; I am asserting I **could not verify a public maintained repo under that name**, and that it is routinely **conflated** with "Awakened PoE Trade."
- **Armilla:** no PoE "Armilla" repository or bot surfaced (search returned PoB AI agents, trade tools, and an unrelated LilyPond music file `josiah-wolf-oberholtzer/armilla`, a viola-duet score, not PoE). → **`unresolved`.**

**QA consequence:** the ledger shortlist must be **re-verified against primary sources before any architectural decision leans on it.** Do not cite awdq/ExileRacer/Awakener/Armilla as authoritative prior art until re-sourced.

---

## 2. (b) Testing / instrumentation / observability / failure-recovery strategy

The single biggest prior-art result reshapes this section: **LocalExile gives AstraBot a real-client, offline, deterministic test oracle** (§1.8). That changes the test strategy from "pygame simulator as oracle" (Rev 1) to "the actual client against a local server." Everything below is built on that.

### 2.1 The test oracle: LocalExile (backbone)

**Recommendation (R1):** make a pinned LocalExile + pinned client-patch environment the **primary integration oracle**, with a thin record/replay harness on top. **`engineering-estimate`** (design; depends on LocalExile's partly-implemented areas).

Why it is strictly better than a pygame simulator for AstraBot's specific risks:
- **Fidelity:** it runs the **real client UI** at **real 33 ms ticks** (cross-ref 03 §F1) — no "sim→live" gap for perception (CV/OCR sees genuine pixels) and for latency.
- **Determinism/reproducibility:** offline, no GGG network nondeterminism, no live-account risk. **`hypothesis`** (mine, needs a LocalExile run to confirm determinism of monster spawns/loot — LocalExile's own docs separate "verified with the real client" from "partly working," so treat spawn determinism as to-be-confirmed).
- **Multi-character:** parties + P2P trading are in the "Works" list → enables **two-character offline testing** relevant to the companion goal.
- **Caveats:** pin **exact** client 3.29.3c/d (client auto-update breaks it); only test the areas LocalExile actually implements (Maps/Delve/crafting partly); GPL-2.0; local/educational use only.

**To resolve (open question):** measure LocalExile's **seed/replay determinism** (same inputs → same world) before relying on it for golden-fixture regression. If not deterministic, fall back to **input replay + state-hash checkpoints** rather than full-world replay.

### 2.2 Layered test pyramid

| Layer | What | Oracle | Determinism | Runs on |
|---|---|---|---|---|
| L0 Unit | Pure decision/FSM/policy logic (no game) | assertions + property-based (hypothesis) | **fully seeded** | CI (any) |
| L1 Golden-fixture | Replay recorded (frame, labels, state → expected action) tuples | recorded from LocalExile | seeded/replay | CI / dev |
| L2 Integration | Drive real client vs LocalExile; assert WorldState + outcomes | LocalExile (real client) | pinned env | consumer-equiv machine |
| L3 Live soak | Real GGG, limited, read-mostly; watchdogs on | production | non-det → metrics only | game machine |

**Rationale:** decision logic is pure and **seedable** → cheap, fast, exhaustive at L0. Perception + action correctness is checked against **recorded real-client fixtures** (L1) so perception regressions are caught without the network. End-to-end is checked against the **real client offline** (L2). Only L3 touches live accounts, so it is **metrics-only** (never pass/fail on a single flaky live run). **`engineering-estimate`.**

**Official testing-framework grounding (verified this session):**
- **pytest fixtures** — reusable test setup/teardown via `@pytest.fixture` and `yield` (setup→yield→cleanup), plus `@pytest.mark.parametrize` for feeding a matrix of golden fixtures and `scope=` for expensive session-scoped setup (e.g., one LocalExile env per session, not per test). `verified-fact` — https://docs.pytest.org/en/stable/how-to/fixtures.html
- **Hypothesis** — property-based testing: "write tests which should pass for **all inputs** in whatever range you describe," with an example database for **shrinking/reproducing** failures. Use it at L0 to hunt FSM/policy invariant violations (e.g., "for any WorldState, the chosen action is a legal action and never leaves a 'stuck' state on a solvable map"). `verified-fact` — https://hypothesis.readthedocs.io/en/latest/

### 2.3 Golden fixtures (the core regression artifact)

**Recommendation (R2):** every LocalExile run records a **versioned trace**: `(frame_index, captured_frame, perception_labels, WorldState, chosen_action, outcome)` → replay as **golden fixtures** parametrized through pytest. This is what makes a *real-time, perception-driven* system testable at all:
- **Perception regressions** (a patch changes a UI element) show up as a label diff on a fixed frame — caught at L1 with zero network.
- **Decision regressions** show up as a chosen-action diff on a fixed WorldState — caught at L0/L1.
- **New fixtures** are minted by running LocalExile in a scenario and recording.
Keep fixtures **versioned** with the **bot build, client patch, perception-model version, and capture resolution** (see 2.6 reproducibility). **`engineering-estimate`.**

### 2.4 Structured logging + observability

**Recommendation (R3):** emit **three unified signal types — traces, metrics, logs — per decision tick**, and attach a **run_id / correlation id** to every event so a single run is reconstructible.

- **Traces** — one span per pipeline stage: `capture → perceive → decide → act`. A stuck/frozen run becomes trivially visible (a stage whose span never completes). **`established`** (OpenTelemetry is the standard instrumentation model).
- **Metrics (the ones that matter here):** loop period + p50/p95 **capture→act latency**; per-stage latency (CV inference time, decision time, input-injection time); **stuck duration**; **frame-hash stall length**; input-action rate; death count; recovery-ladder invocation count by level; reconnect count. 
- **Structured logs** — **JSON** (not free text) with fields: `ts, run_id, run_manifest (client_patch, bot_version, model_version, seed), state_machine_state, event, stage_latency_ms`. Log **every FSM transition** as a discrete event (this is what makes replay/debugging and A/B diffing possible).

**Official grounding (verified this session):** OpenTelemetry Python SDK provides metrics, logs, and traces with instrumentation libraries and exporters — the standard way to emit all three from one process. `verified-fact` — https://opentelemetry.io/docs/languages/python/

### 2.5 Detecting & recovering from live failure (the five failure classes)

The core principle: **the FSM must be able to re-derive "where am I" from the current screen at any time** (relocalize), rather than trusting internal memory — that is what makes *any* recovery safe, and it is the single most important recovery enabler. **`engineering-estimate`.**

Wrap the running bot in an **external supervisor (watchdog)** in a separate process — the watchdog trusts nothing from the bot and enforces a **heartbeat/deadman switch**: if the bot stops emitting heartbeats, the watchdog takes over. This is the guard against the bot process itself hanging, which the bot cannot detect about itself. **`established`** (deadman-switch/watchdog pattern).

| Failure | **Detection** (independent signal) | **Recovery ladder** (escalate, each step idempotent) |
|---|---|---|
| **Stuck** | No progress for N s: position unchanged **AND** (no XP / no loot / same frame-hash), or a "stuck" FSM flag. Prior art: seokhohong *"stuck ~once / 10 min"*; BOT-MMORPG-AI has a real **"Stuck Detection: automatically escapes when trapped."** | 1) relocalize → 2) re-path to nearest waypoint → 3) move to a known **safe spot** → 4) **/hideout** or waypoint recall → 5) full relogin. Record each level as a metric. |
| **Client freeze** | Screen-hash **stall** + **no WorldState change** + (opt.) process/health check; **distinguish** from "legit idle" (a legitimate still frame) by requiring the stall to persist through an input probe (e.g., a no-op camera turn that *should* change pixels). | 1) re-focus window (Alt+Tab / SetForegroundWindow) → 2) toggle window size → 3) if still frozen, **restart client from a known LocalExile/login state** (deterministic, offline) → 4) in live mode, back out to character-select and re-enter. |
| **Disconnect** | Loss of the character window / appearance of character-select / LocalExile connection drop; network heartbeat absence. | **LocalExile (L2):** relaunch the local server — fully deterministic, no penalty. **Live (L3):** relogin, then **relocalize + resume the current goal** from the trace, not from in-memory state. |
| **Death** | Death screen / HP=0 in WorldState. | 1) recall to town/hideout (in Live) or reset spawn (in LocalExile) → 2) verify gear/level intact → 3) resume goal. In LocalExile, death is **free and instant** → use it to test death-recovery exhaustively at L2. |
| **Lag spike** | capture→act latency or frame time exceeds a budget (cross-ref 03 §F4: PoE network 30 ms normal → 200–2000 ms spikes). | 1) **drop/decimate** non-critical actions (pause cosmetic/idle behavior) → 2) disable non-critical features → 3) if sustained beyond a hard threshold, **fail-safe to a safe state** (stop moving, raise flask, /hideout) rather than acting on stale perception. Never act on a frame older than the staleness budget (cross-ref 03: decisions are **stale-tolerant**). |

**Key design rules (all `engineering-estimate`):** (i) every recovery step is **idempotent** and safe to re-run; (ii) the watchdog is **out-of-process** and trusts only heartbeats; (iii) **stuck ≠ freeze ≠ lag** — each needs a *distinct* detector (progress-absence vs. screen-stall vs. latency), because the fix differs; (iv) **detection must be independent of the thing it watches** (frame-hash + position + latency, not the bot's own "I am fine" flag).

### 2.6 A/B comparison (proving one approach beats another, with evidence)

**Recommendation (R4):** because the oracle (LocalExile) is **deterministic**, run **two policy/config variants against the identical seed and scenario** and compare **metrics, not anecdotes**: clear rate, deaths, total stuck-time, p95 capture→act latency, path length, recovery-ladder invocations. This is the *only* defensible way to answer "conventional vs ML decision layer" (03) with evidence rather than vibes, and it is what makes the "LLM only where justified" decision **testable**. **`engineering-estimate`.**
- **Reproducibility manifest (log with every run):** bot git build, client patch (LocalExile 3.29.3c/d), perception-model version + hash, capture resolution, seed, network-mode setting, and the exact fixture id. Without this, an A/B result is meaningless. **`engineering-estimate`.**

### 2.7 What this does NOT solve (honest limits)

- **Live-account risk is not eliminated by the offline oracle** — L3 still runs on real GGG; detection surface matters (cross-ref 03 §F6: PoE1 has **no kernel anti-cheat**, but GGG still does behavioral detection — seokhohong's account **was banned**, §1.4). The oracle reduces *engineering* risk, not *ban* risk.
- **Partial LocalExile coverage** means some AstraBot features (Maps/Atlas/Delve/crafting) **cannot be tested offline yet** — those fall to L3 (live) or to LocalExile feature-completion. **`verified-fact`** (coverage list) / `engineering-estimate` (planning).
- **Determinism of LocalExile spawns is assumed, not yet measured** (see 2.1 open question).

---

## 3. (c) Companion-behavior patterns worth borrowing

**Calibration finding (adversarial):** in the wild, "PoE companion" overwhelmingly means a **read-only informational overlay** (build/price/quest guidance: Awakened PoE Trade, Sidekick, Exile-UI, the PoB AI agents, `muirch`/`nickolusliquori` companions). **A second, independently controllable character that cooperates with a live human in the same session is genuinely under-explored in public art** — most PoE automation controls a *single* character. **`established`** (survey of the repos above). So there is **no drop-in prior art** for the companion-character goal; we are borrowing *patterns*, not a project.

Patterns worth borrowing (each mapped to an evidence source):

1. **"Mimic the human" (behavior cloning).** BOT-MMORPG-AI records ~15 min of **the human's own** gameplay and trains a model to **reproduce their style**. The transferable pattern: a companion that **learns the human's habits** (route, loot priority, flask usage, when to stop) rather than acting from a generic policy — i.e., **personalization as a data-collection loop**, not a hand-authored rulebook. `verified-fact` that the pattern is implemented in that project / `hypothesis` that it transfers to a second PoE character.
2. **Slow "mind" / fast "body" split.** The PoB AI agents and the `exile-companion` apps are **slow, read-only, LLM-flavored** layers that **advise**; the real-time game loop stays deterministic. This matches 03 §2's measured finding that LLM calls are **seconds with fat tails**. Pattern: the companion's *judgment* (what goal, when to engage, when to stop) can be a **slow async layer** that **emits intents**, while a **fast deterministic body** executes them frame-locked and masks all LLM delay. `verified-fact` (latency measurements in 03) / `engineering-estimate` (for our stack).
3. **Out-of-band coordination, not in-game pings.** Cross-ref 03 §F7: PoE1 has **no in-game map ping/marker**. Companion↔human coordination channels are **chat, emotes, proximity, and out-of-band cues** (voice/text, a shared side app, emote conventions). Pattern: design a **thin, low-bandwidth, human-readable intent channel** (e.g., an emote = "hold position"; a chat macro = "need healing"; a side-UI = "I'm going X"), rather than assuming rich in-game signaling. `established` / `assumption` (PoE1 no-ping — verify before building on it, per 03 §F7).
4. **"Sits over the game, reads-only, respects ToS" posture.** Awakened PoE Trade and the companion apps frame themselves as **non-gameplay-automating**, ToS-compliant, and human-driven (chat macros = "polite invites/thank-yous"). For a *second character* that *does* act, this is a caution: the compliance story must be explicit. Pattern: **default to the least-automation-possible behavior** and make the acting layer opt-in/visible. `verified-fact` (their compliance framing) / `established` (ToS posture).
5. **Guest/host process split.** tachikoma-av's **`0_guest` (logic) / `1_host` (game-side) over TCP** is a clean way to keep the **perception/state side** (touching the game) separate from the **decision side** (pure, testable) — which is exactly the L0/L2 split in §2. `verified-fact` (architecture) / `engineering-estimate` (adoption for AstraBot).
6. **Offline multi-character rehearsal.** LocalExile's **parties + P2P trading (Works)** means the companion can be **rehearsed against a local human/second character offline** — no live-account risk while learning cooperation. `verified-fact` (feature list) / `hypothesis` (that it is sufficient for cooperation rehearsal).

**Gaps / open questions on cooperation:** how a second character **signals state back to the human in-band** (emote set?); how to **avoid action conflicts** (both characters healing/picking up the same thing) — needs a **resource-arbitration / reservation** model in the shared WorldState; and whether **LocalExile P2P + a local human** is stable enough to rehearse against (to be tested). All `unresolved` pending design.

---

## 4. Cross-cutting: reuse verdict, risks, open questions

### 4.1 Reuse verdict (honest, bounded)

| Asset | Reuse as | Verdict |
|---|---|---|
| **LocalExile** | **Primary test oracle** + offline multi-char rehearsal | **Adopt** (highest value). Pin patch; measure determinism first. `verified-fact` + `hypothesis` |
| **ExileApi concept** (structured state layer) | Design reference; possibly a *state backend* | **Reference; cautious dependency** (memory-offset coupling, no clean net10 source). `verified-fact`/`established` |
| **BOT-MMORPG-AI** | Pattern: record-human→train, **stuck-detection/escape** | **Borrow patterns**, not the code (Genshin-first, heavy). `verified-fact` |
| **nogilnick/poeai** | Design reference: **3D world map + projection** | **Reference only** (abandoned, dead dep). `verified-fact` |
| **luceCoding / seokhohong** | CV-only viability + **stuck-rate/ban datapoints** | **Reference only** (abandoned/2013-14). `verified-fact` |
| **tachikoma-av/poe_bot** | **Guest/host TCP split**; ban heuristic | **Reference** (WIP, PoE2). `verified-fact`/`hypothesis` |
| **Awakened PoE Trade / Exile-UI / Sidekick** | Windowed-client + OCR + compliance + read-only companion UX | **Reference** (not bot logic). `verified-fact` |
| **PoB AI agents / exile-companion** | **Slow-LLM "mind"** layer evidence; companion UX | **Reference** (offline, read-only, slow). `verified-fact` |
| **awdq/ExileRacer, Awakener, Armilla** | — | **Unverified — do not cite** until re-sourced. `unresolved` |

### 4.2 Risks / caveats

- **R-A (ledger integrity):** the ledger's shortlist includes **unresolvable** entries (awdq/ExileRacer, Awakener, Armilla). Decisions must not rest on them. `verified-fact` (they don't resolve).
- **R-B (memory vs CV):** ExileApi-style **memory reading** is powerful but **breaks every patch** and enlarges the detection surface; the **CV-only** path (luceCoding/seokhohong) is lower-risk but more fragile. The architecture should **abstract the state source** so it can start CV-only and add a memory backend optionally. (cross-ref 03 §F5/F6.) `engineering-estimate`.
- **R-C (oracle limits):** LocalExile is a **partial** server and **GPL-2.0**; some features can't be tested offline yet; **spawn determinism is assumed, unmeasured**. `verified-fact`/`hypothesis`.
- **R-D (ban risk ≠ eng risk):** offline testing removes *engineering* risk but **not live ban risk** (seokhohong's account was banned; PoE1 has no kernel anti-cheat but does behavioral detection). `verified-fact`.
- **R-E (deployment hardware):** heavy ML (PyTorch training, per BOT-MMORPG-AI) belongs on the **H200 engineering box**; the **12 GB game machine** should run only **inference + the loop** (and LocalExile). Exact deploy hardware is a **stated assumption**. `assumption`.
- **R-F (staleness of "current" claims):** all maintenance dates are **point-in-time (2026-12-03)**; a project can be dead tomorrow. Re-verify before any sign-off that depends on a specific repo's aliveness. `verified-fact` (dates) / `engineering-estimate` (longevity).

### 4.3 Open questions

1. Is LocalExile's world **deterministic enough** (seeded spawns/loot) for golden-fixture regression, or must we fall back to **input-replay + state-hash checkpoints**? *(decides the L2/L1 design)*
2. Does a **clean public source repo exist for the net10 `ExileCore`** runtime, or is it only distributed as a compiled DLL? *(decides whether ExileApi is a viable in-repo dependency)*
3. Can the three unresolvable entries (Awakener, Armilla, awdq/ExileRacer) be **re-sourced** from non-GitHub primary sources (forums, distros, author sites)?
4. What is the **minimum in-band signaling set** (emotes/chat/side-UI) a second PoE1 character needs to coordinate with a human, given **no in-game pings** (03 §F7)?
5. What **resource-arbitration model** prevents action conflicts between two characters in the shared WorldState?
6. What is the measured **local human-vs-LocalExile** stability for **cooperation rehearsal** (§3.6)?

---

## 5. Sources (all accessed 2026-12-03 via GitHub REST API / official docs / web)

**Prior art (repos, data pulled this session):**
- ExileApi core: https://github.com/Qvin0000/ExileApi  ·  2026 plugins: https://github.com/SquirrelRat (e.g. https://github.com/SquirrelRat/SyndicateHelper, csproj references ExileCore.dll/GameOffsets.dll, net10.0-windows), https://github.com/i16xaNe, https://github.com/poplug/Beasts, https://github.com/Vociferate/itemalert
- https://github.com/nogilnick/poeai  ·  https://github.com/seokhohong/PathOfExile  ·  https://github.com/luceCoding/poe-bot  ·  https://github.com/tachikoma-av/poe_bot (issue #12)  ·  https://github.com/ruslanmv/BOT-MMORPG-AI
- https://github.com/LocalExile/LocalExile (README + `Agents/Status.md`)  ·  https://github.com/SnosMe/awakened-poe-trade (README + https://snosme.github.io/awakened-poe-trade/quick-start)  ·  https://github.com/Lailloken/Exile-UI
- Other: https://github.com/Sidekick-Poe/Sidekick  ·  https://github.com/PoE-TradeMacro/POE-TradeMacro  ·  https://github.com/exilemoulei/pob4agents  ·  https://github.com/lifan-builds/poe2brain  ·  https://github.com/urbanvcode/pob-agent-edition  ·  https://github.com/muirch/exile-companion  ·  https://github.com/nickolusliquori/exile-companion
- Unresolved: user `awdq` (0 public repos), org `ExR` (404), name/full-text searches for "POE-TradeScript"/"ExileRacer" (empty), web search for "Awakener"/"Armilla" (no PoE repo).

**Testing / observability (official, verified live this session):**
- pytest fixtures: https://docs.pytest.org/en/stable/how-to/fixtures.html
- Hypothesis (property-based, seeded/shrinking): https://hypothesis.readthedocs.io/en/latest/
- OpenTelemetry Python (metrics/logs/traces): https://opentelemetry.io/docs/languages/python/

**Cross-referenced AstraBot sibling reports:** `docs/research/02-perception-state.md`, `docs/research/03-architecture-decision-perf.md` (PoE1 tick/network/anti-cheat facts F1–F7, LLM-latency measurements).
