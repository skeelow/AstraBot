# LocalExile — offline PoE1 test oracle (install state + runbook)

Written 2026-12-04 by the LocalExile subagent. Everything below is backed by real
command output captured on this machine (C:\Users\sk33l). Actionable from zero:
a fresh session needs only this file.

## 1. What LocalExile is

- Repo: **https://github.com/LocalExile/LocalExile** (GPL-2.0). A from-scratch, local-only
  **server** for the Path of Exile client, written in **C# (.NET 10)**. It speaks the
  client's network protocol over 127.0.0.1 — no GGG connection, no internet, no game files
  shipped (it generates everything it needs from *your* client copy).
- Think TrinityCore-for-PoE: you run the real client, pointed at localhost.
- **Supported client builds (hard, hash-checked):** 3.29.3c (build 327984, and the 3.29.3.5
  hotfix build 328126) and 3.29.3d (build 328228). Anything else is refused by name:
  `src/GameServer.Core/Protocol/ClientBuilds.cs` (SHA-256 of the unpatched executable).
- Project is young (first public builds ~Oct 2026; 9,366 commits on main as of 2026-12-04),
  but coverage of core gameplay is broad (see §7). There is **no 3.30 support on any branch**
  (branches: `main`, `3.29.3b`); 3.30 protocol docs exist in `Agents/docs` but the port is
  not done.

## 2. Install state on this machine (verified 2026-12-04)

| Item | State | Evidence |
|---|---|---|
| Clone | `C:/Users/sk33l/LocalExile` | commit **`669e8003d390e4d8e562bfec64ae794bae2dadbe`** (main, HEAD 2026-12-04) |
| .NET 10 SDK | installed via `winget install --id Microsoft.DotNet.SDK.10` | `dotnet --version` → `10.0.404` |
| Node.js | pre-existing v24.21.0 | `node --version` |
| ooz-wasm (bundle decompression) | installed: `cd Tools/ooz && npm install` | `ooz-wasm 2.0.0` present in `Tools/ooz/node_modules` |
| git / PowerShell 5.1 / Python 3.14.9 | pre-existing | `git 2.56.1`, PS 5.1.26100.9818 |
| Build | `dotnet build GameServer.slnx` | **Build succeeded. 0 Warning(s), 0 Error(s)** (4:27) |
| Tests Core | `dotnet test tests/GameServer.Core.Tests --no-build` | **Passed: 565, Failed: 0, Skipped: 3** |
| Tests Data | `dotnet test tests/GameServer.Data.Tests --no-build` | **Passed: 47, Failed: 0** |
| Tests Gateway | `dotnet test tests/GameServer.Gateway.Tests --no-build` | **Passed: 1328, Failed: 1, Skipped: 45** (5:53). The one failure is an upstream unit test on main, not an install problem: `ChargedDashTests.Paid_release_hits_the_path_once_and_moves_only_the_normal_variant` — `Assert.InRange (1-30), actual 0` (ChargedDashTests.cs:89). Re-run later after a `git pull`. |
| Client copy | `robocopy "C:\Program Files (x86)\Grinding Gear Games\Path of Exile" "C:\Users\sk33l\LocalExile\Client" /E` | 36/36 files, 69.733 GB, 0 FAILED, 1:10 |
| `Client/Game.exe` | copied from the GOG `PathOfExile.exe` | exists (~79 MB) |
| Local account | `echo "astra-local-1" | dotnet src/GameServer.Auth/bin/Debug/net10.0/GameServer.Auth.dll register astrabot` | `[auth] account astrabot created`; `accounts` → 1 |
| Server DBs | built by the Gateway on start from repo `sql/` | `data/client.db`, `data/world.db`, `data/auth.db`, `data/characters.db`, `data/instance-secret.bin` present |
| `data/client-constants.json` | written by probe (HNC mask from repo SQL + GgpkRootHash of the 3.30 GGPK) | see §4 — `live.ps1` regenerates it properly once a supported client is in place |

**No bot code was modified; no git commit/push was done anywhere.**

## 3. ⚠ THE BLOCKER: our client is 3.30.0e; LocalExile wants 3.29.3c/d

The production GOG client (`C:\Program Files (x86)\Grinding Gear Games\Path of Exile\PathOfExile.exe`)
is **3.30.0e** (its own log: `User agent: PoE release/tags/3.30.0e`, web root
`https://patch.poecdn.com/3.30.0.6/`). Its SHA-256 is
`1569091b29105502f592e4c7f604065ee90aee0bc35f7ee34fb0ea5937b0f137` — not in
`ClientBuilds.Allowed` (`cc8aa383…` 3.29.3c release, `01a22fac…` 3.29.3c hotfix,
`e9ba3d31…` 3.29.3d). Every client-facing step therefore stops (all errors captured verbatim):

```
$ dotnet run --project src/GameServer.Auth -- keygen Client/Game.exe
[auth] this is not a Path of Exile executable LocalExile runs (SHA-256 1569091b29105502...):
it runs 3.29.3c (release, build 327984); 3.29.3c (3.29.3.5 hotfix of 2026-11-09, build 328126);
3.29.3d (release of 2026-11-10, build 328228), and refuses any other build.
Give the unpatched PathOfExile.exe (copied to Client/Game.exe).

$ powershell -ExecutionPolicy Bypass -File scripts/dev/extract-data.ps1 -Servers
extract-data: client-constants failed ... UnknownClientBuildException: this is not a Path of
Exile executable LocalExile runs (SHA-256 1569091b29105502...): it runs 3.29.3c ... (same)
```

Why the file couldn't be obtained anonymously (all checked 2026-12-04):

- **GGG patch CDN purged old versions**: `https://patch.poecdn.com/3.29.3.{3..10}/` all 404;
  current `3.30.0.6/gateway_list.txt` is 200. (CDN itself is reachable from this box.)
- **Steam anonymous download is dead**: `client.steampowered.com` no longer exists in DNS
  (NXDOMAIN from Google+Cloudflare DoH, answered by Valve's own nameserver); depot manifest
  XMLs 404 on `steamcdn-a.akamaihd.net` / `cdn.cloudflare.steamstatic.com` (anonymous).
  LocalExile's `ClientBuilds.cs` does list the exact Steam manifests for 3.29.3d
  (depot 238961 manifest 5379264335337066375, depot 238962 manifest 8687196073893351989)
  for a downloader tool — but fetching them now needs an authenticated Steam session.
- No other PoE client copy exists on this machine (scanned `C:\Users\sk33l` for
  `Content.ggpk` / `PathOfExileSteam.exe`); GOG keeps no old install packages here.

### What the user must do (one of):

1. **Recommended — Waypoint** (https://github.com/LocalExile/Waypoint): LocalExile's official
   Windows launcher; it can *download the PoE 3.29.3c/d client from Steam with the user's own
   Steam account* (needs a Steam login — the one credential we don't have), then sets up and
   runs the checkout for you.
2. **Any existing 3.29.3c or 3.29.3d client copy** (standalone folder with `PathOfExile.exe` +
   `Content.ggpk`, or a Steam install with `PathOfExileSteam.exe` + `Bundles2\`) — put it in
   `C:\Users\sk33l\LocalExile\Client\` (replacing the current 3.30 copy) and continue with §5.
3. If the user owns it on Steam, pin/download the 3.29.3d build (Steam build 26554937) via
   Waypoint's path above; GOG cannot roll this game back.

**Do NOT** let the GOG launcher or any updater touch the 3.29.3c/d copy, and do not run the
3.30 production client from `LocalExile\Client` — started outside `live.ps1`, the client
contacts GGG's patch servers and will update/overwrite itself.

## 4. Verified running state (servers, without a supported client)

With the 3.30 client in `Client/` the servers still start — verified by running the built
binaries directly (from the repo root):

- Patch server — `dotnet src/GameServer.Patch/bin/Debug/net10.0/GameServer.Patch.dll`:

  ```
  [patch] cdn passthrough off: only gateway_list.txt is served, everything else is 404
  [patch] gateway_list.txt -> Europe;Local (EU);127.0.0.1:20484;127.0.0.1;false
                              America;Local (US);127.0.0.1:20483;127.0.0.1;false
  [patch] patching protocol on tcp/12995, web root=http://127.0.0.1:8080/, backup=http://127.0.0.1:8080/
  ```

  `netstat`: `127.0.0.1:12995 LISTENING` + `127.0.0.1:8080 LISTENING`.

- **Real patch-protocol handshake (proven):** a Python probe sent the 2-byte client hello
  `\x01\x07` to `127.0.0.1:12995` and received the 125-byte server welcome:
  id `0x02` + 32-byte root hash `dd3e2cd2…` (of the local GGPK) + web root
  `http://127.0.0.1:8080/` + backup `http://127.0.0.1:8080/` (UTF-16, u16-BE length prefix).
  Server log: `[patch] 127.0.0.1:20583 hello v7; root hash dd3e2cd2…` … `disconnected`.
  (Note: without `data/client-constants.json` the welcome encode throws — the file is
  normally written by extraction / `live.ps1`; the probe wrote it manually, see §2.)

- Gateway — `dotnet src/GameServer.Gateway/bin/Debug/net10.0/GameServer.Gateway.dll`:

  ```
  [gateway] client tables: 998 tables, 1,114,360 rows in memory in 1344 ms
  [gateway] WARNING: 1 game data file(s) missing, these features are off:
             data/game-files.zip (levels the Gateway generates itself, ...)
  [gateway] game data: revision 1, ... 1354 unique item(s), ...
  [gateway] atlas: 1935 areas from client.db   [gateway] waypoints: 90 waypoint areas
  [modules] loaded Ritual 1.0.0 (feature, 19 hook(s))
  [gateway] listening on 127.0.0.1:6112
  ```

  It runs entirely from the repo's `sql/` — the client's tables are committed, so the
  Gateway needs no client files at all. **But** `data/game-files.zip` (extracted only from a
  3.29.3c/d GGPK) is missing ⇒ server-generated levels (The Coast etc.) are OFF ⇒ even a
  supported client could not leave town until §5's extraction has run.

- Auth — `dotnet src/GameServer.Auth/bin/Debug/net10.0/GameServer.Auth.dll serve`:
  refuses cleanly without login keys: `[auth] file not found: Could not find file
  '…\data\login-keys.json'` (keys come from `keygen`, which needs a supported client exe).

**Conclusion:** the server stack is installed and demonstrably runs; the only missing
ingredient for a full client login is a 3.29.3c/d client executable+files (§3).

## 5. Runbook: full offline start (once a 3.29.3c/d client is in place)

All commands from `C:\Users\sk33l\LocalExile` in **PowerShell** (scripts need PS 5.1+).
The client copy must sit in `Client\` (git-ignored; never commit `data\` or `Client\`).

```powershell
cd C:\Users\sk33l\LocalExile

# 0) if the client needs to run unblocked scripts (once):
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned

# 1) (only if you changed Client\ contents) copy exe name the tools expect:
Copy-Item Client\PathOfExile.exe Client\Game.exe          # Steam: Client\PathOfExileSteam.exe

# 2) generate login server keys (needs the unpatched 3.29.3c/d exe):
dotnet run --project src/GameServer.Auth -- keygen Client/Game.exe
#    success: [auth] wrote data/login-keys.json

# 3) patch the client copy to trust those keys:
dotnet run --project src/GameServer.Auth -- patch Client/Game.exe Client/Game.patched.exe
#    success: [auth] wrote Client/Game.patched.exe

# 4) point the client's gateway list at the local login server:
dotnet run --project src/GameServer.Patch -- gateway --login 127.0.0.1:20493
#    success: [patch] gateway_list.txt now points at 127.0.0.1:20493 (original saved to data/gateway_list.original.txt)

# 5) extract the game data the servers read (first run: minutes; needs Node/ooz — done):
.\scripts\dev\extract-data.ps1 -Servers

# 6) account: already created on this machine (name: astrabot / password: astra-local-1).
#    To make another:  "new-password" | dotnet run --project src/GameServer.Auth -- register <name>

# 7) START EVERYTHING (servers + client, one command — the ONLY supported way to launch the client):
.\scripts\dev\live.ps1
#    success: prints "client pid …" then "servers up"; client window opens, ~1 min, login screen.
#    Log in with astrabot / astra-local-1 (type the account in the Email field), create a
#    character, Play → you arrive in Lioneye's Watch.
```

Useful `live.ps1` switches: `-NoClient` (restart servers, keep running client),
`-Only Gateway` (restart one server), `-ClientOnly` (start just the client against running
servers), `-Stop` (stop this checkout's servers+clients, wait for ports to free),
`-Release` (faster monster AI), `-PortBase N` (multiple stacks: ports N..N+4).

### Headless / automation mode (for the bot loop)

LocalExile has a purpose-built agent path — **no GPU, no focus stealing**:

```powershell
.\scripts\dev\live.ps1 -Agent          # servers + one -Nullifier session client named "agent"
# or, on a running stack:
.\scripts\dev\live.ps1 -ClientOnly -Session bot1 -Nullifier
.\scripts\dev\control.ps1 login:offline -Session bot1 -PasswordStdin
.\scripts\dev\control.ps1 character:play:<charname> -Session bot1
.\scripts\dev\control.ps1 command '/pos' -Session bot1
.venv\Scripts\python.exe scripts\dev\client_control.py --session bot1 --stdio
# then JSON lines: {"command":"waypoint:travel","area":"0x7ad2"} / {"command":"game:frames"}
```

`client_control.py` drives the *real client process* over Frida RPC (game thread), using the
normal local auth — no screenshots, no OS input, no HTTP. Session clients run with the Null
renderer (`--renderer null`), own settings folder, below-normal priority. Requires
`pip install frida` in a Python env (`.venv` at the repo root is auto-detected). Dev slash
commands (`/goto`, `/tp`, `/pos`, …) come from the `gm-commands` mod in
[LocalExile-Mods](https://github.com/LocalExile/LocalExile-Mods) (install under `Mods/`).

## 6. Ports, config, launch args (defaults)

| What | Address:port | Set by |
|---|---|---|
| Patch protocol TCP (client starts with `--patching-server`) | 127.0.0.1:**12995** | `Game_PATCH_TCP_PORT` / `Patch.Port` |
| Patch web root (`gateway_list.txt` etc.) | 127.0.0.1:**8080** | `Game_PATCH_URL` |
| Login/Auth server | 127.0.0.1:**20493** | `Game_LOGIN_PORT` |
| Auth↔Gateway control (localhost) | 127.0.0.1:**20495** | `Game_AUTH_CONTROL_PORT` |
| Gateway (instance server, where the client connects) | 127.0.0.1:**6112** | `Game_GATEWAY_PORT` |

Config file: `Config\localexile.conf` (auto-written with defaults on first server start;
env vars `Game_*` override). Client launch arg that matters:
**`PathOfExile.exe --patching-server 127.0.0.1:12995`** — `live.ps1` always adds it;
starting the client any other way sends it to GGG's official patch servers (it may then
update itself and break the setup).

## 7. Coverage & determinism (as of commit 669e8003)

Works (verified by the project against the real client): account login / character create &
select; movement, area transitions, waypoints, portals, separate instances; monster packs
(magic/rare), combat, damage, loot; full stat pipeline (life/mana/ES/resists/armour/evasion/
block, auras); XP, levels, passive tree, masteries, jewels; item pickup/equip/stack, rarity,
flasks; NPC dialogue, vendors; parties/friends/chat/trade; stashes (personal+guild), hideouts.

Partly implemented: quest chains Acts 1–10 + epilogue and scripted events; extra gem
mechanics; crafting; maps/atlas; labyrinth/ascendancy; pantheon/delve.
Per-area detail: `Agents/Status.md` (index) → `Agents/status/*.md` (Works / Partly / Not yet).

Determinism notes (what AstraBot can rely on):

- The **server generates area layouts from seeds** (ported level generator, ~220 areas incl.
  all act towns/coasts). `Game_SEED=<n>` pins *every* new non-town instance to seed n;
  `Game_RANDOM_SEEDS=0` forces seed 1 everywhere (towns/hideouts are always seed 1). A fresh
  instance of a server-generated area is therefore byte-identical across runs with the same
  seed. Areas outside the generator's coverage need walk-map captures
  (`live.ps1 -Walkmaps`, Frida) or spawn oddly.
- Network mode is **lockstep by default on localhost** (no desync; Predictive also served;
  client option in Esc→Options→Game, saved in `Documents\My Games\Path of Exile\production_Config.ini`).
- What remains stochastic: monster AI/drop rolls, and anything a module/mod randomizes —
  the project does not expose a global RNG seed; verify per-feature against
  `Agents/status/` before building a test on it.
- Fidelity gap (AstraBot risk R-3): LocalExile serves **3.29.3c/d** while production is
  **3.30.0e** — protocol- and table-level differences mean oracle results carry a
  version delta; keep a FIDELITY-LOCAL gate per the plan.

## 8. Gotchas (learned or documented, all verified where noted)

- **Never start the client outside `live.ps1`** — it will call GGG patch servers and can
  update itself over the pinned build. `live.ps1` also re-runs the data-extraction check on
  every start.
- `live.ps1` must be run **directly** (`. \scripts\dev\live.ps1`), not piped/`Out-String` —
  it keeps pipes open for the child servers; read `logs\` instead.
- Antivirus may flag/quarantine `Client/Game.patched.exe` (modified binary); allow it if it
  vanishes.
- A running client locks `Content.ggpk` / the GGPK — close it before `patch`, `gateway`,
  or re-copying.
- If the gateway log shows `WARNING: … game data file(s) missing`, run
  `.\scripts\dev\extract-data.ps1 -Servers` then `live.ps1 -Only Gateway`.
- A new character created before the tables existed gets an empty start kit — delete its row
  from `data\characters.db` and re-enter (repo troubleshooting table).
- Two stacks at once need `-PortBase` + `-Session`; `live.ps1 -Stop` never touches other
  checkouts' processes.
- `dotnet build`/`test` fails with `MSB3027` while servers from the same `bin\` folders run —
  stop via `live.ps1 -Stop` or build with `--artifacts-path C:\Temp\lx`.
- The 3.30 GOG production client stays exactly as-is: LocalExile only ever reads its files
  (the copy in `LocalExile\Client` is where any modification happens).
- `data\`, `Client\`, `Tools\` are git-ignored (they hold keys/accounts/game data) — keep it
  that way; the only tracked data is `data/schema/`.

## 9. Exact reproduction of what was verified

```bash
# clone @ commit
git clone https://github.com/LocalExile/LocalExile.git C:/Users/sk33l/LocalExile   # HEAD 669e8003d390e4d8e562bfec64ae794bae2dadbe
winget install --id Microsoft.DotNet.SDK.10
cd C:/Users/sk33l/LocalExile
dotnet build GameServer.slnx                       # Build succeeded. 0 Warning(s), 0 Error(s)
dotnet test tests/GameServer.Core.Tests --no-build # Passed: 565, Failed: 0, Skipped: 3
dotnet test tests/GameServer.Data.Tests --no-build # Passed: 47,  Failed: 0
dotnet test tests/GameServer.Gateway.Tests --no-build # Passed: 1328, Failed: 1 (upstream ChargDash test), Skipped: 45
cd Tools/ooz && npm install                        # ooz-wasm 2.0.0
robocopy "C:\Program Files (x86)\Grinding Gear Games\Path of Exile" "C:\Users\sk33l\LocalExile\Client" /E
cp Client/PathOfExile.exe Client/Game.exe
dotnet run --project src/GameServer.Auth -- keygen Client/Game.exe     # REJECTED: 3.30.0e not an allowed build (error captured)
dotnet run --project src/GameServer.Patch -- root-hash Client           # dd3e2cd21f76f416f550c48a717c809cba42429df34e40aa9f34bb2944fd4d2b
dotnet src/GameServer.Patch/bin/Debug/net10.0/GameServer.Patch.dll     # listens 12995 + 8080 (netstat verified)
dotnet src/GameServer.Gateway/bin/Debug/net10.0/GameServer.Gateway.dll # [gateway] listening on 127.0.0.1:6112
python3 - <<'EOF'                                   # handshake probe
import socket, struct
s = socket.create_connection(('127.0.0.1', 12995)); s.sendall(b'\x01\x07')
d = s.recv(4096)   # 125 bytes: id 0x02 + 32-byte root hash + "http://127.0.0.1:8080/" x2 (u16-BE len, UTF-16LE)
EOF
```
