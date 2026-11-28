# Pigeon Airwave Network (CamHack hackathon project)

Shared context for every AI agent (Claude, Gemini, Codex, ...) and human on the team.
Keep this file up to date when a decision changes. `CLAUDE.md` and `GEMINI.md` just import it.

## Rules for agents

- **Never overwrite or rewrite another person's UI work wholesale.** Make targeted edits to
  `game/ui.py`; if a change would restyle or restructure it, ask first.
- Game rules live in the backend (`simulation.py` and friends); the UI only displays and calls it.
- Do not commit `.venv/`. Dependencies go in `requirements.txt`.

## Running

```
uv venv && uv pip install -r requirements.txt   # first time
.venv/bin/python main.py                         # Esc quits
```

We use **pygame-ce** (community edition), imported as `import pygame`. Never install plain
`pygame` alongside it.

## Theme

- A tsunami has wrecked the internet; we're keeping messages moving through the disaster.
- People are the nodes, pigeons are the packets, cats grab birds (packet loss).
- Model: partially synchronous network, crash-recovery nodes, (limited) fair-loss links.

## Game rules (decided)

- **Turn-based, not real time.** Everything is measured in ticks. `Simulation.step()` advances
  the world by exactly one tick. No timer.
- **Edges** are two-way. `capacity` = packets per tick, shared by both directions. A packet sent
  on tick t arrives on tick t+1. Each traversal has a `fail_chance` of being lost.
- **People (nodes)** have a `process_rate` in packets per tick (can be decimal, e.g. 0.5).
  A person takes their whole inbox as one batch and passes **nothing** on until the entire batch
  is processed. Packets arriving mid-batch wait for the next batch.
- **Packets** only store their number. Route / ack status is tracked by the simulation.
- The level starts with `num_packets` packets at the source person.
- The player can create **as many routes as they want** and choose how many packets go down each
  (`Simulation.send(route, count)`), at any point in the game.
- When a packet reaches the destination, an **ack** is sent back along the reversed route using
  exactly the same rules as normal packets.
- **Win:** every packet has reached the destination and its ack has come back to the source.
  Fewer ticks is better.
- Lost packets are never announced; the player infers them from missing acks. If no ack returns
  within `ack_timeout` ticks, the packet goes back to the source's unsent pile to be resent.
- People can crash and reboot (`crash_chance` per tick), losing what they hold. Crashed people
  look identical to healthy ones in the UI (D key = debug reveal for development only).

## UI (decided)

- **Fullscreen-only** application. It doesn't need to support windowed/resizable layouts.
- Visual style is the dark "coastal radar / airwave" look in `game/ui.py`.
- Routes: click people from source to destination; reaching the destination **saves** the route
  (own colour on the map, the panel and its pigeons) and starts a fresh one. Each saved route
  has its own pigeon count (+/- or mouse wheel in the panel, x to delete).
  **Send All** (Space) sends every route its count; earlier routes get first pick of unsent pigeons.
- Controls: Enter/Right = step, P = auto-play, Backspace = undo last node,
  right-click = stop drawing, R = restart, D = debug, Esc = quit.

## Code layout

| File | What it is |
| --- | --- |
| `packet.py` | `Packet` - just a number |
| `node.py` | `Node` - a person: process rate, inbox / processing batch / outbox, adjacency list |
| `edge.py` | `Edge` - two-way link: capacity per tick, fail chance, packets in transit |
| `graph.py` | `Graph` - nodes by name + edges |
| `simulation.py` | `Simulation` - all game rules; `send()`, `step()`, `won` |
| `levels.py` | Level definitions (`level_one()`); node positions are in pixels, UI rescales them |
| `game/ui.py` | `NetworkGameUI` - all drawing and input |
| `main.py` | Starts pygame fullscreen and runs the loop |
| `game/models.py`, `game/level.py` | Old prototype models from the first UI version; unused |

## Ideas not yet built

- Packet ordering as a scoring factor (deliver in order vs just deliver all).
- Reboot requests / dice roll for recovering crashed people.
- More levels; possibly an "endless" mode.
