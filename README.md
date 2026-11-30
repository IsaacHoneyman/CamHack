# Pigeon Loss

![Pigeon Loss](media/cover.png)

**A tsunami has wrecked the internet. Keep the messages flying by pigeon.**

Pigeon Loss is a turn-based puzzle game about getting messages through a broken network.
You're at one end of a stricken coast, HQ is at the other, and every message has to be
carried there by bird, hop by hop through the people in between. Then a receipt has to make
it all the way back. Cats keep turning up on the lines to snatch birds, people keep nodding
off with your messages in their pockets, and every tick counts.

Under the feathers it's a real networking puzzle: packets, acknowledgements, link capacity,
packet loss, congestion, crashed nodes and retransmission. You don't need to know any of
that to play.

Made at **CamHack** by Lucas Alexandre Evans and Isaac James Honeyman.

## Download

| | |
| --- | --- |
| **Windows** | [PigeonLoss-Windows.zip](https://github.com/IsaacHoneyman/CamHack/releases/latest/download/PigeonLoss-Windows.zip): unzip, run `PigeonLoss.exe` (if SmartScreen warns, *More info → Run anyway*) |
| **Mac (Apple Silicon)** | [PigeonLoss-macOS-AppleSilicon.zip](https://github.com/IsaacHoneyman/CamHack/releases/latest/download/PigeonLoss-macOS-AppleSilicon.zip): unzip, then the first time right-click `PigeonLoss.app` → *Open* → *Open* (it isn't signed) |
| **Mac (Intel)** | [PigeonLoss-macOS-Intel.zip](https://github.com/IsaacHoneyman/CamHack/releases/latest/download/PigeonLoss-macOS-Intel.zip): as above |
| **Linux** | [PigeonLoss-Linux.tar.gz](https://github.com/IsaacHoneyman/CamHack/releases/latest/download/PigeonLoss-Linux.tar.gz): extract, run `./PigeonLoss` |

All downloads are on the [Releases page](https://github.com/IsaacHoneyman/CamHack/releases).
There's also a browser version (best on a computer: it's built for a mouse).

## How to play

![Seagull Shore](media/screenshot-2-beach.png)

- **Draw routes.** Click the people your pigeons should fly through, then HQ. Click HQ again
  and the receipts (ACKs) come back the same way, or click people to send them home another way.
- **Send and Step.** Send (Space) puts pigeons on every route, and Step (Enter) moves the world
  on one tick. Every line carries only so many birds per tick, in both directions.
- **Mind the cats.** A cat that lands on a line will snatch birds that set off along it, and
  you can see it coming. Drag a route onto someone else to steer around it, or **Halt**
  someone for a tick to let it pass.
- **Wake the sleepers.** People doze off holding your pigeons, and anything sent their way is
  lost. Send them an **Awaken** pigeon.
- **Resend what's lost.** Nobody tells you a pigeon was eaten: a missing receipt is your clue.
  The chips along the top track every message (white = waiting for its receipt, red = overdue,
  green = home), and Send again resends whatever hasn't been acknowledged yet.
- **Hold Step** to fast-forward. It stops by itself the moment a cat lands on your route,
  a bird gets snatched or someone nods off.
- **Win** when every message has a receipt home. Fewer ticks means more stars, and your best
  time on every level is added up into one **best total**.

New to it? Start with **Pigeon School**, the tutorial, from the title screen. Then come back
every day for the **Daily Flight**: a brand-new map each day, the same for everyone, with its
own par to beat. Still hungry? **Random Flight** makes you a fresh practice map whenever you like.

| | |
| --- | --- |
| ![Comet Causeway](media/screenshot-3-space.png) | ![Sunset Flood](media/screenshot-4-flood.png) |
| ![Pigeon School](media/screenshot-5-tutorial.png) | ![A win](media/screenshot-6-win.png) |
| ![Daily Flight](media/screenshot-7-daily.png) | ![Random Flight](media/screenshot-8-random.png) |

### Levels

A tutorial and ten levels, each with its own scenery, music, messenger bird and cat:

1. **A Walk in the Park** (robins)
2. **Seagull Shore** (seagulls)
3. **Thunder Green** (kingfishers, in a storm)
4. **Midnight Rooftops** (owls, and everyone keeps nodding off)
5. **Container Port** (pelicans, and now two HQs)
6. **Sunset Flood** (ducks, three HQs)
7. **Blizzard Pass** (puffins, one HQ behind a bottleneck)
8. **Volcano Ridge** (crows)
9. **Cloud Kingdom** (swifts, on islands in the sky)
10. **Comet Causeway**: out in space, with helmeted pigeons and helmeted cats

...plus the **Daily Flight**, generated fresh every day, and endless **Random Flight** practice maps.

### Controls

| | |
| --- | --- |
| Click people / HQ | draw a route |
| Drag a route's line onto someone | reroute it through them |
| Click a route | its card: pigeons per Send, Send just it, Delete |
| Space / Enter | Send / Step (hold Enter to keep stepping) |
| H, then click someone | Halt them for a step |
| R, then click someone asleep | Awaken them |
| Backspace / Esc / right-click | undo / back out |
| M | mute |
| T / D / R / C on the title | Tutorial / Daily Flight / Random Flight / Credits |

## Run from source

```
uv venv && uv pip install -r requirements.txt
.venv/bin/python main.py
```

Needs Python 3.10+ and pygame-ce. Every sound, tune and sprite is generated in code: there are
no asset files apart from a font for the browser build.

## Building

- **Browser (itch.io):** `./build_web.sh` → `build/web.zip` (pygbag, WebAssembly)
- **Desktop app:** `python build_desktop.py` builds for the OS it runs on (PyInstaller).
  Pushing a `v*` tag runs `.github/workflows/downloads.yml`, which builds Windows, macOS and
  Linux and attaches them to a GitHub Release.

`AGENTS.md` has the full design notes: game rules, UI and code layout.

## Credits

Made at CamHack by **Lucas Alexandre Evans** and **Isaac James Honeyman**, with Python and
pygame-ce, and a little help from a lot of LLMs (see the in-game credits).
DejaVu fonts (browser build): see `assets/fonts/LICENSE-DejaVu.txt`.
