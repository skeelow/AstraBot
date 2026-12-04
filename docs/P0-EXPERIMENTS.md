# AstraBot — P0 Experiments: R-1 Input Isolation

**Purpose:** decide the R-1 input-isolation architecture on **measured evidence**, not vendor
claims. These experiments run on the **TARGET machine** (RTX 4080 Laptop 12 GB dGPU + an
**integrated GPU** + 64 GB RAM + WSL2). The bot needs only (a) accurate, consistent,
machine-readable frames and (b) responsive, **independent** input — not pretty graphics.

**Framing.** The companion's character **B** plays in the **same PoE area** as the human's
character **H** (same party/instance). So the bot senses **H through B's OWN client's
viewport** (H is a rendered entity there) and drives **B in its OWN input domain**. The goal
of these tests is to find an input domain for B that (1) **never leaks input to H's client**,
(2) **stays active while H plays** (true concurrency), and (3) ideally does **not consume RTX
4080 VRAM**.

**Candidates under test** (do NOT assume any is superior; do NOT treat commercial claims —
e.g. "unfocused controller input", "full minimize support" — as demonstrated). Mapping to
`DECISIONS-R1.md` (A/B/C/D):
- `C-NAT` = **A** — native 2nd instance, pinned to the **iGPU**, same Windows desktop
  (SendInput). **No input isolation** (needs a mechanism); renders fine on the iGPU.
- `C-WINE` = **B** — PoE1 under **Wine/Proton in WSL2**, input via the WSL2 X display. Strong
  input isolation; **GPU is the risk** (dzn crashes on NVIDIA; VRD→iGPU-vs-dGPU unresolved).
- `C-VM` = **C** — PoE1 in a **Hyper-V VM on the iGPU** (GPU-PV), input injected into the VM.
  Structural input isolation; **PRIMARY** — DDA/GPU-P not on client Win11, so it hinges on
  GPU-PV (unresolved → T4/P0-GPUVM).
- `C-2M` = **D** — B's client + perception/actuation on a **separate physical machine**.
  **Cleanest** (hardware) input isolation; ToS-cleanest; costs a 2nd box.
- (Existing same-desktop candidates, only relevant if A is chosen: `C-GPAD` virtual
  gamepad/controller, `C-POST` PostMessage, `C-FSEQ` focus-sequential.)

Report format per test: **PASS/FAIL** + the raw numbers (FPS, VRAM, RAM, latency, template
confidence, input-leakage count) + any crash logs. These measurements feed the R-1 decision
and the PERFORMANCE budgets.

## ⭐ RESULTS SO FAR (2026-12-03 evening) — WSL2 (B) input isolation
**Environment confirmed:** target rig = **Windows 11 Home** (not Pro), Intel Iris Xe iGPU,
RTX 4080 Laptop 12 GB, 64 GB RAM, WSL2 (Ubuntu 26.04) + Wine 10 + Mesa Dozen.

**Rendering (T1-equivalent) — PASS:** PoE1 runs under Wine/Dozen on the **iGPU** at ~40–45
FPS @ ~1080p (1080×768), 4080 idle. `[F]` iGPU pin: `MESA_VK_DEVICE_SELECT=8086:a7a0` +
`MESA_VK_DEVICE_SELECT_FORCE_DEFAULT_DEVICE=1`. Depends on local Mesa/Dozen patches
(`~/poe-work/CHANGES.md`, `~/poe-launch.sh`).

**Candidate C (Hyper-V VM) — NO-GO:** Home edition has **no Hyper-V management stack**
(`Get-VMHostPartitionableGpu`/`Add-VMGpuPartitionAdapter` unavailable). T4/P0-GPUVM is moot.

**Input isolation (T5/P0-IN) — IN PROGRESS, not closed.** Game is **X11 via XWayland**
(`winex11.drv/.so`), window discoverable via xdotool (WM_NAME "Path of Exile"). Input-method
results (controlled Wine test app + game):

| Method | Result |
|---|---|
| ydotool / uinput | No delivery |
| XTEST, foreground focus | **WORKS** |
| XTEST, background X11 focus | No delivery |
| XSendEvent direct to window | No delivery |

**Finding:** WSLg delivers XTEST **only to the foreground/active window** → plain XTEST can't
give true concurrency. No-leak (Windows Notepad clean) expected structurally, **not yet
proven** via the 4-criteria test: (A) input reaches Linux app · (B) Windows keeps its
foreground · (C) physical Windows input independent · (D) no synthetic input reaches Windows.

**Next (decided):** game under **Xephyr** (nested GPU X server, own focus domain) → measure
(1) XTEST delivery while game is **background** on outer display, (2) **iGPU rendering held**
(≥30 FPS, iGPU not software). **Gate:** both pass → **B wins**; either fails → **pivot to D
(separate machine)**. Bounded effort.

---

## T0 — Hardware census (5 min)  `[RUN NOW]`
- iGPU model + driver; dGPU (`nvidia-smi`).
- Can Windows assign a **per-app GPU**? (Settings → Display → Graphics → add app → Prefer GPU.)
- **Report:** iGPU model, per-app-GPU assignment available (Y/N), dGPU+iGPU driver versions.

## T1 — iGPU native render + low-res CV  `[RUN NOW]`
- Launch a 2nd PoE1 instance (or a D3D11 test app if no 2nd account) **pinned to the iGPU**.
  Try **640×480, 800×600, 1280×720**, minimum settings, VSync off.
- **Measure:** launches + renders on the iGPU (no OOM/crash)? FPS. GPU monitor: iGPU is
  rendering it (iGPU memory used), **RTX VRAM for it ≈ 0**.
- **CV check:** template-match a fixed UI element (HP orb / a skill slot / flask belt) at
  640×480 and 720p. *(Probe script provided on request.)* **Report:** template confidence per res.
- **GO/NO-GO:** iGPU renders PoE1 stably at 720p-min **+** CV template confidence acceptable
  **+** RTX VRAM untouched for the bot's instance.

## T2 — Dual-instance VRAM isolation  `[RUN NOW]`
- Human's PoE1 on **RTX 4080** (normal settings) **+** bot's PoE1 on **iGPU** (720p-min),
  simultaneously, 10 min.
- **Measure:** RTX VRAM (human), iGPU memory (bot), total system RAM, both stable, no GPU
  contention (FPS stable on both).
- **GO/NO-GO:** both stable; RTX reserved for human; bot on iGPU; system-RAM headroom OK.

## T3 — WSL2 + Proton PoE1 + input isolation  `[after iso-01 research]`
- In WSL2, launch the real PoE1 under **Proton** (DXVK). **Measure:** launches + renders?
  Proton version + DX12 status. WSLg window res + FPS. Which GPU (dGPU via WSLg, or pinnable
  to iGPU)?
- **Capture:** can an external process grab frames from the WSL2 X display / WSLg window?
- **INPUT ISOLATION (R-1 make-or-break):** with the **Windows** PoE focused, drive the WSL2
  game via synthetic X input (`xdotool`/`XTEST`) scoped to the WSL2 X display. Does input
  reach the WSL2 game **AND** stay out of the Windows desktop?
- **GO/NO-GO:** PoE1 runs under Proton in WSL2 **+** frames capturable **+** input isolated
  (0 leakage to the Windows desktop).

## T4 / P0-GPUVM — Hyper-V VM on the iGPU via GPU-PV  `[after iso-02 — PRIMARY experiment]`
- DDA/GPU-P are **not supported on client Win11** `[F]` — so this tests the **GPU-PV**
  (Virtual Render Driver) path, the one live candidate. **Gate 1:** `Get-VMHostPartitionableGpu`
  on this host — **does the iGPU enumerate?** (else try a driver update, then
  `GpuVirtualizationFlags=1`; if still nothing → **VM path NO-GO**, fall to D / separate machine.)
- Create a **Gen-2 Win11 guest** (vTPM, fixed 8 GB RAM, checkpoints off); `Add-VMGpuPartitionAdapter
  -InstancePath <iGPU>`; copy the host iGPU driver into the guest `HostDriverStore`. **Measure:**
  PoE1 in the guest (borderless, DX11, 720p-min) **sustained FPS** (10-min soak, dense area);
  in-guest capture latency; host check that H's 4080 is unaffected.
- **Input isolation (structural — verify anyway):** guest `SendInput` while a host window is
  focused → host receives nothing (and converse).
- **GO/NO-GO:** iGPU enumerates partitionable **+** PoE1 **≥30 fps** (floor 20 @720p) **+** input
  isolated **+** **60-min stability** (watch the known dxgkrnl GPU-PV feature-flag bug). **This
  decides C — the top recommendation.**

## T5 — Input-isolation make-or-break  `[on whichever of T1–T4 works]`
- Human's client focused on the primary desktop; bot's client in its isolated env. Bot
  issues move/cast input.
- **Measure:** **ZERO** input reaches the human's client (0 camera turns / casts / keystrokes
  on the human's side) **AND** the bot's client responds.
- **GO/NO-GO:** input leakage = 0 **+** bot responsive. **THIS is the measurement that
  decides R-1.**

## T6 — Same-area sensing  `[runnable now on LocalExile, or T1/T2]`
- Both characters in the **same area** (LocalExile party, or the two instances in one area).
- **Measure:** can the bot detect the **HUMAN's character** in the **BOT's OWN** client
  viewport (position, name, HP bar, death state) via CV? (H is just another rendered entity.)
- **GO/NO-GO:** the bot senses H's state from its own client → sensing H needs **no** access
  to H's machine.

---

## Decision rule (lead applies after T0–T6 + iso-01..03 research — see `DECISIONS-R1.md` §5)
Input isolation is **solved by domain separation** (the isolated candidates) — verified, not in
doubt. The decision now ranks the isolated candidates on **GPU-on-iGPU feasibility + the
measured numbers**, in this test order:
1. **C (Hyper-V VM on iGPU)** — GO if T4/P0-GPUVM: iGPU partitionable **+** PoE1 ≥30 fps
   **+** T5/P0-IN clean **+** 60-min stable. **Best outcome (concurrency + iGPU + no extra
   hardware).**
2. **D (separate machine)** — the robust fallback if C no-go's; GO on any 2016+ iGPU box
   **+** R-4 authorization **+** audit log. ToS-cleanest, input isolation by hardware.
3. **A (native iGPU)** — only if true concurrency is waived (bot pauses while H plays)
   **+** T1/P0-GPU: iGPU pin verified **+** ≥30 fps **+** iGPU shared-mem <4 GB **+** the A-path
   input mechanism (T5) is clean.
4. **B (WSL2+Proton)** — only if the VRD→iGPU is pinnable **+** renders ≥30 fps **+** in-VM
   input reliable (and reproducible Linux tooling is a priority).
**Honest fallback:** if **no** candidate passes T5 (input isolation), the companion milestone
is re-scoped — say so in DECISIONS.md; do not force a choice the evidence doesn't support.
**Every topology still requires R-4 written authorization before live running.**
