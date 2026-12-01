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

### Browser build (itch.io)

```
./build_web.sh          # -> build/web.zip: upload to itch.io as an HTML5 game ("played in the browser")
./build_web.sh serve    # build and try it at http://localhost:8000
```

The same code runs in the browser as WebAssembly via **pygbag** (the script installs it).
`main.py` is an async loop (`await asyncio.sleep(0)` each frame, a no-op on desktop); when
`sys.platform == "emscripten"` it opens a fixed 1600x900 canvas (the page letterboxes it at
16:9), uses the bundled DejaVu Sans Condensed (`assets/fonts`, what SysFont picks on our PCs)
since browsers have no system fonts, and never quits. Best times go to the browser's
localStorage (`scoring.py`). The title drops its "Esc quit" hint there. Browsers need one
click before sound, so pygbag shows a "click to start" first. Phones work only roughly
(no hover, tiny UI): say "desktop browser recommended" on the page.

### Downloads (Windows / macOS / Linux)

```
python build_desktop.py                      # this OS only -> build/downloads/ (PyInstaller)
git tag v1.1 && git push origin v1.1         # CI builds all of them and makes a GitHub Release
```

`.github/workflows/downloads.yml` runs `build_desktop.py` on Windows, macOS (Apple Silicon and
Intel) and Linux runners; PyInstaller can't cross-compile, so each OS builds its own. The app
is one file (a `.app` on Mac, unsigned). Packaged, best times go to the player's app-data
folder (`scoring._save_dir`), since the app unpacks to a temp folder. README.md links the
latest release's files. The **icon** (a pigeon with its letter on a sky tile, drawn with the game's
own sprite) is in `assets/icon/`: `icon.png` (window), `icon.ico` (Windows .exe), `icon.icns` (Mac app),
`favicon.png` (browser tab, via pygbag's `--icon`). Store-page art is in `media/` (cover 630x500, 1920x1080 screenshots,
`itch-description.md`), all rendered with the game's own drawing code.

**Keep it fast in the browser:** per-pixel alpha blending is ~25x slower there than natively
(a full-screen see-through layer costs ~35 ms a frame). So: never make or blit a full-screen
`SRCALPHA` layer per frame. Draw see-through effects with `_FxPen` (blends back only the
32px cells drawn on), even washes with `flat_overlay` (one surface-wide alpha), and cache
anything that doesn't change between frames (text, rotated art, stars, level lists).
In the browser `_FxPen` doesn't blend at all (`ui.WEB`, `_FxPen._flush_solid`): each shape is
drawn solid in its colour pre-mixed with the pixel behind it, and faint shapes bigger than a
speck become just their outline (glows -> rings, the lighthouse beam -> its edges); desktop is
unchanged. Text goes through `ui.text()` / `ui._pill()` (cached renders; colour-keyed pills).
Audio: `main.py` asks for a 4096-sample mixer buffer in the browser (pygame's default 512 =
11 ms ran dry every slow frame: crackly music), and tunes build a slice per frame
(`Music._build_steps`, like the ambience) so a new backdrop never freezes the game.
Measured in headless Chrome (pessimistic): title 50 -> ~20 ms a frame, Level 10 45 -> ~22 ms,
every backdrop's animation now <= ~6 ms (was up to 17).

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
  faster finish replaces it). The **best total** (`Records.total`, `ui.best_total`) is those best
  times added up, from any sessions, but only once **every** level has one (no "full run in one go"
  any more). The title screen shows the best total big (or "Finish all 10 levels for a total (n/10
  done)"), then every level's best with its stars. The win card says "NEW BEST TIME!" (plus "NEW
  BEST TOTAL!" when that lowered the total) or shows your best; after the last level the credits
  show the best total. Ctrl+S skips and the tutorial (no par) aren't timed. Old points-format files
  and old "best full run" records are ignored.
- **Stars:** 1 for finishing (always), 2 within 1.5x par (rounded down), 3 at or under par. The win
  card draws them glossy (they burst in) with each one's target underneath ("Finish",
  "≤ 22 ticks", "≤ 15 ticks").
- Lost packets are never announced; the player infers them from missing acks. `ack_timeout` is
  only a display hint for when an unacked packet counts as overdue.
- **Crashes:** each tick a person (not source/destination) has `crash_chance` of crashing. A
  crashed person **keeps the pigeons they hold** (frozen, resumed after a successful reboot),
  **and every pigeon already flying to them when they first show as asleep** (they land and wait in
  the queue: the player couldn't have seen it coming, `Node.slept_at`; that includes ones sent
  later in the same step they crashed), but loses every pigeon *sent* to them after that, and **stays down until a reboot pigeon fixes them**.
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
  4 night rooftops (flat roofs from above, a street grid, the moon, glowing and flickering skylights,
  smoking chimneys, aerials with blinking red lights, water towers) + owls,
  5 container port (ships, container stacks, gantry cranes) + pelicans, 6 flooded town at sunset
  (lighthouse on a flat islet) + ducks, 7 blizzard on a mountain pass + puffins, 8 volcano (lava pools, glowing cracks, smoking vents, embers) + crows,
  9 sky islands (grassy floating islands with rocky roots, cottages, waterfalls, a faint rainbow,
  drifting cloud puffs, wind streaks, hot-air balloons) + swifts, 10 deep space (nebulae, twinkling
  stars, ringed planets, cratered moons, shooting stars, a glowing rainbow ribbon road with sparkles
  racing along it, under the network) + "astro" pigeons in spacesuits and glass bubble helmets.
  `Level.theme` numbers are the backdrops' own ids (0 park ... 8 space, 9 rooftops, 10 sky), not level numbers. Acks have a green
  halo + "ACK #n" tag, data a "#n" tag, wake-up pigeons an amber halo + "WAKE UP" tag.
- **Title screen** (`game/screens.py`) on launch: "Pigeon Loss", the **best total**, the **best
  times** table and Tutorial, **Daily Flight**, **Random Flight** and Credits buttons (keys
  T / D / R / C, Esc quits). There's **no Play
  button**: levels start from their rows (`ui.start_level`; inside a level, debug mode's number
  keys 1-9 and 0 do too). A level not finished yet shows 3 empty stars and "not finished yet". Over its own scene (theme
  "title": the coast at a stormy dusk, a toppled phone mast and a sparking snapped cable) with every bird flying by. Credits from the title skip the score.
  It has an **entrance** (`ui.title_since`): the logo's letters drop in one by one with a bounce,
  the best-times card springs up, its rows slide in, then the buttons pop. Each row shows that
  level's messenger bird (it flaps when hovered, with a soft tick); hovering a row also slides in a
  **preview card** beside the list (`screens._level_preview`): a little map of the network on the
  backdrop's colours (You green, HQs amber), the tagline, messages / people / HQs / routes, and your
  best and par. It shrinks on narrow screens and is skipped if there's no room. The first level
  not finished yet shows a pulsing **PLAY NEXT** tag instead of "not finished yet". On short
  screens (e.g. 1366x768) the whole stack moves up so the hint line stays on screen.
- **Win card** (every level, tutorial too): **Replay (R)**, **Menu** (back to the title) and
  **Next →** (N; on the last level "Credits ▸"). It springs up as the map dims; the finishing time
  counts up (with ticks); each earned star rings a bell as it pops in (a knock for a missed one);
  the run's numbers are pills, gold for "No resends!" and "Nothing lost!"; a new best is
  **stamped** on the card's corner ("NEW BEST!", with "(was n)" in the best line); and a 3-star
  finish (and always the finale) gets **fireworks** behind the card.
- **Credits** roll after the last level (10) (its win card's Next is "Credits ▸"): your best total
  (and NEW BEST TOTAL!) or how many levels are left to finish, then the team and every LLM that helped (`screens.CREDITS`). Click, or wait, to return to the title.
  Behind them the scenery crossfades through the journey: every level in play order, then the
  title scene ("Home"), captioned bottom-left. Backdrops for these screens are drawn with
  `ui.draw_theme(..., scenery_only=True)` (no network to keep clear of).
- **Tutorial + ten levels** (`LEVELS` in `levels.py`), in rising difficulty: 1 A Walk in the Park, 2 Seagull
  Shore, 3 Thunder Green (one HQ, a bigger map and more cats: between 2 and 4), 4 Midnight Rooftops
  (the sleepy level: one HQ, gentle cats, but people fall asleep about twice as often as anywhere else (crash_chance 0.026), and
  lots of rooftop cross-links so there's always a way round a sleeper; Awaken is the core skill),
  5 Container Port (2 HQs), 6 Sunset Flood (3 HQs), 7 Blizzard Pass (one HQ behind a
  bottleneck), 8 Volcano Ridge (2 HQs behind narrow gateways), 9 Cloud Kingdom (Castle HQ and Tower HQ;
  the short middle is full of slow islanders, rate 1-1.5, while wide, fast wind currents round the
  edges are cat-prone: mixing fast and slow routes, and bringing ACKs home another way, is the trick),
  10 Comet Causeway (the space finale: Moon HQ and Mars HQ, a fast cat-prone "highway" down the middle
  with calmer, narrower outer lanes; the hardest). Best times are saved under each level's fixed
  `Level.key` (park, beach, green, rooftops, port, flood, blizzard, volcano, clouds, space), so renaming
  or renumbering a level keeps them (the level functions in `levels.py` are named by key too). Each
  level (not the tutorial) has a par tick count: finish under par for 3 stars, under 1.5x par for 2.
  Every par is **1.3x the median of a decent-player bot** (`daily._bot_game`, 201 games; about the
  bot's 75th percentile), the same rule for every level: park 14, beach 39, green 43, rooftops 49,
  port 51, flood 56, blizzard 81, volcano 90, clouds 96, space 110. (They used to drift up to 2-2.3x
  on the later levels; re-measure with the bot if a map changes.) Win screen has stars,
  confetti, Replay, Menu and Next.
- **Daily Flight** (`daily.py`): a generated level, **the same for everyone each day** (seeded by
  the date). Laid out like the hand-made maps: You left, one or two HQs right, 3-5 columns of
  people between, each column linked to the next by a non-crossing "staircase" plus the odd rung,
  often a fast cat-prone road down the middle; backdrop, bird and cat borrowed from a regular
  level. Its **par** comes from the same decent-player bot the levels' pars were measured with
  (9 games, ~15% over the median), worked out **a slice per frame while the title is up**
  (`DailyBuilder.step`, ~3 ms; the bot plays on its own random state). Its best time is saved per
  day under `daily-YYYY-MM-DD` (not part of the best total); the title's Daily Flight button wears a
  badge with the date and today's best and stars (or "NEW MAP TODAY!"). In it the LEVEL pill
  says DAILY, and the win card says "Daily Flight done!" with Replay, Menu and **Random map ▸**.
- **Random Flight**: endless practice maps from the same generator (`daily.RandomBuilder`, a
  random map number; "Random Flight: Map n"), **not scored** (no best time). From the title's
  Random Flight button (or R; its badge says "A NEW MAP EVERY TIME"), or the Daily / Random win
  card's third button ("Random map ▸" / "Another map ▸", or N). The
  next one's par is worked out in slices while a Daily / Random win card is up (after 2 s), and
  whatever's left is finished while the cloud wipe covers the screen. LEVEL pill: RANDOM.
- **Tutorial ("Pigeon School")** comes before Level 1 (the title's Tutorial button). A lesson card at the bottom of
  the map teaches one mechanic at a time and waits for the player to do it, with a pulsing ring +
  arrow on what to use. Every scripted event is **staged so the action makes sense right then**:
  welcome, draw a route (click HQ), way back (click HQ again), Send 5, Step twice (pigeons spread
  out), **cat → reroute to save them** (a cat lands on a line just as pigeons fly into its near end;
  drag that line onto the one person who swaps it), first ACK, **pigeon count** (open the route's
  card, set it to 3, Send), **halt to save them** (a 2-tick cat lands on You's first line right as
  those 3 wait to leave; halt You), **someone falls asleep** just ahead of those pigeons (the ones
  already flying land safely, but the next one sent is lost; awaken them), **resend** (Send resends exactly the lost ones), finish (free play).
  It is **deterministic**: no random cats or crashes on its map, the script places its cats and
  sleeper (`Simulation.place_cat` / `Simulation.crash`), the random generator is seeded, and it is
  **strict**: each lesson only allows the action it teaches (`Tutorial.blocked`, including which
  line may be dropped on whom). Anything else is refused with a bonk, the card shakes and a red
  "Not yet!" note says what to do. After the cat, ACK, halt, sleep and resend lessons the card
  says what to watch (`Lesson.after`) and the player Steps one tick before the next lesson. The
  win screen waits for the last lesson. "Skip tutorial" on the card (or Ctrl+S) jumps to Level 1.
- No side panel and no how-to-play card: the map fills the screen under the top bar. Each level
  opens with a title banner. Top-bar buttons show a **tooltip** (name, key, what it does) on hover.
- **Screen changes** go behind a **cloud wipe** (`game/fx.py`, `ui.transition`): title → level,
  Next, Replay / Restart, Menu, credits and back. A scalloped cream-and-navy cloud sweeps in with a
  flock of every bird on its edge (and a whoosh), the change happens while it covers the screen
  (showing "LEVEL n / Name" on the way into a level), then it sweeps off. Input waits meanwhile.
  It's solid shapes only, and the hidden screen isn't drawn while fully covered. Debug jumps skip it.
- **Level entrance**: the network builds itself as the level opens (and the wipe uncovers it):
  people drop onto their spots one hop at a time outward from You (a bounce, a puff of dust and a
  rising pentatonic plink each), and each line draws itself out from the nearer end. Hint bubbles
  wait for it to finish.
- **Packet tracker** in the top bar, right of the title: a numbered chip per message, showing only
  what a real sender knows: dim = never sent, white = waiting for its ACK (an amber bar under it
  fills towards the level's `ack_timeout`), red and throbbing = overdue (no ACK after
  `ack_timeout`: probably lost, so Send will resend it), green = ACKed. Hovering a chip explains it
  (sent how many times, how long ago) and rings that message's pigeons flying on the map. Each ACK that lands home flies up as a green token to its
  chip, which pops green as it arrives (the ACKED counter pops too). On narrow screens the chips
  shrink to unnumbered bars.
- The top bar's **TICK / PAR** counter (just TICK in the tutorial) is green while 3 stars are
  still possible, amber once 2 is the best left, red once it's 1. **HALFWAY THERE!** and **ONE TO
  GO!** pop up as the ACKs come in, and the last ACK gets an **ALL HOME!** beat (a flash and the
  words slamming onto the map) before the win card springs up (`WIN_BEAT`; its buttons wait).
- **Hold Step** (Enter / → / the Step button) to keep stepping, a tick every 0.2 s after a short
  delay (pigeons fly faster to keep up; each tick's flight time is fixed as it steps, `_flight_secs`, so
letting go of the key never jerks pigeons back mid-flight). It **stops by itself** when something's worth a look: a cat
  lands on one of your routes, a pigeon is snatched, or someone falls asleep (the status line says
  why; press again to go on). Not in the tutorial, which counts its steps one at a time.
- **Pigeons fly above their lane** (`_flight_lift`), climbing as they take off, with their shadow
  on the line below; the flight eases out. People **squash and stretch** (`_bump`) when pigeons land
  on them, HQ when a delivery lands, You when ACKs land, anyone when they wake up.
- Hovering a person for a moment shows a tooltip: how many pigeons a tick they handle, and what
  they're doing (free, holding n, when their batch goes on, halted, asleep).
- A newly saved route lights up: a spark races out along its lane to HQ and home along its ACK
  lane; a deleted one thins away with a puff. Idle people now and then do a little hop (looks only:
  the hops, dust and fireworks use their own random generator, `ui._fx_rng`, so the tutorial's
  seeded sequence is untouched). Each level's opening banner also says its par and your best.
  Buttons dip in when pressed. Backdrops get a soft **vignette** baked in when they're drawn
  (free per frame).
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
  per level (tutorial and 1: 2, level 2: 3, 3, 4, 5 and 7: 4, 6, 8 and 9: 5, 10: 6; `max_routes` overrides) and at most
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
- **Cats:** each level has its own coat (`Level.cat`, palette `CAT_COATS` in `game/sprites.py`): tutorial ginger, 1 tabby, 2 cream, 3 grey, 4 calico (orange and black patches, `patches`), 5 white, 6 blue-grey, 7 siamese, 8 black, 9 tuxedo (white muzzle and bib, `muzzle`), 10 "cosmic" purple in a glass bubble helmet. A cat leaps out of the sea onto a line when it arrives (meow + "!"), sits there with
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
  `ui.screen`; each tune fades in). Settings' Sound / M mutes it too, Settings' volume sets it, and
  it dips under the win fanfare.
- **Ambience** (`game/ambience.py`): a soft soundscape under the music per backdrop, on a 5th
  reserved channel: birdsong and breeze (park), surf (beach, and the title's stormy coast with
  wind), rain (town green), water and the odd clank (port), lapping water (flood), a howling gale
  (blizzard), rumble and crackle (volcano), crickets, a distant hum and an owl (rooftops), a high breeze
  and wind chimes (sky), a shimmering drone (space); the classroom and credits
  stay quiet. Each is a seamless 6 s loop made at 11 kHz, **built a slice at a time across frames**
  (~3 ms each, so no hitch even in the browser), then faded in. Music owns it (play / mute /
  volume follow), and `ui.update` calls `music.update()` every frame to let it build.
- **Sound** is synthesized in `game/sfx.py` (no files): plucked/woodblock/marimba tones, filtered
  noise for wings and chomps, a formant meow; no raw square waves. M mutes; the Settings menu has mute and a master volume (`Sfx.volume`).
  Also: `whoosh` (the wipe), `land0`-`land5` (people landing in the entrance), `star0`-`star2` /
  `star_miss` (the win card's stars), `stamp` (NEW BEST!), `count` (the time counting up, title
  row hovers, ACK tokens landing) and `firework`.
- **Settings** (top-bar button, far right; replaces the old Sound and Restart buttons) opens a
  little menu: Sound on/off, Volume - / +, Restart level, and **Return to menu** (back to the
  title; discards the current run, so in a scored level it asks for a second click). Clicking
  anywhere else just closes it. **Ctrl+M** returns to the menu from anywhere (levels or credits).
  The **title screen has Settings too** (top-right): Sound, Volume and **Debug mode** (title only).
  **Sound on/off and the volume are remembered between launches** (`settings.py`: `settings.json`
  beside `highscore.json`, git-ignored; the app-data folder when packaged; localStorage in the
  browser). Debug mode is deliberately not saved.
- **Debug mode** (`ui.debug_mode`, off every launch, toggled in the title's Settings) unlocks the
  **dev keys**: 1-9 and 0 jump to levels 1-10 (like the number row), T to the tutorial, Ctrl+S skips a level. With it off they
  do nothing. A DEBUG badge shows in the top bar (and on the title) while it's on. Player features
  (clicking a level row on the title, "Skip tutorial", bear mode's hidden moon) don't need it.
- **Easter eggs:** Ctrl+S+P (debug mode only) = sigeon pex mode (`image.png` everywhere, 1 step = 2 ticks). **Bear mode**
  (`ui.bear_mode`, lasts the session, not saved): You becomes **Isaac** (a brown bear in the teal cap)
  and the HQs **Phoebe HQ** (caramel bears with pink bows; "Phoebe HQ 1, 2..." when there are several),
  hearts on their tummies and floating up, a "BEARY IN LOVE" banner. Names are display-only, so
  every message follows. Hidden way in: click the moon on Midnight Rooftops 3 times (quickly; each
  click pops a heart). Debug mode: Ctrl+P+B in any level. Either again turns it off.
- **Scenery** (backdrops) is placed with `NetworkGameUI._scatter`: every piece has a footprint of
  circles that must stay inside the map, clear of people's whole bodies and the links, and clear
  of all other scenery, so nothing overlaps or gets cut off at the edge.
- Controls: click people = draw route · drag a route line = reroute · click a route + Delete/X = remove it · Space send · Enter/Right step (hold to keep stepping) · R (or B) then click a person = reboot them · Backspace undo · right-click
  cancel drawing · H then click a person = halt them for a step · M mute · Ctrl+M back to the title menu · Settings button (restart, sound, menu; R replays on the win screen) · N next level (after a win) · **debug mode only:** 1-9 / 0 jump to
  levels 1-10 · T tutorial · Ctrl+S skip level (counts as a win, not timed) · **Esc** backs out of whatever's going on (Settings, the wake card, awaken / halt mode, drawing a route, a picked route), else opens Settings; on the title it closes Settings if open, else quits.

## Code layout

| File | What it is |
| --- | --- |
| `packet.py` | `Packet` - just a number |
| `node.py` | `Node` - a person: process rate, inbox / processing batch / outbox, adjacency list |
| `edge.py` | `Edge` - two-way link: capacity per tick, cat chance + current cat, packets in transit |
| `graph.py` | `Graph` - nodes by name + edges |
| `simulation.py` | `Simulation` - all game rules; `send()`, `step()`, `won` |
| `levels.py` | `LEVELS` (tutorial + 10 levels with par ticks); node positions are in pixels, UI rescales them |
| `daily.py` | Daily Flight (a level generated from the date) and Random Flight maps, and their par (a bot, run a slice at a time) |
| `scoring.py` | Best time per level, their total, load/save (`highscore.json`) |
| `settings.py` | Sound on/off and volume, remembered between launches (`settings.json`) |
| `game/screens.py` | Title screen and end credits |
| `game/tutorial.py` | Tutorial lesson script: lessons, goals, highlights, scripted cat + crash |
| `game/ui.py` | `NetworkGameUI` - all drawing, input and animation |
| `game/sprites.py` | Cartoon people, pigeons and cat sprites |
| `game/sfx.py` | Synthesized sound effects |
| `game/music.py` | Synthesized 8-bit background music, one tune per level backdrop |
| `game/ambience.py` | Synthesized ambient soundscapes per backdrop, built a slice per frame |
| `game/fx.py` | The cloud wipe between screens (`Wipe`) |
| `main.py` | Starts pygame (fullscreen, or a 1600x900 canvas in the browser) and runs the async loop |
| `build_web.sh` | Builds the browser version (pygbag) into `build/web.zip` for itch.io |
| `build_desktop.py` | Builds the downloadable app for the current OS (PyInstaller) |
| `.github/workflows/downloads.yml` | On a `v*` tag: builds Windows / macOS / Linux and makes a GitHub Release |
| `media/` | Cover, screenshots and the itch.io description; `README.md` shows them |
| `assets/fonts/` | DejaVu Sans Condensed (+ licence), used by the browser build |
| `assets/icon/` | The game icon: window, Windows .exe, Mac app and browser favicon |
| `game/models.py`, `game/level.py` | Old prototype models from the first UI version; unused |

## Ideas not yet built

- Packet ordering as a scoring factor (deliver in order vs just deliver all).
- More levels. (Random Flight is a first "endless" mode; it could get scoring, streaks...)
- Saving best stars per level between runs.
