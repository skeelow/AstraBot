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
e.g. "unfocused controller input", "full minimize support" — as demonstrated):
- `C-NAT` — native 2nd instance, pinned to the **iGPU**, same Windows desktop (SendInput)
- `C-WINE` — PoE1 under **Wine/Proton in WSL2**, input via the WSL2 X display
- `C-VM` — PoE1 in a **Hyper-V VM on the iGPU**, input injected into the VM
- `C-2M` — B's client + perception/actuation on a **separate physical machine**
- (Existing same-desktop candidates for comparison: `C-GPAD` virtual gamepad/controller,
  `C-POST` PostMessage, `C-FSEQ` focus-sequential.)

Report format per test: **PASS/FAIL** + the raw numbers (FPS, VRAM, RAM, latency, template
confidence, input-leakage count) + any crash logs. These measurements feed the R-1 decision
and the PERFORMANCE budgets.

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

## T4 — Hyper-V VM on the iGPU  `[after iso-02 research]`
- Hyper-V VM (Linux first) on the **iGPU** (or virtio-gpu). **Measure:** PoE1 renders at
  720p-min (native or via Proton-in-VM)? VM display→capture latency. Input injected into the
  VM — isolated from the host?
- **GO/NO-GO:** renders on the iGPU in the VM **+** input isolated **+** latency acceptable.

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

## Decision rule (lead applies after T0–T6 + research)
Rank the surviving candidates on the nine brief criteria (reliability, responsiveness,
compute, maintainability, complexity, testability, extensibility, human-cooperation,
recovery), **weighted by the measured numbers from T0–T6**. The R-1 choice is the candidate
that (1) shows **0 input leakage** in T5, (2) senses H in T6, (3) leaves RTX VRAM for H, and
(4) is maintainable — not the one that looks most elegant. If **no** candidate passes T5, the
honest outcome is that the companion milestone is re-scoped (say so in DECISIONS.md); do not
force a choice the evidence doesn't support.
