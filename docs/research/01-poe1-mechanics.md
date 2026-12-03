# 01 — Path of Exile 1 Mechanics & Client Reality (Automation Reference)

**Domain:** PoE1 domain expert
**Client target:** Path of Exile 1 (PoE1), windowed client, an independent second playable character (a real Exile, not a minion/pet/NPC).
**Current client (verified 2026-12-03):** **3.30.0e** — the "Covens of Umbra" challenge league (3.30, launched 2026-11-13). Latest micro-patch redeployed 2026-11-30.
- Source (GGG official): https://www.pathofexile.com/forum/view-thread/4013680 ("Content Update 3.30.0 — Covens of Umbra", posted by Stacey_GGG, Nov 2026)
- Source (patch timeline 3.27→3.28→3.29→3.30): https://poepatchnotes.com/ and https://exilesfoundry.com/blog/poe-patch-notes/ and http://gamers.guide/poe
- Source (live current league = "Covens"): https://poe.ninja/poe1/api/economy/leagues → `HTTP 200` returned `Covens` as the active challenge league (queried live 2026-12-03).

> **Method note.** Every significant claim below is tagged: **[VF]** verified fact (I observed it directly — e.g. a live API 200, a real `Config.ini`), **[EST]** established (primary/authoritative source: GGG forum/patch notes, poewiki.net citing GGG, maintained ExileApi repo), **[EE]** engineering estimate, **[HYP]** hypothesis, **[ASM]** assumption, **[UNR]** unresolved. "PoE1" sources are cited to pathofexile.com (official GGG), poewiki.net / pathofexile.fandom.com (community wikis that quote GGG patch notes), poedb.tw (item/stat DB), and the maintained ExileApi repo. Where a claim is PoE2, it is labeled and used only as corroborating context, never as a PoE1 fact.

---

## (a) The game client itself

### a.1 Rendering model & projection
- **[EST]** PoE1 renders a **3D world with a fixed-angle, top-down-ish camera using PERSPECTIVE projection, NOT orthographic isometric.** It has visible parallax and slight convergence on tall geometry; the camera never free-orbits during play; the character is positioned slightly above screen-center so you see more "forward" than "behind." Zoom is available (mouse wheel / PageUp-PageDown).
  - Source: https://www.pathofexile.com/forum/view-thread/3031711 (community concludes "top-down perspective," not true isometric)
  - Corroborating: https://steamcommunity.com/app/238960/discussions/0/1643169167149743229/ ("perspective view... objects far from the point of view appear... closer"; "PoE is 100% not isometric")
- **[EE]** Narrow vertical FOV (on the order of ~30°; PoE2's is documented ~28–38° in a reproduction rubric at https://github.com/Sonali-Sharma-tech/exilum/blob/main/POE2_RUBRIC.md — PoE1 FOV is not officially published). Treat exact FOV as an unknown to be measured.
- **Correction to archived "isometric 2.5D" framing:** A bot that maps screen pixels → world coordinates should model a **perspective projection with a fixed pitch/yaw and zoom**, not a simple 2:1 isometric transform. The isometric assumption in the archived Rev 1 spec is an approximation that will introduce targeting error, especially near the top/bottom of the screen. This is a load-bearing correction.

### a.2 Display modes, resolution, FPS
- **[VF]** From a real PoE1 `Config.ini` (forum user dump, https://www.pathofexile.com/forum/view-thread/3191695): the `[DISPLAY]` section contains `fullscreen`, `borderless_windowed_fullscreen`, `maximize_window`, `resolution_width`, `resolution_height`, `renderer_type` (`DirectX11`/`DirectX12`/`auto`), `directx_version=auto`, plus per-renderer AA fields (`dx9_antialias_mode`, `dx11_antialias_mode`, `dx12...`, `vulkan_antialias_mode`), `vsync`, `framerate_limit`, `framerate_limit_enabled`, `background_framerate_limit(_enabled)`, `use_dynamic_resolution`.
- **[EST]** Display modes = **Windowed, Borderless Windowed-Fullscreen, Fullscreen** (set via Options → Graphics "Display Mode"; `fullscreen`/`borderless_windowed_fullscreen` booleans in config).
  - Source: https://www.pcgamingwiki.com/wiki/Path_of_Exile ("Borderless fullscreen windowed — Set with Display Mode in Options, Graphics"); the ExileApi read-me requires windowed/borderless (below).
- **[EST]** Renderers available: **Direct3D 9, Direct3D 11, Direct3D 12, and Vulkan** (config has all four AA knobs + `renderer_type`; the fog-of-war bug report explicitly tests "DX12 and Vulkan renderers").
  - Source: https://www.pathofexile.com/forum/view-thread/3740182 ; config dump https://www.pathofexile.com/forum/view-thread/3191695
- **[EST]** Resolutions are **user-configurable** (`resolution_width`/`resolution_height`); 1920×1080 is the common default, 2560×1440 and 4K are reported; a **render-resolution scale** (e.g. "50% of screen resolution") is supported.
  - Source: https://www.pathofexile.com/forum/view-thread/3294386 (1920×1080 fullscreen), https://www.pathofexile.com/forum/view-thread/3536780 (render resolution as % of screen), https://www.pcgamingwiki.com/wiki/Path_of_Exile (4K listed).
- **[EST]** **FPS:** There is **no hard frame/refresh-rate cap by default** — behavior is governed by VSync (on → capped to monitor refresh; off → uncapped) plus optional in-game **foreground FPS cap** and **background FPS cap** (`framerate_limit`/`framerate_limit_enabled`, `background_framerate_limit`) which are **OFF by default** (a sample user config had `framerate_limit=144, framerate_limit_enabled=true`).
  - Source: https://www.pcgamingwiki.com/wiki/Path_of_Exile ("60 FPS and 120+ FPS — No frame rate or refresh rate cap"); config dump https://www.pathofexile.com/forum/view-thread/3191695; user-reported per-mode caps https://www.pathofexile.com/forum/view-thread/3536780.
- **[EE]** For a bot on the stated deployment hardware (RTX 4080 Laptop, 64 GB RAM — **[ASM]** per project brief; exact hardware is a stated assumption): a 1080p or 1440p borderless window at 60–144 FPS with VSync is the sane operating point; the bot's perception loop should target the frame rate the game is actually producing (measured, not assumed), and should not rely on a fixed 60 Hz.

### a.3 Input model
- **[EST/VF]** **Click-to-move with client-side pathfinding.** Default bindings (from the real `Config.ini`, virtual-key codes, https://www.pathofexile.com/forum/view-thread/3191695):
  - **Left mouse button (LMB) = Move** (attack+move if a skill is on LMB). **Right mouse button (RMB) = Attack** (attack+move; walks into range).
  - **Shift (`attack_in_place=16` = VK_SHIFT) = "attack in place"** (use the skill without moving into range). GGG-confirmed default behavior: https://www.pathofexile.com/forum/view-thread/175772 (Mark_GGG: "That is the correct and intended behaviour... hold shift to perform an attack without moving into range").
  - **Skills 1–6 → number keys 1–6** (`use_bound_skill1=1 … use_bound_skill6=6`).
  - **Flasks 1–5 → Q, W, E, R, T** (`use_flask_in_slot1=49/50/51/52/53` = Q/W/E/R/T).
  - Other defaults: `zoom_in=33`/`zoom_out=34` (+/−), `weapon_swap=88` (X), `detonate_mines=68` (D), `highlight=18` (Ctrl, highlight ground), `enable_corpse_targeting=65` (A), `open_map=9` (TAB), `open_inventory_panel=73` (I), `open_character_panel=67` (C), `open_options=79` (O), `open_passive_skills_panel=80` (P), `open_world_panel=85` (U), `open_atlas_screen=71` (G), `chat=13` (Enter), `performance_overlay=112` (F1), `take_screenshot=119`.
    - Cross-reference keybind list: https://www.poelab.com/keyboard-shortcuts/
- **Correction to archived ledger:** The archived note said "a 5th flask on mouse buttons 4/5." The verified **factory default is flask 5 = T (53)**. Mouse side-buttons (4/5) are a **common rebind** for the 5th (and any) flask, not the default. Any flask can be rebound to any key/button via Options → Key Bindings.
  - Rebind evidence (flasks on mouse 4/5 / 1–5 / QWER all appear in practice): https://www.pathofexile.com/forum/view-thread/939670 , https://www.reddit.com/r/pathofexile/comments/8qoure/whats_your_skillflask_hotkey_setup_and_why/
- **[EST]** All bindings are **rebindable** (Options → Key Bindings), and the in-game skill bar can also bind a skill to a mouse button. The bot should **read the character's actual key bindings from the game's config/state** rather than hardcoding, because the player (or the companion build) may have changed them.
  - Config location: `%USERPROFILE%\AppData\Local\...` / `My Games\Path of Exile\Config.ini` (config lives in the per-user game folder). (Folder paths corroborated by https://www.pathofexile.com/forum/view-thread/3740182 and https://www.pathofexile.com/forum/view-thread/2654552.)
- **[EE]** For the companion: the cleanest input contract is LMB=move, RMB=primary attack, Shift+RMB=attack-in-place, number keys 1–6=skills, Q/W/E/R/T=flasks. The bot should confirm against the live config before acting.

### a.4 Does the client expose structured/external state?
- **[EST]** There is **no official in-game state API.** GGG's documented APIs are web/OAuth (account, stash, item filters, leagues, currency exchange) — none expose *live in-game* state (positions, HP, monsters). See (b) and (c) and the API section below.
- **[EST]** The maintained community mechanism for structured state is **reading the game process memory** — **ExileApi / PoeHelper** (exApiTools). It reads the client's memory and exposes entity lists, per-entity HP/mana/ES, flask charges, rarity, death state, positions, etc., on a transparent overlay. It is the de-facto "in-game API."
  - Source: https://github.com/exApiTools/ExileApi-Compiled (read-me: "reads the memory of the Path of Exile client application and displays it on transparent overlay"; "PoE should be running in **Windowed or Windowed Fullscreen** mode (pure Fullscreen does not let the overlay draw)").
  - Corroborating usage (entity list, monster HP, rarity, death state): https://github.com/biagen/poe-kill-tracker
- **[EE]** **Implication for the perception fork (pure CV vs memory vs hybrid):** A maintained, proven memory-based path exists and is far more reliable than pure CV for *read* operations. But it is in the ToS "interacts with the game" category (see (c)). The pragmatic maintained architecture is **hybrid**: memory (ExileApi) for high-reliability state, CV for anything memory doesn't cleanly expose or as a redundancy/fallback. This materially argues *against* the archived "pure screen-as-API CV + offline simulator" plan and *against* treating a simulator as mandatory (see §5).

---

## (b) Core gameplay systems the bot must READ

### b.1 HP / Energy Shield / Mana
- **[EST]** Three resource pools: **Life (HP)**, **Energy Shield (ES)**, **Mana**. Life reaching **0 = death** (ES and mana do not prevent death once life is 0).
  - Source: https://www.poewiki.net/wiki/Experience#Death ("Death occurs when the player's Life reaches 0").
- **[EST]** **On-screen display:** the **Life orb (with Energy Shield shown as a layer above it)** is at the **bottom-left** of the screen; the **Mana orb** and the **skill bar** are at the **bottom-right**.
  - Source (mana orb bottom-right): https://poedb.tw/Skill_bar ("The skill bar... appears in the bottom right of the interface, next to the mana orb").
  - Life/ES bottom-left is standard PoE1 UI (widely documented; treat exact pixel layout as a CV calibration target — **[EE]**).
- **[EE]** ES behavior that a bot must respect: ES absorbs damage first, then **recharges after a delay** (the "ES recharge delay"), and recharge can be interrupted by further hits; life regenerates via innate regen, leech, flasks, etc. (Recovery model: https://zausgg.com/en/path-of-exile-resistances-armour-evasion-defenses/).
- **[EE]** Reading these reliably: CV on the orbs is brittle (fill fractions, layered ES, low-HP color states); **memory (ExileApi) exposes exact life/ES/mana values** and is the robust path. If CV is used, calibrate to the actual orb geometry for the target resolution/UI scale.

### b.2 The 5-slot flask belt
- **[EST]** Every character has **5 flask slots** (the belt). Flasks are **rechargeable potions**: using one **consumes charges** and recovers life/mana or grants a **temporary effect**.
  - Source: https://www.poewiki.net/wiki/Flask ("Every character has space for five flasks").
- **[EST]** Flasks can be **normal, magic, or unique** (no rare flasks). **Auto-full-charge on entering a town or hideout**; a flask equipped while already in a hostile area starts at **0 charges**.
  - Source: https://www.poewiki.net/wiki/Flask.
- **[EST]** **Effect display:**
  - **Recovery flasks** (life/mana): no dedicated icon. **Utility flasks** show an **icon with a gold border** in the top-left effects row while active.
  - **Flask effects behave like buffs but are NOT classified as buffs** (so "buff" filters won't catch them).
  - Source: https://www.poewiki.net/wiki/Flask (earlier extract: "Life and mana recovery flask effects have no icon, but other flask effects can be identified by icons with a gold border"; "Flask effects behave similarly to buffs, but are not classified as buffs").
- **[EST]** **Charge display (important read constraint):** the belt flask icons show **fullness as a segmented fill representing the number of remaining USES** (not raw charges). E.g. a 60-charge flask that uses 30 shows 2 "uses" = 50% fill. **Partial charges are tracked internally to 2 decimals but NOT displayed as a number on screen in mouse+keyboard** (only the gamepad UI shows an exact count).
  - Source: https://www.pathofexile.com/forum/view-thread/36700 ("the way it currently displays the fullness... is based on the number of uses it has filled versus the number of max uses"); https://www.pathofexile.com/forum/view-thread/3640192 ("in M+K, nothing [no exact charge count]"; "When you switch to Gamepad it's there"); https://www.poewiki.net/wiki/Flask ("Partial charges are tracked with at least two decimals, though not displayed for the player").
  - **Implication:** CV can only estimate flask charges from the segmented fill (coarse). **ExileApi exposes exact charges** — the robust read.
- **[ASM→HYP]** Archived "flask effect durations ~4–8.5s": verified anchor is **Jade Flask (utility) = 6.00 s** (https://www.poewiki.net/wiki/Flask). Base utility durations are ~5–7 s and recovery flasks recover over their duration; all are mod-scalable ("Flask Effect Duration"). Treat the 4–8.5 s window as a reasonable **estimate**, not a fixed constant.

### b.3 Skill-gem cooldowns and mana cost
- **[EST]** **Skill bar (bottom-right)** holds up to a set number of assigned skills (defaults bind 1–6). Each skill icon shows: a **keybind label**, and **cooldown/mana state**.
  - Source: https://poedb.tw/Skill_bar.
- **[EST]** **Cooldown display:** skills with a cooldown (or Vaal skills / one-shot skills) show a **radial sweep (dimming overlay) on the icon** while cooling down. Skills gated by attack/cast speed (not a fixed cooldown) don't have a radial cooldown.
  - Source: https://poedb.tw/Skill_bar (tooltips show "Cooldown"; "If a skill has a cooldown or is a Vaal skill... the DPS section will be replaced with 'Avg. Damage'").
- **[EST]** **Mana display:** each skill has a **Mana Cost** (or **Mana Reserved** for auras/channeled) shown on the skill icon and in the hover **tooltip** (Name / DPS or Avg. Damage / **Mana Cost or Mana Reserved** / Attack/Cast Time). Support gems applied to a skill show as letters in the icon corner; the **effective** (post-support) cost/time are visible via the skill's expanded stats panel / tooltip.
  - Source: https://poedb.tw/Skill_bar ; https://www.pathofexile.com/forum/view-thread/3610218 ("damage... can be seen by expanding the stats panel... cost, cooldown & use time can be seen by hovering the icon in the skills bar"); https://www.reddit.com/r/pathofexile/comments/16n4ji6/ (effective reduced cost shows on the skill-bar tooltip, not the gem).
- **[EE]** Reliable read of exact mana cost / cooldown remaining / reserved mana = **memory (ExileApi)**. CV on the skill bar gives the cooldown sweep + the cost glyph but not precise remaining-time.

### b.4 Buff / debuff display
- **[EST]** **Buffs on the player show as icons with a GREEN border in the TOP-LEFT of the screen.** If an effect has no icon there, it is not a buff attached to you.
  - Source: https://www.poewiki.net/wiki/Buff ; https://poedb.tw/us/Buff ; https://poedb.tw/sp/Effect ("Buffs have a green border and are shown in one row at the upper left corner").
- **[EST]** **Flask effects** appear in that same top-left effects row with a **gold border** (see b.2). Minion/totem icons precede temporary effects and are separated by a bar.
  - Source: https://poedb.tw/sp/Effect.
- **[EST]** **Your own ailments/debuffs** (ignite, chill, shock, bleed, poison, stun, etc.) are shown as effect icons; **enemies' non-damaging ailments (except freeze) display an icon + effect under that enemy's life bar.**
  - Source: https://www.poewiki.net/wiki/Buff ("Non-damaging ailments in particular (other than freeze) display their icon and effect under an affected enemy's life bar").
- **[EST]** These panels are **toggleable** in Options → Interface: `show_aura_icons`, `show_flask_buffs` (both present in the real config; a sample config had them off). **The bot should ensure these are ON** (or read memory instead) so buff/debuff state is legible.
  - Source: config dump https://www.pathofexile.com/forum/view-thread/3191695 ; https://www.pathofexile.com/forum/view-thread/3639020 ("settings → Interface → Gameplay → show aura icons").

### b.5 Mob tiers (rarity) and on-screen indication
- **[EST]** PoE1 monster rarity tiers (item-rarity colors): **Normal (white)**, **Magic (blue)**, **Rare (yellow)**, **Unique (orange/red).**
  - Source: https://www.pathofexile.com/forum/view-thread/509032 ("White = Normal, Blue = Magic, Yellow = Rare, Orange = Unique"); https://www.pathofexile.com/forum/view-thread/3698654 ("Rare = Yellow mobs. Unique = bosses.").
- **Terminology correction:** The task's "(Normal/Fortune/Champion/Unique)" is D2/D3 vocabulary. In **PoE1 the middle tier is "Magic" (blue)**, not "Fortune/Champion." Use Normal/Magic/Rare/Unique in the spec.
- **[EST]** **How each is indicated on screen:**
  - **Name color** when targeted/hovered: white (Normal), blue (Magic), **yellow (Rare)**, **orange (Unique)**.
    - Source: https://www.reddit.com/r/pathofexile/comments/1hdxccb/ ("If the name appears in yellow, it indicates that the enemy is rare"); https://www.pathofexile.com/forum/view-thread/509032.
  - **Rare monsters carry a subtle golden/yellow "rare" aura/glow** (a persistent visual effect) — distinct from a plain white mob. Magic monsters carry a subtle **blue** hue.
    - Source: https://www.reddit.com/r/pathofexile/comments/1hb25wf/ ("rare and magic creatures are marked with a subtle yellow or blue hue"); https://www.reddit.com/r/pathofexile/comments/1hdxccb/ ("All rare creatures display noticeable effects"); https://www.pathofexile.com/forum/view-thread/3594437 (PoE1 "highlighted with Blue or Yellow").
  - **Modifier structure:** Magic = **1 affix** (appended to name); Rare = **3 affixes** (one may be an aura) + a **randomly generated name**; Unique = fixed identity (often a boss/notable).
    - Source: https://pathofexile.fandom.com/wiki/Monster_modifiers ("Magic monsters have one affix; rare monsters have three affixes, one of which may be an aura... rare monsters are given a randomly generated name").
  - **Minimap icons:** Rare = **yellow** marker; Unique = **orange/red** marker.
    - Source: https://poedb.tw/us/Bestiary_league ("Rare beasts... show up on the minimap with a yellow icon"; uniques "marked with a red icon on the minimap"). (PoE2 confirms the yellow-diamond/rare convention at https://poe2path.com/guides/poe2-practical-guide-minimap-delirium-artificer/.)
  - **Enemy HP bars** appear over monsters in view (compact "always-on" mini-bars are an option: `show_enemy_mini_life_bars`).
    - Source: config dump https://www.pathofexile.com/forum/view-thread/3191695 ; https://poedb.tw/us/Bestiary_league ("Always Show Enemy HP" is a bot toggle, implying bars are the norm).
- **[EE]** For the bot: **rarity is best read from memory (ExileApi exposes entity rarity directly)**; CV can use the name color + yellow aura + minimap icon, but the yellow aura is subtle and lighting-dependent — treat CV-based rarity as secondary/confirmation, not primary.

### b.6 Death behavior (softcore + hardcore + cut-throat)
- **[EST]** **Death occurs at Life = 0.** Loss of experience is incurred **immediately**, as a percentage of the XP to the next level, **based on the area/area-level**, and can never push you below 0% XP or cost a level:
  - **0%**: Acts 1–5 and normal Labyrinth.
  - **5%**: Acts 6–10 and cruel/merciless Labyrinth.
  - **10%**: any area reached from the **map device** (maps/endgame) and the Eternal Labyrinth.
  - Exceptions: **no XP penalty in PvP**; dedicated **boss-only areas** (Maven, Searing Exarch, Eater of Worlds, Shaper's Realm, Elder, Sirus/"Eye of the Storm", the Incarnations, Black Star, Infinite Hunger, King in the Mists, Oshabi, Valerius, Sasan, Black Knight, Tul/Esh, Saresh, Zorath, Maven's Crucible) grant **no XP gain/loss**.
  - Source: https://www.poewiki.net/wiki/Experience#Death ; GGG 3.0.0 patch note (quoted on that page: "5% ... Acts 6 through 10...; 10% ... areas reached through the Map device").
- **[EST]** **Exact death→town / respawn behavior (softcore):** on death you choose to **resurrect** — the standard options are **last visited town**, **last activated checkpoint/waypoint**, or **the start of the current area** (if none). **The area you died in resets** (monsters respawn; **ground items are destroyed** except certain guaranteed boss drops). **Your inventory is kept — softcore items are never lost on death.**
  - Source (respawn in act town, no item drop in default league): https://www.pathofexile.com/forum/view-thread/169 (GGG, "when a player dies, they can respawn (with no penalty) in that act's town"); https://www.pathofexile.com/forum/view-thread/3873556 ("Resurrect in Town" button → "teleported to the Act 8 town"); https://poefriend.com/guides/poe-leveling-guide-acts-6-10 ("Items are never lost on death in softcore"). (The town/checkpoint/area-start trio is also documented for the shared client at https://www.poe2wiki.net/wiki/Character_death — used as corroborating context only.)
- **[EST]** **Hardcore:** a dead Hardcore character **and its inventory are transferred permanently** to the corresponding softcore league — **Standard** for permanent Hardcore, or the **SC version of that challenge league** for Hardcore challenge leagues (e.g. "Hardcore Keepers" → "Keepers"). GGG: "We can not restore dead hardcore characters or lost items for any reason."
  - Source: https://www.pathofexile.com/forum/view-thread/3873556 ; https://www.pathofexile.com/forum/view-thread/3368426.
- **[EST]** **Cut-throat** (a special challenge-league mode): on death, **items are dropped from your inventory** (lootable by others).
  - Source: https://gaming.stackexchange.com/questions/102661/whats-the-price-for-dying.
- **[EE]** Companion design: a softcore companion that dies will reset its current area and cost XP (10% in maps). The bot should treat death as a recoverable state (resurrect at town/waypoint) and, per (c), prefer to **avoid death in any authorized content**; in a cut-throat test league, death drops items — avoid it.

### b.7 Disconnect / return behavior and item retention
- **[EST]** **No local "save" — all state is server-side and saved as it happens.** On quit/disconnect, **you reappear in the last visited town** on next login (softcore).
  - Source: https://www.reddit.com/r/pathofexile/comments/m5i84l/ ("you will appear in the last visited town... changes to your inventory, character, etc. are saved on the server as soon as they happen"; "there's no save-game mechanism").
- **[EST]** **Open portals / map instances persist server-side for a limited grace period** (community reports **~8–15 minutes**) before the instance is deleted.
  - Source: https://www.reddit.com/r/pathofexile/comments/m5i84l/ ("your instance should stay active for 8–15 mins").
- **[EST]** **On a mid-fight disconnect, the server keeps your character's state** (positions, HP, the enemy's state) at the moment it detected the drop; if you **reconnect within the grace window, you resume where you were**. If you don't reconnect, the server eventually logs you out and you respawn in town on next login.
  - Source: https://www.pathofexile.com/forum/view-thread/3368426 (GGG Support: server "takes some time to deduce you're no longer connected and should log you out"); https://www.reddit.com/r/pathofexile/comments/1v6g0ye/ ("your character and the map remain in the exact state they were in... typically within ~250 ms").
- **[EST]** **Hardcore + disconnect risk:** if a Hardcore character's death is registered during/after a disconnect, the character is lost (transferred). GGG will not restore it.
  - Source: https://www.pathofexile.com/forum/view-thread/3368426.
- **[EE]** Companion design: the bot must handle "I came back to town" as a normal post-death/post-disconnect state, re-acquire the current area/minimap, and re-plan. It should not assume the previous area is still valid after an extended disconnect.

### b.8 Area structure (rooms, connectors, exit portals)
- **[EST]** **GGG's level-generation model (Rhys Abraham, ExileCon; covers "both Path of Exile and PoE2"):** zones are built from **tile keys** (abstract tile shapes with corner/edge connection states). A **"room" is a blueprint of tile keys with potential door-exits/connection points at its corners.** Rooms are **connected via doorframes at matching edges** (the generator overlaps rooms by ~one tile-key width at boundaries to keep geometry continuous). **Key points of interest — entrances, exits, boss areas, quest triggers — are nodes in a graph; edges are corridors/doors.** The generator **randomizes node placement, runs pathfinding over a weighted grid to link nodes, assembles/overlaps rooms, fills with fallback "filler" tiles, and the server validates traversability, then syncs a layout hash to the client.**
  - Source: https://www.reddit.com/r/pathofexile/comments/1hnckmb/ (notes of GGG ExileCon talk); corroborating https://www.reddit.com/r/PathOfExile2/comments/1hmkqtw/ .
- **[EST]** **Two classes of area with different layout behavior:**
  - **Campaign areas (Acts 1–10 + Epilogue):** **fixed, deterministic layouts** — the same room/connector arrangement every time you enter. A bot could **pre-map these** (they are stable and reproducible).
  - **Endgame map areas (from the map device):** **procedurally generated fresh each instance** — the room/connector count and arrangement **vary per run**. A bot **cannot assume a fixed layout** for maps; it must **discover the layout at runtime** (walk + minimap reveal) or **read the layout from memory**.
    - Source (server-generated, hash-synced, per-instance): GGG ExileCon notes above (https://www.reddit.com/r/pathofexile/comments/1hnckmb/); "each map is a new instance" is standard (https://www.reddit.com/r/pathofexile/comments/88jleu/).
- **Open question "per-area layout counts" — RESOLVED:** There is **no universal fixed number of rooms/connectors per area.** Campaign areas have a **known, fixed** count (stable per area, pre-mappable). Map areas have a **variable, per-instance** count (RNG-generated). The count is also influenced by map tier/density and boss/POI placement.
- **[EST]** **Exit portals:** each area has **exit(s)** (doors/portals) to the next area (campaign) or a boss; maps are exited via the **map portal** (back to the map device / town). Entering/leaving an area spawns a **new instance** (relevant to fog-of-war and to ground-item persistence).
  - Source: GGG ExileCon (exit/boss as graph nodes, https://www.reddit.com/r/pathofexile/comments/1hnckmb/); instance semantics https://www.reddit.com/r/pathofexile/comments/88jleu/.

### b.9 Minimap and fog-of-war (reveal semantics)
- **[EST]** The **in-area minimap is revealed by proximity** — you open the fog by walking around (affected by **light radius**). The revealed portion **persists only while you are in that instance.**
  - Source: https://www.pathofexile.com/forum/view-thread/3496590 ("It's called the Fog of War — you need to walk around the map/area to open it up. Once you've opened the map up, it will show on the overlay"); https://www.reddit.com/r/pathofexile/comments/1l3offo/ (fog "influenced by Light Radius"); https://www.pathofexile.com/forum/view-thread/3719163 ("unlock more permanent visibility... only reset on death").
- **[VF/EST]** **Minimap is persisted to disk per-instance** as an image in **`%USERPROFILE%\Documents\My Games\Path of Exile\Minimap`**. GGG/tech-support note: this "is the minimap cache that is **only valid during a gameplay session**; its content is irrelevant once the area instance is expired yet the game keeps it forever." **Leaving and re-entering the area (new instance) → a fresh, unrevealed minimap** (the old one is stale).
  - Source: https://www.pathofexile.com/forum/view-thread/3825518 (GGG Tech Support); https://www.pathofexile.com/forum/view-thread/2654552 (minimaps stored in Documents\My Games\Path of Exile\Minimap); https://www.reddit.com/r/pathofexile/comments/l1tcp4/ (folder of many small files = per-instance minimaps).
- **[EST]** **Minimap UI:** a **corner minimap** (top-right, `show_corner_map`, `auto_recenter_map`, `minimap_walkability_alpha`) is shown in-play; **TAB** opens the full overlay (scroll with arrow keys, zoom with +/−, `minimap_zoom`). Enemy/rare/unique markers appear on it (rare=yellow, unique=orange).
  - Source: config dump https://www.pathofexile.com/forum/view-thread/3191695 ; https://www.pathofexile.com/forum/view-thread/3496590.
- **[EST]** **Distinct from the Atlas/world map:** the **Atlas world map (U) is separate and persists explored regions across the account** — that is the only "permanent" map; the per-area minimap fog does not.
  - Source: config `open_world_panel=85` (U) https://www.pathofexile.com/forum/view-thread/3191695 ; general PoE1 behavior.
- **Open question "minimap fog-of-war reveal semantics" — RESOLVED:** fog is **proximity/light-radius-based, per-instance, written to a per-instance PNG in `My Games\Path of Exile\Minimap`, and resets on a new instance.** It is NOT a persistent account-level reveal (that's the separate Atlas map). **A bot can (a) read the on-screen minimap via CV, (b) read the per-instance minimap image from disk (read-only), or (c) read the world/room graph from memory** — the disk-read is a legitimate, low-intrusion option since it's a local cache file, but it only reflects the *revealed* portion of the *current* instance.

---

## (c) Anti-cheat / Terms of Service / "authorized gameplay"

This section is the **most load-bearing for the project's legitimacy.**

- **[EST]** **GGG Terms of Use, clause 7 (Restrictions):** "Under no circumstances, **without the prior written approval of Grinding Gear Games**, may you:" — including:
  - **(7.2)** "Modify or adapt (**including through third parties and third-party tools**) the game client or its data, other than in the normal course of PoE gameplay."
  - **(7.3)** "Utilise any **automated software or 'bots'** in relation to your access or use of the Website, Materials or Services."
  - **(7.5)** "Connect to the Servers through any software other than the **authorised game client** software."
  - (Also 7.4: don't knowingly overload/crash servers.)
  - Source: https://www.pathofexile.com/legal/terms-of-use-and-privacy-policy
- **[EST]** **GGG Developer Docs — API Policies / Third-Party Requirements:**
  - "Our general policy is to **only allow the creation of applications that run completely separate from the game**."
  - "Automation of key-strokes (or other inputs) that affect the game in any way **must** follow our macro rules: **Macros must be invoked manually by the user** (automated invocations such as but not limited to: **timers, reacting to file changes, or from reading the screen are not allowed**). Each macro invocation must have **one set function** (it cannot cycle between actions). The resulting function must only perform **one action** that interacts with the game."
  - "**Executable apps that interact with the game or game files** — This behaviour is **strictly against our Terms of Use (sections 7b, 7c, 7i)**."
  - Source: https://www.pathofexile.com/developer/docs
  - **Note on clause numbering:** the Developer Docs cite a **letter** scheme (7b/7c/7i) while the public legal page shows a **numbered** sub-list (7.1–7.5+); the full clause 7 has more sub-items than the abbreviated list on the public page. Treat the *substance* (no client modification, no bots, no unofficial-client connections) as authoritative and verify exact clause labels against the current full ToS before citing them in a spec.
- **[EST]** **What GGG says in practice about automation = botting:**
  - "Moving the cursor and clicking counts as botting — GGG's response on exactly that pattern was that it 'would definitely constitute botting'." (https://www.exiledbench.com/blog/is-input-automation-safe)
  - Accounts are banned for third-party software; repeated key/mouse automation (e.g. a "12345" flask macro on a timer) is cited as a violation. (https://www.pathofexile.com/forum/view-thread/4007460)
- **[EST]** **Detection posture:** PoE1 does **not** use a publicly documented kernel anti-cheat SDK (no VAC/EAC-style driver). Enforcement is **ToS-based + server-side behavior analysis + manual review/bans.** Because GGG already treats "cursor move + click" automation as botting and bans accounts, the effective posture is **strict and manual-review-leaning** rather than signature-based.
  - Source: ToS + developer docs above; ban thread https://www.pathofexile.com/forum/view-thread/4007460. (The specific absence of a named anti-cheat SDK is a **[EE]** inference from the lack of any public documentation of one.)
- **[EST]** **Why "authorized testing" matters for AstraBot (the key conclusion):**
  1. **Every form of automation is prohibited "without the prior written approval of GGG."** A screen-reading, keystroke-sending companion is, on the letter of the macro rules, **outside the permitted macro category** ("from reading the screen are not allowed").
  2. **Memory-reading (ExileApi) falls in "apps that interact with the game,"** which the Developer Docs call **strictly against the ToS (7b/7c/7i)** for public play.
  3. Therefore, for AstraBot to be legitimate it **needs GGG's prior written authorization** for the specific automation it performs, and it should run in **authorized/testing environments** (e.g., GGG-sanctioned testing, a dedicated throwaway test account, or an isolated test league) rather than on a player's live competitive account.
  4. The project's framing ("cooperating with a human in **authorized gameplay and testing environments**") is consistent with this: **authorization is a precondition, not an afterthought.** Without it, both the player's account and any users' accounts are at termination risk (the Developer Docs explicitly warn "account termination for you *as well as* your users").

---

## Open questions — RESOLVED

1. **Current trade/leagues API endpoints** — resolved & **verified live (2026-12-03)**:
   - **Leagues (official, OAuth):** `GET https://api.pathofexile.com/league` (scope `service:leagues`; query `realm=pc|xbox|sony|poe2`, `type=main|event|season|...`). Live check: **401 Unauthorized** without a token (endpoint exists, requires OAuth). (https://www.pathofexile.com/developer/docs/reference)
   - **Official public economy (no auth):** `GET https://web.poecdn.com/api/currency-exchange[/<realm>][/<id>]` (aggregate currency-exchange trade history, hourly digests). Live check: **200 OK**, returned `markets[]` with market pairs, `volume_traded`, ratios. (https://www.pathofexile.com/developer/docs/reference)
   - **Third-party economy (poe.ninja, no auth):** `GET https://poe.ninja/poe1/api/economy/leagues` → **200 OK**, current league **"Covens"**; `GET https://poe.ninja/poe1/api/economy/exchange/current/overview?league={id}&type={type}`. (https://poe.ninja/docs/api) Legacy `https://poe.ninja/api/data/currencyoverview|itemoverview?league=&type=` still referenced but the `/poe1/api/economy/` surface is the current one (https://github.com/Davenads/PoE-Data/blob/master/docs/api/poeninja-api-2025.md).
   - **There is no officially documented public "trade search" REST API** — poe.trade is the web trading site; **poe.ninja** is the de-facto public price/economy API. Other official endpoints: Profile `GET /profile`, Item Filters `GET /item-filter`, Public Stash API (OAuth). (https://www.pathofexile.com/developer/docs/reference)
2. **Exact death→town behavior** — resolved: Life=0 → XP penalty by area (0/5/10%, never below 0%/no level loss, none in PvP or boss-only areas); **resurrect at last town / last checkpoint / area start**; **area resets, ground items destroyed (except guaranteed boss drops), inventory retained (softcore)**; Hardcore → char+inventory transfer to corresponding SC league (irreversible); Cut-throat → inventory dropped on death. (Sources in b.6.)
3. **Per-area layout counts** — resolved: **no universal fixed count.** Campaign areas = **fixed, deterministic, pre-mappable**; map areas = **procedurally generated per instance, variable count** (RNG, tier/density/boss-driven). (Sources in b.8.)
4. **Minimap fog-of-war reveal semantics** — resolved: **proximity/light-radius reveal, per-instance, written to a per-instance image in `My Games\Path of Exile\Minimap`, resets on a new instance**; separate **Atlas world map persists across the account**. (Sources in b.9.)

---

## Corrections to the archived ledger (Rev 1 / Rev 2)

| Archived claim | Finding | Status |
|---|---|---|
| "isometric 2.5D" | PoE1 is **fixed-angle perspective (not orthographic isometric)**; model screen→world as perspective + zoom | **Corrected** |
| "skill slots 1-6, flasks Q W E R, 5th on mouse 4/5" | Defaults verified: **skills 1-6 → 1-6; flasks 1-4 → Q/W/E/R; flask 5 → T (53)**. Mouse 4/5 is a **rebind**, not the default | **Refined** |
| "flask durations ~4-8.5s" | Anchored at **Jade Flask 6.00s** (utility); ~5-7s typical, mod-scalable | **Refined** (est.) |
| "click-to-move, client-side pathfinding" | Confirmed; LMB=move, RMB=attack, **Shift=attack-in-place** | **Confirmed** |
| "5 flask belt slots" | Confirmed (5 slots; auto-charge in town; 0 when equipped in field) | **Confirmed** |
| "lighting Low/Medium/High" | Not re-verified this pass; likely still present in Graphics — **flag to re-verify** | **Unresolved (re-verify)** |
| Perception = "pure screen-as-API CV"; simulator mandatory | A **maintained memory path (ExileApi)** exists and is reliable; **hybrid memory+CV** is the pragmatic path; a simulator is **optional**, not mandatory (see §5) | **Challenged** |
| Mob tiers "Normal/Fortune/Champion/Unique" | PoE1 tiers are **Normal (white) / Magic (blue) / Rare (yellow) / Unique (orange)** | **Corrected** |

---

## Findings index (for machine validation)

**Client**
1. **[EST]** PoE1 uses fixed-angle **perspective** (not orthographic isometric) top-down projection; zoomable; no free orbit. https://www.pathofexile.com/forum/view-thread/3031711
2. **[VF]** Default keybinds from a real `Config.ini`: LMB=move, RMB=attack, **Shift=attack-in-place**, skills 1-6, flasks Q/W/E/R/T, TAB=map, I=inventory, C=stats, P=passives, U=world, G=atlas, X=swap, D=detonate, A=corpse-target, +/−=zoom. https://www.pathofexile.com/forum/view-thread/3191695
3. **[EST]** Display modes Windowed / Borderless / Fullscreen; renderers DX9/DX11/DX12/Vulkan; resolution user-set (1080p common default, 4K ok, render-scale %). https://www.pcgamingwiki.com/wiki/Path_of_Exile ; https://www.pathofexile.com/forum/view-thread/3740182
4. **[EST]** No hard FPS cap by default (VSync or uncapped); optional foreground/background FPS caps off by default. https://www.pcgamingwiki.com/wiki/Path_of_Exile
5. **[EST]** No official in-game state API; **ExileApi reads process memory** (entity list, HP/mana/ES, charges, rarity, death), requires windowed/borderless. https://github.com/exApiTools/ExileApi-Compiled

**Read systems**
6. **[EST]** Life=0 → death; Life orb (+ES layer) bottom-left, Mana orb + skill bar bottom-right. https://www.poewiki.net/wiki/Experience#Death ; https://poedb.tw/Skill_bar
7. **[EST]** 5 flasks; recovery vs utility; utility = gold-border icon in top-left; flask effects ≠ buffs; belt fill = segmented "uses" (no exact charge number in M+K). https://www.poewiki.net/wiki/Flask ; https://www.pathofexile.com/forum/view-thread/36700
8. **[EST]** Skill bar: radial cooldown sweep + mana cost (or reserved) + hover tooltip (DPS/Avg, Mana, Attack/Cast Time). https://poedb.tw/Skill_bar
9. **[EST]** Buffs = green-border icons top-left; your/enemy ailments shown as effect icons (enemies' under their life bar). https://www.poewiki.net/wiki/Buff ; https://poedb.tw/us/Buff
10. **[EST]** Mob tiers Normal(white)/Magic(blue)/Rare(yellow)/Unique(orange); rare = yellow name + subtle golden aura + yellow minimap icon; unique = orange + orange minimap icon. https://www.pathofexile.com/forum/view-thread/509032 ; https://pathofexile.fandom.com/wiki/Monster_modifiers
11. **[EST]** Death: XP 0/5/10% by area; resurrect at town/checkpoint/area-start; area resets, ground items destroyed, inventory kept (softcore); HC → SC transfer; Cut-throat drops items. https://www.poewiki.net/wiki/Experience#Death ; https://www.pathofexile.com/forum/view-thread/169 ; https://www.pathofexile.com/forum/view-thread/3873556
12. **[EST]** Disconnect: server-side state; reopen in last town; map/portal instances persist ~8-15 min; reconnect-in-time resumes in place; HC death on disconnect is lost. https://www.pathofexile.com/forum/view-thread/3368426 ; https://www.reddit.com/r/pathofexile/comments/m5i84l/
13. **[EST]** Areas: tile-key rooms connected by doorframes; POI/exit/boss = graph nodes; server validates + hash-syncs. Campaign = fixed layout; maps = per-instance RNG. https://www.reddit.com/r/pathofexile/comments/1hnckmb/
14. **[VF/EST]** Minimap per-instance image in `My Games\Path of Exile\Minimap`; fog revealed by proximity/light radius, resets on new instance; Atlas map separate & persistent. https://www.pathofexile.com/forum/view-thread/3825518 ; https://www.pathofexile.com/forum/view-thread/3496590

**ToS / authorized**
15. **[EST]** ToS clause 7: no client modification via third parties (7.2), no automated software/bots (7.3), no unofficial-client connections (7.5) — all "without prior written approval of GGG." https://www.pathofexile.com/legal/terms-of-use-and-privacy-policy
16. **[EST]** Developer Docs: only fully-separate apps allowed; macros must be manual/one-action ("reading the screen" not allowed); apps that "interact with the game or game files" = strictly against ToS (7b/7c/7i). https://www.pathofexile.com/developer/docs
17. **[EST]** GGG treats cursor-move + click automation as botting and bans accounts. https://www.exiledbench.com/blog/is-input-automation-safe ; https://www.pathofexile.com/forum/view-thread/4007460
18. **[EE]** No publicly documented kernel anti-cheat SDK; enforcement = ToS + server-side heuristics + manual bans.

**Version / environment**
19. **[EST]** Current PoE1 = **3.30.0e**, league **"Covens of Umbra"** (2026-11-30). https://www.pathofexile.com/forum/view-thread/4013680 ; https://exilesfoundry.com/blog/poe-patch-notes/
20. **[ASM]** Deployment hardware = Windows 11, RTX 4080 Laptop (12 GB), 64 GB RAM (project brief; treat as stated assumption, not a verified requirement).
21. **[EE]** Recommended operating point: 1080p/1440p borderless window, 60-144 FPS, VSync; measure actual frame rate rather than assume.

---

## Sources (all consulted 2026-12-03)
- Official GGG: pathofexile.com — ToS (legal/terms-of-use-and-privacy-policy), Developer Docs (developer/docs, developer/docs/reference), patch notes forum (forum/view-thread/4013680), Death Penalties (forum/view-thread/169), camera/projection (forum/view-thread/3031711), input (forum/view-thread/175772), config dumps (forum/view-thread/3191695, forum/view-thread/3294386, forum/view-thread/3536780, forum/view-thread/3596959), fog-of-war (forum/view-thread/3496590, 3719163, 3740182), minimap cache (forum/view-thread/3825518, 2654552), flasks (forum/view-thread/36700, 3640192, 3610218), rarity (forum/view-thread/509032, 3698654, 3594437), disconnect (forum/view-thread/3368426, 4007460), hardcore (forum/view-thread/3873556), keybinds (forum/view-thread/939670, 3016989).
- Community wikis/DB: poewiki.net (Experience#Death, Flask, Belt, Buff, Debuff), pathofexile.fandom.com (Monster_modifiers), poedb.tw (Skill_bar, Buff, Flasks, Bestiary_league), poe2wiki.net (Character_death — PoE2 context only), poelab.com (keyboard-shortcuts), pcgamingwiki.com (Path_of_Exile).
- Community/other: Reddit PoE (m5i84l, 1hb25wf, 1hdxccb, 88jleu, l1tcp4, 8qoure, 1l3offo, 1hnckmb, 16n4ji6), ExileApi (github.com/exApiTools/ExileApi-Compiled), poe-kill-tracker (github.com/biagen/poe-kill-tracker), poe.ninja (poe.ninja/docs/api), poe.ninja API 2025 notes (github.com/Davenads/PoE-Data), poe-ninja-api (github.com/POE-Resources/poe_tools), patch aggregators (poepatchnotes.com, exilesfoundry.com, gamers.guide, maxroll.gg), exiledbench.com (input-automation-safe), igamemag.com (covens-of-umbra), poefriend.com (acts 6-10 leveling), gaming.stackexchange.com (death penalty), zaussgg.com (defenses), pcoe2path.com (PoE2 minimap — context), github.com/Sonali-Sharma-tech/exilum (PoE2 projection rubric — context).

**Live-verified 2026-12-03 (direct HTTP):** `poe.ninja/poe1/api/economy/leagues` → 200 (league "Covens"); `web.poecdn.com/api/currency-exchange` → 200 (markets); `api.pathofexile.com/league` → 401 (OAuth required).
