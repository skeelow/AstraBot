# 02 — Environment-Level Input Isolation: VM (iGPU) & Separate-Machine Candidates (R-1)

**Domain:** input-isolation / environment isolation (candidates c = VM, d = separate physical machine)
**Date:** 2026-12-03
**Context:** AstraBot R-1 (DECISIONS.md §3): SendInput is machine-global, so a second PoE1 client (companion B) cannot be driven from the same desktop while the human (H) plays H's client without cross-window leakage or focus-sequential freezing. This report tests the NEW direction: put B's client in a separate **input domain** (VM or separate machine) so bot input can never reach H's client, and B stays active while H plays. Sub-question: can the VM run on the **integrated GPU (iGPU)** so the RTX 4080 Laptop (12 GB) stays exclusively for H?

> **Method note.** Every significant claim is tagged: **[VF]** verified fact (observed directly or primary-source-confirmed) · **[VC]** vendor claim (vendor documentation/marketing, not independently measured here) · **[EE]** engineering estimate (my inference from established mechanisms; bounded) · **[HYP]** hypothesis (plausible, unverified) · **[UNR]** unresolved (named gate). "Me" = the researcher agent (web research 2026-12-03; no physical test was performed on the target rig — **no latency/FPS number in this file is a measurement on the target machine**). Target hardware is a stated assumption (Win11 / RTX 4080 Laptop 12 GB / iGPU model TBD (Intel or AMD) / 64 GB RAM / WSL2 available), per project brief.
>
> **Key structural fact (VF):** a Hyper-V guest is a complete, separate operating system (own kernel, own win32k, own input queues, own desktop sessions). This is what makes input isolation in a VM **structural**, not heuristic. Everything else below is about whether the guest can *render* PoE1 acceptably.

---

## Executive summary

1. **Input isolation in a VM is solved and structural.** `SendInput` inside the guest injects into the **guest OS's own keyboard/mouse input stream** (a per-OS-session kernel input queue); there is no mechanism by which guest-side synthetic input reaches the host, and the host's physical keyboard/mouse only reaches the guest via the hypervisor's virtual input devices when the VM window has capture. The bot drives B with guest-local `SendInput`; H's client on the host is never touched. Confirmed by mechanism (primary docs) + trivial empirical gate (see §b.3, P0-IN-VM).
2. **The open question is GPU, not input.** On a standard Windows 11 client host, Hyper-V gives a Gen-2 guest a **synthetic display adapter paired with the WARP software rasterizer** by default — PoE1 (D3D11) will *run* on it (full D3D10+ conformance in software) but is CPU-rendered and slow. **[VF/EE]**
3. **No official GPU passthrough/partitioning for client Windows:** Microsoft docs state DDA (passthrough) and GPU-P (SR-IOV partitioning) "aren't supported on desktop-class hardware or client operating systems such as Windows 10 or 11 Pro." GPU-P additionally requires Windows Server 2025 and a datacenter GPU list (NVIDIA A2/A10/A16/A40/L2/L4/L40/L40S, AMD PRO V710) — **the RTX 4080 Laptop and any iGPU are on no supported list.** **[VF]**
4. **The live candidate is GPU paravirtualization (GPU-PV / "Virtual Render Driver")**: the WDDM mechanism that lets a **Windows guest** inside a Hyper-V VM (or WSL2, or Windows Sandbox) share a *slice* of a host GPU that the host keeps for its own use. Microsoft's driver documentation explicitly lists **client scenarios** ("host OS shares the GPU between VMs and user applications"), the bring-up procedure says "enable the Hyper-V feature … **on the client**," the guest gets a render adapter named after the host GPU, and fullscreen D3D apps work in emulated-fullscreen mode (enabled by default). WSL2's GPU support is GPU-PV on client Windows 11 (vendor+primary). **[VF (mechanism)] / [VC] (client-Hyper-V-iGPU deployment)**
5. **Prior art for exactly this shape exists:** (i) a commercial bot product ships a 1-click "VM Setup" for running bot + game client in a Hyper-V Gen-2 VM on **Windows 10/11 Pro/Enterprise/Education** using `Get-VMHostPartitionableGpu` + `Add-VMGpuPartitionAdapter`, with **Intel UHD/Iris Xe iGPUs explicitly listed as shareable** and dual-GPU (iGPU + NVIDIA) laptops handled via `-InstancePath`; it also states the game runs *without* GPU sharing via "built-in software rendering … slower and uses more CPU." **[VC]** (ii) Community walkthrough (2026-10) shows an **Intel Iris Xe iGPU enumerated as partitionable** and used for GPU-P on Hyper-V. **[community/VC]** (iii) Long-standing PoE-botters have run PoE1 clients in VMware VMs for a decade, with historical shader-error quirks on some patch/OS combos. **[community]**
6. **BUT: client-Windows GPU-PV is not officially supported consumer functionality, and sources conflict.** A Microsoft Q&A expert answer says GPU-PV "is not available for standard Hyper-V VMs on client Windows"; a 2026 community report documents a real **dxgkrnl BSOD bug in GPU-PV guests** (fixed via feature-flag toggling), on a Windows Server 2025 host. Net: **GPU-PV on a client-Win11 host with the iGPU is the single highest-value experiment (P0-GPUVM) and must be measured on the target box, not assumed either way.** **[UNR → P0-GPUVM]**
7. **The iGPU is not the performance constraint — the virtualization path is.** PoE1's official minimum GPU is a GTX 650 Ti / HD 7850 (2012-era); any modern laptop iGPU (Iris Xe / Arc / RDNA iGPU) is far above minimum. The iGPU uses **system RAM** (Intel: "the GPU uses system memory," max graphics memory on Win10/11 = ½ of system RAM by default, BIOS reservation typically 512 MB–2 GB) — on a 64 GB box, iGPU memory is abundant, and a GPU-PV partition is bounded by `Set-VMGpuPartitionAdapter` (the vendor prior art uses ~80–100 MB for the game partition). **[VF]**
8. **Separate physical machine (d) is the cleanest, lowest-risk option** and the recommended fallback: B's client + perception + actuation all live natively on machine B (full GPU, full input isolation, zero virtualization fragility); H's machine A is untouched. Coordination happens **in-game via GGG's servers** (same party/instance) — the bot sees H's character in B's **own** render; no A↔B screen sharing is needed, and LAN/Internet latency between the machines is irrelevant to gameplay. It looks to GGG servers like an ordinary two-player duo; GGG's documented policy tolerates VMs/multiple computers and imposes no same-IP connection limit. **[VF (policy quote, community-sourced)] / [EE (latency)]**
9. **Resources are not a constraint on this box:** 64 GB RAM comfortably hosts an 8–16 GB guest plus the host's own client; WSL2 coexists with the Hyper-V role (no conflict). The real costs are **deployment/maintenance fragility of the VM path** (checkpoints disabled, host GPU driver updates require re-copying driver store into the guest, vTPM for a Win11 guest, Windows-update regression risk) and the **hardware cost** of the separate-machine path. **[EE/VC]**

**Bottom line:** (1) Run the ~1-day, fully reversible **P0-GPUVM experiment** on the target machine (details §b.4): if client-Win11 GPU-PV exposes the iGPU and PoE1 sustains the bot's frame-rate floor with clean input isolation and 60-min stability, the VM path **resolves R-1 with full concurrency and iGPU isolation**. (2) If it fails or the maintenance burden is unacceptable, the **separate machine** is the robust answer and architecturally the cleanest. (3) WARP-only VM is a viable interim for offline/local testing. (4) Defer: DDA registry unlock (unsupported, laptop BIOS often lacks ACS), Linux-host KVM passthrough (host-OS migration; H plays via Proton), VirtualBox/VMware (no iGPU-specific 3D; shared host GPU).

---

## (a) VM GPU options for the iGPU on a laptop

### a.1 What a Hyper-V guest gets by default: synthetic display + WARP

- **[VF]** Hyper-V's default Gen-2 guest display is a **synthetic (software-based) display controller** — the "Microsoft Hyper-V Video" adapter — which, when no paravirtualized GPU is present, is **paired by default with the BasicRender (WARP) adapter for rendering**. Source: Microsoft Learn, *GPU paravirtualization — Windows drivers* (learn.microsoft.com/en-us/windows-hardware/drivers/display/gpu-paravirtualization); corroborated by gpotter2's Hyper-V video explainer (Basic Session Gen2 = "software based" synthetic controller over VMBus) and Microsoft Q&A ("Hyper-V's video … is a software-based adapter; it is not a 3D-accelerated virtual GPU").
- **[VF]** **WARP** (Windows Advanced Rasterization Platform) is "a high speed, fully conformant **software rasterizer**" that "allows you to access all Direct3D 10 and later graphics features even on computers without Direct3D 10 or later graphics hardware" and runs when hardware acceleration is unavailable, including "Virtual PCs." Source: Microsoft Learn, *Windows Advanced Rasterization Platform (WARP) Guide*.
- **[EE]** Consequence for PoE1 (a D3D11 game — GGG system requirements list DirectX 11 as the graphics API; the client's `Config.ini` supports `renderer_type` DirectX11/DirectX12/auto, per 01-poe1-mechanics.md a.2): the game will **load and render on WARP** in a plain Hyper-V guest, i.e. every frame is CPU-rasterized at 1080p. WARP throughput on modern multi-core CPUs is on the order of tens of FPS for simple 3D scenes and degrades with scene complexity; a PoE1 combat scene at 1080p is an estimate (likely low-tens of FPS at low settings, unknown exactly — **measure**). PCGamingWiki's virtualization page independently summarizes Hyper-V as "Not suited for 3D games." This is why every practical VM+PoE effort adds GPU sharing or a second machine.
- **[VC]** The Effigy vendor guide confirms the fallback is real in practice: "Effigy can run without [GPU sharing] using its built-in software rendering, so a VM without GPU partitioning still works; it is just slower and uses more CPU." (effigybot.com/vm-setup)

### a.2 DDA (Discrete Device Assignment — full GPU passthrough)

- **[VF]** DDA "allows you to dedicate one or more physical GPUs to a virtual machine … virtualized workloads run on the native driver and typically have full access to the GPU's functionality … each physical GPU can provide acceleration to at most one VM." Source: Microsoft Learn, *Plan for GPU acceleration in Windows Server*.
- **[VF]** **DDA is not supported on client Windows:** Microsoft Learn troubleshooting guidance (applies to Win Server 2019–2025, Win11, Win10): "**DDA and GPU-P aren't supported on desktop-class hardware or client operating systems such as Windows 10 or 11 Pro.** To use DDA to assign GPUs, the host computer has to run Windows Server 2016 or a newer version." Source: learn.microsoft.com/en-us/troubleshoot/windows-server/virtualization/troubleshoot-hyper-v-gpu-assignment-partitioning-passthrough-issues. DDA also requires IOMMU (VT-d/AMD-Vi) with interrupt remapping + DMA remapping **and Access Control Services (ACS) on PCI Express root ports** (learn.microsoft.com host-hardware-requirements) — laptop BIOSes frequently do not expose ACS, an additional laptop-specific obstacle. **[VF (requirement)] / [EE (laptop ACS availability)]**
- **[HYP/community]** An **unsupported community workaround** makes DDA work on a Windows 11 *client* SKU by flipping the offline registry `ProductType = ServerNT` in WinRE plus disabling VBS/Credential Guard and setting IOMMU policy (github.com/asymysh/dda-unlock; tested 2026-06 on Win11 Enterprise 25H2 with a GTX 1080 Ti → Fedora VM; "Not officially supported by Microsoft … community workaround"). Treated as a hypothesis-grade fallback: it modifies boot configuration and security posture on a machine that is also H's primary gaming rig.
- **[VF/EE]** Laptop display-wiring consequence of DDA-ing the **iGPU**: the laptop's eDP panel is wired to the iGPU; removing the iGPU from the host leaves the host without its built-in display (H would need an external monitor on the dGPU port). Community Optimus-passthrough guides document exactly this topology ("you will lose your capability to extend your host machine display. As there is no display output port connected to the iGPU" — gist.github.com/mskarbek/5c74a4e84b9e4ebba448a514f945e481). DDA-ing the **dGPU** instead keeps the host panel on the iGPU but inverts the goal (B would sit on the 4080, H on the iGPU).

### a.3 GPU-P (SR-IOV partitioning)

- **[VF]** GPU-P "allows you to share a physical GPU device with multiple virtual machines … uses the Single Root IO Virtualization (SR-IOV) interface … **Beginning with Windows Server 2025**." Supported GPUs (Microsoft Learn, *GPU partitioning*): NVIDIA A2/A10/A16/A40/L2/L4/L40/L40S/RTX Pro 6000 Blackwell Server Edition; AMD Radeon PRO V710. **No consumer GeForce (incl. RTX 4080 Laptop) and no iGPU on the list.** Not applicable to this box without installing Windows Server 2025 — out of scope.
- **[VF]** A GPU cannot be both DDA and GPU-P (Microsoft Learn, GPU partitioning: "You can't assign a physical GPU as both Discrete Device Assignment (DDA) or partitionable GPU.").

### a.4 GPU paravirtualization (GPU-PV / Virtual Render Driver) — the live candidate

**Mechanism (primary sources):**
- **[VF]** GPU paravirtualization in WDDM (available since Windows 10 1803 / WDDM 2.4) works by having **no KMD in the guest**: the guest gets a "Virtual Render Driver (VRD)" whose user-mode driver (the *host's* GPU driver's UMD, copied into the guest's `HostDriverStore`) marshals command streams **across the VMBus** to the **host's** KMD, which schedules the work on the physical GPU. The host keeps full ownership of the GPU; the guest is allocated a **partition** (VRAM/encode/decode/compute budgets set by `Set-VMGpuPartitionAdapter`, e.g. Min/Max/Optimal in bytes; by default an adapter exposes 32 virtual functions). Source: Microsoft Learn, *GPU paravirtualization* (full mechanism, registry knobs, bring-up).
- **[VF]** Microsoft documents **client scenarios as first-class**: "Client scenarios (where **the host OS shares the GPU between VMs and user applications**): developing and testing graphics applications (where testing is run in a VM); running applications in a VM for security purposes; running Linux in a VM with GPU acceleration." The documented bring-up says: "1. Enable the Hyper-V feature in the server roles **or the Hyper-V feature on the client**." The guest's Device Manager shows "Microsoft Hyper-V Video" (display) + "Microsoft Virtual Render Driver (the actual name is the name of the GPU adapter on the host)." Source: same Microsoft Learn page.
- **[VF]** Fullscreen D3D in the guest: "DXGI support for fullscreen applications in VMs is enabled by default. … Fullscreen applications must be running in the emulated fullscreen mode" (eFSE) — PoE1's **borderless windowed** mode (its standard bot configuration per 01-poe1-mechanics.md a.2) sidesteps exclusive-fullscreen issues entirely.
- **[VF]** The guest OS for a full D3D experience should be **Windows 11 22H2+ (WDDM 3.1)** (linked-display-adapter support for GPU-PV is gated on that build); a Gen-2 VM with vTPM is required for a Windows 11 guest. Sources: Microsoft Learn (GPU paravirtualization; NVIDIA vGPU deployment doc "make sure to enable TPM support in the VM settings").
- **[VF]** GPU-PV is in production on **client Windows 11** via WSL2: "In WSL 2, Microsoft introduced GPU Paravirtualization Technology" (NVIDIA, *CUDA on WSL* user guide); //build 2020 Microsoft announcement: GPU-PV is "integrated into WDDM … this technology is referred to as WDDM GPU Paravirtualization (GPU-PV)" and "today this technology is limited to Windows guests, i.e. Windows running inside of a VM or container"; WDDM 2.9 extends it to Linux guests. So the host-side WDDM PV stack (including GeForce "Pascal and later … in WDDM mode") demonstrably runs on client Win11; what is **not** officially documented for consumers is attaching a PV partition to a *standalone* Hyper-V Gen-2 VM on client Windows.
- **[VC]** Vendor deployment claim: **Effigy's "VM Setup"** (effigybot.com/vm-setup, closed-beta commercial bot product) is a 1-click + manual guide for exactly this: host = **Windows 10/11 Pro, Enterprise or Education**; enable Hyper-V; `Get-VMHostPartitionableGpu` ("If nothing is listed, your graphics card or driver does not support sharing. Update the driver and try again; **some laptop graphics chips are not supported**"); create a Gen-2 VM (8 GB RAM, 4 vCPU); `Add-VMGpuPartitionAdapter` (+ `Set-VMGpuPartitionAdapter` with an ~80–100 MB VRAM partition for the game); **copy the host GPU driver into the guest's `HostDriverStore`**; supported GPUs: "NVIDIA GeForce GTX 10 series or newer … AMD Radeon RX 5000 series or newer … **Intel: Intel UHD or Iris Xe integrated graphics**"; dual-GPU laptops: "choose which one to share … by using its Name … `Add-VMGpuPartitionAdapter -VMName Effigy -InstancePath "<Name>"`". Caveats stated by the vendor: checkpoints/saved-state disabled with a shared GPU; Dynamic Memory off; every host GPU driver update requires re-copying the driver into the VM; Quick Create gallery images may be expiring evaluation editions; Enhanced Session needs a gpedit ("Use hardware graphics adapters for all Remote Desktop Services sessions = Enabled") so the game uses the GPU in the session.
- **[community]** A 2026-10 community walkthrough (alkanesolutions.co.uk) shows an **Intel Iris Xe** (`DriverVersion 32.0.101.7077, AdapterRAM 2 GB`) enumerated by `Get-CimInstance Win32_VideoController` and listed by `Get-VMHostPartitionableGpu`, then attached as a GPU-P partition to a Hyper-V VM — iGPU partitioning works in at least one real deployment (host SKU not stated).
- **[VF (contradiction to manage)]** A Microsoft Q&A expert answer (learn.microsoft.com Q&A, "Virtualisation Extensions do not work on 3rd party hypervisors") states: "The GPU Paravirtualization (GPU-PV) used by WSL and Windows Sandbox … is **not available for standard Hyper-V VMs on client Windows**." This conflicts with the driver-level documentation and vendor/community deployments above. Resolution is empirical: P0-GPUVM.
- **[community (fragility)]** 2026-10 community report (gist.github.com/MrKirill1232/08e3a018961f219bf28eeb03bd31eac9): a Windows 11 GPU-PV guest (host Windows Server 2025, RTX 2060 SUPER at 40%) **BSODs 0x3B in dxgkrnl** whenever system components probe all video adapters for encoder support (a Microsoft bug: the WARP adapter has no VMBus channel in a GPU-PV guest); fixed by disabling two Windows feature flags via ViVeTool; after the fix "games (D3D11/D3D12 and OpenGL), Steam and Task Manager … work." It also notes that in a **Basic Session with no viewer client attached**, D3D games initially rendered on CPU only (~1 FPS) until the flags were disabled — i.e., the GPU-PV guest's behavior can depend on Windows feature flags and session state. Takeaway: **GPU-PV is a real, working, but not rock-solid consumer path; budget time for troubleshooting and pin/verify OS builds.**
- **[VF]** Documented escape valve if the iGPU's driver doesn't advertise PV: registry `HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\GpuVirtualizationFlags = 1` ("Force the ParavirtualizationSupported cap for all hardware adapters. Use this bit in the host") — Microsoft Learn, GPU paravirtualization (registry settings).

### a.5 "Can the iGPU be used by the VM while the dGPU is exclusive to the host?"

| Mechanism | iGPU to VM, 4080 to host? | Verdict on this laptop |
|---|---|---|
| WARP (no GPU attach) | Yes — guest uses CPU; host keeps both GPUs (H on 4080, panel on iGPU) | Works, slow **[VF/EE]** |
| GPU-PV slice | **Yes by design** — guest UMD targets the *iGPU's* host KMD partition; host retains both GPUs for its own sessions; `-InstancePath` selects which GPU is partitioned **[VF (design)] [VC/iGPU-deployment]** | **The candidate; P0-GPUVM** |
| DDA (official) | No — not supported on client Windows **[VF]** | n/a |
| DDA (registry unlock) | Technically yes, but DDA-ing the iGPU removes the host's eDP panel → H needs external monitor; BIOS ACS usually absent on laptops **[HYP/EE]** | Last resort |
| VBox/VMware 3D | No iGPU-specific targeting — guest 3D runs on whatever GPU the **host** uses **[VF (mechanism)]** | Only isolates GPU load if host is forced to "iGPU-only" (then H also plays on iGPU) **[EE]** |
| KVM/Linux host passthrough | Either GPU can be dedicated to the guest, but the guest owns it *exclusively* (host loses the passed-through GPU; panel-wiring forces external monitor or iGPU→guest) **[VF (community guides)]** | Requires Linux host OS |

### a.6 What "basic virtual display" means for a D3D11 game like PoE1

PoE1 needs a D3D11 device + a desktop surface. In a default Hyper-V guest, DXGI enumeration returns the WARP adapter: the game creates a valid D3D11 device, renders in software, and presents into the synthetic framebuffer. No driver or feature-level failure is expected (WARP is fully D3D10/11-conformant **[VF]**); the cost is CPU-bound frame time **[EE]**. Historical note: community reports that PoE1 *had* VM-specific render failures in some patch/guest-OS combinations ("CreateShaderResourceViewEx … errors … install VMware Workstation 16 … a PathOfExile.exe patch … no longer starts on a VM running Windows 10, Windows 7 is fine" — communityclassic.exiled-bot.net AIO guide, 2021) **[community]**. The 3.30 client on a modern Gen-2 guest (GPU-PV or WARP) is a different environment; P0-GPUVM includes a clean-launch check.

### a.7 VirtualBox / VMware alternatives

- **[VF]** VirtualBox: hardware 3D acceleration for guests is "experimental" and historically limited (OpenGL <3.0, D3D 8/9 subsets, no shader support in old versions; video RAM capped at 128 MiB in legacy docs — Oracle docs *Hardware-Accelerated Graphics*; Wikipedia VirtualBox "Limitations"). **Since VirtualBox 7.0 (2022-10): "3D acceleration with DirectX 11 on Windows [hosts], and DXVK on other hosts"** (Wikipedia, VirtualBox version table, citing release notes) — i.e., a Windows guest gets D3D11 via a DXVK-style mapping to the **host's** D3D stack. No GPU passthrough on Windows hosts (PCI passthrough on Linux hosts was dropped in 6.1 per Wikipedia). The guest 3D path lands on the host GPU — there is no way to steer VirtualBox's guest 3D specifically onto the iGPU while H uses the 4080 **[EE]**.
- **[VF]** VMware Workstation: 3D acceleration via the paravirtualized **SVGA3D** interface — guest D3D11/OpenGL 4.3 rendered on the **host's** GPU (VMware docs, *Prepare the Host System to Use 3D Accelerated Graphics*: Windows host needs a GPU supporting D3D 9–11; Workstation 17+ requires host D3D feature level 11.1; Vulkan renderer available on Linux hosts). The RTX 4080 Laptop (feature level 12.0) qualifies; an iGPU also qualifies (UHD/Iris Xe are FL 11.1+/12.0) **[VF/EE]**. Again, no per-guest GPU selection on a Windows host **[EE]**.
- **[community]** PoE1 has long run in VMware for botting, with mixed performance without real GPU access: "my poe work but i cant have more 15fps … Win10 Pro 64bit on vmware workstation 15" and "the game is just performing poorly … without the videocard the performance was terrible, literally unplayable 1-3 fps" (ownedcore threads, 2015–2016 era) **[community]**. With modern SVGA3D/DXVK paths performance is better, but unmeasured here **[EE]**.
- **[VF]** Hypervisor interaction: if the Hyper-V role is enabled (needed for the VM path), VMware/VirtualBox lose direct VT-x and must use **WHPX** (Windows Hypervisor Platform) — "VMware and VirtualBox use WHPX to request virtualization services from the main Windows Hypervisor … proxied access … often slower" (Microsoft Q&A); WSL2 itself is a lightweight VM on the same root hypervisor and coexists with the Hyper-V role (Microsoft WSL docs; winbook.fyi coexistence guide) **[VF]**.

### a.8 Linux-host (KVM/QEMU) passthrough — for completeness

- **[VF/community]** On a **Linux host**, full GPU passthrough (VFIO/IOMMU) is a well-worn path, including on Optimus laptops (Gentoo wiki, NVIDIA GPU passthrough on ThinkPad P53: host keeps the panel on the iGPU, dGPU passed to the guest; Optimus gist: MUXed vs MUXless, vBIOS extraction for MUXless, "you will lose your capability to extend your host machine display" when the iGPU is the passed-through device). Mapping to our goal: iGPU→guest (B renders on iGPU; host/H needs an **external monitor** on the dGPU port) or dGPU→guest (B on 4080; H on iGPU panel). Either way, **the host OS becomes Linux and H plays PoE1 via Proton** — PoE1 is **Gold on ProtonDB (≈1,179 reports), Playable on Steam Deck, no anti-cheat, no native Linux build** (protondb.com/app/238960; caniplayonlinux.com) **[VF (community-verified)]**.
- **[EE]** Verdict: technically the *strongest* GPU-isolation option (exclusive, native-performance iGPU in guest), but the deployment cost (re-imaging the primary machine's OS, H's UX change to Proton+external monitor, vBIOS/MUX hazards, losing Windows-first support) makes it a third-tier option here.

### a.9 GPU-options verdict

- The **"iGPU for B, 4080 exclusive to H"** goal is **architecturally supported only by GPU-PV** (or WARP, which frees both GPUs at the price of CPU rendering) on a stock Windows 11 client host. DDA/GPU-P are officially off the table for client Windows and (for GPU-P) for this GPU hardware. **[VF]**
- Whether GPU-PV actually enumerates the iGPU and sustains PoE1 on **this** machine is **[UNR → P0-GPUVM]**.

---

## (b) VM display pipeline + latency, and input isolation

### b.1 Display pipeline (B's guest → observation)

- **For the bot (primary path):** perception runs **inside the guest**. The game renders on the guest's GPU partition (GPU-PV) or WARP → guest DWM composes → the bot process captures the game window / desktop **in-guest** (BitBlt / GDI or DXGI Desktop Duplication — standard Windows capture APIs available in the guest). There is **no cross-VM frame shipping at all**: no vmbus, no RDP, no host capture in the hot path. **[EE]**
- **For a human watching B (optional, off the hot path):** two host-side viewers exist (Microsoft Learn, GPU paravirtualization: "You can remote the content of a desktop in a VM to the host using two methods: Hyper-V display adapter; Terminal session remoting"):
  - **Basic Session** — VMConnect over the synthetic display adapter (vmbus framebuffer). Community experience: usable for desktops, not a game viewer (the MrKirill1232 report needed a Sunshine/Moonlight client or feature-flag fixes for the GPU to initialize in a Basic Session) **[community]**.
  - **Enhanced Session** — **RDP** over the VMBus socket. RDP is not a gaming channel: Microsoft's own guidance for RDP-based graphics (Azure Virtual Desktop) targets "Average Encoding Time under 33 ms … supports an input frame rate up to 30 frames/second" (learn.microsoft.com, *Diagnose graphics performance issues Remote Desktop*); community optimization guides report default ~30 FPS and tens of ms of added input latency on LAN (anyviewer.com/nextgen.pk — vendor, **[VC/EE]**). Adequate for a human supervising B at 30 fps; irrelevant to the bot's own loop.
- **Latency budget for the bot (engineering estimate, to be confirmed in P0):** at a guest frame rate of F, the newest frame is ≤ 1/F s old; in-guest window capture adds ≲1–3 ms; the T1 reactive core (≤2 ms) and T2 duty layer (≤20 ms) budgets in DECISIONS.md D-CTRL-1 are unaffected by the VM *as long as the guest renders at ≥30 FPS* and perception reads in-guest. If the guest runs at 10–20 FPS (e.g., WARP at 1080p), perception staleness grows to 50–100 ms — the bot must then lower the guest resolution (render scale / 720p) to restore frame rate **[EE]**. The game's own server tick (~33 ms, community-documented) and network latency (30 ms normal, 200–2000 ms spikes — DECISIONS.md D-CTRL-1) dominate the loop either way.

### b.2 VM input isolation — mechanism confirmation

- **[VF]** `SendInput` "synthesizes keystrokes, mouse motions, and button clicks" by inserting INPUT structures "into the **keyboard or mouse input stream**" (Microsoft Learn, *SendInput function (winuser.h)*). The input stream is the **per-OS-session kernel input queue** of the OS the calling process belongs to ("the interactive desktop session the calling process is attached to" — noidle.app Windows-internals notes, cross-referencing win32k behavior; RDP sessions have their own input queue). A Hyper-V guest is a **separate kernel with its own win32k and input queues**; there is **no VMBus channel that carries guest→host input** (VMBus input devices — virtual keyboard/mouse — are host→guest, used by VMConnect/Enhanced Session). Therefore:
  - Bot `SendInput` **inside the guest** → lands in the guest's input stream → H's client (host) cannot see it. **Leakage is structurally impossible.**
  - Host `SendInput` / H's physical keyboard+mouse → host session only; they reach B's guest only if the human is interacting with the VM window (virtual input devices), i.e. intentional human control of B, not bot leakage.
  - The residual "focus" question of R-1 (which *window* receives guest input) exists **only inside the guest** — exactly the single-client case (B's client is the only game in the guest), so window focus inside the guest is trivially managed. **[VF (mechanism)]**
- **[EE]** One practical caveat: if a human *also* drives B through the VM window (Enhanced Session mouse/keyboard) while the bot injects guest input, both share the guest's input stream and can race — operationally, the human supervises via read-only capture (or pauses the bot). No host-side leakage in any configuration.

### b.3 P0-IN-VM (empirical confirmation, minutes)

In the VM: (1) start B's client; (2) from a guest process, `SendInput` a keystroke while a host window is focused on the host → assert host receives nothing (e.g., host-side `GetAsyncKeyState`/keylog monitor); (3) converse: host `SendInput` while the VM window is unfocused → assert guest receives nothing; (4) record results. Expected: both zero. This converts the structural argument into a measured fact for the audit file.

### b.4 P0-GPUVM (the decisive experiment, ~1 day, fully reversible)

1. Prereqs: Windows 11 **Pro/Enterprise/Education** (Home lacks Hyper-V — VC: Effigy guide; VF: superops/MS support matrix), VT-x in BIOS (check Task Manager → Performance → CPU → Virtualization: Enabled), note the iGPU model (TBD) and current driver.
2. `Get-VMHostPartitionableGpu | FL Name, ValidPartitionCounts, TotalVRAM` → **Gate 1: does the iGPU (or the 4080) enumerate?** If nothing: try updating GPU drivers, then `GpuVirtualizationFlags=1` (MS-documented force-cap). If still nothing → **VM-GPU-PV path is NO-GO on this box**; fall back to §c (separate machine) or WARP-only.
3. Create Gen-2 VM: Win11 guest (same build family as host), **vTPM enabled**, 8 GB fixed RAM (no dynamic memory), 4+ vCPUs, checkpoints disabled, `Set-VM -GuestControlledCacheTypes $true -LowMemoryMappedIoSpace 1GB -HighMemoryMappedIoSpace 32GB` (MS/Effigy bring-up), network = Default Switch (guest gets its own IP via NAT — normal for a game client).
4. `Add-VMGpuPartitionAdapter -VMName B -InstancePath "<iGPU Name>"`; `Set-VMGpuPartitionAdapter` with e.g. Min 512 MB / Optimal 1 GB / Max 2 GB VRAM partition (start higher than Effigy's ~100 MB because PoE1's nominal VRAM need is ≥1 GB at 1080p; shrink after measurement).
5. Copy the host's iGPU driver store into the guest's `C:\Windows\System32\HostDriverStore\FileRepository` (vendor procedure; guest must NOT install its own iGPU driver).
6. In the guest: PoE1 on authorized test account, **borderless windowed**, 1080p (or 720p), low/medium, renderer DirectX11, VSync on; verify the VRD adapter appears in Task Manager and the iGPU (host) shows the partition load.
7. **Measure:** (a) sustained FPS in a dense combat area, 10-minute soak; (b) in-guest capture latency (frame timestamp delta via in-guest DXGI/DWM); (c) host-side check that H's client (on the 4080) is unaffected (FPS/adapter unchanged); (d) P0-IN-VM input-isolation test; (e) 60-minute stability (no dxgkrnl crashes/BSOD — watch for the known feature-flag bug; if it hits, apply the documented ViVeTool flags and record it).
8. **Go/no-go (this path):** sustained **≥30 FPS** (floor **20 FPS** at 720p/low) in dense combat + input isolation clean + 60-min stability + H's 4080 session unaffected → **VM path GO**. Otherwise → separate machine (or WARP-only for offline testing only).

---

## (c) Separate physical machine (candidate d)

### c.1 Architecture

- **Machine A (host/primary):** H's client, native, exactly as today. Zero changes.
- **Machine B:** B's PoE1 client **plus** the AstraBot stack (perception + control + actuation) all local to B. B's client sees the shared area/instance: **H's character appears in B's own render** because both characters are in the same server-side area (01-poe1-mechanics.md b.8: areas are server-generated instances; party members co-inhabit). The bot therefore **never needs H's screen** — perception is B's own client, and coordination is in-game (party/follow/duty per the D-CTRL-1 behavior tree).
- **[EE]** No A↔B channel is required for gameplay. An *optional* side channel (B's bot reporting duty state / H's client receiving markers) would run over LAN (wired Ethernet RTT ~0.2–1 ms; Wi-Fi ~2–10 ms — standard figures) and is non-critical: the game server is already the authoritative coordinator, and the bot's loop is stale-tolerant by design (30 ms tick, 200–2000 ms network spike tolerance — DECISIONS.md D-CTRL-1).
- **Latency for B:** identical to any native machine — the only "latency" is B's own hardware + B's network to GGG. The R-1 problem (input topology) **does not exist** on a separate machine: `SendInput` on B is machine-global *on B*, where B's client is the only game.

### c.2 Does it look like a normal two-player duo?

- **[VF (policy, community-sourced GGG quotes)]** GGG's documented stance (GGG staff forum post by Chris, re-confirmed by GGG Support in 2021, as quoted in the PoeHUD Follower thread): "A player may not run more than two copies of Path of Exile on the same computer. You may use multiple computers to run these extra clients however **each copy of Path of Exile must be manually controlled and no mirroring or automation is allowed**"; earlier original post: "They may use multiple computer (**or virtual machines, begrudgingly, because we can't really stop that**) to run the extra clients … **There is no problem with loading six copies of the game (across multiple computers) into the same area** … as long as they are not controlled by the same set of inputs. **There is no restriction on the number of connections from the same IP**." Source: https://www.ownedcore.com/forums/mmo/path-of-exile/poe-bots-programs/923930-poehud-plugin-follower-11.html (community thread carrying the GGG quotes; the primary GGG post/Support reply are pre-dated by this file's scope but the thread is the available source).
- **Interpretation for AstraBot:** from the server's perspective, machine B is an ordinary second party member in the same area — indistinguishable from a human duo. The topology (VM vs separate machine) is explicitly *tolerated* by GGG per the above; the operative constraint is the **automation authorization** (DECISIONS.md R-4 / D-TOSS-1), which applies identically to both candidates. Counting: separate machine = 1 copy per computer (safest posture). VM path = H (host) + B (guest) = **two copies on one physical computer** — exactly at, not above, the stated "not more than two" limit.
- **[community]** VM *detection* is possible in principle ("a new hypervisor can't be created from within another hypervisor … an easy way to tell if you're running inside a virtual machine" — ownedcore thread 513199), but PoE1 has no kernel anti-cheat (01-poe1-mechanics.md c, [EE] inference), and per the same thread "they aren't banning for it." Community reports of PoE1 in VMs for a decade support practical tolerance. **[community]**

### c.3 Is this the cleanest option?

**Yes — with a hardware cost.** Compared to the VM path: no GPU virtualization risk, no driver-store maintenance, no feature-flag fragility, no guest-image licensing, full native frame rates on B, perfect input isolation by construction, independent failure domain (B's OS crash/reboot never touches A or H's game state; server-side state survives disconnects per 01-poe1-mechanics.md b.7), and the least surprising server-side posture. Costs: a second machine (used i5-class + 16 GB + a GTX 1050 Ti-class GPU is a common budget build for PoE1's *recommended* spec — GGG recommends GTX 1050 Ti/RX 560, 16 GB, 40 GB storage), power/space, a second Windows install + account setup, and two OSes to keep updated. **[EE (cost) / VF (specs)]**

---

## (d) Resource consumption, maintainability, deployment complexity, recovery

### d.1 VM path (Hyper-V on the target box)

- **RAM:** guest 8 GB (vendor: "8 GB is enough for one or two clients; add ~2 GB per extra client"); host keeps ~48 GB — H's client (recommended 16 GB), OS, WSL2 all fit. iGPU framebuffer is system RAM (Intel: default max = ½ of system RAM, i.e. up to 32 GB on this box; "Shared System Memory is not an ongoing reservation" — Intel support article 000020962; BIOS reservation typically 512 MB–2 GB, e.g. the community example's 2 GB Iris Xe `AdapterRAM`). **[VF (iGPU memory model)] / [EE (allocation)]**
- **CPU:** 4+ vCPUs to the guest (vendor). With GPU-PV, rendering is on the iGPU; VMBus marshalling overhead is small (128 KB message cap per MS docs) **[EE]**. With **WARP**, the guest game render is CPU-bound (software rasterizer at 1080p — expect multi-core load; vendor: "slower and uses more CPU") **[VC/EE]**.
- **VRAM:** the GPU-PV partition is explicitly budgeted (`Set-VMGpuPartitionAdapter` Min/Max/Optimal, bytes); vendor prior art uses ~80–100 MB for their game; PoE1's nominal 1080p need suggests starting at 1 GB and measuring down **[EE]**.
- **Disk:** ~80 GB VHD + PoE1 install (40 GB) + guest OS (30–40 GB) → ~120 GB in the guest **[VC/EE]**.
- **Maintainability (VM path, worst of all candidates):** (1) checkpoints/saved-state **disabled** with a shared GPU (vendor/MS troubleshooting); (2) **every host GPU driver update** requires re-copying the driver store into the guest (vendor); (3) **Windows updates** can change GPU-PV behavior (documented dxgkrnl BSOD bug appeared "out of nowhere" behind feature flags — community 2026-10); (4) Win11 guest needs **vTPM**; (5) Quick Create gallery images may be **expiring evaluation editions** (vendor) — a proper license is needed for a long-lived bot machine; (6) host reboot kills B (no independent power domain).
- **Deployment complexity:** moderate — ~1 hour of setup per the vendor's manual (mostly guest OS install), all PowerShell-scriptable, **fully reversible** (delete VM + `Remove-VMGpuPartitionAdapter` + disable Hyper-V feature).

### d.2 Separate-machine path

- **RAM/GPU/disk:** whatever machine B is; no shared-resource contention with A at all — **the R-5 VRAM-contention concern (two clients on a 12 GB card) is eliminated by construction** **[EE]**.
- **Maintainability:** a normal second Windows install (Windows Update, driver updates, PoE client updates) — routine, well-understood; no virtualization-specific failure modes.
- **Deployment complexity:** highest up-front (procure/assemble or designate a machine, full install, account setup), lowest ongoing.
- **Recovery:** best — B is an independent failure domain; B's crash/reboot/update never disturbs A or H's session; B's in-game state is server-side (reconnect-in-place semantics per 01-poe1-mechanics.md b.7).

### d.3 Comparison

| Dimension | Hyper-V VM + GPU-PV (iGPU slice) | Hyper-V VM + WARP (no GPU) | Separate machine | DDA unlock (hack) | KVM Linux host | VBox/VMware |
|---|---|---|---|---|---|---|
| Input isolation | Structural (guest) | Structural (guest) | **Trivial (physical)** | Structural | Structural | Structural |
| B's GPU | iGPU slice (shared with host desktop) | CPU (WARP) | B's own GPU (exclusive) | iGPU or 4080 (exclusive) | iGPU or 4080 (exclusive) | Host GPU (shared, no iGPU targeting) |
| 4080 free for H | Yes | Yes (both GPUs free) | n/a (A keeps it) | Yes (if iGPU→guest) or inverted | Inverted or host loses panel | No (guest shares host GPU) unless host forced to iGPU-only |
| Expected B frame rate | Native-ish, unmeasured (P0) | Low (10–30 FPS est.) | **Native** | Native | Native | Moderate-legacy (unmeasured) |
| Official support | Mechanism yes; client-HV consumer use **not officially supported** | Fully supported | n/a | **Unsupported hack** | Supported (Linux) | Supported |
| Maintenance burden | High (driver copy, flags, vTPM, license) | Low | Low (normal 2nd PC) | Very high (boot config) | High (host OS = Linux, Proton for H) | Medium |
| Up-front cost | ~1 day, reversible | ~1 day | Hardware | ~1–2 days + risk | Host re-image | ~1 day |
| Failure domain | Host reboot kills B | Same | **Independent** | Same | Same | Same |

---

## Findings index (for machine validation)

**VM GPU options**
1. **[VF]** Hyper-V Gen-2 default display = synthetic "Microsoft Hyper-V Video" adapter paired with **WARP** (software rasterizer, full D3D10+/11 conformance); D3D11 games run but CPU-render. https://learn.microsoft.com/en-us/windows-hardware/drivers/display/gpu-paravirtualization ; https://learn.microsoft.com/en-us/windows/win32/direct3darticles/directx-warp
2. **[VF]** **DDA and GPU-P are not supported on client Windows** (Win10/11 Pro) — DDA = Windows Server 2016+, GPU-P = Windows Server 2025 + datacenter GPU list (no GeForce 4080 Laptop, no iGPU). https://learn.microsoft.com/en-us/troubleshoot/windows-server/virtualization/troubleshoot-hyper-v-gpu-assignment-partitioning-passthrough-issues ; https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/gpu-partitioning
3. **[VF]** GPU paravirtualization (GPU-PV) mechanism: guest UMD (host driver's UMD via HostDriverStore) marshals over VMBus to the **host** KMD; host keeps the GPU; partition budgets via `Set-VMGpuPartitionAdapter`; client scenarios explicitly documented; bring-up includes "the Hyper-V feature on the client"; guest = Win11 22H2+ (WDDM 3.1) for LDA; fullscreen via eFSE (default). https://learn.microsoft.com/en-us/windows-hardware/drivers/display/gpu-paravirtualization
4. **[VF]** WSL2 GPU support on client Win11 **is** GPU-PV (in production); //build 2020: GPU-PV "limited to Windows guests … Windows running inside of a VM or container"; WDDM 2.9 extends to Linux guests. https://docs.nvidia.com/cuda/archive/11.5.1/wsl-user-guide/ ; https://cloud.tencent.com/developer/article/1632064 (mirror of MS //build 2020 blog)
5. **[VC]** Vendor (Effigy) 1-click setup: bot+game in Hyper-V Gen-2 VM on **Win10/11 Pro/Ent/Edu** with GPU partitioning; **iGPU (Intel UHD/Iris Xe) supported as the shared GPU**; dual-GPU laptops via `-InstancePath`; ~80–100 MB VRAM partition used for the game; checkpoints off; driver re-copy on every host driver update; software-rendering fallback "slower and uses more CPU." https://effigybot.com/vm-setup
6. **[community]** Iris Xe iGPU enumerated by `Get-VMHostPartitionableGpu` and used as a GPU-P partition on a real Hyper-V host (2026-10 walkthrough). https://www.alkanesolutions.co.uk/2026-10-10/configure-gpu-passthrough-gpu-p-for-a-hyper-v-virtual-machine/
7. **[VF (contradiction)]** MS Q&A expert: GPU-PV "not available for standard Hyper-V VMs on client Windows" — conflicts with #3/#5/#6 → resolved empirically by P0-GPUVM. https://learn.microsoft.com/en-us/answers/questions/2247003/
8. **[community]** GPU-PV guest fragility: dxgkrnl BSOD 0x3B bug in Win11 GPU-PV guest (Microsoft bug; ViVeTool feature-flag fix; games work after); host was Windows Server 2025. https://gist.github.com/MrKirill1232/08e3a018961f219bf28eeb03bd31eac9
9. **[HYP/community]** DDA on client Win11 via `ProductType=ServerNT` unlock (Win11 Enterprise 25H2 tested; unsupported; laptop ACS/BIOS caveats). https://github.com/asymysh/dda-unlock
10. **[VF]** VirtualBox: 3D experimental; ≤D3D9/GL<3.0 legacy; **7.0+: D3D11 on Windows hosts (DXVK mapping)**; no Windows-host GPU passthrough; legacy 128 MB vRAM cap. https://docs.oracle.com/en/virtualization/virtualbox/6.0/user/guestadd-video.html ; https://en.wikipedia.org/wiki/VirtualBox
11. **[VF]** VMware Workstation: SVGA3D paravirtual 3D — guest D3D11/OpenGL 4.3 rendered on the **host** GPU; WS17+ needs host D3D FL 11.1 (4080 Laptop = 12.0, OK); no per-guest GPU targeting on Windows hosts. https://docs.vmware.com/en/VMware-Workstation-Pro/17/com.vmware.ws.using.doc/GUID-EA588485-718A-4FD8-81F5-B6E1F04C5788.html
12. **[EE]** Laptop panel is wired to the iGPU → DDA-ing/passthrough-ing the iGPU leaves the host without its built-in display (external monitor on dGPU port required); documented in community Optimus-passthrough guides. https://gist.github.com/mskarbek/5c74a4e84b9e4ebba448a514f945e481

**Display pipeline & input isolation**
13. **[VF]** VM desktop remoting = Hyper-V display adapter (Basic) or terminal session remoting/RDP (Enhanced). https://learn.microsoft.com/en-us/windows-hardware/drivers/display/gpu-paravirtualization
14. **[VF]** RDP graphics target: encoding <33 ms → ≤30 fps input frame rate (MS AVD guidance); community LAN gaming-RDP figures ≈ tens of ms. https://learn.microsoft.com/en-us/azure/virtual-desktop/remotefx-graphics-performance-counters
15. **[VF]** `SendInput` injects into the OS's own keyboard/mouse input stream (per-session kernel queue); guest = separate kernel → guest input cannot reach host; VMBus input devices are host→guest. https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput
16. **[EE]** Bot hot path = in-guest perception (BitBlt/DXGI in guest) + in-guest SendInput: no cross-VM latency; loop staleness bounded by guest frame rate (≥30 FPS ⇒ ≤33 ms frame age; WARP at 10–20 FPS ⇒ 50–100 ms — lower guest resolution to recover).
17. **[EE]** P0-IN-VM: minutes-long bidirectional injection test converts (15) into a measured fact.

**Separate machine**
18. **[VF (policy, community-sourced GGG quotes)]** GGG: ≤2 copies per computer; multiple computers (and VMs, "begrudgingly") tolerated; no same-IP limit; 2021 re-confirmation "each copy … must be manually controlled and no mirroring or automation is allowed." https://www.ownedcore.com/forums/mmo/path-of-exile/poe-bots-programs/923930-poehud-plugin-follower-11.html
19. **[VF (community)]** PoE1 runs on Linux via Proton (Gold, ~1,179 reports; Steam Deck Playable; no anti-cheat; no native Linux build) — relevant only to the KVM-host option. https://www.protondb.com/app/238960
20. **[EE]** B's coordination needs no A↔B channel (server is coordinator; bot sees H in B's own render); optional LAN side-channel ~1–10 ms; dominant latency = GGG server (30 ms normal, 200–2000 ms spikes — DECISIONS.md D-CTRL-1).
21. **[community]** PoE1 in VMs: long history (VMware botting guides, 2015–2021), including historical shader-error/OS-combo failures and ~15 FPS ceilings on old weak setups; VM detectability noted but not enforced. https://communityclassic.exiled-bot.net/topic/24796-how-to-exiledbot-aio-guide-2021/ ; https://www.ownedcore.com/forums/mmo/path-of-exile/poe-bots-programs/513199-can-i-run-more-than-2-clients-same-time-same-pc.html

**Resources & PoE1 baseline**
22. **[VF]** PoE1 official specs: min GTX 650 Ti/HD 7850, 8 GB RAM, DX11, 40 GB; recommended GTX 1050 Ti/RX 560, 16 GB RAM, SSD. Any modern iGPU ≫ minimum → iGPU hardware is not the bottleneck. https://www.poecommunity.help/information/system-requirements (mirrors Steam/GGG sheet); https://www.pathofexile.com/forum/view-thread/3144462 (GGG staff)
23. **[VF]** iGPU memory = system RAM (Intel: "the GPU uses system memory"; Win10/11 max graphics memory = ½ system RAM by default; shared figure is a limit, not a reservation; BIOS reservation separate). https://www.intel.com/content/www/us/en/support/articles/000020962/graphics.html ; https://www.intel.com/content/www/us/en/support/articles/000028294/graphics.html
24. **[EE]** 64 GB box: 8–16 GB guest + host client + iGPU framebuffer fits with large margin; WSL2 coexists with the Hyper-V role (WSL2 = lightweight VM on the same root hypervisor). https://winbook.fyi/en/windows/dev/hyperv-coexistence/

---

## Go/no-go criteria

**P0-GPUVM (VM + iGPU slice) — GO if ALL hold:**
1. `Get-VMHostPartitionableGpu` on the target client-Win11 host enumerates the **iGPU** (post driver update; `GpuVirtualizationFlags=1` allowed as a documented fallback) — else hard NO-GO for this path.
2. PoE1 in the guest (borderless, D3D11, 1080p-low or 720p) sustains **≥30 FPS** (floor 20 FPS at 720p/low) in a dense combat area over a 10-min soak, with ≥25% VRAM headroom inside the partition.
3. **Input isolation test passes bidirectionally** (P0-IN-VM §b.3): zero host events from guest `SendInput`, zero guest events from unfocused-host `SendInput`.
4. **60-minute stability**: no dxgkrnl crashes/BSOD/checkpoint issues (if the known feature-flag bug appears, the documented ViVeTool flags are acceptable *if* they persist across updates — otherwise stability fails).
5. Host check: H's client on the 4080 keeps its adapter/FPS unaffected; total system headroom (RAM ≥ 8 GB free) confirmed.
6. Licensing: a valid (non-eval-expiring) Windows 11 guest image identified.

**Separate machine — GO if ALL hold:**
1. B's hardware sustains PoE1 at the target settings at ≥30 FPS (GGG-recommended-class GPU is sufficient per official specs).
2. B's network path to GGG is stable (spikes tolerated by the stale-tolerant loop per D-CTRL-1).
3. GGG authorization (R-4/D-TOSS-1) covers the automation on the test account — precondition for *any* live running, both paths.
4. Two-account/co-op setup complete (B char + H char in the same party on the test account).

**WARP-only VM — GO (test-only) if:** guest PoE1 ≥15–20 FPS at reduced resolution for LocalExile/offline testing; explicitly **not** a live-play path unless P0-GPUVM fails and the separate machine is unavailable.

---

## Open questions

1. **Does the target client-Win11 build/edition expose the iGPU (or the 4080) as partitionable at all?** (P0-GPUVM gate 1; sources conflict — MS Q&A vs MS driver docs vs vendor.)
2. **Does the iGPU model matter?** Target iGPU is TBD (Intel or AMD). Intel PV support is well-corroborated; AMD iGPU `ParavirtualizationSupported` behavior is less documented — check `Get-VMHostPartitionableGpu` output for whichever GPU is present.
3. **Does PoE1 3.30.0e launch and run cleanly in a GPU-PV guest** (D3D11 via VRD, borderless, eFSE)? Do the 2021-era VM shader errors recur? (P0-GPUVM gate 2 + clean-launch check.)
4. **What VRAM partition + graphics settings achieve the frame-rate floor** on the iGPU (Effigy's ~100 MB suggests very low settings; PoE1's nominal need suggests ~1 GB — measure and shrink)?
5. **Exact Enhanced-Session/RDP latency** if a human needs to watch B live (only relevant to supervision, not the bot) — measure if the workflow needs it.
6. **GGG's current written position** on VM-hosted automation (the 2021 quote is the best available; R-4/AUTHZ gate must supersede it before live running).
7. **Does the known dxgkrnl GPU-PV bug apply to the target's client Win11 build** (it was reported on 25H2/26H2 guests over a Server 2025 host)?
8. **B's machine selection** (if the separate-machine path is chosen): purchase vs existing hardware; which GPU/iGPU; wired network.

## Risks / caveats

- **Vendor claims are not measurements.** Effigy/Nakivo/Alkane documentation that GPU-PV works on client Windows with an iGPU is treated as hypothesis-grade until P0-GPUVM runs on the target box.
- **Source conflict on client-Hyper-V GPU-PV** (MS Q&A expert answer vs MS driver docs vs vendor/community) — do not resolve by argument; measure (P0-GPUVM).
- **GPU-PV is fragile under Windows updates** (documented 2026-10 dxgkrnl BSOD; feature-flag dependency) — budget a maintenance session per major Windows update; pin/verify builds.
- **The DDA registry unlock is unsupported** (BCD/VBS/registry changes on a primary gaming machine) — exclude from the default plan; it only matters if both GPU-PV and the separate machine are unavailable.
- **VM path = two PoE1 copies on one physical computer** — at (not above) GGG's "not more than two" per-computer line per the quoted policy; the separate-machine posture (1 copy per computer) is strictly cleaner on that dimension.
- **ToS automation prohibition is orthogonal to topology** — VM or separate machine does not change the R-4 authorization requirement; offline testing removes engineering risk, not live ban risk (DECISIONS.md D-TOSS-1).
- **VM detectability** is possible (hypervisor-nesting heuristics, community); PoE1 has no kernel anti-cheat (repo [EE]) → behavioral/ToS-level risk only, consistent with the authorized-testing posture.
- **Guest licensing:** Quick Create gallery images may be expiring evaluation builds (vendor); long-lived deployment needs a proper Win11 license.
- **Host display contention (GPU-PV):** the iGPU partition is shared with the host's own desktop composition (the laptop panel) — host UI bursts can contend with B's render slice (unmeasured; EE).
- **Everything performance-related in this file is an estimate until P0** — per the project's own caution, virtualization is *not* assumed superior; the separate-machine path is the un-fancy baseline against which the VM must earn its keep.

## Sources (all consulted 2026-12-03)

**Microsoft (primary):**
- GPU paravirtualization (WDDM) — https://learn.microsoft.com/en-us/windows-hardware/drivers/display/gpu-paravirtualization
- Plan for GPU acceleration in Windows Server (DDA/GPU-P) — https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/plan/plan-for-gpu-acceleration-in-windows-server
- GPU partitioning (WS2025, supported GPU list) — https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/gpu-partitioning
- Partition and assign GPUs to a VM — https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/partition-assign-vm-gpu
- GPU assignment/partitioning/passthrough troubleshooting (client-OS limitation) — https://learn.microsoft.com/en-us/troubleshoot/windows-server/virtualization/troubleshoot-hyper-v-gpu-assignment-partitioning-passthrough-issues
- Hyper-V host hardware requirements (DDA/IOMMU/ACS) — https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/host-hardware-requirements
- Deploy devices using DDA — https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/plan/plan-for-deploying-devices-using-discrete-device-assignment
- WARP guide — https://learn.microsoft.com/en-us/windows/win32/direct3darticles/directx-warp
- SendInput docs — https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput
- RDP graphics performance (33 ms/30 fps) — https://learn.microsoft.com/en-us/azure/virtual-desktop/remotefx-graphics-performance-counters
- Get-VMHostPartitionableGpu / Add-VMGpuPartitionAdapter (PowerShell) — https://learn.microsoft.com/en-us/powershell/module/hyper-v/get-vmhostpartitionablegpu ; https://learn.microsoft.com/de-de/powershell/module/hyper-v/add-vmgpupartitionadapter
- MS Q&A: 3rd-party hypervisors / GPU-PV availability — https://learn.microsoft.com/en-us/answers/questions/2247003/
- MS Q&A: Win11 Pro GPU allocation (A6000) — https://learn.microsoft.com/en-us/answers/questions/5984525/
- MS Q&A: GPU-P D3D12 support — https://learn.microsoft.com/en-us/answers/questions/5605686/
- MS Q&A: Win XP Hyper-V VM (software video adapter) — https://learn.microsoft.com/en-us/answers/questions/5847959/

**NVIDIA / vendor:**
- NVIDIA vGPU validated platforms (Windows Server + Win11 guests) — https://docs.nvidia.com/vgpu/21.0/grid-vgpu-release-notes-microsoft-windows-server/validated-platforms.html
- NVIDIA CUDA on WSL user guide (GPU-PV in WSL2) — https://docs.nvidia.com/cuda/archive/11.5.1/wsl-user-guide/
- //build 2020 "DirectX is coming to WSL" (GPU-PV; Windows-guest scope) — https://cloud.tencent.com/developer/article/1632064
- Oracle VirtualBox: Hardware 3D Acceleration — https://docs.oracle.com/en/virtualization/virtualbox/6.0/user/guestadd-video.html
- VMware Workstation: Prepare the Host System to Use 3D Accelerated Graphics — https://docs.vmware.com/en/VMware-Workstation-Pro/17/com.vmware.ws.using.doc/GUID-EA588485-718A-4FD8-81F5-B6E1F04C5788.html
- Effigy VM Setup (vendor, PoE-ecosystem bot product) — https://effigybot.com/vm-setup
- Nakivo: Hyper-V GPU passthrough guide — https://www.nakivo.com/blog/hyper-v-gpu-passthrough/
- Intel: graphics memory FAQ (Win10/11; ½ system RAM) — https://www.intel.com/content/www/us/en/support/articles/000020962/graphics.html
- Intel: IGD Aperture Size / Graphics Video Max Memory — https://www.intel.com/content/www/us/en/support/articles/000028294/graphics.html

**Community / measured-by-others (labeled as such in findings):**
- GPU-PV guest BSOD + fix (2026-10; host WS2025) — https://gist.github.com/MrKirill1232/08e3a018961f219bf28eeb03bd31eac9
- DDA unlock on Win11 client (2026-06; Win11 Ent 25H2) — https://github.com/asymysh/dda-unlock
- Iris Xe iGPU as GPU-P partition walkthrough (2026-10) — https://www.alkanesolutions.co.uk/2026-10-10/configure-gpu-passthrough-gpu-p-for-a-hyper-v-virtual-machine/
- Optimus laptop GPU passthrough guides — https://gist.github.com/Misairu-G/616f7b2756c488148b7309addc940b28 ; https://gist.github.com/mskarbek/5c74a4e84b9e4ebba448a514f945e481 ; https://wiki.gentoo.org/wiki/Nvidia_GPU_passthrough_with_QEMU_on_Lenovo_ThinkPad_P53 ; https://wiki.gentoo.org/wiki/GPU_passthrough_with_virt-manager,_QEMU,_and_KVM
- gpotter2: Hyper-V video paths (Basic vs Enhanced) — https://gpotter2.github.io/blog/hyperv-video
- PCGamingWiki: Virtualization (Hyper-V "not suited for 3D games") — https://www.pcgamingwiki.com/wiki/Virtualization
- VirtualBox Wikipedia (7.0 D3D11; limitations) — https://en.wikipedia.org/wiki/VirtualBox ; GPU virtualization comparison table — https://en.wikipedia.org/wiki/GPU_virtualization
- ProtonDB PoE1 (Gold, ~1179 reports) — https://www.protondb.com/app/238960 ; https://caniplayonlinux.com/games/path-of-exile/
- PoE1 VM botting history & GGG policy quotes — https://communityclassic.exiled-bot.net/topic/24796-how-to-exiledbot-aio-guide-2021/ ; https://www.ownedcore.com/forums/mmo/path-of-exile/poe-bots-programs/923930-poehud-plugin-follower-11.html ; https://www.ownedcore.com/forums/mmo/path-of-exile/poe-bots-programs/513199-can-i-run-more-than-2-clients-same-time-same-pc.html
- PoE1 system requirements (GGG/Steam sheet mirrors) — https://www.poecommunity.help/information/system-requirements ; https://www.pathofexile.com/forum/view-thread/3144462
- WSL2/Hyper-V/VMware/VBox coexistence — https://winbook.fyi/en/windows/dev/hyperv-coexistence/
- RDP gaming latency figures (vendor blogs, labeled) — https://www.anyviewer.com/remote-gaming/how-to-reduce-remote-desktop-lag-for-gaming-2578-iw.html ; https://nextgen.pk/blog/rdp-low-latency-gaming-streaming-pakistan

**Repo cross-references:** DECISIONS.md (R-1, R-4, R-5, D-CTRL-1, D-TOSS-1); docs/research/01-poe1-mechanics.md (a.2 display modes, b.7 disconnect semantics, b.8 area instances, c ToS/anti-cheat).
