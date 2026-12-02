# Rev 2 Research Ledger (WIP — paused 2026-12-02)

Working state file for the Rev 2 research pass. Findings land here as they verify;
final deliverables are `docs/RESEARCH.md`, revised `docs/SPEC.md`, `docs/CHANGELOG.md`.

## Verified so far (web evidence)

### PoE1 mechanics
- Skills: skill slot 1 = Mouse Button 1; skill slots hotkeys `1`–`6`; flasks on `Q W E R`;
  5th flask on mouse buttons 4/5. (poewiki.net/wiki/Hotkeys, via search extract; page needs a
  browser pass for full text.)
- Belt has **5** flask slots ("characters have room for 5 flasks" — poe2db PoE1 Flask dump).
  Rev 1's "4 flask slots" claim: correct to 5. [F]
- Flask base effect durations 4–8.5 s (poe2db PoE1 Flask dump). Rev 1's "base flask
  cooldown 8 s" is the top of that duration range, not a cooldown constant. [F→H]
- Click-to-move: client-side pathfinding, ~15 tiles between interactions (7–23 range);
  "running" state entered via movement keys; running speed = movement speed.
  (Fandom PoE1 wiki + poe2wiki corroboration.) [F]
- Lighting setting Low/Medium/High exists (Fandom PoE1/Settings). [F]
- Areas can have multiple layouts (poewiki Area page snippet). Rev 1's "~19 layout
  variants" is unverified detail. [H]

### Libraries
- mss (PyPI), PyAutoGUI (PyPI), pathfinding (PyPI), py-trees (PyPI), transitions (PyPI
  0.9.x), pygame-ce (PyPI 2.5.8, community fork, actively released) — all live. [V]
- Ultralytics YOLO11: docs confirm detection/segmentation/pose/cls/obb tasks, export
  modes, COCO benchmarks (yolo11n 39.5 mAP @640). [V]
- ONNX Runtime CUDA EP: docs confirm NVIDIA GPU acceleration; current PyPI
  `onnxruntime-gpu` builds target CUDA 12.8/13.0; interops with PyTorch DLLs via
  `preload_dlls()`. [V]

### Prior art
- ExileApi ecosystem (C# companion tools reading the in-game API): active repos
  incl. `awdq/POE-TradeScript` (2025), PoE-Price-Check, PoE-Forge-Trade-App;
  `ExR` (ExileRacer) overlay framework. [V-existence; capabilities H]
- CV-based bots: `nogilnick/poeai` (TF model, screen capture), `ruslanmv/BOT-MMORPG-AI`,
  `luceCoding/poe-bot` (OpenCV+Tesseract), `seokhohong/PathOfExile` (2013),
  `tachikoma-av/poe_bot` (PoE2). Maintenance status: unchecked. [H]

## Open questions (verify after resume)
1. poewiki Hotkeys/Minimap/Area/Death pages 404 through web_extract — browser pass.
2. Death → town via town portal; disconnect → character select, items retained.
3. Minimap fog-of-war reveal claim.
4. "~19 layout variants per area" number.
5. Live trade API endpoints: `www.pathofexile.com/trade-api/` 404s — find current
   (poe.ninja `apiData/get` 403: needs league/type params).
6. ExileApi / ExileRacer / poeai maintenance & suitability for PoE1 legacy client.
7. 12 GB VRAM headroom for a YOLO11-class detector + Python client loop — bench.

## Next steps after resume
1. Browser pass on the wiki pages above (Hotkeys, Minimap, Death, Area,
   Character Screen/Disconnect).
2. GitHub deep-read: poeai, poe-bot, ExileApi, ExileRacer — code, maintenance,
   reusable pieces.
3. Draft `docs/RESEARCH.md` from this ledger + findings; revise `docs/SPEC.md`;
   write `docs/CHANGELOG.md`; commit all three; push.
