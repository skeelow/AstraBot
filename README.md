# AstraBot

A Path of Exile bot — LLM-controller prototype.

## Goal

Start simple: a bot that levels by itself using specific skills or rotations and heals/buffs itself. Build from there.

## Subsystems (in order they'd have to work)

1. **Perception** — knowing game state. CV (template matching for UI, HP/ES globes, minimap icons). Slow but clean-room.
2. **Navigation** — simple movement toward a target, avoid terrain. No graph building yet.
3. **Combat policy** — target selection, skill rotation, flask management, retreat-on-low-HP.
4. **Task layer** — leveling, stash management, map device loops.
5. **Actuation** — synthetic mouse/keyboard that the game accepts.
6. **Detection avoidance** — humanizing everything. Leave for later.

## MVP scope

- Fixed-layout content
- Basic combat loop
- CV perception
- Simple skill rotation
- Healing/buffs

## Not in MVP

- Random maps
- Full detection layer
- LLM controller (only for slow task-planning layer)

## LLM controller

Not viable for real-time combat — latency and cost per action are too high. Only usable for the slow task-planning layer.

## Detection layer

Unbounded. Not a feature, it's a subscription. Leave for later.
