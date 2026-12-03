# ISO-03 — iGPU Low-Resolution Rendering Path, Virtualization Trade-offs, ToS & Training Implications

**Domain:** iGPU low-res rendering feasibility + cross-cutting trade-offs (input-isolation candidate (a)–(d)) for R-1
**Role:** Isolation research subagent (source-backed)
**Date:** 2026-12-03
**Status:** Research complete.
**Evidence labels** (per project convention): `verified-fact` = observed in a primary/authoritative source (GGG page, MS docs, vendor docs, benchmark database, maintained repo) · `vendor-claim` = vendor-published statement not independently measured · `engineering-estimate` = our derivation from sourced components · `hypothesis` = reasoned, untested · `unresolved` = no reliable answer found; each has a named gate.

**Candidate set under evaluation (R-1 input isolation):**
- **(A)** Native PoE1 client, same desktop, pinned to the **iGPU** at low resolution (Windows per-app GPU preference).
- **(B)** **WSL2 + Proton/Wine** — B's client inside a WSL2 VM, rendered via WSLg/vGPU.
- **(C)** **Hyper-V VM** with a 2nd OS — B's client in a user-created VM.
- **(D)** **Separate physical machine** — B's client on a 2nd PC.

All candidates render B's client on the machine's **iGPU** (model TBD — likely Intel or AMD) at 640×480 / 800×600 / 1280×720, minimum settings, to keep the RTX 4080 Laptop (12 GB) free for H's client.

**Target rig (stated assumption from the brief, not a verified requirement):** Windows 11, RTX 4080 Laptop 12 GB (dGPU), iGPU (Intel or AMD, **exact SKU unknown**), 64 GB RAM, WSL2 available.

---

## 0. TL;DR (load-bearing answers)

1. **iGPU feasibility is high — but must be measured, not assumed.** PoE1's official minimum GPU is a 2012 card (GTX 650 Ti / HD 7850, DX11, 8 GB RAM). 3DMark Time Spy (GPU) scores: GTX 650 Ti ≈ **603–712**; Iris Xe G7 96EU ≈ **1,287–1,560**; Radeon 780M ≈ **2,784–2,832** (i.e., 2–4× the official minimum even at low TGP). `verified-fact` (benchmark DBs) + `engineering-estimate` (in-game FPS at 800×600/720p min settings on the target iGPU — gate **P0-GPU**). Corroborating community datapoints: PoE1 at ~30 fps on a **2011 Intel HD 2000** at 640×480 low (single Reddit report, low confidence), ~45 fps on a Steam Deck APU at 800×600 (single community measurement, low confidence).
2. **Resolution floor: 800×600 is the UI-supported minimum; 640×480 is config-edit territory with conflicting reports.** GGG forum: smallest option is 800×600; an edit to 600×450 "snaps" back to 800×600; other users ran 640×480 (some at 6 fps on ancient CPUs). Recommend **800×600** as the default operating point. `verified-fact` (forum, user reports) — gate P0-GPU confirms UI legibility for CV.
3. **Windows per-app GPU pinning is an officially supported mechanism, and on Win10 2004+ the Windows setting takes priority over vendor control panels** — but some applications that install their own DXGI adapter selector **ignore** the preference (documented failure class). Whether PoE1 honors it is **unverified** → gate **P0-GPU** (verify with per-process GPU monitoring). `verified-fact` (MS/ASUS/Dell docs; GitHub failure example).
4. **iGPU memory comes from system RAM, allocated dynamically, with no ongoing reservation** (Intel official FAQ). With 64 GB system RAM, a 720p/min-settings PoE1 (est. 1–2 GB) is trivially affordable; the dGPU's 12 GB VRAM is untouched. `vendor-claim` (Intel FAQ) + `engineering-estimate` (sizing).
5. **Candidate (C) — a user-created Hyper-V VM on client Windows 11 — is the weakest option: no 3D GPU acceleration.** MS docs: **DDA and GPU-P are not supported on desktop-class hardware or client operating systems such as Windows 10/11 Pro.** A user Hyper-V VM therefore renders D3D11 via WARP (CPU software rasterizer). PoE1 under WARP at 720p low is estimated **5–20 fps** (engineering estimate) → likely fails a 30 fps perception gate and burns the CPU the game already needs. Note the asymmetry: WSL2 and Windows Sandbox are Microsoft-managed Hyper-V-based environments that **do** get WDDM GPU virtualization; user Hyper-V VMs on client Pro do not. `verified-fact` (MS docs) + `engineering-estimate` (WARP fps).
6. **Candidate (B) — WSL2 + Proton — is technically viable (PoE1 is Gold on ProtonDB, 1,179+ reports; Deck Playable), with vendor-documented overhead:** WSLg's v1 display path copies rendered content through system memory (VRAM→sysmem→GPU) with penalty "proportionate to the presentation rate" — up to ~50% at 600 fps on a dGPU, **"much closer to native" at low frame rates or on iGPU** (vendor claim). At our 30–60 fps target, expect roughly 5–15% overhead (engineering estimate). Unresolved: which host GPU a D3D11 app gets via the WSL2 VRD on a hybrid laptop (dGPU or iGPU) — **must be measured** (gate P0-WSL), because if WSL2 always picks the dGPU, candidate (B) does not achieve the "free the 4080" goal. WSL2 also defaults to 50% of system RAM (32 GB here) — pin via `.wslconfig`. `verified-fact` (MS docs) + `unresolved` (VRD GPU choice).
7. **ToS: virtualization does not change the dominant risk, but it adds an interpretation question.** GGG staff (forum, 2023–2025) state the multi-client policy: **max 2 clients per computer; more must run on a separate PC ("laptop on the side"); "VMWare and other types of emulators for running more than 2 clients on a PC is not okay"; "Absolutely no input mirroring allowed; each PC needs to be self-contained with its own mouse/keyboard etc inputs"; separate accounts required.** All our topologies run exactly 2 clients / 2 accounts, so they sit inside the stated cap; the emulator clause is *scoped to running >2 clients* — running 1 client under WSL2/VM is not that scenario, but GGG has not explicitly approved it (inference; unresolved). GGG has made **no public statement** about Wine/Proton/VM hosting per se; the client binary remains unmodified (ToS 7.2 not triggered by modification). The load-bearing ToS issue in every topology remains **synthetic input automation** (ToS 7.3 + Developer Docs macro rules) — D-TOSS-1 stands: written authorization is a precondition. `verified-fact` (GGG forum posts) + `hypothesis` (GGG interpretation of 7.5 for a Wine-hosted client).
8. **A separate machine (D) looks like a normal two-player duo** — it is the configuration GGG's own policy names as the remedy ("separate PC in the room"). Server-side it presents as two clients, two accounts, one LAN IP — indistinguishable from permitted multi-clienting. It also *solves R-1 input isolation by hardware* (SendInput is machine-global; on machine 2 it can only hit machine 2's desktop). Cost: 2nd hardware + no cheap snapshotting. `verified-fact` (GGG forum) + `engineering-estimate` (server indistinguishability is inference — the server can't be observed from our side).
9. **Containerized/virtualized environments support reproducible offline testing and offline training, but they do NOT remove the live-service dependency of the real client.** PoE1 has no offline mode (login always requires GGG's services — established from the client config dump: no offline flag exists). Offline determinism comes from **LocalExile** (real client + local offline server = our own process, server-side ground truth — D-ORACLE-1) and **frame replay**. WSL2 distros are exportable/importable snapshots (`wsl --export` tar/`.vhdx` — MS docs); Docker gives pinned, reproducible tooling images; Hyper-V checkpoints give VM snapshots on Win11. Specialist-model training (PoE-specific detectors) runs entirely offline on recorded `(frame, state, input, outcome)` tuples — the training pipeline never touches the live service by construction. Running LocalExile's patched client under Wine/Proton is **unverified** (hypothesis).

**Recommended iGPU strategy (primary):** native client, same desktop, **800×600** (fallback 1280×720 only if CV needs more pixels), windowed, all graphics minimum, DX11 renderer, **framerate cap 60** for a stable perception cadence, pinned to the iGPU via Settings → System → Display → Graphics → add `PathOfExile.exe` → **Power saving**, with P0-GPU verification. **Fallback ranking if P0 fails:** (D) separate machine (cleanest ToS + input isolation) ≻ (A) native iGPU ≻ (B) WSL2+Proton ≻ (C) Hyper-V VM (avoid on client Win11 — software rendering).

---

## 1. Scope, method, and evidence discipline

- Scope: (a) iGPU low-res feasibility for the real D3D11 PoE1 client; (b) resource/latency/maintainability/deployment/recovery profiles of (A)–(D); (c) ToS implications of virtualization/translation layers vs native, and the "normal duo" question; (d) reproducible offline testing + specialist-model training in isolated environments.
- Method: web_search + web_extract against primary sources (GGG legal/forum, Microsoft Learn, Intel support, ProtonDB, 3DMark/hwbot benchmark DBs, GitHub issue trackers). No claim is taken from a commercial/vendor source as *demonstrated* — vendor claims are labeled as such. All numbers for the target rig are `engineering-estimate` until measured at M0 (per DECISIONS.md R-5: budgets are on a stated-assumption rig).
- This report **adds inputs to R-1** (input topology), **R-4** (authorization scope), and **R-5** (VRAM/resource contention). It does not decide them.

---

## 2. (a) iGPU low-resolution rendering feasibility

### 2.1 What PoE1 actually requires

| Requirement | Value | Status | Source |
|---|---|---|---|
| OS | Windows 10 | verified-fact (GGG/Steam) | https://help.steampowered.com/en/wizard/HelpWithGameTechnicalIssue?appid=238960 |
| CPU (min) | Quad-core 2.6 GHz | verified-fact (GGG/Steam) | same |
| RAM (min) | 8 GB | verified-fact (GGG/Steam) | same |
| GPU (min) | **NVIDIA GTX 650 Ti or ATI Radeon HD 7850** | verified-fact (GGG/Steam) | same; https://www.poecommunity.help/information/system-requirements |
| API | **DirectX 11** | verified-fact (GGG/Steam + config `renderer_type`) | same; config dump https://www.pathofexile.com/forum/view-thread/3191695 |
| Storage | 40 GB | verified-fact (GGG/Steam) | same |
| In-game renderers | DX9 / **DX11** / DX12 / Vulkan (user-selectable) | verified-fact (config `renderer_type`) | https://www.pathofexile.com/forum/view-thread/3191695 |
| Minimum UI resolution | **800×600** (smallest in Options); below that the window "snaps" back (user test: 600×450 → 800×600); other users report running 640×480 via config edit | verified-fact (forum user reports, conflicting) | https://www.pathofexile.com/forum/view-thread/99186/page/2 ; 640×480 run reports: https://www.reddit.com/r/pathofexile/comments/b71f7g/ |
| FPS model | No hard cap; VSync or optional `framerate_limit` (config, verified) | verified-fact | https://www.pcgamingwiki.com/wiki/Path_of_Exile |

- **`verified-fact`:** PoE1 is a plain D3D11 (also DX9/DX12/Vulkan) game whose *official minimum* GPU is a 2012-era DX11 card. There is **nothing in its documented requirements that would preclude an iGPU**; the minimum spec assumes a discrete card, but iGPUs from ~2020+ exceed it (see 2.2).
- **`verified-fact` (config):** the client has **no in-game GPU-device selector** — the `Config.ini` dump (https://www.pathofexile.com/forum/view-thread/3191695) contains `renderer_type`, `directx_version`, AA knobs, resolution, VSync, FPS caps — but **no "select graphics card" field**. GPU selection is therefore governed **entirely by the OS/vendor layer** (Windows Graphics settings, vendor control panels). This is why per-app pinning is the only clean lever, and why it must be *verified* (2.3).

### 2.2 Can the likely iGPUs carry PoE1 at low res?

3DMark **Time Spy (Graphics, 1440p)** scores from benchmark databases:

| GPU | Time Spy (GPU) | vs. official min GPU |
|---|---|---|
| **GTX 650 Ti** (GGG official minimum, 2012) | **≈ 603–712** (stock/OC submissions) | 1.0× |
| Intel UHD Graphics Xe G4 48EUs (11th-gen U-series iGPU) | ≈ 560–1,030 (laptop samples) | ~1.0× |
| Intel Iris Xe G7 96EUs (Tiger Lake, 28 W TGP) | ≈ 1,287–1,560 | **~2–2.5×** |
| AMD Radeon 780M (Zen 4, 2023; the likely iGPU on Ryzen 7000/8000 laptops) | ≈ 2,784–2,832 | **~4×** |

- Sources: https://esports.hwbot.org/benchmarks/3dmark_-_time_spy_(gpu)/submissions/5380863 (GTX 650 Ti, 603; same rig unoc 712 at https://www.3dmark.com/spy/32209402 context) · https://nanoreview.net/en/gpu-compare/radeon-780m-vs-intel-iris-xe-graphics-g7-96eu (780M 2784 / 96EU 1287) · https://www.notebookcheck.net/Iris-Xe-G7-96EUs-vs-Radeon-780M-vs-Radeon-760M_10364_11564_11566.247598.0.html (780M 2832; 96EU 1805/1628 at lower TGP) · https://www.notebookcheck.net/AMD-Radeon-780M-iGPU-analysis-AMD-s-new-RDNA-3-GPU-takes-on-its-competitors.714019.0.html (780M 7839 Fire Strike vs 96EU 5601/5419).
- **`verified-fact`:** every plausible target iGPU (Iris Xe 96EU, Radeon 780M) is at or well above the official minimum GPU on synthetic benchmarks; even the weaker 48EU iGPU is approximately at it.
- **`engineering-estimate` (labeled):** in-game PoE1 FPS at 800×600 / 720p minimum settings on the target iGPU is **expected ≥ 30 fps, likely 45–60 fps+** (GPU headroom above the official minimum; PoE1's known bottleneck at low res is often CPU, which this laptop has in abundance — but PoE1's heavy scenes, e.g. large town/area with many effects, can spike GPU load). Anchors: Intel HD 2000 (2011) at ~30 fps @ 640×480 low (single report, https://www.reddit.com/r/lowendgaming/comments/1n6cru6/); Steam Deck APU at ~45 fps @ 800×600 (single community measurement cited at https://steamfps.com/games/path-of-exile). **This is an estimate until P0-GPU measures it on the target rig.**
- **`unresolved`:** the exact iGPU SKU on the target laptop — identify it before M0 (Task Manager → GPU, or `dxdiag`). The conclusion above is robust across 48EU/96EU/780M, but the margin differs 2–4×.

### 2.3 Pinning a D3D11 game to the iGPU on Windows

**Mechanism (verified-fact):** Settings → System → Display → **Graphics** → Add desktop app → **Options** → **Power saving** (= iGPU) / **High performance** (= dGPU) / Let Windows decide.
- Microsoft-documented UI: https://help.bethesda.net/app/answers/detail/a_id/59430/~/how-can-i-set-my-primary-gpu-for-a-game-in-windows-10%2F11%3F (steps, including "you may need to restart your game or PC for changes to take effect").
- **Priority rule:** "In Windows 10 (version 2004) or later, some applications prioritize the graphics performance preference settings in Windows over the default selection settings in the graphics card manufacturer's control panel (such as NVIDIA Control Panel and AMD Radeon Software)" — https://www.asus.com/support/faq/1044213/ (vendor docs, ASUS; corroborated by https://www.asus.com/support/faq/1046445/ and Dell https://www.dell.com/support/kbdoc/en-us/000190229/). **Consequence: the Windows per-app setting is the authoritative lever; vendor panels are secondary (sync both, per ASUS).**
- **Laptop caveat (verified-fact):** on battery power Windows may default to iGPU; power mode "Best performance" affects behavior (Bethesda tip, URL above). For a plugged-in laptop this is irrelevant to pinning but relevant to dGPU availability for H.

**Known failure mode (verified-fact class, community-documented):** applications that **install their own DXGI adapter selector** and rank `DiscreteGpu` first **ignore** the Windows per-app preference; the correct API they should honor is `IDXGIFactory6::EnumAdapterByGpuPreference` / `GpuPreference`. Documented example: https://github.com/storytold/craft-launcher/issues/399 (Windows Graphics "Power saving" set for the exact executable, dGPU still used; fixed by an env-var power-preference override). **PoE1's own adapter-selection behavior is unverified** → P0-GPU must confirm which GPU the PoE1 process actually uses (Task Manager per-process GPU engine utilization, or GPU-Z per-process monitor, while B's client is in an area).
- **`hypothesis` (working assumption, to be falsified):** PoE1, a 2013-era D3D11 client, uses the system-default adapter (i.e., honors the OS preference) — most old D3D11 games do not custom-enumerate. **Do not assume; measure.**
- **Secondary levers (if P0-GPU shows the pin failing):** (i) Intel Graphics Control Panel / AMD Radeon Software per-app "integrated only" mode (vendor panels); (ii) rename/alias the pinned exe entry (some apps resolve by exe path); (iii) worst case, candidate (D) — a separate machine removes the pinning question entirely. **Do not** attempt to disable the dGPU: on hybrid laptops the dGPU is a secondary render target and is not cleanly disable-able while the system uses it (engineering judgment; not vendor-documented for this rig).

### 2.4 iGPU memory sourcing

- **`vendor-claim` (Intel official support FAQ, Win10/11):** "The integrated Intel® processor graphics hardware doesn't use a separate memory bank for graphics/video. Instead, the GPU uses system memory." / "The reported Shared System Memory is not an ongoing reservation of system memory. It's simply the limit of how much system memory the OS will allow graphics to use at a given time." / "The amount of graphics memory in use is dynamically allocated to balance the needs of the operating system and all running applications." / "By default, the Intel graphics driver will report 128 MB of fictitious Dedicated Video Memory for compatibility with applications that don't correctly comprehend a fully unified memory architecture." — https://www.intel.com/content/www/us/en/support/articles/000020962/graphics.html ; corroborating: https://www.intel.com/content/www/us/en/support/articles/000097336/graphics.html ("The iGPU Unit does not have a dedicated memory and uses shared memory with the system's physical memory that will be allocated automatically").
- **`vendor-claim` (analogous, AMD):** AMD iGPUs also source memory dynamically from system RAM (Adrenalin/AMD support docs; same UMA architecture — labeled, not re-fetched).
- **`engineering-estimate` (sizing):** PoE1 at 800×600 / 1280×720 minimum settings needs on the order of **1–2 GB** of GPU memory (frame buffers, textures at min quality, effects). With 64 GB system RAM, the iGPU's dynamic allocation headroom is not a constraint; the dGPU's 12 GB VRAM remains entirely available to H's client. Verify actual iGPU shared-memory usage at P0-GPU (Task Manager → GPU 1 "Shared" counter) — gate threshold **< 4 GB**.

### 2.5 D3D11 on integrated GPUs — known issues

- **No blocker found.** All modern Intel/AMD iGPU drivers implement D3D11 at feature level 11.1+ (vendor docs/specs); PoE1's documented minimum (GTX 650 Ti, DX11, shader 5.0) is comfortably within iGPU capability. `verified-fact` (driver capability) + `engineering-estimate` (in-game behavior).
- **Known issue classes (labeled):** (i) **GPU-prefence ignoring** by apps with custom adapter selectors (2.3); (ii) **TGP throttling** — iGPU boost clocks are power-limited (28–54 W in the benchmark table, 2.2), so sustained FPS can be below peak benchmark extrapolation (mitigate: 800×600, min settings, plugged in, "Best performance" mode); (iii) **UMA memory bandwidth** — shared system RAM is slower than GDDR6; at low resolutions PoE1 is not bandwidth-bound (engineering judgment); (iv) Proton/Wine path adds a translation layer (2.6).
- **`unresolved`:** whether PoE1's specific D3D11 usage (e.g., any DX11.1 features, multi-sample, its dynamic-resolution system) behaves identically under an iGPU driver vs a dGPU driver — expected yes; P0-GPU smoke test (town + area + combat + effects).

### 2.6 PoE1 under Wine/Proton (input for candidate B)

- **`verified-fact` (community-verified rating base):** PoE1 is **Gold on ProtonDB with 1,179+ reports** and **Valve-rates it "Playable" on Steam Deck** (caveat: small interface text on 7″ screen) — https://www.protondb.com/app/238960 ; summary mirrors: https://caniplayonlinux.com/games/path-of-exile/ ; https://steamdeckplayable.com/is-path-of-exile-playable-on-steam-deck . Community practice notes on ProtonDB: in-game **Vulkan renderer** is the favored option on Linux; "Dynamic Resolution doesn't seem to work on Linux" (ProtonDB reporter note).
- **`vendor-claim` (mechanism):** Proton translates D3D11/12 to Vulkan via **DXVK (D3D9/11→Vulkan) and vkd3d-proton (D3D12→Vulkan)**; both are drop-in Win32 DLLs for Wine; `VKD3D_VULKAN_DEVICE` (vkd3d) / DXVK equivalents can force a specific Vulkan device index — https://github.com/SildurFX/vkd3d-proton/blob/master/README.md .
- **`verified-fact` (WSL2 specifics, community/issue-tracker):** on WSL2, **Intel iGPU Vulkan requires a non-default ICD** — Intel's OneAPI WSL2 ICD (targets Arc/Iris Xe) or a self-built Mesa `dzn` (DirectX12-backed) driver; stock Ubuntu mesa enumerates only llvmpipe on Intel iGPU in WSL2. AMD provides a WSL2-specific Vulkan ICD (ROCm for WSL2 stack, Adrenalin 26.1.1+). Measured datapoint from the Intel issue thread: llama.cpp inference ~2/3 of native-Windows Vulkan speed on an Arrow Lake iGPU (proxy workload, not a game) — https://github.com/microsoft/WSL/issues/12634 .
- **Implication for (B):** under WSL2, a *Windows* PoE1 exe runs its D3D11 stack against the WSL2 **VRD (Virtual Render Device)** — the WDDM GPU-paravirtualization path — *not* against Vulkan. Which host GPU the VRD presents on a hybrid laptop is **`unresolved`** (P0-WSL). The Vulkan route above only matters if one runs the Linux-native Proton stack *inside the distro*.

---

## 3. (b) Candidate profiles — resource / latency / maintainability / deployment / recovery

### 3.0 Summary matrix

| Axis | **(A) Native iGPU, same desktop** | **(B) WSL2 + Proton** | **(C) Hyper-V VM (2nd OS)** | **(D) Separate machine** |
|---|---|---|---|---|
| GPU used by B's client | iGPU (if pin verified — P0-GPU) | host GPU via VRD (iGPU **or** dGPU — P0-WSL) | **WARP (CPU) — no 3D accel on client Win11** (MS docs) | machine-2's iGPU/dGPU (its own) |
| dGPU (4080) contention for H | none (if pin holds) | **risk: VRD may use dGPU** (P0-WSL) | none (software render) | none |
| iGPU memory source | system RAM, dynamic (Intel FAQ) | host system RAM (VRD) — same model | n/a (CPU raster) | machine-2 RAM |
| Added display-path latency | 0 (native window) | WSLg v1 sysmem interop: penalty ∝ presentation rate; "much closer to native" at low fps/iGPU (vendor); est. ~5–15% at 30–60 fps (EE) | WARP CPU cost + 2D display path (EE) | 0 |
| Network overhead | 0 | WSL2 NAT/mirrored: small steady overhead; known bug class can spike host vSwitch latency (70–116 ms in a filed case) — risk | Hyper-V vSwitch: small; standard | ~0 (LAN hop < 1 ms, EE) |
| CPU contention | shared cores (PoE1 is CPU-hungry; 8–16 cores available — EE fine) | shared cores + VM + WSLg compositor (EE) | **WARP consumes 1–4 cores** competing with the game's own CPU need (EE) | none on laptop |
| Est. FPS at 800×600 min | 30–60+ (EE, P0-GPU) | 30–60 (EE, minus WSLg overhead) | **5–20 (EE — likely NO-GO)** | 30–60+ on m2's iGPU (EE) |
| RAM budget | ~2–4 GB game + iGPU shared (EE) | WSL2 **default = 50% of 64 GB = 32 GB** (MS docs) → pin via `.wslconfig` (e.g., 12–16 GB) | 8–16 GB VM (EE) | none on laptop |
| Input topology (R-1) | **hardest**: machine-global SendInput on shared desktop; focus-sequential or per-window needed (repo R-1) | improved: VM desktop is B-exclusive → in-VM SendInput unambiguous; **but** host→WSLg input path unverified (P0-IN-W) | improved: VM desktop B-exclusive; in-VM input unverified (P0-IN-V) | **cleanest**: hardware isolation; SendInput on m2 can only hit m2 |
| Maintainability | trivial (1 OS, 1 install) | heavy (WSL + Proton + ICD/driver stack; version churn) | medium (VM image; but no GPU story on client Win11) | medium (2 machines to patch) |
| Deployment | minutes | hours (provisioning, pinning, bug surface) | hours + no 3D payoff | hardware procurement |
| Recovery/snapshot | reboot; server-side state anyway (PoE1 has no local save — established) | **`wsl --export/--import` (tar or `.vhdx`)** — MS docs; `.wslconfig` pinning; `safeMode` | Hyper-V checkpoints (Win11, MS docs) | disk imaging (manual) |
| Offline test env | native LocalExile works as-is (repo D-ORACLE-1) | LocalExile under Wine = **unverified** (hypothesis) | same as native (Win guest) or worse (Linux guest) | native LocalExile on m2 |
| ToS surface | native client; 2 clients/1 PC = GGG-permitted | adds 7.5 interpretation question (unmodified client under translation layer) | adds 7.5 interpretation question; GGG's emulator clause is scoped to >2 clients | GGG-endorsed ("separate PC in the room"); normal duo |
| Verdict | **primary (conditional on P0-GPU)** | secondary (if VRD→iGPU pinnable + WSL tooling wanted) | **reject on client Win11** (software rendering) | strongest fallback (ToS + isolation), cost |

### 3.1 Candidate A — native iGPU, same desktop (detail)

- **Resources:** B's client + iGPU share system RAM (dynamic; EE 1–2 GB for the game at 720p min). The dGPU and its 12 GB VRAM are untouched *if the pin holds*. PoE1's CPU load on a shared laptop CPU: with an 8–16 core part and one dGPU client (H) + one iGPU client (B), expect headroom at 30–60 fps cap (EE; measure at M0 — also thermal: two sustained GPU workloads on a laptop chassis is a real M0 measurement, not an assumption).
- **Latency:** zero added path. Perception capture = normal window capture (mss/GDI/DXGI ~1–5 ms at 800×600, EE per repo 02 report). Actuation = native SendInput (the **R-1 machine-global input problem remains — this is the defining weakness of A**).
- **Maintainability/deployment:** lowest. One OS, one client install, vendor-pinned graphics settings + in-game config. Recovery = Windows reboot; PoE1 state is server-side (no local save — established, repo 01 b.7), so there is little local state to recover in any candidate.
- **ToS:** the authorized native client on the same PC as H — the exact "2 clients on one computer" configuration GGG staff permit (4 below).

### 3.2 Candidate B — WSL2 + Proton/Wine (detail)

- **Resources (concrete, MS-documented):** WSL2 is a lightweight Hyper-V VM. Defaults: **memory = 50% of host RAM** (→ 32 GB on this machine), **processors = all logical CPUs**, **swap = 25%**, **`gpuSupport=true`**, `networkingMode=NAT` default, `vmIdleTimeout` 60 s — all pinned in `~/.wslconfig` (https://learn.microsoft.com/en-us/windows/wsl/wsl-config). **Action item: pin memory to 12–16 GB and processors to half** so H's client keeps headroom.
- **GPU path (concrete):** Windows GUI apps under WSLg render via the WSL2 vGPU (WDDM GPU paravirtualization, "provided by your Windows GPU driver" — https://devblogs.microsoft.com/commandline/wslg-architecture/ ; https://github.com/microsoft/wslg/blob/main/README.md ). **Which physical GPU on a hybrid laptop is `unresolved`** — no MS doc or community source found that specifies iGPU-vs-dGPU selection for the VRD on dual-GPU laptops; **P0-WSL must measure** (GPU-Z/Task Manager on the host while B's client renders in the VM; check whether a setting exists). If the VRD always takes the dGPU, candidate (B) fails its own purpose.
- **Display path overhead (vendor-documented, wslg README v1):** "vGPU interops with the Weston compositor through system memory… rendered content needs to be copied to system memory before being presented to the compositor, to be brought back onto the GPU in the RDP client running on Windows… at very high frame rates such as 600 fps on a discrete GPU, that overhead can be as high as 50%. **At lower frame rate or on integrated GPU, performance much closer to native can be achieved** depending on the workload." → at our 30–60 fps target, **EE ~5–15% overhead**; treat as vendor-claim until measured.
- **Network (concrete, filed-issue evidence):** WSL2 networking modes: NAT (default), mirrored (Win11 22H2+), bridged (deprecated) — https://learn.microsoft.com/en-us/windows/wsl/wsl-config . Known bug class (WSL 2.6.3): mirrored-mode stale UDP port reservations caused **host-wide vSwitch DPC latency spikes from <1 ms to 70–116 ms** (https://github.com/microsoft/WSL/issues/41162 ); ~10 ms per-`bind()` syscall cost (https://github.com/microsoft/WSL/issues/41470 ). Steady-state overhead for an established game connection is small (EE, a few ms against PoE's 30–200 ms server RTT — repo 03 F4), but **spike behavior on the target WSL version must be checked at P0-WSL** (update WSL to latest; monitor gateway RTT in a long session).
- **Input topology (R-1):** the VM's desktop is **exclusively B's** — SendInput inside the WSL2/Proton desktop unambiguously targets B's client (focus ambiguity removed *within the VM*). The open question is where the bot process lives and how input crosses the boundary: (i) bot inside WSL2 (Linux or Wine Win32 SendInput/PostMessage to the Wine window) — plausible, **unverified**; (ii) bot on the host sending SendInput to the WSLg window (host-global input → RDP input channel → VM) — **unverified** (P0-IN-W). Note the R-1 lesson inverts: under WSL2, *host-side* input isolation is not the issue; *cross-boundary* input reliability is.
- **Perception:** capture the WSLg window from the host (GDI/DWM of the RDP-composited window — content is already on the host; EE ~1–5 ms capture, same as native) **or** capture inside the VM. Unverified which yields clean frames (P0-WSL: verify the captured window is the real rendered content, not a placeholder/async buffer).
- **Proton patch-regression risk:** PoE1 patches can shift Wine/Proton behavior (ProtonDB reports show per-version quirks, e.g., "needs Proton 10 for Awakened PoE Trade", "Dynamic Resolution doesn't work on Linux") — track ProtonDB 238960 each league (maintainability cost, community-borne).
- **Offline/testing:** the real client still needs GGG's login service (no offline mode). **LocalExile (patched Windows client) under Wine/Proton: no reports found → `hypothesis`.** Docker inside WSL2 adds nothing for the Windows client itself; its value is for the bot's Linux tooling + dataset pipelines (5.3).

### 3.3 Candidate C — Hyper-V VM with a 2nd OS (detail)

- **The decisive finding (`verified-fact`, MS docs):** "**DDA and GPU-P aren't supported on desktop-class hardware or client operating systems such as Windows 10 or 11 Pro.**" (https://learn.microsoft.com/en-us/troubleshoot/windows-server/virtualization/troubleshoot-hyper-v-gpu-assignment-partitioning-passthrough-issues — extracted 2026-12-03; also "To use GPU-P, the host computer has to run Windows Server 2025 or newer"). A user-created Hyper-V VM on this Win11 machine therefore gets the "Microsoft Hyper-V Video" adapter paired with **BasicRender = WARP software rendering** for D3D11 (https://learn.microsoft.com/en-us/windows-hardware/drivers/display/gpu-paravirtualization — VRD architecture; https://learn.microsoft.com/en-us/answers/questions/5847959/ — "Hyper-V's video in both Gen 1 and Gen 2 is a software-based adapter… not a Direct3D-capable virtual GPU").
  - Corroboration of the API ceiling where GPU-P *does* exist: "only with OpenGL and DirectX 11 or earlier… DirectX 12 and Vulkan… did not function properly" (https://learn.microsoft.com/en-us/answers/a/12323326).
  - **Contrast (verified-fact):** WSL2 and **Windows Sandbox** are Microsoft-managed environments that *do* get WDDM GPU virtualization — Sandbox: "A system with a compatible GPU and graphics drivers (WDDM 2.5 or newer)… Incompatible systems render apps… with WARP" (https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-architecture ); vGPU enabled via `config.wsb` `<VGpu>Enable</VGpu>` (https://learn.microsoft.com/en-us/windows-hardware/drivers/display/gpu-paravirtualization ). So the "VM" that works on this rig is the *built-in* one (WSL2/Sandbox), not a user Hyper-V VM.
- **Performance consequence (`engineering-estimate`):** PoE1 under WARP at 720p low: WARP (AVX2) software-rasterizes the full scene on CPU; PoE1's dense areas (terrain + particle effects) are heavy. Est. **5–20 fps at 720p min** — likely below the 30 fps perception gate, while consuming 1–4 CPU cores the game's own logic also needs (PoE1 is CPU-bound at low res). No PoE-specific WARP measurement found → **label: engineering estimate; P0-VM only if C is revisited** (recommendation: skip).
- **Windows Sandbox as the alternative "container-ish VM":** hardware-accelerated (WDDM 2.5+), but **ephemeral by design** — state is deleted when the sandbox closes; re-provisioned from a profile each launch (`/copy-profile`). A persistent companion client with a logged-in session does not fit an ephemeral container well; short isolated *test runs* do. (verified-fact: sandbox architecture docs; ephemerality is its documented purpose — https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox )
- **Recovery:** Hyper-V checkpoints on Win11 (MS docs — https://learn.microsoft.com/en-us/windows/win32/hyperv_v2/about-checkpoints ) give snapshot/revert of the guest — the best *guest-state* recovery of all candidates, but moot if rendering is software-bound.
- **ToS:** GGG's emulator clause ("VMWare and other types of emulators for running **more than 2 clients**… is not okay") is scoped to multi-clienting beyond 2; one client in a VM is outside that scope but **not explicitly approved** (inference; unresolved). PoE1-in-VM has no community norm the way Proton does (weaker empirical precedent — noted honestly).

### 3.4 Candidate D — separate physical machine (detail)

- **Resources/latency:** zero added cost on the laptop; the 4080 is 100% available to H (plus any local training). Machine 2 needs: 40 GB disk, 8 GB RAM, an iGPU or entry dGPU at/above the official minimum (any 2016+ laptop qualifies — the official minimum GPU is a 2012 card). LAN hop to the game server adds < 1 ms locally (EE) against 30–200 ms server RTT (repo 03 F4) — negligible.
- **Maintainability/deployment:** two OSes, two client installs, two update cycles; procurement cost (used laptop/mini-PC, ~$150–500 — EE, not a claim about any vendor). No cross-OS coupling: a bot/WSL/Proton bug on m2 cannot touch H's machine — **strongest operational isolation**.
- **Recovery:** reboot/reimage; no first-class snapshot (manual disk imaging). PoE1's server-side state model means recovery is mostly "re-login" (established, repo 01 b.7).
- **Input (R-1):** solved by hardware — SendInput on m2 is machine-global *to m2's desktop only*. The bot's perception loop runs entirely on m2 (its CPU/GPU). This is the only candidate where R-1's "machine-global input" risk is eliminated rather than managed.
- **ToS:** GGG's policy *names this configuration* — "Anything more will need to be run on a separate PC in the room (**i.e. laptop on the side**)" (4 below). From the server's perspective: two clients, two accounts, one LAN public IP — the same signature as the permitted 2-clients-one-PC setup. **`engineering-estimate`:** indistinguishable from a normal duo (we cannot observe GGG's heuristics — stated as inference, not a verified GGG fact).

---

## 4. (c) ToS implications — what GGG actually says vs what is inferred

### 4.1 GGG's actual statements (verified-fact, all quoted)

1. **ToS clause 7 (Restrictions)** — "Under no circumstances, without the prior written approval of Grinding Gear Games, may you": (7.2) modify/adapt the game client or its data via third parties; (7.3) utilise automated software or "bots"; (7.5) "Connect to the Servers through any software other than the authorised game client software." — https://www.pathofexile.com/legal/terms-of-use-and-privacy-policy (also: Developer Docs — only fully-separate apps allowed; macro rules bar automation "from reading the screen"; apps that "interact with the game or game files" are "strictly against our Terms of Use" — https://www.pathofexile.com/developer/docs ). (Verified in repo 01 (c) on 2026-12-03; not re-fetched here.)
2. **Multi-client policy (GGG staff, forum, repeated verbatim 2023–2025):**
   - "No more than **2 clients** can be run at the same time on one computer."
   - "Anything more will need to be run on a **separate PC in the room (i.e. laptop on the side)**."
   - "**'VMWare' and other types of emulators** for running **more than 2 clients** on a PC is **not okay**."
   - "**Absolutely no input mirroring allowed; each PC needs to be self-contained with its own mouse/keyboard etc inputs**."
   - "You will need to login with **separate accounts** for each Path of Exile client you're running."
   - Sources: Vash_GGG 2025-01-22 (https://www.pathofexile.com/forum/view-thread/3706707 ); RoryF_GGG 2023-03-27 (https://www.pathofexile.com/forum/view-thread/3361062 ); Will_GGG 2023-07-05 (https://www.pathofexile.com/forum/view-thread/3403923 ); Drew_GGG 2023-07-05 (same thread). Community corroboration incl. the caution that "people have been banned while claiming to have done nothing more than sharing resources between multiple accounts" (https://www.pathofexile.com/forum/view-thread/3143493 ).
3. **No public GGG statement found** (searched 2026-12-03) specifically about: running the client under **Wine/Proton**, running the client in a **VM/WSL2**, or low-resolution/iGPU operation. `unresolved` — ask under R-4 if any of these paths is chosen.

### 4.2 Per-topology analysis (inference unless labeled otherwise)

| Topology | Client modification (7.2) | "Software other than the authorised game client" (7.5) | Multi-client policy fit | Verdict |
|---|---|---|---|---|
| (A) Native iGPU, same desktop | none (unmodified native exe) | none — the authorized client itself | 2 clients / 2 accounts / 1 PC = explicitly permitted | **ToS-cleanest of the virtualized options; the only issue is input automation (7.3) — same in every topology** |
| (B) WSL2 + Proton | none — client files unmodified (Wine does not patch the binary; unlike ExileApi-style tools) | **inference:** the *connecting process* is still the authorized client; Wine/Proton is the hosting environment, not a connecting "software". GGG has not said otherwise — **conservative reading: an interpretation question to close with GGG** | 1 client in a container + 1 native = 2 clients / 1 physical PC = within the stated cap; the emulator clause is scoped to ">2 clients" (inference from the clause text) | Empirical norm: PoE1 is Gold on Proton with 1,179+ reports (https://www.protondb.com/app/238960 ) — **observed community practice, NOT a GGG policy statement**; no evidence of GGG enforcement against Proton users found, but absence of evidence ≠ approval |
| (C) Hyper-V VM | none | same 7.5 inference as (B) | 2 clients / 1 PC = within cap; "VMWare… for running more than 2 clients" is not our scenario (inference) | Weaker community precedent than Proton (PoE1-in-VM is not an established practice) | |
| (D) Separate machine | none | none — identical to (A) on machine 2 | **GGG's own named remedy** ("separate PC in the room") | Cleanest optics; server sees a normal duo signature (EE) |

- **The honest, conservative position:** virtualization/translation changes **no verified GGG rule** — the client remains unmodified and connects as itself; it adds a 7.5 *interpretation* surface (is the hosting environment "software other than the authorized game client"?). The **dominant ToS risk is unchanged across all four candidates: the synthetic-input automation itself (7.3 + Developer Docs macro rules)** — cursor-move-and-click automation is, per GGG's own cited response, "would definitely constitute botting" (repo 01 (c): https://www.exiledbench.com/blog/is-input-automation-safe ). D-TOSS-1 therefore stands: **prior written authorization is a precondition regardless of topology**, and the ToS audit file (every input logged with decision + state context) is the mitigation.
- **Input-mirroring constraint (verified-fact, GGG):** "Absolutely no input mirroring allowed; each PC needs to be self-contained with its own mouse/keyboard etc inputs." Consequence for design: the bot must never *copy* H's physical input into B; B's input stream is generated by the bot on B's own (virtual) input device. This is consistent with all four candidates **provided the bot's input is generated locally to B's client** — and it rules out any future "watch H's mouse and replay it on B" design (flagged for the control spec).
- **Two characters, same area, one IP:** the multi-client policy permits 2 clients per machine and 2 accounts; same-LAN public IP is the same signature in (A) and (D). Whether GGG's *behavioral* heuristics additionally flag same-IP dual-clienting in league play is **unknown** (no public statement) — noted as a residual risk, not a finding.

### 4.3 Does a separate machine "look like a normal two-player duo"?

- **`verified-fact`:** GGG's policy treats a second PC in the room as the *standard* remedy for multi-clienting (quoted above) — i.e., two PCs is the *blessed* shape, not a suspicious one.
- **`engineering-estimate`:** to any server-side observer, (D) presents as two clients / two accounts / one household IP with independent input timing — the same profile as two humans duoing on one LAN. We cannot verify GGG's actual heuristics (they are not public); the claim is bounded to "no visible distinguishing feature is known." The distinguishing feature of AstraBot (synthetic input cadence) exists in **every** topology and is exactly what the written-authorization + audit-log regime addresses.

---

## 5. (d) Reproducible offline testing & specialist-model training

### 5.1 What "offline" can and cannot mean here

- **`verified-fact` (client config):** PoE1's `Config.ini` (repo 01 a.2 dump) contains **no offline-mode flag** — the client always authenticates against GGG's services. The real client has **no offline mode** (established from the config surface + standard GGG account flow).
- **Consequence:** virtualization (WSL2/VM/container) **isolates B's runtime but does not remove the live-service dependency**. True offline determinism comes from the repo's existing machinery (D-ORACLE-1): **LocalExile** (real client + *local* offline server = our own process → server-side ground truth, 33 ms ticks) and **frame replay** (`(frame, state, input, outcome)` tuples).
- **`hypothesis`:** LocalExile's patched client runs under Wine/Proton (candidate B offline testing) — no reports found; gate **P0-LXL** (only if B is chosen and offline-in-WSL2 testing is needed; otherwise run LocalExile natively on the host or on machine 2).

### 5.2 Deterministic environments & snapshotting (verified building blocks)

| Mechanism | Verified capability | Source | Use in AstraBot |
|---|---|---|---|
| WSL2 distro export/import | `wsl --export <Distro> <File>` (tar) / `--format vhd` → `wsl --import` / `wsl --import-in-place`; "backup and save states of (or move) your WSL distributions" | https://learn.microsoft.com/en-us/windows/wsl/basic-commands ; https://learn.microsoft.com/en-us/windows/wsl/faq (both MS docs, verified) | **Snapshot of the entire B environment** (Proton prefix, config, bot tooling) for backup, rollback, and cross-machine transfer |
| `.wslconfig` pinning | memory (default 50%), processors, swap, `networkingMode`, `gpuSupport`, `vmIdleTimeout`, `safeMode`, `kernel` (custom kernel pin!) | https://learn.microsoft.com/en-us/windows/wsl/wsl-config (MS docs, verified) | Pin VM resources + kernel + networking mode → reproducible WSL2 env; `safeMode` for recovery |
| Docker (WSL2 backend) | Pinned image digests → identical containers; standard Docker reproducibility guarantee **within Docker's documented scope** (vendor claim — images are bit-for-bit, but behavior can still vary with host kernel/driver) | Docker docs (vendor); WSL2 backend is Docker Desktop's default | Bot tooling + **dataset/training pipelines** run in pinned containers — reproducibility for the *toolchain*, not for the game client (which is a Windows app, not containerized) |
| Hyper-V checkpoints (Win11) | Snapshot/restore of a VM's state | https://learn.microsoft.com/en-us/windows/win32/hyperv_v2/about-checkpoints (MS docs) | Candidate C only (moot if C is rejected on GPU grounds) |
| Windows Sandbox | Ephemeral, re-provisioned identical environment per launch; vGPU via `config.wsb` | https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-architecture (MS docs) | Short isolated *test runs* of risky client builds (not a persistent companion home) |
| LocalExile determinism | **Unmeasured** (repo R-2: G-DET gate) | repo DECISIONS.md | The one *unverified* determinism claim in the whole offline-testing story — everything above is deterministic *environment*; the *game's* determinism is LocalExile's problem |

**`verified-fact` vs `vendor-claim` discipline:** WSL export/import, `.wslconfig`, Sandbox architecture, and checkpoint capability are **documented Microsoft capabilities** (verified against MS docs). "Docker images are reproducible" is a **vendor claim** true within Docker's documented scope (image bits are identical; runtime behavior still depends on host OS/kernel/drivers — stated conservatively). LocalExile's spawn/loot determinism remains **unmeasured** (G-DET) and is the actual risk to *test* reproducibility, not the container layer.

### 5.3 Specialist-model training in the isolated environment

- **Data collection:** the bot records `(frame, state, input, outcome)` tuples from **B's client in its isolated runtime** (WSL2 distro snapshot / machine 2 / native iGPU — any candidate). Frames are captured at the *same resolution and settings the bot runs* (800×600 min) — training set must include the low-res iGPU domain, not just 1080p/1440p live frames (R-3 fidelity logic extends to the iGPU domain — **new open item**). Offline runs (LocalExile) yield labeled, reproducible, server-ground-truthed data; live runs (authorized, throwaway account) mint golden frames per patch (repo D-ORACLE-1).
- **Training pipeline:** runs **entirely offline on recorded data** — the pipeline (Docker/venv, pinned digests) never opens a connection to GGG's servers by construction. Training location options: engineering machine (H200 — contributes to dev only, per ground rules) **or the 4080 itself once B's client no longer occupies it** — 12 GB VRAM comfortably fine-tunes small CV models (YOLOv8n/s-class; repo 02 benchmarks: YOLOv8n 3.2M params — EE: fits with batch training in ≤ 12 GB). `engineering-estimate`.
- **What virtualization buys for training:** (i) *isolation* — a buggy/patched client build in B's environment cannot touch H's machine or account (especially (D)); (ii) *snapshotting* — the exact client+config+Proton state that produced a dataset shard is exportable (`wsl --export`) → dataset-to-environment traceability; (iii) *reproducible toolchain* — pinned Docker images for labeling/eval/retraining. What it does **not** buy: offline-ness of the live client (5.1), determinism of the game (G-DET), or any ToS change (4.2).

---

## 6. Recommendations

1. **Primary iGPU strategy (candidate A, native, same desktop) — conditional on P0-GPU:**
   - **Resolution:** **800×600** (UI-supported minimum; verified floor). 1280×720 only if CV template/detector calibration needs the extra pixels and P0-GPU shows headroom. 640×480 = config-edit only, conflicting reports — **not the default**.
   - **Settings (via Options + `Config.ini`, mirroring the community "potato" profile — https://www.reddit.com/r/pathofexile/comments/1vohon/ ):** antialias off, post-processing off, shadows off, screen shake off, texture quality minimum, **vsync off + `framerate_limit=60`, `framerate_limit_enabled=true`** (verified config keys, repo 01 a.2) → a *stable 60 Hz perception cadence* instead of an uncapped variable one (EE design choice; the bot's loop tracks measured frame rate, never assumes — repo 02).
   - **Display mode:** **Windowed** (required for capture robustness and the ExileApi-style ecosystem's own stated requirement, repo 01/02; borderless also acceptable — P0 confirms capture).
   - **Renderer:** **DirectX 11** on native Windows (the direct, un-translated path on the iGPU; ProtonDB's Vulkan preference is Linux-specific). Re-test Vulkan at M0 if DX11 shows driver issues (EE).
   - **GPU pinning:** Settings → System → Display → Graphics → Add `PathOfExile.exe` (the actual client exe, not the launcher — P0 confirms which exe renders) → **Power saving (iGPU)**; sync the vendor panel (Intel/AMD) to "integrated" for the same exe (per ASUS priority guidance, 2.3). **Verify the pin with per-process GPU monitoring before any bot work (P0-GPU).**
   - **Power/thermals:** plugged-in, Windows "Best performance" mode (dGPU stays available for H; iGPU boost clocks need headroom). M0 thermal check: sustained 2-client run.
2. **Fallback ranking if P0-GPU fails or iGPU perf is insufficient:** **(D) separate machine** (ToS-cleanest, R-1 solved by hardware, zero laptop contention) ≻ (A) native iGPU ≻ (B) WSL2+Proton (only if VRD→iGPU pinning is demonstrated at P0-WSL and Linux-side tooling is desired) ≻ **(C) Hyper-V VM — reject on client Win11** (no 3D acceleration; WARP ~5–20 fps EE).
3. **If candidate B is ever chosen:** pin `.wslconfig` (memory 12–16 GB, processors half, `gpuSupport=true`, latest WSL, check the mirrored-mode DPC bug on the installed version); track ProtonDB 238960 per patch; run the bot process *inside* WSL2 (P0-IN-W) so input stays on B's side of the boundary.
4. **ToS questions for the lead's decision (close under R-4):** (i) Does GGG's written approval explicitly cover **synthetic input automation** of B (the dominant issue in *every* topology)? (ii) If B runs under **Wine/Proton or a VM/WSL2**, does the approval address the **7.5 interpretation** (hosting environment as "software other than the authorized game client")? (iii) Confirm **2 clients / 2 accounts / same LAN** matches GGG's multi-client policy for the *league(s)* in question (re-verify the forum staff statements at authorization time — policy may evolve). (iv) Confirm the **throwaway/authorized test account** scope. (v) Design constraint to carry into the control spec: **no input mirroring from H** (GGG explicit) — B's input is generated locally to B's client.
5. **New gates to add to the project ledger:** **P0-GPU** (iGPU pin verified + FPS + iGPU shared-memory ceiling + capture cadence at 800×600), **P0-WSL** (VRD GPU choice, WSLg capture fidelity, network-spike check, in-VM input) — only if B is pursued, **P0-IN-W/P0-IN-V** (cross-boundary input reliability), **P0-LXL** (LocalExile under Wine) — only if B is pursued, **M0-thermal** (2-client sustained run).
6. **Training:** adopt the 5.3 pipeline — datasets recorded from B's isolated runtime at native operating resolution; pinned Docker toolchain; environment snapshots (`wsl --export`) for dataset-to-env traceability; training offline on recorded tuples only; 4080 freed by the iGPU strategy can host small-model fine-tuning locally (EE).

---

## 7. Go/No-Go criteria (concrete, measurable)

**GO — candidate A (native iGPU):**
1. P0-GPU: B's client process verified rendering on the **iGPU** (per-process GPU engine utilization on the iGPU > 0 and dGPU = 0 for that process) in an actual area with effects.
2. Sustained **≥ 30 fps** at 800×600 minimum settings in a dense area (town + active combat + effects), median over ≥ 5 min; **≥ 45 fps preferred** for headroom.
3. iGPU shared-memory usage **< 4 GB** (Task Manager GPU "Shared"); dGPU VRAM usage attributable to B's client **= 0**.
4. Capture: mss/DXGI capture of B's window delivers a clean frame at the 60 fps cap with **no tearing/placeholder artifacts**; end-to-end perception tick (capture→WorldState) ≤ ~20 ms at 800×600 (EE budget vs D-CTRL-1's 33 ms loop).
5. Input: P0-IN (repo R-1) passes for the chosen topology — B's inputs reach B's client while H plays on the dGPU client.
6. M0-thermal: 60-min 2-client run — no thermal throttling of iGPU below 30 fps, no dGPU starvation of H.

**NO-GO — candidate B (WSL2+Proton)** if any of: VRD presents the **dGPU** (and no pinning lever found); WSLg window capture < 30 fps clean frames; cross-boundary input unreliable (dropped/mis-targeted inputs at > 0.1%); Proton regression after a patch with no community fix within ~2 weeks; WSL2 network spike bug observed on the installed version (70+ ms host-wide spikes).

**NO-GO — candidate C (Hyper-V VM, client Win11):** pre-emptively, on the verified-fact absence of DDA/GPU-P on client OS (MS docs) — unless WARP rendering is measured ≥ 30 fps at 800×600 (expected: 5–20 fps EE; do not spend the P0-VM gate unless the lead wants hard numbers).

**GO — candidate D (separate machine):** machine 2 hardware ≥ official minimums (any 2016+ iGPU laptop), R-4 authorization covers the 2-PC deployment, ToS audit logging runs on m2; no performance gate beyond "playable at 30+ fps" (it's a normal game box).

---

## 8. Open questions

1. **What is the exact iGPU SKU on the target laptop** (Intel UHD 48EU / Iris Xe 96EU / AMD 780M / other)? Determines the 2–4× performance margin. (Identify: `dxdiag` / Task Manager.)
2. **Does native PoE1 honor the Windows per-app "Power saving" GPU preference?** (No custom adapter selector found in its config, but behavior unmeasured.) → P0-GPU.
3. **Is 640×480 stable in PoE1?** (Forum: snaps back to 800×600; Reddit: users ran it, some at 6 fps on ancient CPUs.) → P0-GPU decides; default is 800×600 regardless.
4. **Which host GPU does the WSL2 VRD present on a hybrid laptop** (iGPU vs dGPU)? No MS doc or community answer found. → P0-WSL (only if B is pursued).
5. **Does LocalExile's patched client run under Wine/Proton?** No reports found. → P0-LXL (only if B is pursued).
6. **How does synthetic input cross the WSL2 boundary** (host SendInput → WSLg window → RDP input → VM, vs bot process inside WSL2)? Unmeasured. → P0-IN-W (only if B is pursued).
7. **GGG's interpretation of ToS 7.5 for a client hosted under Wine/Proton/VM/WSL2** — no public statement found. → R-4, GGG correspondence.
8. **Do GGG's behavioral heuristics distinguish same-IP dual-clienting (human+human) from same-IP (human+bot)?** Not public. Residual risk in (A) and (D); audit log is the mitigation.
9. **Current status of the WSL2 mirrored-mode vSwitch DPC bug (70–116 ms host-wide latency spikes, filed 2026) on the target WSL version** — verify WSL version + long-session RTT monitoring if B is pursued.
10. **PoE1 UI legibility for CV at 800×600** (UI scales with resolution — the fixed-aspect quirk noted in repo 03 F3): template/ROI geometry must be calibrated at the operating resolution — new calibration item, not a blocker.

---

## 9. Risks & caveats

- **All target-rig performance numbers are engineering estimates** (repo R-5 discipline): the iGPU SKU, the pin behavior, the WSL2 overhead, and WARP fps are sourced from other hardware/benchmarks and must be measured at M0/P0. Nothing here is a measurement on the target machine.
- **Benchmark transfer limit:** 3DMark Time Spy ratios (iGPU vs GTX 650 Ti) are a *necessary, not sufficient* feasibility argument — PoE1's real bottleneck at low res is often CPU, and dense endgame areas spike GPU load. Community iGPU datapoints (Intel HD 2000 @ ~30 fps 640×480; Steam Deck @ ~45 fps) are **single-source, low-confidence** anchors, used only as corroboration.
- **Vendor claims are labeled, not demonstrated:** WSLg "much closer to native at low frame rate/iGPU" (MS), Intel dynamic-memory behavior (Intel), Docker reproducibility (Docker, within its documented scope). None was independently measured here.
- **GGG forum staff statements (2023–2025) are the best available policy text, but policy can evolve**; re-verify verbatim at authorization time. They are *staff forum statements*, not the legal ToS text — the ToS (clause 7) + Developer Docs remain the binding documents.
- **ProtonDB Gold ≠ GGG approval.** It is empirical community practice (1,179+ reports, ongoing). Absence of observed enforcement is not a GGG sanction — stated to avoid the classic conflation.
- **Thermal/thermodynamic risk on a laptop:** two sustained GPU workloads (H on dGPU at 100% + B on iGPU) plus optional local training on the 4080 — M0-thermal gate is mandatory before any long co-op session.
- **WSL2 default resource claims (32 GB RAM, all CPUs) will silently starve H's client if not pinned** — `.wslconfig` pinning is a deployment prerequisite, not an optimization.
- **Input-mirroring prohibition (GGG, explicit):** any future design where B replays H's physical input is *banned by the policy text* — carry as a hard design constraint.
- **The ToS floor is unchanged by any isolation choice:** D-TOSS-1 — synthetic input automation is the dominant, topology-invariant risk; virtualization changes only the *interpretation* surface (7.5), and offline testing removes engineering risk but **not live ban risk**.

---

## Findings index (for machine validation)

1. `verified-fact` — GGG official multi-client policy: max 2 clients/PC; more on a separate PC ("laptop on the side"); emulators not okay *for >2 clients*; no input mirroring; separate accounts. https://www.pathofexile.com/forum/view-thread/3706707 (Vash_GGG 2025); https://www.pathofexile.com/forum/view-thread/3361062 (RoryF_GGG 2023); https://www.pathofexile.com/forum/view-thread/3403923 (Will_GGG/Drew_GGG 2023)
2. `verified-fact` — Windows per-app GPU preference: Settings→Display→Graphics, options Let Windows decide / Power saving / High performance; on Win10 2004+ the Windows setting can take priority over vendor control panels. https://www.asus.com/support/faq/1044213/ ; https://help.bethesda.net/app/answers/detail/a_id/59430/~/how-can-i-set-my-primary-gpu-for-a-game-in-windows-10%2F11%3F
3. `verified-fact` — Intel iGPU uses system memory, dynamically allocated, no ongoing reservation; reports "128 MB fictitious dedicated" for compatibility. https://www.intel.com/content/www/us/en/support/articles/000020962/graphics.html
4. `verified-fact` — DDA and GPU-P not supported on desktop-class hardware or client OS (Win 10/11 Pro); GPU-P (server) requires Windows Server 2025+. https://learn.microsoft.com/en-us/troubleshoot/windows-server/virtualization/troubleshoot-hyper-v-gpu-assignment-partitioning-passthrough-issues
5. `verified-fact` — Windows Sandbox gets WDDM GPU virtualization (WDDM 2.5+), vGPU via `config.wsb`, WARP fallback; GPU-P/VRD supports D3D11 (not DX12/Vulkan in the supported path). https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-architecture ; https://learn.microsoft.com/en-us/windows-hardware/drivers/display/gpu-paravirtualization
6. `vendor-claim` — WSLg v1: vGPU interops with the compositor through system memory; overhead ∝ presentation rate, up to ~50% at 600 fps on dGPU, "much closer to native" at lower fps / on iGPU. https://github.com/microsoft/wslg/blob/main/README.md
7. `verified-fact` — WSL2 config: memory default 50% of host RAM, `gpuSupport=true` default, `networkingMode` (NAT default/mirrored/bridged-deprecated), `safeMode`, custom `kernel`. https://learn.microsoft.com/en-us/windows/wsl/wsl-config
8. `verified-fact` — `wsl --export` / `wsl --import` (tar or `.vhdx`) for distro backup/move/snapshot. https://learn.microsoft.com/en-us/windows/wsl/basic-commands ; https://learn.microsoft.com/en-us/windows/wsl/faq
9. `verified-fact` (community-verified rating base) — PoE1: Gold on ProtonDB (1,179+ reports), Valve "Playable" on Steam Deck; Vulkan renderer favored on Linux; "Dynamic Resolution doesn't work on Linux". https://www.protondb.com/app/238960
10. `verified-fact` — PoE1 official minimums: Win10, quad-core 2.6 GHz, 8 GB RAM, **GTX 650 Ti / HD 7850**, **DirectX 11**, 40 GB. https://help.steampowered.com/en/wizard/HelpWithGameTechnicalIssue?appid=238960
11. `verified-fact` — 3DMark Time Spy (GPU): GTX 650 Ti ≈ 603–712; Iris Xe G7 96EU ≈ 1,287–1,560; Radeon 780M ≈ 2,784–2,832 (iGPUs at/above the official minimum GPU). https://esports.hwbot.org/benchmarks/3dmark_-_time_spy_(gpu)/submissions/5380863 ; https://nanoreview.net/en/gpu-compare/radeon-780m-vs-intel-iris-xe-graphics-g7-96eu ; https://www.notebookcheck.net/Iris-Xe-G7-96EUs-vs-Radeon-780M-vs-Radeon-760M_10364_11564_11566.247598.0.html
12. `verified-fact` — PoE1 UI minimum resolution 800×600 (smallest option); edits below snap back (600×450 test); 640×480 runs reported by other users. https://www.pathofexile.com/forum/view-thread/99186/page/2
13. `verified-fact` (community-documented failure class) — some Windows apps with custom DXGI adapter selectors ignore the per-app GPU preference; the honoring API is `IDXGIFactory6::EnumAdapterByGpuPreference`. https://github.com/storytold/craft-launcher/issues/399
14. `vendor-claim` — vkd3d-proton (D3D12→Vulkan) / DXVK (D3D9/11→Vulkan) as Proton's translation layers; `VKD3D_VULKAN_DEVICE` can force the Vulkan device. https://github.com/SildurFX/vkd3d-proton/blob/master/README.md
15. `verified-fact` (issue-tracker evidence) — WSL2 Intel iGPU Vulkan needs a non-default ICD (Intel OneAPI WSL2 ICD or built Mesa `dzn`); AMD ships a WSL2 Vulkan ICD (Adrenalin 26.1.1+); proxy measurement ~2/3 native-Windows Vulkan speed on an Arrow Lake iGPU. https://github.com/microsoft/WSL/issues/12634
16. `verified-fact` (filed bug, specific WSL version) — WSL2 mirrored-mode stale port reservations can spike host vSwitch latency 70–116 ms. https://github.com/microsoft/WSL/issues/41162
17. `engineering-estimate` — PoE1 at 800×600/720p min on the target iGPU: expected ≥ 30 fps (likely 45–60+) — unmeasured; gate P0-GPU. Anchors: findings 9, 11, 12.
18. `engineering-estimate` — PoE1 under WARP (Hyper-V VM, client Win11): 5–20 fps at 720p min; unmeasured; pre-emptive NO-GO on finding 4.
19. `engineering-estimate` — WSL2 display-path overhead at 30–60 fps: ~5–15% (vendor model, finding 6).
20. `hypothesis` — native PoE1 honors the OS per-app GPU preference (no custom DXGI selector observed in its config surface) — gate P0-GPU.
21. `hypothesis` — LocalExile's patched client runs under Wine/Proton — no reports found — gate P0-LXL.
22. `hypothesis` — host SendInput reaches the WSLg window / bot-in-WSL2 input path is reliable — gate P0-IN-W.
23. `hypothesis` — GGG reads a Wine/Proton/VM-hosted client as still "the authorised game client" (7.5) — no public statement; R-4.
24. `unresolved` — which host GPU the WSL2 VRD presents on a hybrid laptop — gate P0-WSL.
25. `unresolved` — GGG's behavioral heuristics re: same-IP dual-clienting — no public statement.
26. `verified-fact` — no GGG public statement found (searched 2026-12-03) on Wine/Proton, VM/WSL2 hosting, or low-res/iGPU operation; enforcement record for Proton users: none observed (community practice ongoing, finding 9).

---

## Sources (all consulted 2026-12-03)

- **GGG:** ToS https://www.pathofexile.com/legal/terms-of-use-and-privacy-policy · Developer Docs https://www.pathofexile.com/developer/docs · Multi-client policy threads 3706707 / 3361062 / 3403923 / 3143493 (forum.pathofexile.com) · Minimum resolution thread 99186 · Config dump 3191695 · 640×480/becoming-unplayable reddit r/pathofexile b71f7g · Potato-settings tutorial reddit 1vohon
- **Microsoft:** wsl-config https://learn.microsoft.com/en-us/windows/wsl/wsl-config · WSL basic commands (export/import) https://learn.microsoft.com/en-us/windows/wsl/basic-commands · WSL FAQ https://learn.microsoft.com/en-us/windows/wsl/faq · Hyper-V GPU assignment/troubleshooting https://learn.microsoft.com/en-us/troubleshoot/windows-server/virtualization/troubleshoot-hyper-v-gpu-assignment-partitioning-passthrough-issues · GPU paravirtualization (WDDM) https://learn.microsoft.com/en-us/windows-hardware/drivers/display/gpu-paravirtualization · Windows Sandbox architecture https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-architecture · WSLg architecture blog https://devblogs.microsoft.com/commandline/wslg-architecture/ · wslg README (v1 sysmem interop) https://github.com/microsoft/wslg/blob/main/README.md · Hyper-V checkpoints https://learn.microsoft.com/en-us/windows/win32/hyperv_v2/about-checkpoints · MS Q&A: GPU-P DX11-only https://learn.microsoft.com/en-us/answers/a/12323326 ; software-video Gen1/Gen2 https://learn.microsoft.com/en-us/answers/questions/5847959/
- **Vendors:** Intel graphics-memory FAQ https://www.intel.com/content/www/us/en/support/articles/000020962/graphics.html (+ 000097336, 000041253) · ASUS GPU-priority FAQ https://www.asus.com/support/faq/1044213/ (+ 1046445) · Dell switchable-graphics guide https://www.dell.com/support/kbdoc/en-us/000190229/ · Bethesda GPU selection https://help.steampowered.com/en/wizard/HelpWithGameTechnicalIssue?appid=238960 (system requirements)
- **Community/benchmark:** ProtonDB https://www.protondb.com/app/238960 · caniplayonlinux.com/games/path-of-exile/ · steamdeckplayable.com · 3DMark https://www.3dmark.com/spy/32209402 · hwbot Time Spy GTX 650 Ti https://esports.hwbot.org/benchmarks/3dmark_-_time_spy_(gpu)/submissions/5380863 · nanoreview 780M vs 96EU · notebookcheck 780M iGPU analysis + comparison pages · lowendgaming Intel HD 2000 list https://www.reddit.com/r/lowendgaming/comments/1n6cru6/
- **GitHub (issue-tracker evidence):** microsoft/WSL #12634 (Intel iGPU Vulkan ICDs in WSL2), #41162 (mirrored-mode DPC latency bug), #41470 (bind() ~10 ms) · SildurFX/vkd3d-proton README · storytold/craft-launcher #399 (GPU preference ignored)
- **Repo cross-refs:** docs/DECISIONS.md (D-CTRL-1, D-ORACLE-1, D-TOSS-1, R-1, R-2, R-3, R-4, R-5) · docs/research/01-poe1-mechanics.md (client, ToS 7, config) · docs/research/02-perception-state.md (capture/input latency) · docs/research/03-architecture-decision-perf.md (33 ms tick, network 30–200 ms, F2/F3)
