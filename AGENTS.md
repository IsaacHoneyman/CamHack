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
  on tick t arrives on tick t+1.
- **Cats (link failure):** at the END of each tick, every cat-free line has `fail_chance` of a cat
  turning up. The cat sits on the line for `cat_stay` ticks (2-3) and, each tick, snatches up to
  `cat_appetite` (1) of the pigeons arriving over it, then leaves. Cats are **visible**, and
  appear before they start hunting, so the player can route around them. A cat never turns up
  where it would leave **no cat-free path** from source to destination, so there is always a way
  through.
- **People (nodes)** have a `process_rate` in packets per tick (can be decimal, e.g. 0.5).
  A person takes their whole inbox as one batch and passes **nothing** on until the entire batch
  is processed. Packets arriving mid-batch wait for the next batch.
- **Packets** are individual and numbered 1..N. Each has a status in `Simulation.packets`
  (`times_sent`, `last_sent`, `delivered`, `acked`). The `Packet` object itself only stores its
  number; each copy in flight is tracked in `Simulation.trips`.
- The level starts with `num_packets` packets at the source person. **The source (You) has no
  processing time:** sent pigeons go straight out on the next tick, and acks count the moment
  they land home. Everyone else batches as above.
- **Sending:** `Simulation.send(route, packets, ack_route=None)`. `packets` is a list of specific
  numbers, or an int = "next N unacked" (never-sent first, then oldest). Any number of routes,
  at any time.
- **Resending:** any un-acked packet can be sent again whenever the player likes; duplicate copies
  in flight are fine. Acked packets can't be resent. Nothing is resent automatically.
- **Acks** take their own route (`ack_route`, destination -> source), which can differ from the
  data route. Defaults to the data route reversed. Acks follow exactly the same rules as data.
- **Multiple HQs:** later levels have several destinations (`Level.dests`). They are
  interchangeable: a packet counts once it reaches any HQ, and its ack starts from the HQ it
  reached. Routes never pass through another HQ. Cats only guarantee a cat-free path to *some* HQ.
- **Win:** every packet has been acked. Fewer ticks is better.
- Lost packets are never announced; the player infers them from missing acks. `ack_timeout` is
  only a display hint for when an unacked packet counts as overdue.
- **Crashes:** each tick a person (not source/destination) has `crash_chance` of crashing. A
  crashed person **keeps the pigeons they hold** (frozen, resumed after a successful reboot),
  drops anything that arrives while down, and **stays down until the player reboots them**. `Simulation.reboot(node)` queues an attempt for the **next tick**,
  which only sometimes works. The chance rises with each attempt during the same outage:
  75% / 90% / 100% (placeholders, `reboot_chances` in `levels.py`). If it fails the person
  stays down and must be rebooted again. Rebooting a healthy person takes them down immediately
  (they keep what they hold, but lose arrivals until they're back up), so guessing wrong costs you.
  Crashed people look identical to healthy ones in the UI (D key = debug reveal for development).

## UI (decided)

- **Fullscreen-only** application. Cartoon coastal look (Gemini's sprites/palette in `game/ui.py`):
  open sea between two beaches, You's coast on the left, HQ's on the right.
- **Five levels** (`LEVELS` in `levels.py`; 4 and 5 have 2 and 3 HQs), each with its own animated
  backdrop (park, beach, storm, harbour docks, flooded town at sunset) and a par tick count: finish under par for 3
  stars, under 1.5x par for 2. Win screen has stars, confetti, Replay and Next Level.
- A **how-to-play card** shows on launch (H or ? reopens it). Each level opens with a title banner.
- **Drawing routes (waypoints):** click any person and the route finds the shortest way there
  (dashed preview while you hover). Click HQ to finish the trip out; then click HQ again for the
  same way back, or click people to choose a different way home and finish on You. Each finished
  round trip becomes a route with its own colour, lane on the map (way back dashed if different)
  and pigeon count (+/- or mouse wheel, x to delete). Clicking a route's "←" line redraws its way
  back. Backspace undoes, right-click on water cancels.
- **Split:** the Split button on a route copies it and shares its pigeons with the copy (which
  gets selected), so you can drag the copy elsewhere.
- **Rerouting part of a route:** drag any route's line onto a person and the route bends through
  them, rejoining the old path as soon as it can (dropping it on a later stop = shortcut;
  dropping the way out on a different HQ makes the route finish there).
  Pigeons already on their way that haven't passed the changed bit switch to the new path
  (`Simulation.reroute`). There is deliberately **no automatic detour** around cats: dodging
  them is the player's job. Route rows just show a red "⚠ CAT" badge when a cat sits on them.
- **Send** (Space) sends each route its count of unacked pigeons (never-sent first, then oldest,
  i.e. it resends). **Pigeon chips** in the panel show each packet (new / sent / at HQ / home, red
  ring = overdue); click chips to pick specific ones and Send sends only those.
- **Cats:** a cat leaps out of the sea onto a line when it arrives (meow + "!"), sits there with
  paw dots counting its ticks left while the line glows red, pounces on pigeons ("CHOMP!",
  feathers, screen shake) and hops back into the sea when done.
- **Crashed people look like they're buffering:** same spinner bubble and pigeon count as a busy
  person (pigeons that fly into them pile onto the count); only their progress bar never moves.
- **Reboot:** right-click a person (or the Reboot button in the panel when they're selected). They
  shiver with a REBOOTING tag; next tick shows BACK ONLINE! or REBOOT FAILED. Whether they were
  crashed before stays hidden.
- **Sound** is synthesized in `game/sfx.py` (no files); M or the Sound button mutes.
- Controls: click people = draw route · drag a route line = reroute · Split = copy a route · Space send · Enter/Right step · Backspace undo · right-click reboot
  (on a person) / cancel drawing (on water) · H help · M mute · R restart · N next level (after a
  win) · 1-5 jump to a level · Ctrl+S skip level (counts as a win) · D debug (shows crashed people) · Esc quit.

## Code layout

| File | What it is |
| --- | --- |
| `packet.py` | `Packet` - just a number |
| `node.py` | `Node` - a person: process rate, inbox / processing batch / outbox, adjacency list |
| `edge.py` | `Edge` - two-way link: capacity per tick, cat chance + current cat, packets in transit |
| `graph.py` | `Graph` - nodes by name + edges |
| `simulation.py` | `Simulation` - all game rules; `send()`, `step()`, `won` |
| `levels.py` | `LEVELS` (5 levels with par ticks); node positions are in pixels, UI rescales them |
| `game/ui.py` | `NetworkGameUI` - all drawing, input and animation |
| `game/sprites.py` | Cartoon people, pigeons and cat sprites |
| `game/sfx.py` | Synthesized sound effects |
| `main.py` | Starts pygame fullscreen and runs the loop |
| `game/models.py`, `game/level.py` | Old prototype models from the first UI version; unused |

## Ideas not yet built

- Packet ordering as a scoring factor (deliver in order vs just deliver all).
- More levels; possibly an "endless" mode.
- Saving best stars per level between runs.
