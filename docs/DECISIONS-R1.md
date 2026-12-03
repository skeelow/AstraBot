# AstraBot — R-1 Input Isolation: Decision Spine

**Date:** 2026-12-03 · **Role:** Lead-engineer synthesis (Lizzy)
**Inputs:** the three isolation research reports (`docs/research/iso-01..03`), cross-
verified by me against primary Microsoft docs (2026-12-03).
**Scope:** resolves the *structure* of R-1. The *final candidate choice* is gated on
the physical experiments in `docs/P0-EXPERIMENTS.md` (P0-GPU / P0-GPUVM / P0-WSL /
P0-IN / P0-thermal) — all performance numbers are **estimates** until measured on the
target rig (R-5 discipline).

**Evidence labels:** `[F]` verified (primary source, or I checked it myself) ·
`[VC]` vendor claim (not independently measured) · `[E]` engineering estimate ·
`[U]` unresolved (named gate).

---

## 1. The realization that reframes R-1
The companion character **B** and the human **H** play in the **same server-side PoE
area/instance**. Therefore:
- **Sensing:** H's character is rendered **inside B's own client**. The bot senses H
  (position, name, HP bar, death) through **B's own viewport**. Sensing H needs **no
  access to H's machine**. *(Resolves the adversarial review's "no channel to sense
  the human" finding — independent of the isolation topology.)*
- **Coordination:** in-game, via **GGG's servers** (party/follow/duty in the behavior
  tree). No A↔B side channel is required; the game server is the authoritative
  coordinator.
- **Consequence:** R-1 is **not** "how do we let the bot see the human." R-1 is
  purely: **"how do we inject B's input so it can never reach H's client, while B
  stays active during H's play?"** That question is answered by *where B's client
  lives* — an **input domain separate from H's desktop**.

## 2. Input isolation is SOLVED by domain separation (not a mechanism)
Verified by mechanism across iso-01/02/03:
- **WSL2 (B):** bot actuation = XTEST on the WSL2 X display (`DISPLAY=:0`). The
  Windows desktop is a **separate** input stack with no bridge. XTEST injected in
  WSL2 **cannot reach H's client** regardless of which Windows window is focused.
  **Strong, high-confidence.** (iso-01 §C)
- **Hyper-V VM (C):** the guest is a **separate OS** with its own win32k + input
  queues. Bot `SendInput` in the guest lands in the guest's input stream; reaching
  the host is **structurally impossible**. (iso-02 §b.2)
- **Separate machine (D):** hardware isolation; `SendInput` on machine 2 is
  machine-global *to machine 2 only*. **Cleanest.** (iso-02 §c)
- **Native same-desktop (A):** **NO** isolation — `SendInput` is machine-global on
  the shared desktop. A avoids leaking into H only via a *mechanism* (virtual-gamepad
  / PostMessage / focus-sequential) — the **original** R-1 problem — and
  **focus-sequential freezes the bot while H plays** (no true concurrency).

**Bottom line:** for **true concurrency** (B active while H plays — the project
goal), **A (native) is out** unless a focus-independent input mechanism is proven.
The candidate set is **B / C / D** (isolated input domain). The decision reduces to:
**"Which of B / C / D can render PoE1 on the iGPU at the frame-rate floor?"**

## 3. The GPU is the deciding factor (input is a non-issue for B/C/D)

| Candidate | Input isolation | B's GPU on this rig | 4080 free for H | Verdict |
|---|---|---|---|---|
| **A · native iGPU** | ✗ (needs mechanism) | iGPU, **native** — renders fine (iGPU ≫ PoE1's 2012-era min GPU) `[F]` | yes (if pin holds) | **out for concurrency**; kept only if the bot pausing while H plays is acceptable |
| **B · WSL2+Proton** | ✓ strong | host GPU via VRD — **iGPU or dGPU? `[U]` P0-WSL**; dzn-Vulkan **crashes on NVIDIA** (bug) `[F]`, slow on iGPU `[F]` | **risk** if VRD→dGPU | viable **only** if VRD→iGPU is pinnable **and** renders ≥30 fps |
| **C · Hyper-V VM** | ✓ structural | **DDA/GPU-P: NOT supported on client Win11 `[F]`** → WARP (CPU, ~5–20 fps `[E]`) *unless* GPU-PV partition is available on client Win11 — **`[U]` P0-GPUVM (source conflict)** | yes | the **high-value gamble** |
| **D · separate machine** | ✓ hardware | machine-2's **own** GPU (native, full perf) | n/a (A keeps it) | **surest**; ToS-cleanest; costs a 2nd box |

### The verified hinge (I checked the MS docs myself, 2026-12-03)
- **`[F]` DDA and GPU-P are NOT supported on client Windows (Win 10/11 Pro).**
  "To use GPU-P, the host computer has to run Windows Server 2025"; GPU-P's
  supported-GPU list is datacenter cards (A2/A10/A16/A40/L-series) — **no GeForce,
  no iGPU.** → **C cannot get the iGPU via DDA or GPU-P.**
  Source: learn.microsoft.com — *Hyper-V GPU assignment, partitioning, and
  passthrough troubleshooting guidance*.
- **`[F]` GPU-PV (paravirtualization / VRD) is a real WDDM feature since Win10 1803
  and is explicitly documented for *client* scenarios** ("the host OS shares the GPU
  between VMs and user applications"); **without a PV GPU the guest falls back to
  BasicRender (WARP).** This is the path WSL2 and Windows Sandbox use.
  Source: learn.microsoft.com — *GPU paravirtualization*.
- **`[U]` → P0-GPUVM:** whether a **standalone client-Win11 Hyper-V Gen-2 VM** can
  obtain a GPU-PV partition is **genuinely unresolved** — the MS driver docs list
  client scenarios, a bot vendor + a real Intel Iris-Xe walkthrough show it working,
  and an MS Q&A expert says it is "not available for standard Hyper-V VMs on client
  Windows." **Resolve empirically; do not argue it.**

## 4. R-5 (VRAM) and R-4 (ToS) — solved by the iGPU strategy; topology-invariant
- **R-5 VRAM:** the iGPU sources memory **dynamically from system RAM** (Intel
  official FAQ — no ongoing reservation) `[VC]`. On 64 GB, a 720p/min PoE1 (~1–2 GB
  `[E]`) is trivial; the dGPU's **12 GB stays entirely for H.** So "two clients on a
  12 GB card" is solved **by construction** whenever B renders on the iGPU (A/C/D).
- **R-4 ToS:** the dominant risk is **topology-invariant** — the synthetic-input
  automation itself (ToS 7.3 + Developer Docs macro rules). Virtualization changes
  only the 7.5 *interpretation* surface (is the hosting env "software other than the
  authorized client?"); **GGG has no public statement** on Wine/Proton/VM/WSL2
  hosting. **D-TOSS-1 (prior written authorization) is a precondition in EVERY
  case.** **D (separate machine) is ToS-cleanest** — it is GGG's own named remedy
  ("separate PC in the room"). All topologies = 2 clients / 2 accounts / 1–2 PCs =
  within GGG's stated "≤2 clients per PC" cap `[F]`.
  **Hard design constraint (GGG, explicit): NO input mirroring from H — B's input is
  generated locally to B's client.**

## 5. LEAD RECOMMENDATION (evidence-based; final choice gated on the experiments)
The same perception/control/actuation stack runs across A/B/C/D (the channel-agnostic
seam applied to the environment) — **only "where B's client lives" changes.**
Test order:
1. **Run P0-GPUVM first** (~1 day, fully reversible). Highest-value experiment: if
   client-Win11 GPU-PV exposes the iGPU and PoE1 renders **≥30 fps** in the guest
   with clean input isolation + 60-min stability → **choose C (Hyper-V VM on the
   iGPU).** Best outcome: concurrency + iGPU isolation + **no extra hardware** +
   structural input isolation.
2. **If P0-GPUVM NO-GOes** (GPU-PV unavailable on client / WARP < 30 fps) →
   **choose D (separate machine)** — the robust, un-fancy default: no GPU gamble,
   input isolation by hardware, ToS-cleanest. Cost: a 2nd box (any 2016+ iGPU laptop
   ≥ PoE1's 2012-era minimum). *(B/WSL2 only if the user specifically wants the
   reproducible Linux env AND P0-WSL shows VRD→iGPU is pinnable.)*
3. **A (native iGPU) is retained** as a fallback **only if** true concurrency is
   waived (accept the bot pausing while H plays) **and** P0-GPU confirms the iGPU
   pin + frame-rate floor. Simplest / lowest-fragility, but **no concurrency**.
- **B (WSL2+Proton)** is the weakest isolation-by-domain path on GPU grounds (dzn-on-
  NVIDIA crash; VRD GPU choice unresolved) but the best if reproducible offline
  tooling (`wsl --export`) is a priority.

### Decision rule (what the measurements plug into)
- **C** if P0-GPUVM: iGPU enumerates partitionable **+** PoE1 ≥30 fps (floor 20 @720p)
  in guest **+** P0-IN clean **+** 60-min stable.
- else **D** (always GO: any 2016+ iGPU box **+** R-4 authorization **+** audit log).
- else **A** if concurrency waived **+** P0-GPU: iGPU pin verified **+** ≥30 fps
  **+** iGPU shared-mem <4 GB **+** P0-IN (mechanism) clean.
- **B** only if VRD→iGPU pinnable **+** renders ≥30 fps **+** in-VM input reliable.

## 6. What this does NOT decide (gated)
- **The final A/B/C/D choice** — needs the user's physical experiments on the target
  rig. Nothing in the research is a measurement on the target machine yet.
- **The iGPU SKU** (Intel 48EU/96EU vs AMD 780M) — identify **first** (dxdiag / Task
  Manager); it sets the 2–4× performance margin.
- **GGG's written authorization (R-4)** — hard precondition before any live running.
- **LocalExile determinism (G-DET) + 3.29→3.30 fidelity (R-3)** — testing-side gates,
  orthogonal to R-1.
