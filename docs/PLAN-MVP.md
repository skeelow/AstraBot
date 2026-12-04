# AstraBot — Reduced-MVP Implementation Plan

> Plan of record after the **2026-12-04 direction change**. **Supersedes** the
> Phase-3 "full spec + 12 deliverable docs" plan. The companion / R-1 thread is
> **deferred, not deleted** — its docs (`DECISIONS-R1.md`, `P0-EXPERIMENTS.md`,
> `research/iso-01..03`) are the re-entry point for the companion phase.

## 1. Source of the direction
Chris-endorsed engineering directive (relayed verbatim from GPT, 2026-12-04):
build a **functional, standalone, single-client, native-Windows** AstraBot MVP.
Companion play comes **after** the standalone autonomous loop is proven.

Ground rules carried over: working > theory; correctness > speed; simplicity >
sophistication; proven tech; reuse what works; no unapproved scope creep;
inspect → decide → implement → test → correct → commit; never report
unverified work as working.

## 2. Test-bed facts [F] (verified 2026-12-04 on the build rig)
- Rig = this **Windows 11** machine, **RTX 4080 Laptop**, native (no WSL / no X).
- **Python 3.12** (`.python-version`) + a repo-local venv (`.venv/`) with **numpy
  2.5.5, mss 10.2.0, opencv 5.1.0, pytest 9.2.0** — installed + verified working.
  **⚠ ENV ISOLATION (critical on this rig):** Hermes injects its own venv's
  `site-packages` onto `PYTHONPATH` for terminal sessions. That both *shadows* the
  project venv AND makes `pip` think deps are "already satisfied" (so it skips
  installing them). **Create the venv, install deps, and run everything with
  `PYTHONPATH` cleared:**
  `PYTHONPATH= .venv/Scripts/python -m pytest tests/ -q`.
  Rebuild recipe:
  `rm -rf .venv && "<Python312>/python.exe" -m venv .venv && PYTHONPATH= .venv/Scripts/python -m pip install -r requirements.txt`.
  Chose 3.12 (not 3.14): on 3.14 the leak was *masked* (Hermes' cp314 numpy happened
  to be compatible); on 3.12 it *crashes* (cp314 numpy is incompatible) — which is how
  we caught it. 3.12 + isolation is the robust, reproducible base.
- **Real PoE1 client installed & logged in** (GOG):
  `C:\Program Files (x86)\Grinding Gear Games\Path of Exile\PathOfExile_x64.exe`
  (production account data in `Documents\My Games\Path of Exile`).
- **LocalExile NOT installed** → the offline oracle to add for safe actuation.
- **No legacy code to reuse** (`archive/legacy-v1` branch is docs-only) → clean slate.

## 3. The MVP loop (concrete, testable)
A closed, repeatable operational loop; each stage independently replaceable:

```
perceive -> recognize -> decide -> act -> verify -> recover -> (loop)
   |          |            |        |        |          |
 30 Hz CV   classify     behavior SendInput re-capture backoff +
 capture    game state    tree    kb/mouse   & check    log
```

- **Perceive:** grab the client window at ~30 Hz (OpenCV + mss).
- **Recognize:** classify the current state from the frame — MVP states:
  `LOBBY · CHARACTER_SELECT · IN_GAME_MAP · IN_GAME_COMBAT · DEAD · ERROR/LOST_FOCUS`.
- **Decide:** a **behavior tree** (safety-first) maps state → next action. No LLM
  on the hot path (D-CTRL-1).
- **Act:** **SendInput** keyboard/mouse (click-to-move, skill keys), thin ctypes wrapper.
- **Verify:** re-capture and confirm the expected state change (position moved,
  target HP dropped, skill indicator). No change = the action did not register.
- **Recover:** after N failed verifies or `ERROR/LOST_FOCUS` → back off, re-acquire,
  log the failure (error detection + recovery).
- **Audit:** every action + verification appended to a JSONL audit log (D-TOSS-1).

## 4. Acceptance scenario ("done")
In a **controlled dummy / test area**, the bot autonomously:
navigate to target → attack → **verify** the effect → recover from a miss → repeat,
all logged, for a sustained soak. This is the bar for "a complete, repeatable
operational loop."

## 5. Oracle + authorization
- **LocalExile** = primary offline oracle for **actuation** (D-ORACLE-1) — to install.
- **Real client** for **perception** (read-only screenshots — needs no authorization)
  and for client-fidelity checks.
- **Live-account actuation** (driving the logged-in production client) is gated on
  **R-4 GGG authorization** (D-TOSS-1) — the one thing that needs Chris's sign-off
  before it happens.

## 6. Locked decisions (MVP)
- **CV baseline = OpenCV normalized template matching** (`TM_CCOEFF_NORMED`) on fixed
  UI elements — no model/CNN for the MVP (D-PERC-1; simplicity). A learned model is a
  deferred precision upgrade.
- **Actuation = SendInput** via a thin ctypes wrapper (proven, native, no extra deps).
- **3-layer boundary** perception / reasoning / execution, joined by a StateSource
  seam (D-PERC-2) so each layer is replaceable.
- **Decision = behavior tree**, not LLM, on the reactive loop (D-CTRL-1).

## 7. Milestones (small, sequential; each = implement → test → correct → docs → commit+push)
| # | Milestone | Verify |
|---|-----------|--------|
| M0 | Repo reviewed, plan revised, test-bed confirmed, deps proven | ✅ done 2026-12-04 |
| M1 | **Perception:** screen capture + template match + unit tests | ✅ **DONE** `4b4bb33` — 5/5 pass (rig, Python 3.12) |
| M2 | **State recognizer:** classify game state from a frame; test on saved frames | correct state on labeled frames |
| M3 | **Actuation:** SendInput wrapper (move/cast/keys) + safe non-game target test + audit log | input delivered to a dummy target, logged |
| M4 | **Decision layer:** behavior tree (state → action); pure unit tests (no game) | tree picks the expected action per state |
| M5 | **The loop:** wire perceive→…→recover; run on LocalExile/real client in the acceptance scenario | end-to-end loop runs + verifies |
| M6 | **Recovery + soak:** error detection, backoff, 60-min stability | no crash; failures recovered + logged |
| M7 | **R-4 gate + live run:** authorization confirmed, then run on the real client | authorized, logged, stable |

Then: **companion re-entry** — the deferred R-1 / concurrency / input-isolation
thread resumes.

## 8. Deferred (preserved, off the critical path)
Companion play · concurrent clients · independent background input · WSL2/Wine/nested
X (Xephyr) · complex GPU isolation · multi-agent coordination · custom model training ·
premature performance optimization. None of these block the standalone MVP.

## 9. Repo layout (as it grows)
```
astra/
  __init__.py
  perception/   # capture.py, match.py (M1); state.py (M2)
  reasoning/    # state.py, tree.py (M4)
  execution/    # actuate.py (SendInput), audit.py (M3)
  loop.py       # the operational loop (M5)
tests/
  test_perception.py (M1) ...
docs/
  PLAN-MVP.md (this file) · HANDOFF.md · DECISIONS*.md · research/ · review/
```
