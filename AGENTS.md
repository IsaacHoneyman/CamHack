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
  on tick t arrives on tick t+1. Each tick an edge has `fail_chance` of being down **for that
  tick only**: everything arriving over it that tick is lost. It works again next tick.
- **People (nodes)** have a `process_rate` in packets per tick (can be decimal, e.g. 0.5).
  A person takes their whole inbox as one batch and passes **nothing** on until the entire batch
  is processed. Packets arriving mid-batch wait for the next batch.
- **Packets** are individual and numbered 1..N. Each has a status in `Simulation.packets`
  (`times_sent`, `last_sent`, `delivered`, `acked`). The `Packet` object itself only stores its
  number; each copy in flight is tracked in `Simulation.trips`.
- The level starts with `num_packets` packets at the source person.
- **Sending:** `Simulation.send(route, packets, ack_route=None)`. `packets` is a list of specific
  numbers, or an int = "next N unacked" (never-sent first, then oldest). Any number of routes,
  at any time.
- **Resending:** any un-acked packet can be sent again whenever the player likes; duplicate copies
  in flight are fine. Acked packets can't be resent. Nothing is resent automatically.
- **Acks** take their own route (`ack_route`, destination -> source), which can differ from the
  data route. Defaults to the data route reversed. Acks follow exactly the same rules as data.
- **Win:** every packet has been acked. Fewer ticks is better.
- Lost packets are never announced; the player infers them from missing acks. `ack_timeout` is
  only a display hint for when an unacked packet counts as overdue.
- **Crashes:** each tick a person (not source/destination) has `crash_chance` of crashing. A
  crashed person loses everything they hold, drops anything that arrives, and **stays down until
  the player reboots them**. `Simulation.reboot(node)` queues an attempt for the **next tick**,
  which only sometimes works. The chance rises with each attempt during the same outage:
  50% / 75% / 90% / 100% (placeholders, `reboot_chances` in `levels.py`). If it fails the person
  stays down and must be rebooted again. Rebooting a healthy person takes them down immediately
  and drops what they hold, so guessing wrong costs you.
  Crashed people look identical to healthy ones in the UI (D key = debug reveal for development).

## UI (decided)

- **Fullscreen-only** application. It doesn't need to support windowed/resizable layouts.
- Visual style is the dark "coastal radar / airwave" look in `game/ui.py`.
- Routes: click people from source to destination; reaching the destination **saves** the route
  (own colour on the map, the panel and its pigeons) and starts a fresh one. Each saved route
  has its own pigeon count (+/- or mouse wheel in the panel, x to delete).
- **Ack paths:** the A button on a route row starts drawing that route's ack path (HQ back to
  You, shown dashed). A filled A = custom ack path; press it again to go back to "reversed".
- **Pigeon chips** in the panel show every packet (new / sent / delivered / acked, red ring =
  overdue). Click chips to pick them; Space then sends the picked ones ("Send Picked").
  With nothing picked, **Send All** (Space) sends every route its count of unacked pigeons,
  never-sent first, then the oldest sends (i.e. it resends).
- **Reboot:** click a person, then the Reboot button in the panel (or hover + B). The person
  shows a REBOOTING tag until the next tick. Whether they were crashed stays hidden.
- **Link failure:** no cats are shown until a link actually fails. Then a cat leaps out of the
  sea onto that link, catches the pigeons lost there ("CHOMP!" + feathers), sits on the link for
  `CAT_STAY_TICKS` (3) ticks, then hops back into the sea. Link failures are visible; intended.
- **Background:** open sea (gradient + drifting swell marks) between two beaches: You's coast on
  the left, HQ's on the right.
- **Route drawing:** clicking a neighbour of the route's last person always extends the route;
  it only branches off an earlier person if the last one isn't adjacent.
- **Crashed people look like they're buffering:** same spinner bubble and pigeon count as a busy
  person (pigeons that fly into them pile onto the count), so the player can't tell crashed from
  slow. The only hint is that a crashed person's progress bar never moves. Rebooting is the gamble.
- Controls: Enter/Right = step, P = auto-play, Backspace = undo last node,
  right-click = cancel drawing, R = restart, D = debug (shows crashed people + failed links),
  Esc = quit.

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
