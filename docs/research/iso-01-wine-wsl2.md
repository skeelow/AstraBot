# iso-01 — PoE1 under Wine/Proton in WSL2: rendering, GPU, and INPUT ISOLATION

**Role:** Environment-isolation researcher (C-WINE candidate)
**Scope:** Can the **real PoE1 client** run under **Wine/Proton inside WSL2**, and does WSL2 give us (1) usable GPU-accelerated rendering and (2) **INPUT ISOLATION** (synthetic input to the WSL2 display that never reaches the Windows desktop)? Covers (a) PoE1 Proton compatibility, (b) WSL2/WSLg graphics + capture, (c) WSL2 input isolation, (d) the Docker-under-WSL2 variant.
**Date:** 2026-12-03

**Fact convention (matches `DECISIONS.md`):** `[VF]` verified fact (primary/community-confirmed) · `[VC]` vendor claim (stated by MSFT/Valve, not independently re-measured) · `[E]` engineering estimate · `[A]` stated assumption · `[U]` unresolved (needs the named gate). Status labels: `verified-fact` / `vendor-claim` / `engineering-estimate` / `hypothesis` / `unresolved`.

**The single load-bearing conclusion up front:** C-WINE's **input isolation is architecturally strong and high-confidence** (the WSL2 X display is a separate X server confined to the VM; XTEST synthetic input cannot reach the Windows desktop). Its **GPU/rendering path is the gating risk**: WSL2 exposes the GPU to Linux **only as D3D12** (`/dev/dxg`, no `/dev/dri`), so every 3D path is a **translation stack**, and the only Vulkan in WSL2 (`dzn`) is experimental and, **as of the reported driver stack, crashes on NVIDIA**. PoE1's proven "Gold/Excellent" Proton rating is on **native Linux with a real vendor Vulkan ICD** — it does **not** automatically transfer to WSL2's D3D12-only backend. T3 must measure whether PoE1 actually renders ≥30 fps on the **iGPU** in WSL2.

---

## 0. Method & honesty rules

- All claims below carry a source URL or an explicit label. Vendor claims (Microsoft WSLg/WSL blogs & wiki, Valve Proton) are marked `[VC]` and are **not** treated as demonstrated capability.
- The one thing I could NOT verify without the physical box is **whether PoE1 under Proton actually launches and renders at usable FPS inside WSL2 on the target iGPU/dGPU** — that is the T3 experiment. Everything structural (GPU path, display topology, input domain, capture path) is verified against primary sources.

---

## A. PoE1 under Wine/Proton — compatibility (question a)

### A.1 On **native Linux**, PoE1 is a strong, well-supported Proton case

- **`[VF]` ProtonDB overall rating for PoE1 (Steam AppID 238960) is "Excellent" / "Gold"**, with many recent reports "Runs perfectly out of the box", "played very long sessions with no issues, performance same as Windows or slightly better" (Vulkan). Modern reports use Proton 10/11 or GE-Proton; some set DX12 in `production_Config.ini [DISPLAY]`. Tinker notes: a few users pin **Proton 10.0-3**; recent report: "used Proton 11-7 experimental and DX12".
  - Source: https://www.protondb.com/app/238960 ; https://www.protondb.com/app/238960?device=pc
- **`[VF]` Historical mechanism (2019–2023, now resolved):** "PoE runs great with **DX11 (DXVK)** with a shader patch"; DX9 mode was bad ("runs with DX9 but performance is indeed bad and it crashes frequently"). Older Proton needed the `d3d11-Deferred_Context` wine-staging patchset to make Wine's builtin D3D11 behave like DXVK. Proton 8 had a regression (`comctl32.dll failed to initialize`, "works with Proton 7"); a font-related Proton-only crash was tracked at Wine bug 59680 (paste-to-notepad). These are **legacy issues**; current Proton/GE-Proton runs clean per A.1 ProtonDB reports.
  - Source: https://protonscr.com/issue/ValveSoftware/Proton/58 ; https://github.com/ValveSoftware/Proton/issues/58 ; https://protonscr.com/game/238960/path-of-exile ; https://bugs.winehq.org/show_bug.cgi?id=59680
- **`[VF]` Renderer surface:** PoE1's `Config.ini [DISPLAY]` exposes `renderer_type` = `DirectX11` / `DirectX12` / `auto` plus a **Vulkan** AA knob (per a real `Config.ini` dump in the repo's `01-poe1-mechanics.md` a.2). Under Proton: **DXVK** handles D3D9/10/11 → Vulkan; **vkd3d-proton** handles D3D12 → Vulkan; `PROTON_USE_WINED3D=1` forces Wine's builtin D3D → OpenGL.
  - Source: https://dxvk.dev/faq/ (DXVK=8/9/10/11, D3D12→vkd3d-proton) ; https://www.protondb.com/app/238960

**Implication for C-WINE:** PoE1 is **not a known-broken Proton case** — it is a Gold case. **But every one of those "Gold" datapoints is native Linux with a real GPU Vulkan ICD (NVIDIA proprietary / RADV / Intel).** The WSL2 environment substitutes a fundamentally different, weaker Vulkan backend (see B.2). So "Proton runs PoE1" does **not** imply "Proton runs PoE1 *in WSL2*."

### A.2 Anti-cheat interaction

- **`[VF]`** (from repo `DECISIONS.md` D-TOSS-1 / `01-poe1-mechanics.md`): PoE1 has **no publicly documented kernel anti-cheat SDK** (no VAC/EAC-style driver); enforcement is ToS + server-side behavior + manual bans.
- **`[E]`** Running the identical `PathOfExileSteam.exe` under Wine/Proton therefore does **not** add a new anti-cheat surface to bypass — there is no anti-cheat driver to detect the Wine prefix. The only automation concern remains **ToS** (input automation), which is identical to the native case and is covered by the D-TOSS-1 / R-4 authorization gates. **C-WINE is ToS-neutral vs native.** No Proton-specific ban vector found in sources.

---

## B. WSL2 / WSLg graphics (question b)

### B.1 How WSLg renders: Weston compositor + RDP, presented **through system memory**

- **`[VC]`** WSLg = **Weston** compositor (Wayland) with a heavily expanded **RDP backend** (RAIL/VAIL shell) + **XWayland** (X11) + PulseAudio, launched by `WSLGd`, which establishes the RDP link by launching **`mstsc.exe` (silent) on the Windows host**. Each app is remoted as an individual window (RAIL copies pixels over RDP; VAIL/GrfxRedirection uses host/guest shared memory to avoid pixel copies).
  - Source: https://devblogs.microsoft.com/commandline/wslg-architecture/ ; https://github.com/microsoft/wslg
- **`[VC]` (vendor, key perf caveat — Steve Pronovost):** "For WSLg v1, Mesa interop with our instance of Weston/XWayland through **system memory**. On a **discrete GPU** this means we're rendering on the GPU … then copying from the rendered frame in the dGPU VRAM **back to system memory (over PCIe)**, then presenting to the compositor … and once on the Windows side … the data gets back into VRAM. … this adds overhead and this overhead **scales with the frame rate**." And: "It's not really an Intel vs NVIDIA thing as much as **integrated versus discrete GPU** thing."
  - Source: https://devblogs.microsoft.com/commandline/wslg-architecture/ (author comment thread)
- **`[VC]`** WSLg is a **cascaded compositor** (Weston in Linux + DWM in Windows): "the frame rate observed by those applications within Linux will **not always match** the frame rate observed by the user." Default WSLg presentation = **up to 60 fps**; tunable via `WESTON_RDP_MONITOR_REFRESH_RATE` in `C:\ProgramData\Microsoft\WSL\.wslgconfig` (hard cap **144 fps**).
  - Source: https://github.com/microsoft/wslg/wiki/Controlling-WSLg-frame-rate
- **`[E]` (for the bot's 30 Hz budget):** the bot perceives **inside** the WSL2 VM, reading the app's **X window** at the **Linux-side** render rate — so it is not forced to the Windows-presented 60 fps for perception. The real ceiling is the app's render rate on the (i)GPU under the translation stack, not the RDP cap. A **`[U]`** that T3 must measure.

### B.2 Which GPU WSL2 uses: **D3D12 only**, no DRM node; iGPU is the default and is pin-able

- **`[VF]`** WSL2 uses **GPU paravirtualization (GPU-P)**, not SR-IOV/passthrough: the physical GPU stays under full **Windows driver control**; a Linux `dxgkrnl` kernel module forwards over the **Hyper-V VMBus** to the Windows `dxgkrnl.sys` scheduler. The **only** GPU entry in the VM is **`/dev/dxg`** (DXCore/D3D12). **There is no `/dev/dri` DRM render node** (nested wlroots compositors cannot get a GPU renderer in WSLg for exactly this reason).
  - Source: https://github.com/turbofish-pk/linux-graphics-stack-book/blob/main/chapters/part-09-tooling-contributing/ch136-wsl2-linux-graphics.md ; https://github.com/microsoft/wslg/issues/1531 ; https://github.com/maliubiao/windows-run-chromium-in-wsl-with-3d-webgl-and-smooth-font-support/blob/main/TUTORIAL.en.md
- **`[VF]`** Consequence for 3D: **NVIDIA in WSL2 ships only CUDA + D3D12 passthrough, no native Linux OpenGL/Vulkan ICD.** Therefore:
  - **OpenGL** in WSL2 = **Mesa `d3d12` Gallium driver** (GL→D3D12→host). Works after configuring the driver; community-verified (e.g. a game went **1.1 → 60 fps** at 720p once Mesa d3d12 Gallium was wired up; `glxinfo -B` reports `D3D12 (NVIDIA …)`).
  - **Vulkan** in WSL2 = **Mesa `dzn` ("Dozen")** driver (Vulkan→D3D12). `dzn` requires **building Mesa** with `-Dvulkan-drivers=microsoft-experimental` + LLVM + SPIRV-LLVM-Translator; **Ubuntu's stock `mesa-vulkan-drivers` does NOT ship it** → out of the box, `vulkaninfo` often shows only **`llvmpipe`** (CPU). Without dzn, the only Vulkan is the **CPU** lavapipe (slow).
  - Source: https://github.com/YahiaAngelo/vphone-linux/blob/main/docs/WSL.md ; https://github.com/kiuckhuang/cozy-room/blob/main/WSL_GPU.md ; https://github.com/maliubiao/windows-run-chromium-in-wsl-with-3d-webgl-and-smooth-font-support/blob/main/TUTORIAL.en.md ; https://gist.github.com/lzlrd/0d9b757d2122f551794fd00c7f0752d6
- **`[VF]` (vendor) — iGPU pinning WORKS:** `MESA_D3D12_DEFAULT_ADAPTER_NAME` selects the GPU for the Mesa d3d12 backend (case-insensitive substring match, e.g. `=NVIDIA` vs the iGPU name). On newer Mesa the d3d12 backend **defaults to the first enumerated integrated GPU** "to avoid accidentally waking up the more powerful (and power hungry) GPU." So a WSL2 app **runs on the iGPU by default** and can be opted **into** the dGPU. This is **better** than native Windows per-app GPU preference (which only applies to Windows processes, not WSL VM submissions).
  - Source: https://github.com/microsoft/wslg/wiki/GPU-selection-in-WSLg
- **`[VF]` (bug report) — dzn + NVIDIA is currently broken:** on Mesa 26.1.6 + **NVIDIA 610.88** + WSLg 1.0.77, pinning the `dzn` ICD makes stock `vulkaninfo` **SIGSEGV at `vkCreateDevice`** inside NVIDIA's WSLg D3D12 UMD ("Any Linux Vulkan app on this WSLg+NVIDIA host that selects the Dozen ICD dies at device creation"). Version-specific; status **unresolved/evolving** (could be fixed in newer Mesa/driver — T3 must check the actual stack).
  - Source: https://github.com/microsoft/wslg/issues/1492 ; https://github.com/steelbrain/reims-vgpu/issues/32
- **`[VF]` (bug report) — dzn on Intel iGPU works (but slow):** `vulkaninfo` enumerates `Microsoft Direct3D12 (Intel(R) UHD Graphics)`; however "Vulkan alone does **not** bypass WSLg's current **system-memory** presentation path": **`vkcube` ≈ 8 FPS at 640×480, ≈ 24 FPS at 300×300** over Wayland/XCB. `dzn` is explicitly "not a conformant Vulkan implementation, testing use only."
  - Source: https://github.com/microsoft/wslg/issues/40
- **`[E]`** Net for C-WINE: on the **iGPU**, the **GL path** (PoE1 → Wine builtin D3D11 → Mesa d3d12 Gallium → D3D12 → iGPU) is the most **stable** (mature, community-proven), while the **DXVK path** (→ Vulkan → dzn) is more **experimental** and slow. On the **dGPU**, DXVK is additionally **blocked by the current dzn-on-NVIDIA crash**. iGPU unified memory also removes the PCIe readback penalty that the vendor flags as the dGPU's overhead.
  - Source: synthesis of the URLs above.

### B.3 Can an external process CAPTURE the WSL2 X display / WSLg window?

- **`[VF]`** A process **inside** the WSL2 VM with `DISPLAY=:0` (XWayland) can capture X windows via **`import -window <id>` / `xwd -id <id>` / `maim -i <id>`** (per-window). **Full-root** `GetImage`/`scrot` on the WSLg root is **flaky** ("X11 protocol error … GetImage BadMatch"; `scrot`/`XGetImage` on an Xvfb root does not work). **Per-window capture is the supported path.**
  - Source: https://github.com/trycua/cua/issues/2932 ; https://github.com/microsoft/wslg/issues/1500
- **`[VF]`** WSLg's **Weston does not expose `wlr-screencopy`**, so there is no clean Wayland screencopy route — capture must go through the **X11 path** on `DISPLAY=:0`.
  - Source: https://github.com/trycua/cua/issues/2932
- **`[E]`** Because PoE1 under Proton is an **X11** app (Wine's `winex11.drv`), its window is an X11 client on `:0`, so the bot can target its specific X window ID (via `xdotool search --name` / `wmctrl -l`) and grab **that** window — not the whole root, not the Windows RDP window. This keeps perception **inside the isolated VM domain** and adds no Windows-side RDP decode latency.
  - Source: https://github.com/microsoft/wslg (XWayland overview) ; synthesis.

---

## C. WSL2 INPUT isolation (question c) — the strong part

### C.1 The input domain is genuinely separate from the Windows desktop

- **`[VF]`** WSLg runs an **X server (XWayland / Xorg) inside the WSL2 VM**; `DISPLAY=:0`, `WAYLAND_DISPLAY=wayland-0` (projected into the user distro). The **Windows desktop is not a client of this X server** — it is a completely separate Windows input stack (Win32 `SendInput`/`GetAsyncKeyState`). There is **no bridge** from WSL2 X input to Windows desktop input.
  - Source: https://github.com/microsoft/wslg ; https://gist.github.com/oleksis/871e185ff85b67e77565a214b163b0f0
- **`[VF]`** **XTEST is the standard X11 synthetic-input primitive** (single request `XTestFakeInput`: button/key/motion). `xdotool` is built on it; the xdotool maintainer states "**on X11, xdotool works with almost any window manager … works correctly and without restrictions**" (unlike Wayland, where each compositor needs its own path). WSLg's X server is an Xorg X server that supports XTEST.
  - Source: https://man.archlinux.org/man/xdotool.1 ; https://www.semicomplete.com/blog/xdotool-and-exploring-wayland-fragmentation/ ; https://chromium.googlesource.com/external/gitlab.freedesktop.org/libinput/libei/
- **`[VF]`** On X11, "any client can … inject synthetic events into other windows (with XTEST, as xdotool does)." XTEST events enter the **X server's** input pipeline **as if from a physical keyboard**, delivered to the **focused client on that display**.
  - Source: https://www.bigiron.cc/guides/what-x11-lets-any-app-see-clipboard-keystrokes-and-screen-and-how-to-contain-it

### C.2 The isolation argument (why 0 leakage is architecturally expected)

- The bot's **actuation** = `xdotool`/`xte` **XTEST** on `DISPLAY=:0` (the WSL2 X display). The only relevant X client there is the **PoE1/Proton X11 window**. The human's client **H** lives in the **Windows** input domain. Since there is no path from the WSL2 X server to the Windows desktop input stack, **XTEST input injected in WSL2 cannot reach H's client** — regardless of which Windows window is focused.
- This is **strictly stronger** than focus-sequential: WSL2 input does not even require the WSLg window to be the foreground *Windows* window; the isolation is by **display-domain separation**, not by focus juggling.
- **Status: `verified-fact`** (the domain-separation topology is architecturally verifiable from the sources above). **`[U]` residual → T3/T5:** the *empirical* "0 leakage to the Windows desktop **and** the game actually responds" still must be measured (T5 is the make-or-break in `P0-EXPERIMENTS.md`).

### C.3 The one real open question: does PoE1-under-Wine **receive and act on** XTEST input?

- **`[VF]` (Wine source)** Wine's X11 keyboard driver **does** translate X input into Windows input state: `X11DRV_KeyEvent → X11DRV_send_keyboard_input → __wine_send_input → send_hardware_message`, and maintains async key state via `set_async_key_state()/update_key_state()`; `NtUserGetAsyncKeyState` reads that state. So **XTEST → Wine → GetAsyncKeyState/WM_KEYDOWN is a real, implemented path.**
  - Source: https://fossies.org/dox/wine-11.22/winex11_8drv_2keyboard_8c.html ; https://fossies.org/dox/wine-11.0/win32u_2input_8c.html
- **`[E]/[U]` caveats that can bite a frame-accurate bot (T3 must confirm):**
  - **Focus:** Wine's `GetAsyncKeyState` historically reports keys only when the Wine window **has focus** ("that test program doesn't work for me in Wine unless it has the focus"). The PoE1 X window must hold X input focus on `:0` when the bot types. (Mitigation: `xdotool windowfocus` on the game window before injecting.)
  - **Caching/determinism:** Wine's `GetAsyncKeyState` is reported to **cache the previous query for ~50 ms** and input events are **queried on a separate thread** from the render thread ("Inputs are not processed deterministically"). A 30 Hz actuator must not assume per-frame key-state precision from a single `GetAsyncKeyState` poll.
  - **RawInput:** if PoE1's specific input path uses **RawInput** (`GetRawInputData`), Wine's support for that exact path is **not verified** here and could be a gap. (Most PoE bots use `GetAsyncKeyState`/`WM_KEYDOWN`; `01-poe1-mechanics.md` notes the client may poll `GetAsyncKeyState`/`RawInput` — **re-verify which one at T3**.)
  - Source: https://forum.winehq.org/viewtopic.php?t=814 ; https://github.com/clementgallet/libTAS/issues/249

**C.3 verdict:** input **isolation** is high-confidence; input **efficacy on the game** is medium-confidence and is a T3 measurement (not an assumption).

---

## D. Docker-under-WSL2 variant (question d)

- **`[VF]`** Docker containers on WSL2 run in the **same WSL2 VM** (MobyVM). **x11docker** has an explicit **`--mobyvm`** mode "for WSL2 only that defaults to Linux Docker," and the WSLg X server (in the system distro) is reachable from a container if the runtime socket is mounted and `DISPLAY` is set.
  - Source: https://manpages.opensuse.org/Tumbleweed/x11docker/x11docker.1.en.html ; https://github.com/microsoft/wslg
- **`[E]`** **GPU into the container** = the **same** `/dev/dxg` D3D12 device (mounted in); the identical Mesa d3d12/dzn translation path applies; **`MESA_D3D12_DEFAULT_ADAPTER_NAME`** pinning still works the same. **Input isolation** = **identical** (same WSL2 X display). Docker does **not** add, remove, or change any of the three properties (GPU, X display, input isolation) relative to running Proton directly in a WSL2 distro.
- **Verdict:** **Docker is NOT an isolation differentiator.** It adds containerization complexity (Proton-in-a-container is harder to set up than Proton directly in a distro). The **only** benefit is a reproducible/pinnable environment. **Recommendation:** test C-WINE **without** Docker first (Proton directly in a WSL2 Ubuntu/Arch distro); add Docker later **only** if a reproducible containerized prefix is wanted for CI/testing. Do **not** choose the Docker variant to "improve" isolation or GPU — it does neither.

---

## E. Synthesis — where C-WINE is strong vs weak

| Property | Verdict | Confidence |
|---|---|---|
| Input **isolation** from Windows desktop | **Strong / expected 0 leakage** (display-domain separation) | High (topology) / `[U]` empirical (T5) |
| PoE1 **launches** under Proton (native Linux baseline) | **Gold/Excellent**, not a broken case | High (community) |
| PoE1 **renders** in WSL2 (dGPU) | **High risk** — DXVK→dzn; dzn **crashes on NVIDIA** at reported stack; dGPU has PCIe readback | Low (needs T3) |
| PoE1 **renders** in WSL2 (iGPU) | **Moderate** — GL path (d3d12 Gallium) stable; dzn Vulkan works but slow; iGPU = WSLg default, no readback | Medium (needs T3) |
| **Capture** frames from WSL2 | **Per-window X capture works**; full-root flaky; no Wayland screencopy | Medium-high (T3 confirms latency) |
| **Docker** adds isolation/GPU benefit | **No** — identical to WSL2; complexity only | High (architectural) |

**The honest read:** C-WINE's *isolating* property is real and clean — it is a legitimate R-1 candidate on the isolation axis. Its *usability* hinges entirely on whether PoE1 sustains a usable frame rate (the bot needs ≥ ~30 fps perception + responsive input) **on the iGPU** through the WSL2 D3D12 translation stack. Given the dzn-on-NVIDIA crash and the system-memory presentation ceiling (vkcube ≈ 8 fps @ 640×480), **expect the dGPU path to fail and the iGPU path to be borderline; measure, don't assume.**

---

## F. Go / No-Go criteria for T3 (the physical experiment)

**T3 GO** — C-WINE survives only if **ALL** hold on the target rig:
1. PoE1 **launches and renders** under Proton in WSL2 (iGPU via default / `MESA_D3D12_DEFAULT_ADAPTER_NAME=<iGPU>`; confirm actual Mesa/dzn/driver versions — dzn-on-NVIDIA crash must not trigger).
2. **Sustained ≥ 30 fps** at **720p-min, VSync off**, iGPU — and template-match confidence on a fixed UI element (HP orb / skill slot / flask) is **acceptable** at that resolution.
3. **Frames capturable** by an in-VM process via `import -window <poe1id>` / `xwd -id <poe1id>` at a rate that keeps perception latency within the D-PERC budget (measure end-to-end capture→frame ms).
4. **Input isolation = 0:** with the **Windows** PoE (H) focused, drive the WSL2 game via **XTEST** (`xdotool`/`xte`) scoped to `DISPLAY=:0`; the WSL2 game **responds** (move/cast) **and ZERO** camera-turns/casts/keystrokes reach H's Windows client. **This is the T5 make-or-break, applied to C-WINE.**
5. **Wine input efficacy:** confirm PoE1's input path (`GetAsyncKeyState` vs RawInput) actually receives XTEST (resolve the focus + ~50 ms cache caveat).

**T3 NO-GO** — any of:
- PoE1 fails to render / crashes in WSL2 (incl. dzn SIGSEGV not resolvable on iGPU) → C-WINE **out on rendering**, regardless of the (good) isolation.
- < 30 fps sustained on iGPU at 720p-min → **out on the perception budget**.
- **Any** input leakage to the Windows desktop (1+ stray keystroke/cast/camera turn on H's side) → **out on R-1**.
- PoE1 ignores XTEST entirely (input path unhandled by Wine) → **out** unless a viable alternate (e.g. `xinput`/uinput in-VM) is found and re-tested.

**Decision rule:** C-WINE is a **WORTH-RUNNING** experiment (isolation is its best feature), but it is the **highest-risk on GPU/render** of the WSL2 family. If T3 fails on rendering/FPS, the isolation win does not rescue it — the candidate is dropped and R-1 falls to the surviving candidate (likely C-NAT iGPU or C-2M) that passes T5.

---

## G. Recommendations

1. **Run T3, but scope the first pass to the iGPU + GL-first render path** (avoid dzn Vulkan initially): set `MESA_D3D12_DEFAULT_ADAPTER_NAME=<iGPU>` (or rely on the iGPU default) and try `PROTON_USE_WINED3D=1` (Wine builtin D3D11 → Mesa d3d12 Gallium → D3D12). Treat the **DXVK→dzn** path as the second attempt (iGPU dzn works but is slow; dGPU dzn is currently crashing).
2. **Capture in-VM, per-window** (`import -window <id>`/`xwd -id <id>`), targeting the PoE1 X window on `DISPLAY=:0` — do not attempt full-root capture, and do not capture the Windows RDP window.
3. **Actuate via XTEST** (`xdotool`/`xte`) scoped to `DISPLAY=:0`; `xdotool windowfocus` the PoE1 window before each action burst; log every injected event as the ToS audit file (D-TOSS-1).
4. **Do not gate R-1 on Docker.** Test bare WSL2+Proton first; add a container only for reproducibility/CI.
5. **Pin and record versions** in T3 (WSL build, WSLg, Mesa, dzn presence, NVIDIA/Intel driver) — the dzn-NVIDIA crash is version-specific, so a newer stack may change the dGPU verdict; re-measure, don't extrapolate.
6. **Cross-check against C-NAT iGPU (T1/T2):** if C-NAT (native 2nd instance on iGPU) passes T1/T2 with 0-leakage-via-PostMessage or acceptable focus-sequential, it is **simpler and lower-risk** than C-WINE for the same iGPU/VRAM benefit — C-WINE's only added value is *stronger* isolation (true concurrency while H's window is foreground). Decide on the measured T5 leakage, not elegance.

---

## H. Open questions (carried to the physical gates)

- **OQ1 `[U→T3]`** Does PoE1 render ≥ 30 fps at 720p-min on the **iGPU** in WSL2 (GL path and/or dzn path)? (vkcube ≈ 8 fps @ 640×480 is a stress ceiling, not PoE1's rate.)
- **OQ2 `[U→T3]`** On the **target's actual Mesa/NVIDIA driver stack**, does the dzn-on-NVIDIA `vkCreateDevice` SIGSEGV (wslg#1492) reproduce? (Version-specific; may be fixed.)
- **OQ3 `[U→T3]`** Does PoE1-under-Wine **receive and act on XTEST** input (focus + ~50 ms `GetAsyncKeyState` cache + possible RawInput dependency)?
- **OQ4 `[U→T3]`** Measured end-to-end **capture→frame latency** in-VM (per-window `import`/`xwd`), and **input→frame** actuation latency, vs the D-PERC/actuation budgets.
- **OQ5 `[U→T5]`** **Empirical 0-leakage** to the Windows desktop when H's client is focused (the R-1 make-or-break).
- **OQ6 `[U→T0]`** Exact **iGPU model** on the target (Intel vs AMD) — affects dzn/iGPU-path expectations and `MESA_D3D12_DEFAULT_ADAPTER_NAME` value.
- **OQ7 `[U]`** Does WSLg's **frame-rate control** (`WESTON_RDP_MONITOR_REFRESH_RATE`) interact with the in-VM capture rate for the bot's 30 Hz loop?

---

## I. Source index

- PoE1 Proton compat: https://www.protondb.com/app/238960 · https://www.protondb.com/app/238960?device=pc · https://protonscr.com/issue/ValveSoftware/Proton/58 · https://github.com/ValveSoftware/Proton/issues/58 · https://protonscr.com/game/238960/path-of-exile · https://bugs.winehq.org/show_bug.cgi?id=59680
- DXVK/vkd3d: https://dxvk.org/ · https://dxvk.dev/faq/
- WSLg architecture / presentation: https://devblogs.microsoft.com/commandline/wslg-architecture/ · https://github.com/microsoft/wslg · https://github.com/microsoft/wslg/wiki/Controlling-WSLg-frame-rate
- WSL2 GPU path (D3D12-only, no DRM, dzn, iGPU): https://github.com/turbofish-pk/linux-graphics-stack-book/blob/main/chapters/part-09-tooling-contributing/ch136-wsl2-linux-graphics.md · https://github.com/YahiaAngelo/vphone-linux/blob/main/docs/WSL.md · https://github.com/kiuckhuang/cozy-room/blob/main/WSL_GPU.md · https://github.com/maliubiao/windows-run-chromium-in-wsl-with-3d-webgl-and-smooth-font-support/blob/main/TUTORIAL.en.md · https://gist.github.com/lzlrd/0d9b757d2122f551794fd00c7f0752d6
- iGPU/dGPU pinning (vendor): https://github.com/microsoft/wslg/wiki/GPU-selection-in-WSLg
- dzn-on-NVIDIA crash / iGPU dzn perf: https://github.com/microsoft/wslg/issues/1492 · https://github.com/steelbrain/reims-vgpu/issues/32 · https://github.com/microsoft/wslg/issues/40
- No-DRM / capture limits: https://github.com/microsoft/wslg/issues/1531 · https://github.com/trycua/cua/issues/2932 · https://github.com/microsoft/wslg/issues/1500
- XTEST / xdotool / X11 input model: https://man.archlinux.org/man/xdotool.1 · https://www.semicomplete.com/blog/xdotool-and-exploring-wayland-fragmentation/ · https://www.bigiron.cc/guides/what-x11-lets-any-app-see-clipboard-keystrokes-and-screen-and-how-to-contain-it · https://chromium.googlesource.com/external/gitlab.freedesktop.org/libinput/libei/
- Wine input→Windows state: https://fossies.org/dox/wine-11.22/winex11_8drv_2keyboard_8c.html · https://fossies.org/dox/wine-11.0/win32u_2input_8c.html · https://forum.winehq.org/viewtopic.php?t=814 · https://github.com/clementgallet/libTAS/issues/249
- WSLg X display / WSL2 + Proton feasibility: https://gist.github.com/oleksis/871e185ff85b67e77565a214b163b0f0 · https://ubuntu.com/docs/steam/howto/ · https://www.theregister.com/software/2026/03/20/wsl-wine-updates-speed-cross-os-app-performance/5224241
- Docker-under-WSL2: https://manpages.opensuse.org/Tumbleweed/x11docker/x11docker.1.en.html
