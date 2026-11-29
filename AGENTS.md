# Pigeon Loss (CamHack hackathon project)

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
  on tick t arrives on tick t+1. Each person sends their outbox **first in, first out**, and the
  capacity is first come, first served. **Deliberate:** flooding a route (Send every tick) can
  fill a line one way so ACKs coming back can't get through. That's intended: it punishes
  spamming Send and rewards pacing and spreading routes, so don't "fix" it with direction fairness.
- **Cats (link failure):** at the END of each tick, every cat-free line has `fail_chance` of a cat
  turning up. The cat sits on the line for `cat_stay` ticks (2-3) and, each tick, snatches up to
  `cat_appetite` (1) of the pigeons arriving over it, then leaves. Cats are **visible**, and
  appear before they start hunting, so the player can route around them. A cat only catches
  pigeons that set off along its line **after** it appeared (`Edge.cat_fresh`: the ones already
  flying when it lands get through), so no loss is unpreventable. Default stay is 3-4 ticks (the
  first only lets those in-flight pigeons by). A cat never turns up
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
- **Sending (UI):** Send (Space) sends **every route its own count** (Route 1 at 2 + Route 2 at 4
  = Send 6). A route's count is set on its card (click its line: -/+, mouse wheel or +/- keys) and
  can be **0** (it sits out). The card's own "Send n" sends just that route.
- **Sending (backend):** `Simulation.send(route, packets, ack_route=None)`. `packets` is a list of specific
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
- **Best times** (`scoring.py`, `Records`), saved to `highscore.json` (git-ignored, so per PC, not
  global): each level keeps its **fewest ticks**, recorded the moment you win it (only a
  faster finish replaces it), and the **best full run** is the fewest total ticks for every level in
  one go from the title's Play (no skipped levels; replaying a level mid-run keeps its best try).
  The title screen shows the best full run big, then every level's best with its stars. The win card
  says "NEW BEST TIME!" / "NEW BEST FULL RUN!" or shows your best; after the last level the credits show
  the run's ticks. Ctrl+S skips and the tutorial (no par) aren't timed. Old points-format files are
  ignored. A full run is saved with its **course** (`scoring.course()`, the scored levels' keys in
  order) and only counts while the levels stay the same, so adding a level drops the old best run.
- **Stars:** 1 for finishing (always), 2 within 1.5x par (rounded down), 3 at or under par. The win
  card draws them glossy (they burst in) with each one's target underneath ("Finish",
  "≤ 22 ticks", "≤ 15 ticks").
- Lost packets are never announced; the player infers them from missing acks. `ack_timeout` is
  only a display hint for when an unacked packet counts as overdue.
- **Crashes:** each tick a person (not source/destination) has `crash_chance` of crashing. A
  crashed person **keeps the pigeons they hold** (frozen, resumed after a successful reboot),
  drops anything that arrives while down, and **stays down until a reboot pigeon fixes them**.
  Crashes are **visible**: the person shows **asleep** (closed eyes, snoring Zs, ASLEEP tag) and
  a "fell asleep" popup appears. Every level has some (level 1: 0.01 per person per tick).
- **Halting:** `Simulation.halt(node)` holds a person for **one more step**: they still receive
  and process pigeons but send nothing (their outbox waits), then carry on. Halts **stack**:
  halting someone already halted adds another step (no cancelling). Any person can be halted,
  You included. Use: a cat's paw dots show how many steps it will hunt; pigeons already flying
  into it can't be saved, but halting the sender keeps the next batch out of its last tick
  instead of taking a long detour.
- **Reboots ("Awaken" in the UI: button, tags, popups) are targeted and always work, and only
  for people who are asleep** (awake ones are refused, in `Simulation.reboot` too): `Simulation.reboot(node, route)` sends a **reboot
  pigeon** from the source to that person (not source/destination; one at a time per person)
  **down one of the player's routes** that passes them (the UI picks it: a way out, or an ACK way
  back flown backwards). No route through them = can't reboot them; someone asleep earlier on the
  way = wake them first. If several routes reach them by different paths, clicking them opens a
  "Wake X via..." card (one button per route; hovering one traces its path in amber). Reboot pigeons **jump every
  queue**: they skip processing, leave before anything else and are handled first on arrival (so
  a person who comes back up also catches the rest of that tick's arrivals). Cats can eat them,
  and one passing through a crashed person is lost like any pigeon. When it reaches its target
  the reboot **always succeeds**: a crashed person comes back up (keeping what they hold); a
  healthy one is unaffected, so guessing wrong only wastes the pigeon. Crashed people look like
  busy ones; the result shows the same either way.

## UI (decided)

- **Fullscreen-only** application. Cartoon look (sprites/palette in `game/ui.py`, `game/sprites.py`).
  Each level has its own animated backdrop (`Level.theme`) and its own messenger bird
  (`Level.bird`), all different: tutorial chalkboard + pigeons, 1 park + robins, 2 beach + seagulls,
  3 rainy town green in a thunderstorm (puddles, pines, street lamps, lightning) + kingfishers,
  4 container port (ships, container stacks, gantry cranes) + pelicans, 5 flooded town at sunset
  (lighthouse on a flat islet) + ducks, 6 blizzard on a mountain pass + puffins, 7 volcano (lava pools, glowing cracks, smoking vents, embers) + crows. Acks have a green
  halo + "ACK #n" tag, data a "#n" tag, wake-up pigeons an amber halo + "WAKE UP" tag.
- **Title screen** (`game/screens.py`) on launch: "Pigeon Loss", the all-time high score, Play
  (a full run from Level 1), Tutorial and Credits (keys Enter / T / C, Esc quits) and the **best
  times** table, whose level rows are clickable: a row plays that level **on its own** (`ui.solo`;
  inside a level, debug mode's number keys 1-7 do too). A solo level's best time counts but it's never part of a full run; winning
  it offers Replay or "Menu ▸" (back to the title, no credits). Over its own scene (theme
  "title": the coast at a stormy dusk, a toppled phone mast and a sparking snapped cable) with every bird flying by. Credits from the title skip the run score.
- **Credits** roll after the last level (7) (its win card's button is "Credits ▸"): the run's score (and NEW
  HIGH SCORE!), then the team and every LLM that helped (`screens.CREDITS`). Click, or wait, to return to the title.
  Behind them the scenery crossfades through the journey: every level in play order, then the
  title scene ("Home"), captioned bottom-left. Backdrops for these screens are drawn with
  `ui.draw_theme(..., scenery_only=True)` (no network to keep clear of).
- **Tutorial + seven levels** (`LEVELS` in `levels.py`), in rising difficulty: 1 A Walk in the Park, 2 Seagull
  Shore, 3 Thunder Green (one HQ, a bigger map and more cats: between 2 and 4), 4 Container Port (2 HQs),
  5 Sunset Flood (3 HQs), 6 Blizzard Pass (one HQ behind a
  bottleneck), 7 Volcano Ridge (2 HQs behind narrow gateways: the hardest, about 18% harder than 6). Best times are saved under each level's fixed `Level.key` (park,
  beach, green, port, flood, blizzard, volcano), so renaming a level keeps them. Each level (not the tutorial) has a par tick count, measured with a decent-player bot (about 15%
  over its median): finish under par for 3 stars, under 1.5x par for 2. Win screen has stars,
  confetti, Replay and Next Level.
- **Tutorial ("Pigeon School")** comes before Level 1 (the title's Tutorial button). A lesson card at the bottom of
  the map teaches one mechanic at a time and waits for the player to do it, with a pulsing ring +
  arrow on what to use. Every scripted event is **staged so the action makes sense right then**:
  welcome, draw a route (click HQ), way back (click HQ again), Send 5, Step twice (pigeons spread
  out), **cat → reroute to save them** (a cat lands on a line just as pigeons fly into its near end;
  drag that line onto the one person who swaps it), first ACK, **pigeon count** (open the route's
  card, set it to 3, Send), **halt to save them** (a 2-tick cat lands on You's first line right as
  those 3 wait to leave; halt You), **someone falls asleep** just ahead of those pigeons (some
  really are lost; awaken them), **resend** (Send resends exactly the lost ones), finish (free play).
  It is **deterministic**: no random cats or crashes on its map, the script places its cats and
  sleeper (`Simulation.place_cat` / `Simulation.crash`), the random generator is seeded, and it is
  **strict**: each lesson only allows the action it teaches (`Tutorial.blocked`, including which
  line may be dropped on whom). Anything else is refused with a bonk, the card shakes and a red
  "Not yet!" note says what to do. After the cat, ACK, halt, sleep and resend lessons the card
  says what to watch (`Lesson.after`) and the player Steps one tick before the next lesson. The
  win screen waits for the last lesson. "Skip tutorial" on the card (or Ctrl+S) jumps to Level 1.
- No side panel and no how-to-play card: the map fills the screen under the top bar. Each level
  opens with a title banner. Top-bar buttons show a **tooltip** (name, key, what it does) on hover.
- **Drawing routes (waypoints):** click any person and the route finds the shortest way there
  (dashed preview while you hover). Click HQ to finish the trip out; then click HQ again for the
  same way back, or click people to choose a different way home and finish on You. Each finished
  round trip becomes a route with its own colour; each Send sends up to 5 pigeons per route.
  Click a route's line to pick it: a little card appears where you clicked with [-] count [+],
  "Send n" and "✕ Delete" (Delete/X keys too). Clicking anywhere else closes it (Send and Step
  keep it, so you can send-step-send).
- **Level 1 second-route tips** (a mini tutorial): every time Level 1 is played **until it's been
  beaten on this PC** (it has a best time; in debug mode always), saving the first route starts 7 short popups
  (`ROUTE_TIPS` in `game/ui.py`), each pointing at what it's about with the tutorial's ring + arrow:
  1 you can have two routes (rings the ROUTES counter; Next) · 2 make a second route (rings a person
  off your routes; done when it's saved) · 3 use both: press Send (rings Send) · 4 delete a route
  (rings the newest route's line, then its card's ✕ Delete) · 5 make a new one (rings a person; done when
  drawing starts) · 6 undo a stop (rings ↶ Undo; done on Undo or Cancel) · 7 now finish the route
  (rings whoever to click next: the person again if undone back to You, else HQ, then HQ again /
  You for the way back; done when it's saved). Steps move on when the player does the
  thing; "Skip tips" ends them for that attempt. Cards sit wherever covers no people. The pointer
  arrows (tutorial and tips) are `ARROW_SCALE` (1.6x) size.
- **Route limits** (`Level.route_limit`, `Level.routes_per_line`): at most `nodes // 4 + 1` routes
  per level (tutorial and 1: 2, level 2: 3, 3, 4 and 6: 4, 5 and 7: 5; `max_routes` overrides) and at most
  4 **lanes** on any one line, where each route's way out and its ACK way back are a lane each (so
  two "same way back" routes fill a line). Drawing finds its way round full lines (going out it
  prefers lines with room for the ACKs too); a way back or drag that would overfill a line is
  refused. The top bar shows ROUTES used/allowed.
- **Route lanes on the map:** every route is drawn as two outlined lanes side by side in its
  colour: its sender lane and its **ACK lane** (white chevrons pointing home), always shown, even
  when the ACKs come back the same way. Both are the same thickness (14px on a quiet line).
  Lanes sharing a line sit side by side, but each line has a **max band width** (56px): the more
  lanes through it, the thinner they all get (down to 3px), so busy lines don't clutter.
- **Separate ACK routes:** dragging an ACK lane reroutes only the ACKs (the sender stays put);
  dragging a sender lane leaves a separate ACK route alone (with "same way back" the ACKs follow
  it). While drawing, **✕ Cancel (Esc)** and **↶ Undo (Backspace)** buttons sit at the top-left
  of the map; right-click on water cancels too.
- **Rerouting part of a route:** drag any route's line onto a person and the route takes the
  **smallest change** that goes through them, replacing a stretch that contains the dragged line
  (dropping a line on someone linked to both its ends swaps just that line; a later stop =
  shortcut; the way out dropped on a different HQ finishes there).
  Pigeons already on their way that haven't passed the changed bit switch to the new path
  (`Simulation.reroute`). There is deliberately **no automatic detour** around cats: dodging
  them is the player's job.
- **Send** (Space; its tooltip lists each route's count) sends each route its count of unacked pigeons (never-sent first, then oldest,
  i.e. it resends).
- **Cats:** each level has its own coat (`Level.cat`, palette `CAT_COATS` in `game/sprites.py`): tutorial ginger, 1 tabby, 2 cream, 3 grey, 4 white, 5 blue-grey, 6 siamese, 7 black. A cat leaps out of the sea onto a line when it arrives (meow + "!"), sits there with
  paw dots counting its ticks left while the line glows red (a red hazard band drawn over any
  route lanes on it), pounces on pigeons ("CHOMP!",
  feathers, screen shake) and hops back into the sea when done.
- **Crashed people are asleep** (see Crashes). Pigeons drawn on the map fly along their own
  route's lane, not the middle of the line.
- **Errors** (anything that can't be done) show as a big red toast on the map with a bonk; the
  top-bar status line is for normal news.
- **Reboot:** press R (or B, or the top-bar Reboot button, which turns into Cancel) to arm
  reboot mode (crosshair pointer), then click a person to send them a reboot pigeon. R again or
  right-click cancels. The target shows a "REBOOT COMING" tag, then REBOOTED! when it lands.
- **Halt:** press H (or the top-bar Halt button, which turns into Cancel), then click a person:
  a red HALT sign shows over them (with "x2", "x3"... when halts are stacked) until it runs out.
  Halt them again to add a step. H again or right-click leaves halt mode.
- **Music**: 8-bit, synthesized in `game/music.py` (no files): one looping tune per backdrop (pulse lead,
  pulse arpeggio, triangle bass, noise drums on 4 reserved mixer channels), written as chords + an
  8th-note melody in `TUNES`, plus a title theme and a credits tune (`Music.play` follows
  `ui.screen`). Settings' Sound / M mutes it too, Settings' volume sets it, and it dips under the win
  fanfare.
- **Sound** is synthesized in `game/sfx.py` (no files): plucked/woodblock/marimba tones, filtered
  noise for wings and chomps, a formant meow; no raw square waves. M mutes; the Settings menu has mute and a master volume (`Sfx.volume`).
- **Settings** (top-bar button, far right; replaces the old Sound and Restart buttons) opens a
  little menu: Sound on/off, Volume - / +, Restart level, and **Return to menu** (back to the
  title; discards the current run, so in a scored level it asks for a second click). Clicking
  anywhere else just closes it. **Ctrl+M** returns to the menu from anywhere (levels or credits).
  The **title screen has Settings too** (top-right): Sound, Volume and **Debug mode** (title only).
- **Debug mode** (`ui.debug_mode`, off every launch, toggled in the title's Settings) unlocks the
  **dev keys**: 1-7 jump to a level, 0 / T to the tutorial, Ctrl+S skips a level. With it off they
  do nothing. A DEBUG badge shows in the top bar (and on the title) while it's on. Player features
  (clicking a level row on the title, "Skip tutorial", the easter eggs) don't need it.
- **Scenery** (backdrops) is placed with `NetworkGameUI._scatter`: every piece has a footprint of
  circles that must stay inside the map, clear of people's whole bodies and the links, and clear
  of all other scenery, so nothing overlaps or gets cut off at the edge.
- Controls: click people = draw route · drag a route line = reroute · click a route + Delete/X = remove it · Space send · Enter/Right step · R (or B) then click a person = reboot them · Backspace undo · right-click
  cancel drawing · H then click a person = halt them for a step · M mute · Ctrl+M back to the title menu · Settings button (restart, sound, menu; R replays on the win screen) · N next level (after a win) · **debug mode only:** 1-7 jump to a
  level · 0 or T tutorial · Ctrl+S skip level (counts as a win, not timed) · **Esc** backs out of whatever's going on (Settings, the wake card, awaken / halt mode, drawing a route, a picked route), else opens Settings; on the title it closes Settings if open, else quits.

## Code layout

| File | What it is |
| --- | --- |
| `packet.py` | `Packet` - just a number |
| `node.py` | `Node` - a person: process rate, inbox / processing batch / outbox, adjacency list |
| `edge.py` | `Edge` - two-way link: capacity per tick, cat chance + current cat, packets in transit |
| `graph.py` | `Graph` - nodes by name + edges |
| `simulation.py` | `Simulation` - all game rules; `send()`, `step()`, `won` |
| `levels.py` | `LEVELS` (tutorial + 7 levels with par ticks); node positions are in pixels, UI rescales them |
| `scoring.py` | Level score, all-time high score load/save (`highscore.json`) |
| `game/screens.py` | Title screen and end credits |
| `game/tutorial.py` | Tutorial lesson script: lessons, goals, highlights, scripted cat + crash |
| `game/ui.py` | `NetworkGameUI` - all drawing, input and animation |
| `game/sprites.py` | Cartoon people, pigeons and cat sprites |
| `game/sfx.py` | Synthesized sound effects |
| `game/music.py` | Synthesized 8-bit background music, one tune per level backdrop |
| `main.py` | Starts pygame fullscreen and runs the loop |
| `game/models.py`, `game/level.py` | Old prototype models from the first UI version; unused |

## Ideas not yet built

- Packet ordering as a scoring factor (deliver in order vs just deliver all).
- More levels; possibly an "endless" mode.
- Saving best stars per level between runs.
