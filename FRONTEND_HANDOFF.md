# Frontend handoff: hook the UI up to the new backend features

For: the agent working on `game/ui.py`. Read `AGENTS.md` first for the full game rules.

The backend (`simulation.py`, `node.py`, `edge.py`, `levels.py`) has new features the UI doesn't
use yet. The UI still runs as it is, but players can't reboot crashed people, so the network
slowly dies. **Only edit UI files** (`game/ui.py`, `main.py`). If the backend is missing
something you need, ask rather than changing it.

## What to add (in priority order)

1. **Reboot a person.** Without this, crashed people stay down forever.
   - Call `sim.reboot(node)`. The attempt happens on the **next** `sim.step()`, and only
     sometimes works. Returns `False` if a reboot is already pending.
   - The player must NOT be shown whether someone is crashed (`node.is_down` stays hidden, except
     in the D debug view). Rebooting a healthy person knocks them offline, so it's a gamble.
   - Fine to show: `node.reboot_pending` (e.g. a "rebooting..." badge until the next step) and
     `sim.reboot_chance(node)` (chance the next attempt works).
   - Suggested input: a "Reboot" button in the person inspector, or a modifier-click on a node.

2. **Choose an ack route separately from the data route.**
   - `sim.send(route, packets, ack_route=None)`. `ack_route` is a list of `Node`s from
     `level.dest` to `level.source`. `None` means the data route reversed.
   - Validate with `sim.valid_ack_route(nodes)`. `send` returns 0 if either route is invalid.
   - Ideas: let a saved route be marked as an ack route, or give each data route an
     "acks return via" dropdown that cycles through saved routes.

3. **Pick individual packets.**
   - `sim.packets` is `{number: PacketStatus}` with `.times_sent`, `.last_sent` (tick or None),
     `.delivered`, `.acked`.
   - `sim.send(route, [3, 7, 12], ack_route)` sends exactly those numbers. Acked numbers are
     skipped; duplicates of in-flight packets are allowed.
   - `sim.send(route, 5, ...)` (an int) = the next 5 unacked, never-sent first, then oldest send.
   - Suggested UI: a grid of packet chips coloured by state (unsent / sent, waiting / acked)
     showing ticks since last send. Click to select, then send the selection down a route.

4. **Fix "Send All" wording/behaviour.** It currently calls `sim.send(route, count)`. Because
   every unacked packet counts as sendable, pressing it again **resends duplicates of packets
   still in flight**. It probably needs to say that clearly, or send only selected packets.

5. **Optional: link failures.** `edge.failed` is True on ticks when that link is down (everything
   arriving over it that tick is lost). It's back up the next tick. Decide whether the player
   sees this. Hidden fits the theme; a debug-only flash is useful.

## API cheat sheet

| Call | Meaning |
| --- | --- |
| `level = level_one(); sim = level.new_simulation()` | new game |
| `sim.step()` | advance one tick |
| `sim.tick`, `sim.won` | current tick; all packets acked |
| `sim.send(route, packets, ack_route=None)` | `packets` = list of numbers or int N; returns copies sent |
| `sim.valid_route(nodes)` / `sim.valid_ack_route(nodes)` | source→dest / dest→source paths |
| `sim.unacked()` | unacked numbers, never-sent first then oldest |
| `sim.packets[n]` | `PacketStatus(number, times_sent, last_sent, delivered, acked)` |
| `sim.acked`, `sim.delivered` | sets of packet numbers |
| `sim.copies_in_flight(n)` | copies of packet n currently travelling (debug: reveals losses) |
| `sim.reboot(node)` | queue a reboot attempt for next tick |
| `sim.reboot_chance(node)` | chance the next attempt on `node` succeeds |
| `node.reboot_pending` | reboot will be attempted next step |
| `node.is_down` | crashed (**hidden from the player**; debug only) |
| `edge.failed` | link down this tick (your call whether to show) |
| `edge.in_transit` | list of `(packet, node it's heading to)` |
| `sim.is_ack(packet)`, `sim.trips[packet].route` | ack or data; the path this copy follows |
| `node.inbox` / `node.processing` / `node.outbox`, `node.progress`, `node.process_rate` | person's queues |

Still there for the current UI: `sim.unsent` (now the same as `sim.unacked()`),
`sim.awaiting_ack` (`{number: last_sent_tick}`), `sim.timed_out` (count of sent packets older
than `sim.ack_timeout` ticks, display only; nothing is auto-resent).
