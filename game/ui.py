from __future__ import annotations

import math
import random
import sys
from datetime import date
from pathlib import Path

import pygame

import daily

from edge import Edge
from game import fx
from game.music import Music
from game.sfx import Sfx
from game.sprites import CAT_COATS, CartoonSpriteBank, _draw_heart
from game.tutorial import Tutorial
from game import screens
from scoring import Records
import settings
from node import Node
from packet import Packet

# Cartoon coastal palette
OUTLINE = (20, 26, 38)
PANEL_SHADOW = (11, 16, 26)
BG_COLOR = (22, 34, 54)
PANEL_BG = (32, 48, 74)
PANEL_INNER = (22, 35, 56)
PANEL_BORDER = (58, 84, 120)

SEA_BG = (34, 98, 148)
WAVE_FOAM = (228, 246, 255)
SAND_COL = (238, 208, 146)
GRASS_COL = (102, 196, 114)
CAT_FUR = (246, 154, 68)
CAT_FUR_LIGHT = (252, 200, 150)

TEXT_PRIMARY = (244, 248, 255)
TEXT_MUTED = (176, 198, 224)
TEXT_DIM = (126, 150, 182)

ACCENT_CYAN = (76, 224, 242)
ACCENT_BLUE = (96, 168, 255)
ACCENT_GREEN = (86, 224, 146)
ACCENT_AMBER = (252, 196, 74)
ACCENT_RED = (242, 96, 108)

EDGE_IDLE = (146, 194, 232)
EDGE_BUSY = (248, 154, 68)
EDGE_HOVER = (255, 234, 128)
EDGE_ROUTE = (82, 238, 252)
EDGE_CAT_GLOW = (255, 112, 84)

PIGEON_FLIGHT_SECONDS = 0.45   # flight animation after each step
CAT_LEAP_SECONDS = 0.35        # cat jumping onto / off a line
POUNCE_SECONDS = 0.8           # cat leaping at a pigeon and back
POPUP_SECONDS = 1.3

EGG_IMAGE = Path(__file__).resolve().parent.parent / "image.png"
TUTORIAL_CARD_SPACE = 215  # map space kept free at the bottom for the tutorial's lesson card
WEB = sys.platform == "emscripten"  # the browser build (pygbag): see _FxPen's solid mode
PEX_POPUP_SECONDS = 2.6   # how long "SIGEON PEX TIME" stays up
BEAR_MOON_CLICKS = 3      # clicks on Midnight Rooftops' moon that switch bear mode (the hidden way in)
HEART_RED = (238, 72, 110)
INTRO_SECONDS = 3.2            # level title banner
WIN_BEAT = 0.75                # "ALL HOME!" on the map before the win card springs up
MILESTONE_SECONDS = 1.8        # "HALFWAY!" / "ONE TO GO!" banners

# Each saved route gets its own colour on the map, in the panel and on its pigeons.
ROUTE_COLOURS = [   # saturated, and drawn with a dark outline, so they pop on every backdrop
    (255, 204, 32),   # amber
    (178, 108, 255),  # violet
    (255, 72, 158),   # hot pink
    (40, 216, 255),   # cyan (not green: that's grass, and ACKs)
    (255, 124, 32),   # orange
    (64, 124, 255),   # blue
]
LANE_W = 14            # route / ACK lane thickness (colour, inside a dark outline) on a quiet line
LANE_FOCUS_EXTRA = 4   # the hovered / selected lane is this much fatter
LANE_GAP = 19          # centre-to-centre spacing of lanes sharing a line...
LINE_BAND_MAX = 56     # ...until they'd fill more than this: then every lane on it gets thinner
LANE_MIN_W = 3
BACK_OFFSET = 15              # the way back being drawn runs this far beside the line
BACK_COLOUR = ACCENT_GREEN     # the way-back (ack) path while you draw it
DEFAULT_ROUTE_COUNT = 5        # pigeons each route sends per Send
TOOLTIP_DELAY = 0.35           # seconds hovering a button before its tooltip shows
HOLD_STEP_DELAY = 0.35         # holding Step (Enter / → / the button): it starts repeating after this...
HOLD_STEP_EVERY = 0.2          # ...stepping this often, until something happens worth a look
HOLD_FLIGHT_SECONDS = 0.18     # pigeons' flight animation while held steps fly by
ACK_FLY_SECONDS = 0.6          # an ACK landing home flies up to its chip in the top bar's tracker

# Button tooltips: (heading with its key, what it does)
BUTTON_TIPS = {
    "send": ("Send  (Space)", "Sends every route its pigeons (click a route to set how many; "
                              "0 = that route sits out)."),
    "route_minus": ("Fewer pigeons  (-)", "How many this route sends each time. 0 = it sits out."),
    "route_plus": ("More pigeons  (+)", "How many this route sends each time."),
    "route_send": ("Send just this route", "Space / the top Send button sends every route at once."),
    "step": ("Step  (Enter or →)", "Moves time on one tick. Hold it to keep stepping: it stops by itself "
                                   "when a cat lands on your route, a pigeon's snatched or someone falls asleep."),
    "halt": ("Halt  (H)", "Then click someone: they hold their pigeons for one step."),
    "reboot": ("Awaken  (R or B)", "Then click someone asleep: a wake-up pigeon flies down your route to them."),
    "settings": ("Settings", "Sound, restart this level, or go back to the menu (Ctrl+M)."),
    "set_mute": ("Sound on / off  (M)", "Mute or unmute the sound effects and music."),
    "set_vol_minus": ("Quieter", "Turn the sound effects and music down."),
    "set_vol_plus": ("Louder", "Turn the sound effects and music up."),
    "set_restart": ("Restart level", "Start this level again."),
    "set_debug": ("Debug mode", "For the devs: 1-9 and 0 jump to levels 1-10, T to the tutorial, Ctrl+S skips "
                                "a level. Off for players."),
    "set_menu": ("Return to menu  (Ctrl+M)", "Back to the title. The level you're on is lost (only finished "
                                              "levels get a best time; Ctrl+S skips don't)."),
    "replay": ("Replay  (R)", "Play this level again."),
    "next": ("Next  (N)", "On to the next level (the credits after the last one; after a Daily or Random Flight, "
                          "a fresh random practice map)."),
    "win_menu": ("Menu", "Back to the title screen and its best times."),
    "draw_cancel": ("Cancel this route  (Esc)", "Stop drawing it. Right-click does the same."),
    "draw_undo": ("Undo last stop  (Backspace)", "Take back the last person you clicked."),
    "delete": ("Delete route  (Delete or X)", "Removes this route. Pigeons already flying on it carry on."),
}
ROUTE_POPUP_KEYS = ("route_minus", "route_plus", "route_send", "delete")
# Level 1's one-off "mini tutorial" on a second route (the first time it's played on this PC),
# shown once the first route is saved: (key, title, text, button label or None, what to point at).
ROUTE_TIPS = [
    ("routes", "You can have two routes",
     "This counter shows routes used / allowed: {used} of {limit}. Room for one more!", "Next  ▸", "stat"),
    ("draw", "Make a second route",
     "Click {suggest}, then {hq} - and {hq} again to bring the ACKs back the same way.", None, "suggest"),
    ("send", "Use both routes",
     "Press Send: pigeons fly down both routes at once.", None, "send"),
    ("delete", "Delete a route",
     "Click a route's line to open its card, then press ✕ Delete.", None, "delete"),
    ("redraw", "Make a new one",
     "Start a new route: click {suggest}.", None, "suggest"),
    ("undo", "Undo a stop",
     "↶ Undo (Backspace) takes back your last stop. Try it! (✕ Cancel would drop the whole route.)",
     None, "undo"),
    ("finish", "Now finish the route",
     "{finish_text}", None, "finish"),
]
ARROW_SCALE = 1.6  # size of the bouncing pointer arrows (tutorial + tips)
SETTINGS_KEYS = ("set_mute", "set_vol_minus", "set_vol_plus", "set_restart", "set_menu", "set_debug")
ASLEEP_COL = (150, 124, 236)   # crashed people: asleep


def lerp_colour(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(a[0] + (b[0] - a[0]) * t),
        int(a[1] + (b[1] - a[1]) * t),
        int(a[2] + (b[2] - a[2]) * t),
    )


def dist_point_to_segment(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    dx = x2 - x1
    dy = y2 - y1
    len_sq = dx * dx + dy * dy
    if len_sq == 0:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / len_sq))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def ease_out_back(t: float) -> float:
    t = max(0.0, min(1.0, t))
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def ease_out_bounce(t: float) -> float:
    """0 -> 1, landing with a couple of shrinking bounces (a dropped ball)."""
    t = max(0.0, min(1.0, t))
    n1, d1 = 7.5625, 2.75
    if t < 1 / d1:
        return n1 * t * t
    if t < 2 / d1:
        t -= 1.5 / d1
        return n1 * t * t + 0.75
    if t < 2.5 / d1:
        t -= 2.25 / d1
        return n1 * t * t + 0.9375
    t -= 2.625 / d1
    return n1 * t * t + 0.984375


INTRO_DROP_SECONDS = 0.5  # a person's fall onto their spot as a level opens
INTRO_HOP_DELAY = 0.1     # ...each hop further from You lands this much later
EDGE_GROW_SECONDS = 0.3   # a line drawing itself out between two people


def draw_cartoon_panel(
    surface: pygame.Surface,
    rect: pygame.Rect,
    bg: tuple[int, int, int] = PANEL_BG,
    border: tuple[int, int, int] = OUTLINE,
    radius: int = 12,
    shadow_offset: int = 4,
) -> None:
    """Rounded panel with a chunky comic outline and drop shadow."""
    pygame.draw.rect(surface, PANEL_SHADOW, rect.move(0, shadow_offset), border_radius=radius)
    pygame.draw.rect(surface, bg, rect, border_radius=radius)
    pygame.draw.rect(surface, border, rect, width=2, border_radius=radius)


def draw_star(surface: pygame.Surface, centre: tuple[float, float], r: float,
              fill: tuple[int, int, int], outline: tuple[int, int, int] = OUTLINE) -> None:
    cx, cy = centre
    pts = []
    for k in range(10):
        ang = -math.pi / 2 + k * math.pi / 5
        rad = r if k % 2 == 0 else r * 0.45
        pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
    pygame.draw.polygon(surface, fill, pts)
    pygame.draw.polygon(surface, outline, pts, 3)


def _star_points(cx: float, cy: float, r: float, inner: float = 0.47, spin: float = 0.0) -> list:
    return [(cx + math.cos(-math.pi / 2 + spin + k * math.pi / 5) * (r if k % 2 == 0 else r * inner),
             cy + math.sin(-math.pi / 2 + spin + k * math.pi / 5) * (r if k % 2 == 0 else r * inner))
            for k in range(10)]


_STAR_CACHE: dict = {}  # (radius, filled) -> a ready-drawn still star


def draw_fancy_star(surface: pygame.Surface, centre: tuple[float, float], r: float, filled: bool,
                    spin: float = 0.0) -> None:
    """A cartoon star: drop shadow, two-tone gold (or dark slate when not earned) and a
    thick outline."""
    if r < 2:
        return
    cx, cy = centre
    if spin == 0 and cx == int(cx) and cy == int(cy) and r * 1.5 == int(r * 1.5):
        # A still star at a whole-pixel spot (the title's rows): drawn once and kept.
        # Same pixels as drawing it fresh, just not redone every frame.
        key = (r, filled)
        if key not in _STAR_CACHE:
            sprite = pygame.Surface((int(r * 3), int(r * 3)), pygame.SRCALPHA)
            _paint_fancy_star(sprite, r * 1.5, r * 1.5, r, filled, 0.0)
            _STAR_CACHE[key] = sprite
        surface.blit(_STAR_CACHE[key], (cx - r * 1.5, cy - r * 1.5))
        return
    _paint_fancy_star(surface, cx, cy, r, filled, spin)


def _paint_fancy_star(surface: pygame.Surface, cx: float, cy: float, r: float, filled: bool,
                      spin: float) -> None:
    shadow = pygame.Surface((int(r * 3), int(r * 3)), pygame.SRCALPHA)
    pygame.draw.polygon(shadow, (0, 0, 0, 90), _star_points(r * 1.5 + r * 0.08, r * 1.5 + r * 0.14, r, spin=spin))
    surface.blit(shadow, (cx - r * 1.5, cy - r * 1.5))
    rim, body = ((236, 150, 30), (255, 206, 64)) if filled else ((44, 56, 80), (64, 80, 108))
    pygame.draw.polygon(surface, rim, _star_points(cx, cy, r, spin=spin))
    pygame.draw.polygon(surface, body, _star_points(cx, cy - r * 0.04, r * 0.8, spin=spin))
    pygame.draw.polygon(surface, OUTLINE, _star_points(cx, cy, r, spin=spin), max(2, int(r * 0.12)))


FX_CELL = 32  # grid cell size for blending effect layers back (see _FxPen): small = less blending
_FX_LAYERS: dict = {}  # size -> a reusable, always-cleared see-through layer for backdrop effects


class _FxPen:
    """Draws see-through effects (rain, embers, twinkles...) onto a shared layer the size of
    the map, remembering where it drew. `flush` then blends just those grid cells onto the
    screen and wipes them, so the layer stays clear for next time. Blending only where
    something was drawn gives exactly the same pixels as blending the whole layer, but costs
    far less (that matters in the browser build), and the layer isn't re-made every frame.
    Use it like pygame.draw without the surface: pen.circle(colour, centre, r)."""

    def __init__(self, size: tuple[int, int]) -> None:
        self.calls: list | None = [] if WEB else None  # browser: solid mode (see _flush_solid)
        if WEB:
            return
        if size not in _FX_LAYERS:
            if len(_FX_LAYERS) > 4:
                _FX_LAYERS.clear()
            _FX_LAYERS[size] = pygame.Surface(size, pygame.SRCALPHA)
        self.layer = _FX_LAYERS[size]
        self.dirty: list[pygame.Rect] = []

    def __getattr__(self, name: str):
        fn = getattr(pygame.draw, name)
        if self.calls is not None:  # browser: just remember it; flush draws it solid
            def record(*args, **kwargs):
                self.calls.append((name, args, kwargs))
            return record

        def draw(*args, **kwargs):
            r = fn(self.layer, *args, **kwargs)
            self.dirty.append(r)
            return r
        return draw

    def flush(self, surface: pygame.Surface, topleft: tuple[int, int]) -> None:
        if self.calls is not None:
            self._flush_solid(surface, topleft)
            return
        if not self.dirty:
            return
        bounds = self.layer.get_rect()
        union = self.dirty[0].unionall(self.dirty[1:]).clip(bounds)
        c = FX_CELL
        cells = set()
        for r in self.dirty:
            r = r.clip(bounds)
            if r.w > 0 and r.h > 0:
                for gx in range(r.left // c, (r.right - 1) // c + 1):
                    for gy in range(r.top // c, (r.bottom - 1) // c + 1):
                        cells.add((gx, gy))
        if len(cells) * c * c >= union.w * union.h * 0.6:
            areas = [union]  # nearly everywhere anyway: one blit
        else:  # separate cells don't overlap, so every pixel is still blended exactly once
            areas = [pygame.Rect(gx * c, gy * c, c, c).clip(union) for gx, gy in cells]
        x0, y0 = topleft
        for a in areas:
            surface.blit(self.layer, (x0 + a.x, y0 + a.y), a)
            self.layer.fill((0, 0, 0, 0), a)
        self.dirty = []

    def _flush_solid(self, surface: pygame.Surface, topleft: tuple[int, int]) -> None:
        """The browser's way (per-pixel blending is ~25x slower there): each shape is drawn
        solid, in its colour already mixed with whatever is on screen behind it (one pixel read
        where it sits). Small effects (rain, snow, embers, twinkles, smoke, cloud puffs) look the
        same. A faint shape bigger than a speck (a glow, a halo, the lighthouse beam) can't be faked
        filled, so it's drawn as just its outline, faintly: a glowing ring, a beam's edges."""
        ox, oy = topleft
        sw, sh = surface.get_size()
        for name, args, kwargs in self.calls:
            colour = args[0]
            alpha = colour[3] if len(colour) > 3 else 255
            if alpha <= 3:
                continue
            if name == "circle":
                (cx, cy), r = args[1], args[2]
                width = args[3] if len(args) > 3 else kwargs.get("width", 0)
                if alpha < 100 and 2 * r > 10:
                    width = width or 2  # faint and not tiny: just its ring
                sample = (cx + r - max(1, width) / 2, cy) if width else (cx, cy)
                shape = lambda col: pygame.draw.circle(surface, col, (cx + ox, cy + oy), r, width)
            elif name == "ellipse":
                rect = pygame.Rect(args[1])
                width = args[2] if len(args) > 2 else kwargs.get("width", 0)
                if alpha < 100 and max(rect.w, rect.h) > 10:
                    width = width or 2
                sample = (rect.centerx, rect.y + 1) if width else rect.center
                shape = lambda col: pygame.draw.ellipse(surface, col, rect.move(ox, oy), width)
            elif name == "line":
                (ax, ay), (bx, by) = args[1], args[2]
                width = args[3] if len(args) > 3 else kwargs.get("width", 1)
                sample = ((ax + bx) / 2, (ay + by) / 2)
                shape = lambda col: pygame.draw.line(surface, col, (ax + ox, ay + oy), (bx + ox, by + oy), width)
            elif name == "polygon":
                pts = args[1]
                xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                width = 2 if alpha < 100 and max(max(xs) - min(xs), max(ys) - min(ys)) > 10 else 0
                sample = (sum(xs) / len(xs), sum(ys) / len(ys))
                shape = lambda col: pygame.draw.polygon(surface, col, [(x + ox, y + oy) for x, y in pts], width)
            else:
                continue
            sx, sy = int(sample[0] + ox), int(sample[1] + oy)
            if not (0 <= sx < sw and 0 <= sy < sh):
                continue
            under = surface.get_at((sx, sy))
            k = alpha / 255
            shape((int(under[0] + (colour[0] - under[0]) * k), int(under[1] + (colour[1] - under[1]) * k),
                   int(under[2] + (colour[2] - under[2]) * k)))
        self.calls = []


_OVERLAYS: dict = {}


def flat_overlay(size: tuple[int, int], colour: tuple[int, int, int], alpha: int) -> pygame.Surface:
    """An even see-through wash (dimming, a lightning flash) as one plain surface with a
    single transparency, made once. Blending that is several times cheaper than a per-pixel
    alpha layer (it matters a lot in the browser build); colours match to within 1/255."""
    key = (size, colour, alpha)
    if key not in _OVERLAYS:
        if len(_OVERLAYS) > 8:
            _OVERLAYS.clear()
        wash = pygame.Surface(size)
        wash.fill(colour)
        wash.set_alpha(alpha)
        _OVERLAYS[key] = wash
    return _OVERLAYS[key]


def draw_dashed_line(surface, colour, a, b, width=2, dash=10, gap=7, offset=0.0) -> None:
    ax, ay = a
    bx, by = b
    length = math.hypot(bx - ax, by - ay) or 1.0
    ux, uy = (bx - ax) / length, (by - ay) / length
    d = -offset % (dash + gap) - (dash + gap)
    while d < length:
        s, e = max(0.0, d), min(length, d + dash)
        if e > s:
            pygame.draw.line(surface, colour, (ax + ux * s, ay + uy * s), (ax + ux * e, ay + uy * e), width)
        d += dash + gap


class Button:
    def __init__(self, rect: pygame.Rect, label: str, enabled: bool = True,
                 accent: tuple[int, int, int] = ACCENT_BLUE) -> None:
        self.rect = rect
        self.label = label
        self.enabled = enabled
        self.accent = accent

    def draw(self, surface: pygame.Surface, font: pygame.font.Font, hovered: bool, pressed: bool = False) -> None:
        if not self.enabled:
            bg, lip, fg = (42, 56, 80), (28, 38, 56), TEXT_DIM
        elif hovered:
            bg = tuple(min(255, int(c * 0.88 + 42)) for c in self.accent)
            lip = tuple(max(20, int(c * 0.55)) for c in self.accent)
            fg = OUTLINE
        else:
            bg = tuple(min(255, int(c * 0.72 + 28)) for c in self.accent)
            lip = tuple(max(20, int(c * 0.45)) for c in self.accent)
            fg = OUTLINE
        draw_rect = self.rect.move(0, 3 if pressed else 1) if (hovered or pressed) and self.enabled else self.rect
        lip_rect = self.rect.move(0, 3)
        pygame.draw.rect(surface, lip, lip_rect, border_radius=10)
        pygame.draw.rect(surface, OUTLINE, lip_rect, width=2, border_radius=10)
        pygame.draw.rect(surface, bg, draw_rect, border_radius=10)
        pygame.draw.rect(surface, OUTLINE, draw_rect, width=2, border_radius=10)
        text_surf = font.render(self.label, True, fg)
        surface.blit(text_surf, text_surf.get_rect(center=draw_rect.center))


class RoutePlan:
    """A saved round trip: pigeons go out along `nodes`, acks come home along
    `ack_route` (None = the same way back). `count` pigeons per Send."""

    def __init__(self, nodes: list[Node], count: int, colour: tuple[int, int, int],
                 ack_route: list[Node] | None = None) -> None:
        self.nodes = nodes
        self.count = count
        self.colour = colour
        self.ack_route = ack_route
        self.sent = 0
        self.history: list[list[Node]] = []  # earlier paths (pigeons may still be on them)

    @property
    def label(self) -> str:
        return " › ".join(n.name for n in self.nodes)

    @property
    def back_nodes(self) -> list[Node]:
        return self.ack_route if self.ack_route is not None else self.nodes[::-1]

    @property
    def back_label(self) -> str:
        if self.ack_route is None:
            return "same way back"
        return " › ".join(n.name for n in self.ack_route)


class NetworkGameUI:
    """Cartoon coastal-airwave game screen wrapped around the turn-based Simulation."""

    def __init__(self, levels) -> None:
        self.levels = list(levels) if isinstance(levels, (list, tuple)) else [levels]
        pygame.font.init()
        family = ["comicsansms", "dejavusans", "verdana", "sans"]
        self.font_huge = pygame.font.SysFont(family, 48, bold=True)
        self.font_big = pygame.font.SysFont(family, 36, bold=True)
        self.font_title = pygame.font.SysFont(family, 20, bold=True)
        self.font_tut_title = pygame.font.SysFont(family, 24, bold=True)  # tutorial lesson card
        self.font_tut_body = pygame.font.SysFont(family, 16, bold=True)
        self.font_heading = pygame.font.SysFont(family, 14, bold=True)
        self.font_body = pygame.font.SysFont(family, 13, bold=True)
        self.font_small = pygame.font.SysFont(family, 12)
        self.font_badge = pygame.font.SysFont(family, 11, bold=True)
        self._big_font_mid = pygame.font.SysFont(family, 72, bold=True)  # the wipe's caption
        self.sprites = CartoonSpriteBank(person_size=(68, 88), pigeon_size=(48, 40))
        self._text_cache: dict[tuple, pygame.Surface] = {}  # rendered text and label pills (see text())
        self.sfx = Sfx()
        saved = settings.load()      # sound on/off and volume, as the player left them last time
        self.sfx.muted, self.sfx.volume = saved["muted"], saved["volume"]
        self.music = Music(self.sfx)  # a looping 8-bit tune per level backdrop
        self.elapsed = 0.0
        self._sea_cache: tuple | None = None
        self._scenes: dict[tuple, tuple] = {}  # rendered backdrops: (theme, size, level or None) -> (base, extra)
        self._scenery_only = False              # rendering for the title / credits: no network
        self.screen = "title"        # "title" (launch), "game", "credits" (after the last level)
        self.settings_open = False   # the top-bar Settings menu is showing (in a level or on the title)
        self.debug_mode = False      # title Settings: unlocks the dev keys (1-9 / 0 / T jumps, Ctrl+S skip)
        self.bear_mode = False       # easter egg: You and the HQs are bears in love (Isaac, Phoebe HQ...)
        self.bear_since = -99.0      # when it was last switched on (for its banner)
        self._moon_at: tuple | None = None   # Midnight Rooftops' moon on screen (x, y, r), for the egg
        self._moon_clicks: list[float] = []  # recent clicks on it
        self._menu_confirm_at = -99.0  # "Return to menu" clicked once: click again to confirm
        self.records = Records()              # best times on this PC: per level (and their total)
        self.credits_at = 0.0
        self.credits_from_title = False   # credits opened from the title: no score to show
        self.credits_length = 60.0        # seconds the credits take to roll by (set while drawing)
        self._wipe: fx.Wipe | None = None  # the cloud wipe between screens, while it plays
        self._fx_rng = random.Random()     # for looks only (idle hops, dust, fireworks): never touches the
                                           # game's own random sequence, so the tutorial stays the same every time
        self.daily: daily.DailyBuilder | None = None  # today's Daily Flight (its par is worked out on the title)
        self._daily_factory = None    # set while playing a generated map (Daily / Random Flight): makes its Level
        self._custom_kind: str | None = None          # ...and which: "daily" or "random"
        self._next_random: daily.RandomBuilder | None = None  # the next Random Flight, worked out ahead
        self.reset_level(0)

    # ------------------------------------------------------------------ state

    def reset_level(self, index: int | None = None) -> None:
        if index is not None:
            self.level_index = index
        self._skipped = False     # Ctrl+S'd: not timed
        self.new_best = False     # this win beat the level's best time
        self.new_best_total = False  # ...and with every level done, the best total went down
        self.level = (self._daily_factory or self.levels[self.level_index])()
        random.seed(2026 if self.level.tutorial else None)  # the tutorial plays out the same every time
        self.sim = self.level.new_simulation()
        self._real_names = {n: n.name for n in (self.level.source, *self.level.dests)}
        self._apply_bear_names()
        if self.screen == "game":  # same backdrop (e.g. Restart): the tune just carries on
            self.music.play(self.level.theme)
        self.route: list[Node] = [self.level.source]   # out leg being drawn
        self.ack_draw_route: list[Node] = []           # way-back leg being drawn
        self.drawing_back = False
        self.plans: list[RoutePlan] = []
        self.next_colour = 0
        self.hovered_node: Node | None = None
        self.hovered_edge: Edge | None = None
        self.selected_node: Node | None = None
        self.selected_edge: Edge | None = None
        self.drag: dict | None = None            # dragging a route line to reroute it
        self.reboot_mode = False                 # armed by R: next person clicked gets rebooted
        self.wake_choice: tuple | None = None    # (sleeper, options): picking which route to wake them by
        self.route_tips: dict | None = None      # Level 1's step-by-step second-route tips: {"i", "at", "next", "sent"}
        self._stat_rects: dict[str, pygame.Rect] = {}
        self._wake_card: pygame.Rect | None = None
        self._wake_hover: int | None = None
        self.halt_mode = False                   # armed by H: next person clicked holds for a step
        self.hover_lane: tuple | None = None     # (plan, leg, hop) under the mouse
        self.hover_cat: Edge | None = None
        self.selected_plan: RoutePlan | None = None
        self.selected_at: tuple[int, int] | None = None  # where the route was clicked (its Delete button)
        self.mouse = (0, 0)
        self.over = False
        self.won_at = 0.0
        self.since_step = PIGEON_FLIGHT_SECONDS
        self._flight_secs = PIGEON_FLIGHT_SECONDS  # this tick's flight time (set as it steps)
        # The level's entrance (title banner, the network popping in) starts once any
        # cloud wipe has uncovered it
        self.level_started = self.elapsed + (self._wipe.remaining(self.elapsed) * 0.6 if self._wipe else 0.0)
        # animation state
        self.cats: dict[Edge, dict] = {}      # cats sitting on lines
        self.pounces: list[dict] = []
        self.cat_exits: list[dict] = []
        self.popups: list[dict] = []
        self.particles: list[dict] = []
        self.pex_mode = False      # sigeon pex mode (Ctrl+S+P): 1 step = 2 ticks, image everywhere
        self.pex_since = -99.0     # when it was last switched on (for the big popup)
        self._keys_held: set[int] = set()
        self._step_hold: dict | None = None  # Step held down: {"key", "since", "last"} (see HOLD_STEP_*)
        self._step_alert = ""               # what the last step did that should stop a held Step
        self._skip_armed = False   # Ctrl+S pressed: skip the level on release (unless it was Ctrl+S+P)
        self._pex_cache: dict[tuple, pygame.Surface | None] = {}  # scaled easter egg images
        self._big_font = pygame.font.SysFont(["comicsansms", "dejavusans", "verdana", "sans"], 120, bold=True)
        self._tag_cache: dict[tuple, pygame.Surface] = {}  # pigeon number tags
        self._splice_cache: dict[tuple, list[Node] | None] = {}  # reroute previews
        self._lane_width: dict[tuple, int] = {}  # (plan, leg, hop) -> lane thickness, set by _lane_segments
        self._cursor: int | None = None    # system cursor we last set
        self._cursor_set_at = -99.0
        self.confetti: list[dict] = []
        self.ack_flash: dict[int, float] = {}
        self._milestone: tuple[str, float] | None = None  # (banner text, when) for HALFWAY! / ONE TO GO!
        self._milestones_done: set[str] = set()
        self.beat_at = -99.0
        self._ack_fliers: list[dict] = []   # ACKs flying from You up to their tracker chips
        self._route_runs: list[tuple] = []  # (route, when saved): a spark races out and back along it
        self._route_poofs: list[tuple] = []  # (route, when deleted): its lanes shrinking away
        self._pressed_btn: tuple = (None, -99.0)  # the button last pressed and when (it dips in)
        self.shake = 0.0
        self._confetti_spawned = False
        self._tip_key: str | None = None   # button under the mouse, for its tooltip
        self._tip_since = 0.0
        self.error_text = ""               # the last thing that couldn't be done (big red toast)
        self.error_at = -99.0
        self._popup_card: pygame.Rect | None = None  # the selected route's little control card
        self._tut_card_rect: pygame.Rect | None = None
        self._segs: list[tuple] = []       # route lanes this frame (pigeons fly along them)
        self.status_message = (
            f"Click {self._hq_names()} for the quickest route, or click people first to go via them."
        )
        self._compute_bounds()
        self._plan_entrance()
        self._bumps: dict[Node, tuple[float, float]] = {}  # person -> (when, how hard): a squash-and-stretch
        self._idle_hops: dict[Node, float] = {}  # person -> when they started a little idle hop (signs of life)
        self._tut_next_rect: pygame.Rect | None = None
        self._tut_skip_rect: pygame.Rect | None = None
        self.tutorial = Tutorial(self) if self.level.tutorial else None

    @property
    def screen(self) -> str:
        """"title" (launch), "game" or "credits"."""
        return self._screen

    @screen.setter
    def screen(self, value: str) -> None:
        self._screen = value  # each screen has its tune: the title theme, the level's, the credits
        self.music.play(self.level.theme if value == "game" and hasattr(self, "level") else value)
        if value == "title":  # its entrance plays once any cloud wipe has uncovered it
            wipe = getattr(self, "_wipe", None)
            self.title_since = self.elapsed + (wipe.remaining(self.elapsed) * 0.55 if wipe else 0.0)

    def next_level(self) -> None:
        """The win card's Next button / N: on to the next level (credits after the last; the
        title after the Daily Flight)."""
        if self.is_daily:
            self.return_to_menu()
            return
        nxt = self.level_index + 1
        if nxt >= len(self.levels):  # finished the last level: roll the credits
            self.show_credits()
            return
        self.reset_level(nxt)

    def scored_keys(self) -> list[str]:
        """Every scored level's key (all but the tutorial), in play order (built once:
        the title asks every frame)."""
        if getattr(self, "_scored_keys", None) is None:
            self._scored_keys = [make().key for make in self.levels[self._first_real_level():]]
        return self._scored_keys

    @property
    def best_total(self) -> int | None:
        """Your best time on every level added up (from any sessions), once each has one."""
        return self.records.total(self.scored_keys())

    def start_from_title(self, tutorial: bool) -> None:
        """Title screen's Tutorial (or Level 1)."""
        self.start_level(0 if tutorial else self._first_real_level())

    def start_level(self, index: int) -> None:
        """Play a level: a title screen row, or the number keys (debug mode)."""
        self._daily_factory = self._custom_kind = None
        self.reset_level(index)
        self.screen = "game"

    # ---- the Daily Flight (daily.py): a generated level, the same for everyone each day

    @property
    def is_daily(self) -> bool:
        return self._daily_factory is not None and self._custom_kind == "daily"

    @property
    def is_random(self) -> bool:
        return self._daily_factory is not None and self._custom_kind == "random"

    @property
    def is_generated(self) -> bool:
        """A Daily or Random Flight (made by daily.py) rather than one of the levels."""
        return self._daily_factory is not None

    def daily_builder(self) -> daily.DailyBuilder:
        """Today's builder (a new one when the date changes)."""
        if self.daily is None or self.daily.day != date.today():
            self.daily = daily.DailyBuilder()
        return self.daily

    def play_daily(self) -> None:
        """The title's Daily Flight button (D): today's map, behind the cloud wipe."""
        builder = self.daily_builder()

        def go() -> None:
            day, par = builder.day, builder.finish()
            self._daily_factory = lambda: daily.make_level(day, par)
            self._custom_kind = "daily"
            self.reset_level()
            self.screen = "game"
        self.transition(go, ("DAILY FLIGHT", f"{builder.day.strftime('%A %b')} {builder.day.day}"))

    def play_random(self) -> None:
        """A Random Flight: a fresh practice map from the Daily Flight's generator (not
        scored). Its par is usually worked out already, while the last win card was up."""
        builder = self._next_random or daily.RandomBuilder()
        self._next_random = None

        def go() -> None:  # (any par still to work out happens while the cloud covers the screen)
            par = builder.finish()
            self._daily_factory = lambda: builder.make(par)
            self._custom_kind = "random"
            self.reset_level()
            self.screen = "game"
        self.transition(go, ("RANDOM FLIGHT", f"Map {builder.number}"))

    def _next(self) -> None:
        """The win card's third button / N: the next level, or another Random Flight after a
        Daily or Random one."""
        if self.is_generated:
            self.play_random()
        else:
            self.transition(self.next_level, self.level_caption(self.level_index + 1))

    # ---- screen changes behind the cloud wipe (game/fx.py)

    def transition(self, action, caption: tuple[str, str] | None = None) -> None:
        """Do `action` (change level or screen) behind a cloud wipe: it sweeps in, `action`
        runs while the screen is covered (showing `caption` if any), then it sweeps off.
        Input waits until it's done; a second request while one is playing is ignored."""
        if self._wipe is not None:
            return
        self._wipe = fx.Wipe(self.elapsed, action, caption)
        self.sfx.play("whoosh")

    def level_caption(self, index: int) -> tuple[str, str]:
        """What the wipe shows on its way into a level: ("LEVEL 3", "Thunder Green")."""
        if index >= len(self.levels):
            return ("THE END", "Thanks for playing!")
        name = self.levels[index]().name
        small, _, big = name.partition(": ")
        return (small.upper(), big or name)

    def play_level(self, index: int) -> None:
        """Start a level from the title or the win card, behind the cloud wipe."""
        self.transition(lambda: self.start_level(index), self.level_caption(index))

    def go_title(self) -> None:
        """Back to the title screen (from the credits)."""
        self.screen = "title"

    def show_credits(self, from_title: bool = False) -> None:
        """Roll the credits: after finishing the last level (your best total first), or from
        the title screen's Credits button (just the credits)."""
        self.credits_from_title = from_title
        self.screen = "credits"
        self.credits_at = self.elapsed
        if not from_title:
            self.sfx.play("win")

    def _first_real_level(self) -> int:
        """Index of Level 1 (the tutorial, if any, comes before it). Worked out once: it's
        asked several times a frame and would otherwise build the tutorial level each time."""
        if getattr(self, "_first_real", None) is None:
            self._first_real = 1 if self.levels and self.levels[0]().tutorial else 0
        return self._first_real

    def tutorial_finished(self) -> None:
        """Called by the tutorial when its last lesson is done."""
        if not self.over:
            self._win()

    def scripted_cat(self, edge: Edge) -> None:
        """The tutorial put a cat on `edge`: play its arrival like a random one."""
        self.cats[edge] = {"arrive": self.elapsed, "seed": random.random() * 6}
        self._popup("!", ACCENT_RED, ("cat", edge), dur=1.0)
        self.sfx.play("meow")
        self.status_message = f"A cat landed on {edge.node_a.name}-{edge.node_b.name}!"

    @property
    def stars(self) -> int:
        par = self.level.par_ticks
        if par is None:  # the tutorial: no par, no stars
            return 0
        if self.sim.tick <= par:
            return 3
        if self.sim.tick <= par * 1.5:
            return 2
        return 1

    def _compute_bounds(self) -> None:
        xs = [n.x for n in self.level.graph.nodes.values()]
        ys = [n.y for n in self.level.graph.nodes.values()]
        self._bounds = (min(xs), max(1.0, max(xs) - min(xs)), min(ys), max(1.0, max(ys) - min(ys)))

    # ---- the level's entrance: people drop onto their spots one hop at a time from You,
    #      and the lines draw themselves out between them

    def _plan_entrance(self) -> None:
        hops = {self.level.source: 0}
        frontier = [self.level.source]
        while frontier:
            nxt = []
            for node in frontier:
                for v in node.neighbours():
                    if v not in hops:
                        hops[v] = hops[node] + 1
                        nxt.append(v)
            frontier = nxt
        far = max(hops.values(), default=0) + 1
        ranked = sorted(self.level.graph.nodes.values(), key=lambda n: (hops.get(n, far), n.y))
        self._drop_at: dict[Node, float] = {}
        seen: dict[int, int] = {}
        for node in ranked:
            h = hops.get(node, far)
            seen[h] = seen.get(h, -1) + 1
            self._drop_at[node] = 0.12 + h * INTRO_HOP_DELAY + seen[h] * 0.035
        self._hops = hops
        self._landed: set[Node] = set()

    def _intro_person(self, node: Node) -> tuple[float, float]:
        """(pad scale 0..1, how far above their spot they still are, in pixels)."""
        age = self.elapsed - self.level_started - self._drop_at.get(node, 0.0)
        if age >= INTRO_DROP_SECONDS:
            return 1.0, 0.0
        pad = ease_out_back((age + 0.12) / 0.3) if age > -0.12 else 0.0
        return pad, (1.0 - ease_out_bounce(age / INTRO_DROP_SECONDS)) * 260

    def _edge_grow(self, edge: Edge) -> tuple[float, Node]:
        """How much of a line has drawn itself (0..1), and the end it grows from."""
        a, b = edge.node_a, edge.node_b
        start = a if self._drop_at.get(a, 0) <= self._drop_at.get(b, 0) else b
        age = self.elapsed - self.level_started - self._drop_at.get(start, 0.0) - INTRO_DROP_SECONDS * 0.55
        return max(0.0, min(1.0, age / EDGE_GROW_SECONDS)), start

    def _entrance_done(self) -> bool:
        return self.elapsed - self.level_started > max(self._drop_at.values(), default=0) + 0.8

    def _bump(self, node: Node, strength: float = 0.14) -> None:
        """Give a person a quick squash-and-stretch (pigeons landing on them, waking...)."""
        self._bumps[node] = (self.elapsed, strength)

    def _bump_scale(self, node: Node) -> tuple[float, float]:
        rec = self._bumps.get(node)
        if rec is None:
            return 1.0, 1.0
        k = (self.elapsed - rec[0]) / 0.36
        if k >= 1 or k < 0:
            if k >= 1:
                del self._bumps[node]
            return 1.0, 1.0
        squash = rec[1] * math.sin(k * math.pi * 2) * (1 - k)
        return 1.0 + squash * 0.7, 1.0 - squash

    def _update_idle(self, dt: float) -> None:
        """Now and then someone who isn't doing anything does a little hop on the spot, so the
        map never looks frozen between ticks (about one hop every 9 s each)."""
        if self.over or not self._entrance_done():
            return
        people = [n for n in self.level.graph.nodes.values() if not n.is_down and not n.processing]
        if people and self._fx_rng.random() < dt * len(people) / 9.0:
            self._idle_hops[self._fx_rng.choice(people)] = self.elapsed

    def _hold_step(self, key) -> None:
        """Step was pressed (Enter / → / the button): if it's held down, keep stepping."""
        if self.tutorial is None and not self.over:  # the tutorial counts its steps one by one
            self._step_hold = {"key": key, "since": self.elapsed, "last": self.elapsed}

    def _update_step_hold(self) -> None:
        """While Step is held: a step every HOLD_STEP_EVERY seconds, stopping by itself when
        something happens the player should look at (they press again to carry on)."""
        hold = self._step_hold
        if hold is None:
            return
        if self.over or self._wipe is not None or self.settings_open:
            self._step_hold = None
            return
        if self.elapsed - hold["since"] < HOLD_STEP_DELAY or self.elapsed - hold["last"] < HOLD_STEP_EVERY:
            return
        hold["last"] = self.elapsed
        self.step()
        self._flight_secs = HOLD_FLIGHT_SECONDS  # a repeat: fly fast to keep up
        if self._step_alert and not self.over:
            self._step_hold = None
            self.status_message += f"  (Stopped stepping: {self._step_alert}. Press Step again to go on.)"

    def _update_entrance(self) -> None:
        """As each person touches down in the level's entrance: a bump, a puff of dust and
        a plink (higher the further they are from You)."""
        if len(self._landed) == len(self._drop_at):
            return
        age = self.elapsed - self.level_started
        for node, at in self._drop_at.items():
            if node not in self._landed and age >= at + INTRO_DROP_SECONDS * 0.364:  # first touchdown
                self._landed.add(node)
                self._bump(node, 0.24)
                self._dust(node)
                self.sfx.play(f"land{min(5, self._hops.get(node, 5))}", 0.8)

    def _dust(self, node: Node, n: int = 6) -> None:
        """A little puff of dust kicked up round someone's feet."""
        rng = self._fx_rng
        for k in range(n):
            ang = math.pi + (k + rng.uniform(0.2, 0.8)) / n * math.pi  # out to the sides and up
            speed = rng.uniform(50, 95)
            self.particles.append({
                "anchor": ("feet", node), "start": self.elapsed, "life": rng.uniform(0.35, 0.55),
                "vx": math.cos(ang) * speed, "vy": math.sin(ang) * speed * 0.35, "grav": 60,
                "colour": (238, 230, 214), "sparkle": False, "size": rng.uniform(5, 8),
            })

    def layout_rects(self, width: int, height: int) -> tuple[pygame.Rect, pygame.Rect]:
        top_bar = pygame.Rect(16, 12, width - 32, 64)
        viewport = pygame.Rect(16, 88, width - 32, height - 106)
        return top_bar, viewport

    def node_pos(self, node: Node, viewport: pygame.Rect) -> tuple[float, float]:
        min_x, span_x, min_y, span_y = self._bounds
        pad_x, pad_top, pad_bottom = 96, 112, 62
        if self.level.tutorial:
            pad_bottom += TUTORIAL_CARD_SPACE  # keep the map clear of the lesson card
        usable_w = max(1, viewport.w - pad_x * 2)
        usable_h = max(1, viewport.h - pad_top - pad_bottom)
        return (
            viewport.x + pad_x + (node.x - min_x) / span_x * usable_w,
            viewport.y + pad_top + (node.y - min_y) / span_y * usable_h,
        )

    def hit_test(self, pos: tuple[int, int], viewport: pygame.Rect) -> tuple[Node | None, Edge | None]:
        mx, my = pos
        if not viewport.collidepoint(mx, my):
            return None, None
        for node in sorted(self.level.graph.nodes.values(), key=lambda n: n.y, reverse=True):
            nx, ny = self.node_pos(node, viewport)
            on_body = abs(mx - nx) <= 28 and (ny - 74) <= my <= (ny + 16)
            on_pad = ((mx - nx) / 36.0) ** 2 + ((my - ny) / 16.0) ** 2 <= 1.0
            if on_body or on_pad:
                return node, None
        best_edge, best_dist = None, 12.0
        for edge in self.level.graph.edges:
            ux, uy = self.node_pos(edge.node_a, viewport)
            vx, vy = self.node_pos(edge.node_b, viewport)
            d = dist_point_to_segment(mx, my, ux, uy, vx, vy)
            if d < best_dist:
                best_dist, best_edge = d, edge
        return None, best_edge

    # ---------------------------------------------------------- route drawing

    def draft_out(self) -> list[Node]:
        """The out leg shown while drawing."""
        return self.route

    def active_path(self) -> list[Node]:
        return self.ack_draw_route if self.drawing_back else self.route

    def goals(self) -> set[Node]:
        """Where the leg being drawn can finish: any HQ going out, You on the way back."""
        return {self.level.source} if self.drawing_back else set(self.level.dests)

    def _is_hq(self, node: Node) -> bool:
        return node in self.level.dests

    def _hq_names(self) -> str:
        names = [d.name for d in self.level.dests]
        return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " or " + names[-1]

    def valid_next_nodes(self) -> set[Node]:
        """While a route is being drawn, its finish line pulses."""
        if self.over or (not self.drawing_back and len(self.route) == 1):
            return set()
        return self.goals()

    def _waypoint_path(self, path: list[Node], node: Node, limit: bool = True) -> list[Node] | None:
        """Shortest way from the end of `path` to `node` without doubling back over
        people already on it (or passing through a finish unless it's the target), and
        (with `limit`) without a line that has no lane left. Going out, it prefers lines
        with room for two lanes, so the ACKs can come back the same way."""
        if self.drawing_back and self._is_hq(node):
            return None  # the acks head home: they never go via an HQ
        # never through an HQ that isn't the target (incl. other HQs on the way back)
        avoid = set(path[:-1]) | (self.goals() - {node}) | (set(self.level.dests) - {node})
        if not limit:
            return self._bfs(path[-1], {node}, avoid, set())
        counts = self._lane_counts()
        if self.drawing_back:  # the new route's own way out takes a lane too
            self._add_lanes(counts, self.route)
            return self._bfs(path[-1], {node}, avoid, self._full_edges(counts, 1))
        return (self._bfs(path[-1], {node}, avoid, self._full_edges(counts, 2))
                or self._bfs(path[-1], {node}, avoid, self._full_edges(counts, 1)))

    # ---- route limits: Level.route_limit routes in all, and at most Level.routes_per_line
    #      lanes on a line (each route's way out and its ACK way back are a lane each)

    def _plan_edges(self, plan: RoutePlan) -> set[Edge]:
        """Every line a route uses, going out or bringing ACKs home."""
        hops = list(zip(plan.nodes, plan.nodes[1:])) + list(zip(plan.back_nodes, plan.back_nodes[1:]))
        return {a.edge_to(b) for a, b in hops}

    @staticmethod
    def _add_lanes(counts: dict, path: list[Node]) -> dict:
        for a, b in zip(path, path[1:]):
            edge = a.edge_to(b)
            counts[edge] = counts.get(edge, 0) + 1
        return counts

    def _lane_counts(self, ignore: RoutePlan | None = None) -> dict[Edge, int]:
        """Lanes on each line: one per route leg (way out, ACK way back) that uses it."""
        counts: dict[Edge, int] = {}
        for plan in self.plans:
            if plan is not ignore:
                self._add_lanes(counts, plan.nodes)
                self._add_lanes(counts, plan.back_nodes)
        return counts

    def _full_edges(self, counts: dict[Edge, int], need: int = 1) -> set[Edge]:
        """Lines without room for `need` more lanes."""
        return {e for e, n in counts.items() if n + need > self.level.routes_per_line}

    def _overfull_edge(self, nodes: list[Node], back: list[Node], ignore: RoutePlan | None = None) -> Edge | None:
        """A line that would carry too many lanes with this round trip added, if any."""
        counts = self._add_lanes(self._add_lanes(self._lane_counts(ignore), nodes), back)
        return next((e for e, n in counts.items() if n > self.level.routes_per_line), None)

    def _routes_full(self) -> bool:
        return len(self.plans) >= self.level.route_limit

    def _no_way_message(self, path: list[Node], node: Node, back: bool) -> str:
        if self._waypoint_path(path, node, limit=False) is not None:
            return (f"Every way to {node.name} uses a full line: a line holds at most "
                    f"{self.level.routes_per_line} lanes.")
        return f"Can't reach {node.name}{' on the way back' if back else ' from here'} without doubling back."

    def preview_path(self) -> list[Node] | None:
        """The bit that would be added if you clicked the person under the mouse."""
        node = self.hovered_node
        path = self.active_path()
        if node is None or self.over or self.drag is not None or self.reboot_mode or self.halt_mode or node in path:
            return None
        if self.tutorial is not None and self.tutorial.blocked("draw", node):
            return None  # no preview of a click the tutorial won't allow
        return self._waypoint_path(path, node)

    def route_edges(self) -> set[Edge]:
        path = self.draft_out()
        return {a.edge_to(b) for a, b in zip(path, path[1:]) if a.edge_to(b) is not None}

    def _error(self, msg: str) -> None:
        """Something can't be done: a bonk and a big red toast on the map saying why."""
        self.sfx.play("fail")
        self.status_message = msg
        self.error_text, self.error_at = msg, self.elapsed

    def _tutorial_blocks(self, action: str, node: Node | None = None, edge: Edge | None = None,
                         leg: str | None = None) -> bool:
        """In the tutorial you can only do what the lesson asks: anything else is blocked
        with a nudge (bonk, the lesson card shakes and says what to do instead)."""
        if self.tutorial is None or self.over:
            return False
        why = self.tutorial.blocked(action, node, edge, leg)
        if why is None:
            return False
        self.tutorial.nudge(why)
        self._error("Not yet!  " + why)
        return True

    def _click_person(self, node: Node) -> None:
        if self._tutorial_blocks("draw", node):
            return
        self.selected_node = node
        self.selected_edge = None
        if not self.drawing_back and len(self.route) == 1 and self._routes_full():
            self._error(f"All {self.level.route_limit} routes are in use. Drag one to change it, "
                        "or click it and Delete it.")
            return
        if self.drawing_back:
            self._click_back(node)
        else:
            self._click_out(node)

    def _click_out(self, node: Node) -> None:
        if node in self.route:
            idx = self.route.index(node)
            if idx == len(self.route) - 1 and idx > 0:
                self.route.pop()
            else:
                self.route = self.route[: idx + 1]
            self.status_message = f"Route trimmed back to {self.route[-1].name}."
            return
        sub_path = self._waypoint_path(self.route, node)
        if sub_path is None:
            self._error(self._no_way_message(self.route, node, back=False))
            return
        self.route += sub_path[1:]
        self.sfx.play("click")
        if self._is_hq(node):
            self.drawing_back = True
            self.ack_draw_route = [node]
            self.sfx.play("save")
            self.status_message = (
                f"Way back for the acks: click {node.name} again to come back the same way, "
                f"or click people to choose a different way home. (Esc cancels.)"
            )
        else:
            self.status_message = (f"Route goes via {node.name}. Click more stops, or {self._hq_names()} to "
                                   "finish. (Esc cancels, Backspace undoes.)")

    def _click_back(self, node: Node) -> None:
        path = self.ack_draw_route
        if node is path[-1]:
            if len(path) == 1:
                self._finish_round_trip(None)  # clicked HQ again: same way back
            return
        if node in path:
            self.ack_draw_route = path[: path.index(node) + 1]
            self.status_message = f"Way back trimmed to {node.name}."
            return
        if self._is_hq(node):
            self._error(f"The acks can't go through {node.name}: routes never pass through another HQ. "
                        f"Click people to bring them home to {self.level.source.name}.")
            return
        sub_path = self._waypoint_path(path, node)
        if sub_path is None:
            self._error(self._no_way_message(path, node, back=True))
            return
        self.ack_draw_route = path + sub_path[1:]
        self.sfx.play("click")
        if node is self.level.source:
            self._finish_round_trip(self.ack_draw_route)
        else:
            self.status_message = f"Acks come home via {node.name}. Click {self.level.source.name} to finish."

    def _finish_round_trip(self, back: list[Node] | None) -> None:
        out = self.draft_out()
        if back is not None and back == out[::-1]:
            back = None
        full = self._overfull_edge(out, back if back is not None else out[::-1])
        if any(p.nodes == out and p.ack_route == back for p in self.plans):
            self._error("You already have that exact round trip.")
            return
        if full is not None:
            self._error(f"The ACKs can't come back that way: {full.node_a.name}-{full.node_b.name} would have "
                        f"more than {self.level.routes_per_line} lanes. Click people to pick another way home.")
            return
        if self._routes_full():
            self._error(f"All {self.level.route_limit} routes are in use on this level.")
        else:
            colour = self._free_colour()
            count = min(DEFAULT_ROUTE_COUNT, self.level.num_packets)
            self.plans.append(RoutePlan(list(out), count, colour, back))
            self._route_runs.append((self.plans[-1], self.elapsed))  # a spark races round it
            self.status_message = (
                f"Route {len(self.plans)} ready ({len(self.plans)}/{self.level.route_limit} routes). "
                "Send (Space), then Step (Enter)."
            )
            self._start_route_tips()
        self.sfx.play("save")
        self._reset_draft()

    def _start_route_tips(self) -> None:
        """Level 1, every time until it's been beaten on this PC (always in debug mode): once the
        first route exists, walk through a second route one short popup at a time (ROUTE_TIPS)."""
        if (self.route_tips is None and self.level.key == "park" and len(self.plans) == 1
                and self.level.route_limit > 1
                and ("park" not in self.records.levels or self.debug_mode)):  # debug: always, for testing
            self.route_tips = {"i": 0, "at": self.elapsed, "next": False, "sent": self._sends(), "progress": 0}

    def _sends(self) -> int:
        return sum(st.times_sent for st in self.sim.packets.values())

    def _tip_goto(self, i: int) -> None:
        if i >= len(ROUTE_TIPS):
            self.route_tips = None
            return
        if i != self.route_tips["i"]:
            self.sfx.play("save")
        self.route_tips.update(i=i, at=self.elapsed, next=False, sent=self._sends(), progress=self._draft_progress())

    def _draft_progress(self) -> int:
        """How far the route being drawn has got (clicks so far); goes down on Undo / Cancel."""
        if not (self.drawing_back or len(self.route) > 1):
            return 0
        return len(self.route) + (len(self.ack_draw_route) + 1 if self.drawing_back else 0)

    def _update_route_tips(self) -> None:
        """Move the tips along as the player does each thing (or presses Next)."""
        t = self.route_tips
        if t is None or self.over:
            return
        key = ROUTE_TIPS[t["i"]][0]
        two = len(self.plans) >= 2
        if key == "routes":
            if two:
                self._tip_goto(2)
            elif t["next"]:
                self._tip_goto(1)
        elif key == "draw":
            if two:
                self._tip_goto(2)
        elif key == "send":
            if self._sends() > t["sent"]:
                self._tip_goto(3)
        elif key == "delete":
            if len(self.plans) < 2:
                self._tip_goto(4)
        elif key in ("redraw", "undo", "finish"):
            drawing = self.drawing_back or len(self.route) > 1
            if two:
                self._tip_goto(len(ROUTE_TIPS))  # route saved: all done
                self.status_message = "That's routes sorted: make, use, delete and redraw. Good luck!"
            elif key == "redraw" and drawing:
                self._tip_goto(t["i"] + 1)
            elif key == "undo":
                if self._draft_progress() < t["progress"]:
                    self._tip_goto(t["i"] + 1)  # they undid (or cancelled): now finish it
                else:
                    t["progress"] = self._draft_progress()  # more stops clicked first: undo from there

    def _tip_suggest(self) -> Node | None:
        """Someone to send a new route through: off every current route, nearest the middle."""
        on = {n for p in self.plans for n in p.nodes}
        free = [n for n in self.level.graph.nodes.values()
                if n not in on and n is not self.level.source and not self._is_hq(n)]
        return min(free, key=lambda n: abs(n.y - self.level.source.y), default=None)

    def _tip_targets(self, btns: dict, vp: pygame.Rect) -> list[tuple]:
        kind = ROUTE_TIPS[self.route_tips["i"]][4]
        if kind == "stat" and "ROUTES" in self._stat_rects:
            return [("rect", self._stat_rects["ROUTES"])]
        if kind == "suggest" and self._tip_suggest() is not None:
            return [("node", self._tip_suggest())]
        if kind == "undo":
            return [("button", "draw_undo")] if "draw_undo" in btns else []
        if kind == "finish":  # whoever to click next to get the route saved
            if not (self.drawing_back or len(self.route) > 1):
                return [("node", self._tip_suggest())] if self._tip_suggest() is not None else []
            if self.drawing_back and len(self.ack_draw_route) > 1:  # a different way back: ends on You
                return [("node", self.level.source)]
            return [("node", self.level.dest)]
        if kind == "send":
            return [("button", "send")]
        if kind == "delete" and "delete" in btns:  # the route's card is open: its Delete button
            return [("button", "delete")]
        if kind == "delete" and self.plans:  # else the newest route's line
            segs = [sg for sg in self._lane_segments(vp) if sg[0] is self.plans[-1] and sg[1] == "out"]
            if segs:
                _, _, _, p0, p1 = segs[len(segs) // 2]
                return [("point", ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2))]
        return []

    def _tip_card(self, vp: pygame.Rect) -> tuple[pygame.Rect, list[str]]:
        """The current tip's card (placed clear of people) and its body text, wrapped."""
        i = self.route_tips["i"]
        _, _, text, label, _ = ROUTE_TIPS[i]
        sug = self._tip_suggest()
        hq = self.level.dest.name
        if self.drawing_back and len(self.ack_draw_route) > 1:
            finish_text = f"Click {self.level.source.name} to finish the way back - that saves it."
        elif self.drawing_back:
            finish_text = f"Click {hq} again to bring the ACKs back the same way - that saves it."
        elif len(self.route) > 1:
            finish_text = f"Keep going: click {hq}, then {hq} again to bring the ACKs back."
        else:
            finish_text = f"Back at the start - click {sug.name if sug else 'someone'} again, then {hq}, then {hq} again."
        text = text.format(finish_text=finish_text, limit=self.level.route_limit, used=len(self.plans), hq=hq,
                           suggest=sug.name if sug else "someone else")
        w = min(560, vp.w - 40)
        lines, line = [], ""
        for word in text.split(" "):
            cand = f"{line} {word}".strip()
            if self.font_tut_body.size(cand)[0] <= w - 40:
                line = cand
            else:
                lines.append(line)
                line = word
        lines.append(line)
        h = 18 + 18 + 32 + len(lines) * (self.font_tut_body.get_linesize() + 2) + 58
        return self._hint_card_rect(vp, w, h), lines

    def _draw_route_tips(self, surface: pygame.Surface, vp: pygame.Rect, btns: dict, mouse_pos) -> None:
        if self.route_tips is None or self.over or "tip_skip" not in btns:
            return
        for target in self._tip_targets(btns, vp):
            self._draw_tut_highlight(surface, vp, btns, target)
        i = self.route_tips["i"]
        _, title, _, label, _ = ROUTE_TIPS[i]
        card, lines = self._tip_card(vp)
        pop = ease_out_back(min(1.0, (self.elapsed - self.route_tips["at"]) / 0.35))
        draw_cartoon_panel(surface, card, bg=PANEL_BG, radius=14, shadow_offset=5)
        pygame.draw.rect(surface, ACCENT_GREEN, card, width=3, border_radius=14)
        x, y = card.x + 20, card.y + 16
        surface.blit(self.font_badge.render(f"TIP  ·  {i + 1}/{len(ROUTE_TIPS)}", True, ACCENT_GREEN), (x, y))
        head = self.font_tut_title.render(title, True, TEXT_PRIMARY)
        if pop < 1:
            head = pygame.transform.rotozoom(head, 0, max(0.2, pop))
        surface.blit(head, (x, y + 16))
        ly = y + 52
        for line in lines:
            surface.blit(self.font_tut_body.render(line, True, TEXT_PRIMARY), (x, ly))
            ly += self.font_tut_body.get_linesize() + 2
        for key in ("tip_next", "tip_skip"):
            if key in btns:
                btns[key].draw(surface, self.font_body if key == "tip_skip" else self.font_title,
                               btns[key].rect.collidepoint(mouse_pos))

    def _hint_card_rect(self, vp: pygame.Rect, w: int = 680, h: int = 206) -> pygame.Rect:
        """Where the tip card goes: of a handful of spots on the map, the one that covers no
        people (whole bodies) and as little of the lines as possible. Cached per level."""
        key = (vp.topleft, vp.size, id(self.level), w, h)
        cached = getattr(self, "_hint_rect_cache", None)
        if cached and cached[0] == key:
            return cached[1].copy()
        people = [pygame.Rect(0, 0, 110, 150) for _ in self.level.graph.nodes]
        for r, node in zip(people, self.level.graph.nodes.values()):
            x, y = self.node_pos(node, vp)
            r.midbottom = (int(x), int(y) + 40)
        lines = []
        for e in self.level.graph.edges:
            (ax, ay), (bx, by) = self.node_pos(e.node_a, vp), self.node_pos(e.node_b, vp)
            lines += [(ax + (bx - ax) * t / 20, ay + (by - ay) * t / 20) for t in range(21)]
        best = None
        for fx in (0.5, 0.3, 0.7, 0.22, 0.78):
            for fy in (0.88, 0.5, 0.15, 0.7, 0.32):
                card = pygame.Rect(0, 0, w, h)
                card.center = (int(vp.x + vp.w * fx), int(vp.y + vp.h * fy))
                card.clamp_ip(vp.inflate(-36, -36))
                cost = 1000 * sum(card.colliderect(r) for r in people) + sum(card.collidepoint(p) for p in lines)
                if best is None or cost < best[0]:
                    best = (cost, card)
        self._hint_rect_cache = (key, best[1])
        return best[1].copy()

    def _reset_draft(self) -> None:
        self.route = [self.level.source]
        self.ack_draw_route = []
        self.drawing_back = False

    def cancel_draft(self) -> None:
        if self.drawing_back or len(self.route) > 1:
            if self._tutorial_blocks("undo"):
                return
            self._reset_draft()
            self.status_message = "Drawing cancelled."

    def undo(self) -> None:
        if (self.drawing_back or len(self.route) > 1) and self._tutorial_blocks("undo"):
            return
        if self.drawing_back:
            if len(self.ack_draw_route) > 1:
                self.ack_draw_route.pop()
            else:
                self.drawing_back = False
                self.ack_draw_route = []
                self.route.pop()  # un-reach HQ
        elif len(self.route) > 1:
            self.route.pop()

    def plan_colour_for(self, packet: Packet) -> tuple[int, int, int] | None:
        trip = self.sim.trips.get(packet)
        if trip is None:
            return None
        for plan in self.plans:
            path = plan.back_nodes if trip.is_ack else plan.nodes
            if path == trip.route:
                return self.lane_colour(plan, "back" if trip.is_ack else "out")
        for plan in self.plans:  # pigeons still on a route's old path after a reroute
            if any(trip.route == h or trip.route == h[::-1] for h in plan.history):
                return plan.colour
        return None

    # ------------------------------------------------------------- rerouting

    @staticmethod
    def _bfs(start: Node, goals: set, avoid_nodes: set, avoid_edges: set) -> list[Node] | None:
        """Shortest path from start to any goal, skipping given people and lines."""
        from collections import deque
        prev: dict[Node, Node | None] = {start: None}
        queue = deque([start])
        while queue:
            u = queue.popleft()
            if u in goals and u is not start:
                path = [u]
                while prev[path[-1]] is not None:
                    path.append(prev[path[-1]])
                return path[::-1]
            for e in u.edges:
                v = e.other(u)
                if e in avoid_edges or v in prev or v in avoid_nodes:
                    continue
                prev[v] = u
                queue.append(v)
        return None

    def _cat_edges(self) -> set[Edge]:
        return {e for e in self.level.graph.edges if e.has_cat}

    def _splice(self, path: list[Node], i: int, via: Node, full: frozenset = frozenset()) -> list[Node] | None:
        """A new version of `path` that goes through `via`, for dragging hop i onto them.

        Keeps as much of the old route as it can: bends at hop i if possible, else at
        an earlier hop, else takes the shortest simple path start -> via -> end.
        Cat-free lines are preferred; lines in `full` (already carrying the most routes
        allowed) are never used. Returns `path` unchanged if it already visits `via`
        at/before the dragged hop, None if no simple path through `via` exists.
        Cached (the drag preview asks every frame)."""
        cats = self._cat_edges()
        key = (tuple(path), i, via, frozenset(cats), frozenset(full))
        if key not in self._splice_cache:
            if len(self._splice_cache) > 256:
                self._splice_cache.clear()
            result = None
            for avoid in (cats | full, set(full)) if cats - full else (set(full),):
                result = self._splice_avoiding(path, i, via, avoid)
                if result is not None:
                    break
            self._splice_cache[key] = result
        return self._splice_cache[key]

    def _splice_avoiding(self, path: list[Node], i: int, via: Node, avoid: set) -> list[Node] | None:
        """The smallest change to `path` that takes it through `via`, for dragging hop i
        (path[i] -> path[i+1]) onto them. Every candidate swaps a stretch path[k..j]
        that contains the dragged hop (k <= i < j) for a detour through `via`. The
        winner changes the fewest lines (so dropping a hop onto someone linked to both
        its ends swaps just that hop), then stays closest to the dragged hop, then is
        shortest. Lines in `avoid` are never used; other HQs are never relays."""
        n = len(path)
        others = set(self.level.dests) - set(path)
        old_hops = {frozenset(h) for h in zip(path, path[1:])}
        cands: list[tuple] = []

        def add(new: list[Node] | None, k: int, j: int) -> None:
            if new is None or len(set(new)) != len(new) or new == path:
                return
            changed = len({frozenset(h) for h in zip(new, new[1:])} ^ old_hops)
            cands.append((changed, abs(k - i) + abs(j - (i + 1)), len(new), new))

        if via in others:  # dropped on another HQ: the trip out now ends there instead
            if not self._is_hq(path[-1]):
                return None  # a way back has to start from the HQ it left
            for k in range(i + 1):
                sub = self._bfs(path[k], {via}, set(path[:k]) | (others - {via}), avoid)
                add(path[:k] + sub if sub else None, k, n - 1)
        elif via in path:
            m = path.index(via)
            if m in (i, i + 1):
                return path  # already on this hop
            if m > i + 1:  # a later stop: cut across to them from the dragged hop (or before)
                for k in range(i + 1):
                    sub = self._bfs(path[k], {via}, set(path[:k]) | set(path[m + 1:]) | others, avoid)
                    add(path[:k] + sub + path[m + 1:] if sub else None, k, m)
            else:  # an earlier stop: cut across from them to after the dragged hop
                for j in range(i + 1, n):
                    sub = self._bfs(via, {path[j]}, set(path[:m]) | set(path[j + 1:]) | others, avoid)
                    add(path[:m] + sub + path[j + 1:] if sub else None, m, j)
        else:
            for k in range(i + 1):
                for j in range(i + 1, n):
                    blocked = set(path[:k]) | set(path[j + 1:]) | others
                    sub1 = self._bfs(path[k], {via}, blocked, avoid)
                    if not sub1:
                        continue
                    sub2 = self._bfs(via, {path[j]}, blocked | set(sub1[:-1]), avoid)
                    add(path[:k] + sub1 + sub2[1:] + path[j + 1:] if sub2 else None, k, j)
        if not cands:
            return None
        return min(cands, key=lambda c: c[:3])[3]

    def _apply_route_change(self, plan: RoutePlan, leg: str, new: list[Node]) -> int:
        """Swap in a new out/back path for `plan` and move pigeons that can still take it."""
        if leg == "out":
            old = plan.nodes
            if new == old:
                return 0
            plan.history.append(old)
            plan.nodes = new
            if plan.ack_route is not None and plan.ack_route[0] is not new[-1]:
                plan.ack_route = None  # now ends at another HQ: acks come home the same way
            moved = self.sim.reroute(old, new, is_ack=False)
            if plan.ack_route is None:  # "same way back" follows the new path home
                moved += self.sim.reroute(old[::-1], new[::-1], is_ack=True)
        else:
            old = plan.back_nodes
            if new == old:
                return 0
            plan.history.append(old)
            plan.ack_route = None if new == plan.nodes[::-1] else new
            moved = self.sim.reroute(old, new, is_ack=True)
        self.sfx.play("save")
        return moved

    def _plan_cat_edges(self, plan: RoutePlan) -> set[Edge]:
        return self._plan_edges(plan) & self._cat_edges()

    def _leg_full_edges(self, plan: RoutePlan, leg: str) -> frozenset:
        """Lines a new path for this leg of `plan` can't use: no lane left for it (or for
        it and its ACKs, when they come back the same way)."""
        counts = self._lane_counts(ignore=plan)
        if leg == "out" and plan.ack_route is None:
            return frozenset(self._full_edges(counts, 2))  # the ACKs follow it home
        self._add_lanes(counts, plan.back_nodes if leg == "out" else plan.nodes)
        return frozenset(self._full_edges(counts, 1))

    def _lane_segments(self, vp: pygame.Rect) -> list[tuple]:
        """Every drawn route lane: (plan, leg, hop index, p0, p1), p0 -> p1 in the direction
        pigeons travel. Every route has an out lane and an ACK lane ("back", even when it's
        the same way back); lanes sharing a line sit side by side. Shared by draw + hit test."""
        shared: dict[Edge, list[tuple[RoutePlan, str, int, Node]]] = {}
        for plan in self.plans:
            legs = [("out", plan.nodes), ("back", plan.back_nodes)]  # ACK lane always shown
            for leg, path in legs:
                for i, (a, b) in enumerate(zip(path, path[1:])):
                    shared.setdefault(a.edge_to(b), []).append((plan, leg, i, a))
        segs = []
        self._lane_width = {}
        self._lane_band: dict[Edge, float] = {}  # half-width of each line's band of lanes
        for edge, users in shared.items():
            ux, uy = self.node_pos(edge.node_a, vp)
            vx, vy = self.node_pos(edge.node_b, vp)
            length = math.hypot(vx - ux, vy - uy) or 1.0
            nx, ny = -(vy - uy) / length, (vx - ux) / length
            # Busy lines squeeze: the whole band of lanes never gets wider than LINE_BAND_MAX
            pitch = min(LANE_GAP, LINE_BAND_MAX / len(users))
            width = max(LANE_MIN_W, min(LANE_W, round(pitch) - 5))
            self._lane_band[edge] = (len(users) - 1) / 2 * pitch + width / 2 + 3
            for j, (plan, leg, i, start) in enumerate(users):
                self._lane_width[(plan, leg, i)] = width
                off = (j - (len(users) - 1) / 2) * pitch
                pa = (ux + nx * off, uy + ny * off)
                pb = (vx + nx * off, vy + ny * off)
                segs.append((plan, leg, i, pa, pb) if start is edge.node_a else (plan, leg, i, pb, pa))
        return segs
    def _lane_at(self, pos: tuple[int, int], vp: pygame.Rect) -> tuple | None:
        best, best_d = None, 14.0
        for plan, leg, i, p0, p1 in self._lane_segments(vp):
            if math.dist(pos, p0) < 34 or math.dist(pos, p1) < 34:
                continue  # near a person: that's a person click
            d = dist_point_to_segment(pos[0], pos[1], *p0, *p1)
            if d < best_d:
                best, best_d = (plan, leg, i), d
        return best

    def _cat_at(self, pos: tuple[int, int], vp: pygame.Rect) -> Edge | None:
        for edge in self.cats:
            if edge.has_cat:
                sx, sy = self._cat_seat(edge, vp)
                if math.dist(pos, (sx, sy + 6)) < 30:
                    return edge
        return None

    def _leg_path(self, plan: RoutePlan, leg: str) -> list[Node]:
        return plan.nodes if leg == "out" else plan.back_nodes

    # ------------------------------------------------------------- actions

    def planned_send(self) -> int:
        """How many pigeons Send would launch right now."""
        return min(sum(p.count for p in self.plans), len(self.sim.unsent))

    def send_all(self, only: RoutePlan | None = None) -> None:
        """Send every route its own count of pigeons (never-sent first, then the oldest
        un-acked; a route set to 0 sits out), or just `only` (its card's Send button)."""
        if self.over or self._tutorial_blocks("send"):
            return
        if not self.plans:
            self._error("Draw a route first: click HQ (or anyone you want to go via) on the map.")
            return
        plans = [only] if only is not None else self.plans
        if not any(p.count for p in plans):
            self._error("Every route is set to send 0 pigeons. Click a route and press + first."
                        if only is None else f"Route {self.plans.index(only) + 1} is set to 0 pigeons: press + first.")
            return
        if not self.sim.unsent:
            return
        total = used = 0
        for plan in plans:
            if plan.count:
                n = self.sim.send(plan.nodes, plan.count, ack_route=plan.ack_route)
                plan.sent += n
                total += n
                used += n > 0
        if total:
            self.sfx.play("send")
            self._popup(f"{total} pigeon{'s' if total != 1 else ''} away!", ACCENT_AMBER,
                        ("node", self.level.source))
            self._dust(self.level.source, 5)  # a flurry as they take off
            self._bump(self.level.source, 0.12)
            where = (f"Route {self.plans.index(plans[0]) + 1}" if used == 1 and len(plans) == 1
                     else f"{used} route{'s' if used != 1 else ''}")
            self.status_message = f"{total} pigeon{'s' if total != 1 else ''} queued on {where}. Step (Enter) to fly."

    def change_plan_count(self, plan: RoutePlan, delta: int) -> None:
        if self._tutorial_blocks("count"):
            return
        plan.count = max(0, min(self.level.num_packets, plan.count + delta))  # 0: sits out Send

    def remove_plan(self, plan: RoutePlan) -> None:
        """Delete a route (select it on the map, then Delete or X). Its pigeons already
        flying carry on."""
        if self._tutorial_blocks("delete"):
            return
        n = self.plans.index(plan) + 1
        self.plans.remove(plan)
        self._route_poofs.append((plan, self.elapsed))  # its lanes shrink away in a puff
        for a, b in zip(plan.nodes, plan.nodes[1:]):
            for k in (0.33, 0.66):
                self.particles.append({
                    "anchor": ("between", (a, b, k)), "start": self.elapsed, "life": 0.5,
                    "vx": self._fx_rng.uniform(-30, 30), "vy": self._fx_rng.uniform(-50, -20), "grav": 40,
                    "colour": lerp_colour(plan.colour, (255, 255, 255), 0.5), "sparkle": False,
                    "size": self._fx_rng.uniform(6, 10)})
        if self.selected_plan is plan:
            self.selected_plan = None
        self.hover_lane = None
        self.sfx.play("delete")
        self.status_message = (f"Removed Route {n} ({len(self.plans)}/{self.level.route_limit} routes). "
                               "Its pigeons already flying carry on.")

    def toggle_halt_mode(self) -> None:
        """H / the Halt button: arm (or disarm) halt mode; the next person clicked holds
        their pigeons for one step."""
        if self.over or (not self.halt_mode and self._tutorial_blocks("halt_mode")):
            return
        self.halt_mode = not self.halt_mode
        self.reboot_mode = False
        self.status_message = (
            "Halt: click the person who should hold their pigeons for one step (H or right-click to cancel)."
            if self.halt_mode else "Halt cancelled.")

    def halt(self, node: Node) -> None:
        """Halt `node` for one more step (halt mode's click); halts stack."""
        if self._tutorial_blocks("halt", node):
            return  # stays armed, so they can click the right person
        self.halt_mode = False
        steps = self.sim.halt(node)
        self.sfx.play("click")
        self._popup("HALT!" if steps == 1 else f"HALT x{steps}", ACCENT_RED, ("node", node))
        self.status_message = (
            f"{node.name} will hold their pigeons for the next step, then carry on. (Halt them again to add a step.)"
            if steps == 1 else
            f"{node.name} will hold their pigeons for the next {steps} steps, then carry on.")

    def toggle_reboot_mode(self) -> None:
        """R / B / the Reboot button: arm (or disarm) reboot mode; the next person
        clicked gets a reboot pigeon."""
        if self.over or (not self.reboot_mode and self._tutorial_blocks("reboot_mode")):
            return
        self.reboot_mode = not self.reboot_mode
        self.halt_mode = False
        self.status_message = (
            "Awaken: click someone asleep to send them a wake-up pigeon (R or right-click to cancel)."
            if self.reboot_mode else "Awaken cancelled.")

    def reboot(self, node: Node, path: list[Node] | None = None) -> None:
        """Send a wake-up pigeon to `node` (awaken mode's click). With several of your
        routes passing them and no `path` given, a little card asks which way to send it."""
        if self._tutorial_blocks("reboot", node):
            return  # stays armed, so they can click the right person
        # Mistakes leave awaken mode armed, so the right person can be clicked next
        if node is self.level.source or self._is_hq(node):
            self._error(f"{node.name} never falls asleep.")
            return
        if not node.is_down:
            self._error(f"{node.name} is awake! Only people who are asleep can be awakened.")
            return
        if node.reboot_pending:
            self._error(f"A wake-up pigeon is already on its way to {node.name}.")
            return
        if path is None:
            options = self.reboot_options(node)
            if not options:
                self._error(f"No route goes through {node.name}. Wake-up pigeons fly down your routes: "
                            "draw or drag one through them.")
                return
            if len(options) > 1:  # several ways to get there: the player picks
                self.wake_choice = (node, options)
                self.status_message = f"Which way should the wake-up pigeon fly to {node.name}? Pick a route."
                return
            path = options[0][1]
        self.wake_choice = None
        sleeper = next((n for n in path[1:-1] if n.is_down), None)
        if sleeper is not None:
            self._error(f"{sleeper.name} is asleep on the way to {node.name}: awaken {sleeper.name} first.")
            return
        self.reboot_mode = False
        self.sim.reboot(node, path)
        self.sfx.play("reboot")
        self._popup("WAKE-UP SENT", ACCENT_AMBER, ("node", self.level.source))
        self.status_message = (
            f"Wake-up pigeon heading for {node.name} down your route. It skips every queue and always "
            "works when it gets there. Step to fly it."
        )

    def reboot_options(self, node: Node) -> list[tuple[str, list[Node], RoutePlan]]:
        """Every way a wake-up pigeon can fly to `node` down one of your routes: (label,
        path from You, route). A route's way out, and its own ACK way back flown backwards."""
        options, seen = [], set()
        for k, plan in enumerate(self.plans):
            legs = [(f"Route {k + 1}", plan.nodes)]
            if plan.ack_route is not None:
                legs.append((f"Route {k + 1} ACK way", plan.back_nodes[::-1]))
            for label, path in legs:
                if node in path:
                    way = path[: path.index(node) + 1]
                    if tuple(way) not in seen:
                        seen.add(tuple(way))
                        options.append((label, way, plan))
        return options

    def reboot_path(self, node: Node) -> list[Node] | None:
        """The best way to `node`, for hints: fewest sleepers on the way, then fewest hops."""
        options = self.reboot_options(node)
        if not options:
            return None
        return min((p for _, p, _ in options), key=lambda p: (sum(1 for n in p[1:-1] if n.is_down), len(p)))

    def _wake_buttons(self, vp: pygame.Rect) -> dict[str, Button]:
        """The "wake X via ..." card's buttons, next to the sleeper."""
        self._wake_card = None
        if not self.wake_choice or self.over:
            return {}
        node, options = self.wake_choice
        nx, ny = self.node_pos(node, vp)
        labels = [f"{label}  ·  {len(path) - 1} hop{'s' if len(path) != 2 else ''}"
                  + ("  (someone asleep)" if any(n.is_down for n in path[1:-1]) else "")
                  for label, path, _ in options]
        title_w = self.font_heading.size(f"Wake {node.name} via...")[0]
        bw = max(max(self.font_body.size(t)[0] for t in labels) + 34, title_w + 4)
        card = pygame.Rect(0, 0, bw + 24, 44 + len(options) * 38 + 36)
        card.midbottom = (int(nx), int(ny) - 96)
        if card.top < vp.top + 8:
            card.midtop = (int(nx), int(ny) + 50)
        card.clamp_ip(vp.inflate(-10, -10))
        self._wake_card = card
        btns = {}
        for k, ((label, path, plan), text) in enumerate(zip(options, labels)):
            asleep_on_way = any(n.is_down for n in path[1:-1])
            btns[f"wake_{k}"] = Button(pygame.Rect(card.x + 12, card.y + 38 + k * 38, bw, 32),
                                       text,
                                       not asleep_on_way, plan.colour)
        btns["wake_cancel"] = Button(pygame.Rect(card.x + 12, card.bottom - 40, bw, 28), "Cancel", True, ACCENT_RED)
        return btns

    def _draw_wake_card(self, surface: pygame.Surface, btns: dict, mouse) -> None:
        if self._wake_card is None or not self.wake_choice:
            return
        node = self.wake_choice[0]
        card = self._wake_card
        draw_cartoon_panel(surface, card, bg=PANEL_BG, radius=12, shadow_offset=4)
        pygame.draw.rect(surface, ACCENT_AMBER, card, width=3, border_radius=12)
        title = self.font_heading.render(f"Wake {node.name} via...", True, ACCENT_AMBER)
        surface.blit(title, (card.x + 14, card.y + 12))
        for key, b in btns.items():
            if key.startswith("wake_"):
                b.draw(surface, self.font_body, b.rect.collidepoint(mouse))

    def _draw_wake_preview(self, surface: pygame.Surface, vp: pygame.Rect) -> None:
        """While choosing, the hovered option's path traced in amber on the map."""
        if not self.wake_choice or self._wake_hover is None:
            return
        _, options = self.wake_choice
        path = options[self._wake_hover][1]
        for a, b in zip(path, path[1:]):
            p0, p1 = self.node_pos(a, vp), self.node_pos(b, vp)
            pygame.draw.line(surface, OUTLINE, p0, p1, 12)
            draw_dashed_line(surface, ACCENT_AMBER, p0, p1, 7, dash=14, gap=6, offset=self.elapsed * 50)

    def step(self) -> None:
        """Advance one tick (two in sigeon pex mode)."""
        if self.over or self._tutorial_blocks("step"):
            return
        self._step_alert = ""  # (set by either half of a sigeon pex double step)
        for _ in range(2 if self.pex_mode else 1):
            self._step_once()

    def _step_once(self) -> None:
        if self.over:
            return
        awake = {n for n in self.level.graph.nodes.values() if not n.is_down}
        arriving = {dest for e in self.level.graph.edges for _, dest in e.in_transit}
        self.sim.step()
        for node in arriving:  # pigeons landing on someone: they bob under the weight
            if not node.is_down:
                self._bump(node, 0.1)
        self.since_step = 0.0
        self._flight_secs = PIGEON_FLIGHT_SECONDS  # (a held repeat speeds it up after; never changes mid-flight)
        fell_asleep = [n for n in awake if n.is_down]
        self.sfx.play("step")
        events: list[str] = []

        # Cats snatching pigeons (one cat per line, may grab several)
        prey: dict[Edge, list] = {}
        for edge, packet, dest, is_ack, index in self.sim.edge_losses:
            t = max(0.12, 0.82 - index * 0.09)  # where _draw_packet_pigeon had it hovering
            prey.setdefault(edge, []).append((edge.other(dest), dest, t, is_ack, packet.number))
        for edge, caught in prey.items():
            self.pounces.append({"edge": edge, "start": self.elapsed, "prey": caught})
        if prey:
            self.shake = max(self.shake, 9.0)
            self.sfx.play("chomp")
            n = len(self.sim.edge_losses)
            events.append(f"a cat snatched {n} pigeon{'s' if n != 1 else ''}")
            self._step_alert = "a cat snatched a pigeon"

        # Cats finishing their shift (after any last pounce)
        for edge in self.sim.cats_left:
            self.cats.pop(edge, None)
            delay = POUNCE_SECONDS if edge in prey else 0.0
            self.cat_exits.append({"edge": edge, "start": self.elapsed + delay})

        # New cats
        for edge in self.sim.new_cats:
            self.cats[edge] = {"arrive": self.elapsed, "seed": random.random() * 6}
            self._popup("!", ACCENT_RED, ("cat", edge), dur=1.0)
        if self.sim.new_cats:
            self.sfx.play("meow")
            on_routes = [i + 1 for i, p in enumerate(self.plans) if self._plan_cat_edges(p) & set(self.sim.new_cats)]
            if on_routes:
                events.append(f"a cat landed on Route {', '.join(map(str, on_routes))}!")
                self._step_alert = "a cat landed on your route"
            else:
                names = ", ".join(f"{e.node_a.name}-{e.node_b.name}" for e in self.sim.new_cats)
                events.append(f"cat spotted on {names}")

        # Deliveries and acks
        if self.sim.new_deliveries:
            per_hq: dict[Node, int] = {}
            for hq in self.sim.new_delivery_hqs:
                per_hq[hq] = per_hq.get(hq, 0) + 1
            for hq, n in per_hq.items():
                self._popup(f"+{n} delivered", ACCENT_BLUE, ("node", hq))
                self._bump(hq, 0.2)
                self._burst(("node", hq), ACCENT_BLUE, 8, sparkle=True)
            self.sfx.play("deliver")
        if self.sim.new_acks:
            n = len(self.sim.new_acks)
            for k, num in enumerate(self.sim.new_acks):  # each flies up to its chip, which pops as it lands
                start = self.elapsed + k * 0.07
                self._ack_fliers.append({"num": num, "start": start})
                self.ack_flash[num] = start + ACK_FLY_SECONDS
            self._popup(f"+{n} ACK{'S' if n != 1 else ''}!", ACCENT_GREEN, ("node", self.level.source), big=True)
            self._burst(("node", self.level.source), ACCENT_GREEN, 14, sparkle=True)
            self._bump(self.level.source, 0.22)
            self.sfx.play("ack")
            left = self.sim.num_packets - len(self.sim.acked)
            for key, hit in (("one", left == 1 and self.sim.num_packets > 2),
                             ("half", left <= self.sim.num_packets // 2 and left > 1)):
                if hit and key not in self._milestones_done and not self.level.tutorial:
                    self._milestones_done.add(key)
                    if key == "one":
                        self._milestones_done.add("half")
                    self._milestone = ("ONE TO GO!" if key == "one" else "HALFWAY THERE!", self.elapsed)
                    self.sfx.play("star0", 0.7)
                    break
            events.append(f"{n} ack{'s' if n != 1 else ''} home")

        # People falling asleep (crashing)
        for node in fell_asleep:
            self._popup("Zzz... ASLEEP", ASLEEP_COL, ("node", node))
            events.append(f"{node.name} fell asleep (Awaken them: R, then click them)")
        if fell_asleep:
            self.sfx.play("sleep")
            self._step_alert = f"{fell_asleep[0].name} fell asleep"

        # Reboot results
        for node in self.sim.reboot_results:
            self._popup("AWAKE!", ACCENT_GREEN, ("node", node))
            self._bump(node, 0.3)
            self._burst(("node", node), ACCENT_AMBER, 16, sparkle=True)
            self.sfx.play("online")
            events.append(f"{node.name} is awake again")

        if events:
            text = "; ".join(events)
            self.status_message = f"Tick {self.sim.tick}: " + text + ("" if text.endswith(("!", ".")) else ".")

        if self.sim.won and (self.tutorial is None or self.tutorial.finished):
            self._win()

    def _win(self) -> None:
        self.over = True
        self.beat_at = self.elapsed            # "ALL HOME!" first...
        self.won_at = self.elapsed + WIN_BEAT  # ...then the card (everything on it times from here)
        self._step_hold = None
        self._win_fx = {"stars": set(), "stamp": False, "count": 0, "count_at": -99.0}
        self._fireworks: list[dict] = []
        self._next_rocket = self.elapsed + 0.9
        self._prev_best = self.records.levels.get(self.level.key, {}).get("ticks")
        if self.is_generated:  # after a Daily / Random Flight, the next random map gets worked out
            self._next_random = self._next_random or daily.RandomBuilder()
        if not self.level.tutorial and not self.is_random:  # score it (Random Flights are practice)
            if not self._skipped:  # time it, and keep the level's best time up to date
                before = self.best_total
                self.new_best = self.records.record_level(self.level.key, self.sim.tick)
                after = self.best_total  # every level done: did the total of bests go down?
                self.new_best_total = after is not None and (before is None or after < before)
        self.confetti = []
        self.music.duck()  # let the fanfare through
        self.sfx.play("win")

    def skip_level(self) -> None:
        """Ctrl+S: act as if the level was just completed (debug/demo shortcut)."""
        if self.over:
            return
        self.sim.force_win()
        self.status_message = "Level skipped (Ctrl+S): skips aren't timed, so no best time for this one."
        self._skipped = True
        self._win()

    # --------------------------------------------------------------- input

    def buttons(self, top_bar: pygame.Rect, size: tuple[int, int]) -> dict[str, Button]:
        planned = self.planned_send()
        send_label, send_w = "Send", 110
        live = not self.over
        y, x = top_bar.y + 14, top_bar.right - 14
        btns: dict[str, Button] = {}
        for key, w, label, enabled, accent in (
            ("settings", 104, "Close" if self.settings_open else "Settings", True,
             ACCENT_CYAN if self.settings_open else ACCENT_BLUE),
            ("reboot", 86, "Cancel" if self.reboot_mode else "Awaken", live,
             ACCENT_RED if self.reboot_mode else ACCENT_AMBER),
            ("halt", 70, "Cancel" if self.halt_mode else "Halt", live,
             ACCENT_RED if self.halt_mode else ACCENT_AMBER),
            ("step", 70, "Step", live, ACCENT_CYAN),
            ("send", send_w, send_label, live and planned > 0, ACCENT_GREEN),
        ):
            x -= w
            btns[key] = Button(pygame.Rect(x, y, w, 36), label, enabled, accent)
            x -= 8
        btns.update(self._route_popup(self.layout_rects(*size)[1]))
        if self.route_tips is not None and not self.over:
            card, _ = self._tip_card(self.layout_rects(*size)[1])
            label = ROUTE_TIPS[self.route_tips["i"]][3]
            if label:
                btns["tip_next"] = Button(pygame.Rect(card.right - 20 - 130, card.bottom - 16 - 38, 130, 38),
                                          label, True, ACCENT_GREEN)
            btns["tip_skip"] = Button(pygame.Rect(card.x + 20, card.bottom - 16 - 30, 100, 30), "Skip tips",
                                      True, PANEL_BORDER)
        btns.update(self._wake_buttons(self.layout_rects(*size)[1]))
        drawing = self.drawing_back or len(self.route) > 1
        if drawing and not self.over and (self.tutorial is None or self.tutorial.blocked("undo") is None):
            vp = self.layout_rects(*size)[1]  # while drawing: a way out, right there on the map
            btns["draw_cancel"] = Button(pygame.Rect(vp.x + 14, vp.y + 14, 160, 36), "✕ Cancel  (Esc)", True, ACCENT_RED)
            btns["draw_undo"] = Button(pygame.Rect(vp.x + 182, vp.y + 14, 210, 36), "↶ Undo  (Backspace)", True, ACCENT_BLUE)
        if self.settings_open:
            btns.update(self._settings_buttons(btns["settings"].rect))
        if self.over and self.elapsed >= self.won_at:  # (not during the ALL HOME! beat before the card)
            w, h = size
            last = self.level_index + 1 >= len(self.levels)
            bw, gap = 156, 12  # Replay · Menu · Next, across the win card
            last = last and not self.is_generated
            x0 = w // 2 - (3 * bw + 2 * gap) // 2
            btns["replay"] = Button(pygame.Rect(x0, h // 2 + 96, bw, 46), "Replay (R)", True, ACCENT_BLUE)
            btns["win_menu"] = Button(pygame.Rect(x0 + bw + gap, h // 2 + 96, bw, 46), "Menu", True, ACCENT_AMBER)
            btns["next"] = Button(pygame.Rect(x0 + 2 * (bw + gap), h // 2 + 96, bw, 46),
                                  "Random map  ▸" if self.is_daily else "Another map  ▸" if self.is_random
                                  else "Credits  ▸" if last else "Next  →", True, ACCENT_GREEN)
        return btns

    def _settings_panel(self, anchor: pygame.Rect) -> pygame.Rect:
        panel = pygame.Rect(0, 0, 280, 236)
        panel.topright = (anchor.right, anchor.bottom + 10)
        return panel

    def _settings_buttons(self, anchor: pygame.Rect, on_title: bool = False) -> dict[str, Button]:
        """The Settings menu's controls, in a card under the Settings button. On the title
        screen it's sound, volume and Debug mode (no level to restart or leave)."""
        p = self._settings_panel(anchor)
        x, w = p.x + 16, p.w - 32
        confirming = self.elapsed - self._menu_confirm_at < 3.0
        snd = self.sfx.enabled
        if on_title:
            return {
                "set_mute": Button(pygame.Rect(p.right - 16 - 96, p.y + 44, 96, 30),
                                   "Off" if self.sfx.muted else "On", snd,
                                   ACCENT_RED if self.sfx.muted else ACCENT_GREEN),
                "set_vol_minus": Button(pygame.Rect(p.right - 16 - 96, p.y + 84, 30, 30), "-", snd and not self.sfx.muted),
                "set_vol_plus": Button(pygame.Rect(p.right - 16 - 30, p.y + 84, 30, 30), "+", snd and not self.sfx.muted),
                "set_debug": Button(pygame.Rect(p.right - 16 - 96, p.y + 132, 96, 30),
                                    "On" if self.debug_mode else "Off", True,
                                    ACCENT_AMBER if self.debug_mode else ACCENT_BLUE),
            }
        return {
            "set_mute": Button(pygame.Rect(p.right - 16 - 96, p.y + 44, 96, 30),
                               "Off" if self.sfx.muted else "On", snd,
                               ACCENT_RED if self.sfx.muted else ACCENT_GREEN),
            "set_vol_minus": Button(pygame.Rect(p.right - 16 - 96, p.y + 84, 30, 30), "-", snd and not self.sfx.muted),
            "set_vol_plus": Button(pygame.Rect(p.right - 16 - 30, p.y + 84, 30, 30), "+", snd and not self.sfx.muted),
            "set_restart": Button(pygame.Rect(x, p.y + 130, w, 34), "Restart level", True, ACCENT_BLUE),
            "set_menu": Button(pygame.Rect(x, p.y + 172, w, 34),
                               "Sure? This level is lost - click again" if confirming else "Return to menu",
                               True, ACCENT_RED),
        }

    def escape(self) -> None:
        """Esc backs out of whatever's going on, one thing at a time: Settings, the "wake
        via" card, awaken / halt mode, a dragged line, drawing a route, a picked route.
        With nothing to back out of it opens Settings (which has Return to menu)."""
        if self.settings_open:
            self.settings_open = False
        elif self.wake_choice:
            self.wake_choice = None
            self.status_message = "Awaken cancelled."
        elif self.reboot_mode:
            self.toggle_reboot_mode()
        elif self.halt_mode:
            self.toggle_halt_mode()
        elif self.drag is not None:
            self.drag = None
        elif self.drawing_back or len(self.route) > 1:
            self.cancel_draft()
        elif self.selected_plan is not None:
            self.selected_plan = None
        else:
            self.settings_open = True
            self._menu_confirm_at = -99.0

    def return_to_menu(self) -> None:
        """Back to the title screen (the level in progress is dropped)."""
        self.settings_open = False
        self._menu_confirm_at = -99.0
        self.reboot_mode = self.halt_mode = False
        self.screen = "title"

    def draw_debug_badge(self, surface: pygame.Surface, topleft: tuple[int, int]) -> int:
        """Little amber DEBUG pill (dev keys on). Returns its right edge."""
        t = self.font_badge.render("DEBUG", True, OUTLINE)
        pill = t.get_rect(topleft=(topleft[0] + 7, topleft[1] + 3)).inflate(14, 6)
        pygame.draw.rect(surface, ACCENT_AMBER, pill, border_radius=7)
        pygame.draw.rect(surface, OUTLINE, pill, width=2, border_radius=7)
        surface.blit(t, t.get_rect(center=pill.center))
        return pill.right

    def _draw_settings(self, surface: pygame.Surface, btns: dict, mouse_pos) -> None:
        if not self.settings_open or "set_mute" not in btns:
            return
        on_title = "set_debug" in btns
        p = self._settings_panel(btns["settings"].rect)
        draw_cartoon_panel(surface, p, bg=PANEL_BG, radius=14, shadow_offset=5)
        pygame.draw.rect(surface, ACCENT_BLUE, p.inflate(-6, -6), width=2, border_radius=11)
        x = p.x + 16
        surface.blit(self.font_heading.render("SETTINGS", True, ACCENT_CYAN), (x, p.y + 14))
        surface.blit(self.font_title.render("Sound", True, TEXT_PRIMARY), (x, p.y + 47))
        surface.blit(self.font_title.render("Volume", True, TEXT_PRIMARY), (x, p.y + 87))
        vol = btns["set_vol_minus"].rect
        pct = self.font_heading.render(f"{round(self.sfx.volume * 100)}%", True,
                                       TEXT_DIM if self.sfx.muted else TEXT_PRIMARY)
        surface.blit(pct, pct.get_rect(center=((vol.right + btns["set_vol_plus"].rect.x) // 2, vol.centery)))
        if not self.sfx.enabled:
            n = self.font_small.render("(no sound device)", True, TEXT_DIM)
            surface.blit(n, (x, p.y + 112))
        if on_title:
            surface.blit(self.font_title.render("Debug mode", True, TEXT_PRIMARY), (x, p.y + 135))
            self._draw_wrapped_text(surface, "Dev keys: 1-9 and 0 jump to levels 1-10, T tutorial, Ctrl+S skip a level.",
                                    self.font_small, TEXT_DIM, x, p.y + 172, p.w - 32)
        for key in SETTINGS_KEYS:
            if key in btns:
                btns[key].draw(surface, self.font_body, btns[key].rect.collidepoint(mouse_pos))
        hint = self.font_small.render("M mute" if on_title else "M mute  ·  Ctrl+M menu", True, TEXT_DIM)
        surface.blit(hint, hint.get_rect(midbottom=(p.centerx, p.bottom - 8)))

    def _route_popup(self, vp: pygame.Rect) -> dict[str, Button]:
        """While a route is picked, a little card beside it: [-] count [+], Send down it,
        Delete. It sits where the route was clicked (or a third of the way along its
        middle hop) and goes away when you click anywhere else."""
        self._popup_card = None
        plan = self.selected_plan
        if plan not in self.plans or self.over or self.drawing_back or len(self.route) > 1 or self.drag:
            return {}
        if self.selected_at is not None:
            ax, ay = self.selected_at
        else:
            a, b = plan.nodes[(len(plan.nodes) - 1) // 2], plan.nodes[(len(plan.nodes) - 1) // 2 + 1]
            (x0, y0), (x1, y1) = self.node_pos(a, vp), self.node_pos(b, vp)
            ax, ay = x0 + (x1 - x0) * 0.35, y0 + (y1 - y0) * 0.35
        send_label = f"Send {min(plan.count, len(self.sim.unsent))}  ▸"
        title_w, cw = 96, 36
        widths = [30, cw, 30, self.font_body.size(send_label)[0] + 24, self.font_body.size("✕ Delete")[0] + 22]
        card = pygame.Rect(0, 0, 12 + title_w + sum(widths) + 6 * (len(widths) - 1) + 12, 50)
        card.topleft = (int(ax) + 16, int(ay) + 14)
        card.clamp_ip(vp.inflate(-12, -12))
        self._popup_card = card
        x, y = card.x + 12 + title_w, card.y + 10
        btns = {}
        for (key, label, accent), w in zip(
                (("route_minus", "-", plan.colour), (None, None, None), ("route_plus", "+", plan.colour),
                 ("route_send", send_label, ACCENT_GREEN), ("delete", "✕ Delete", ACCENT_RED)), widths):
            if key is not None:
                enabled = key != "route_send" or (plan.count > 0 and bool(self.sim.unsent))
                btns[key] = Button(pygame.Rect(x, y, w, 30), label, enabled, accent)
            x += w + 6
        return btns

    def _draw_route_popup(self, surface: pygame.Surface, btns: dict, mouse) -> None:
        card, plan = self._popup_card, self.selected_plan
        if card is None or plan not in self.plans:
            return
        draw_cartoon_panel(surface, card, bg=PANEL_BG, radius=12, shadow_offset=4)
        pygame.draw.rect(surface, plan.colour, card, width=3, border_radius=12)
        title = self.font_heading.render(f"Route {self.plans.index(plan) + 1}", True, plan.colour)
        surface.blit(title, title.get_rect(midleft=(card.x + 14, card.y + 18)))
        sub = self.font_small.render("pigeons/send", True, TEXT_DIM)
        surface.blit(sub, sub.get_rect(midleft=(card.x + 14, card.y + 35)))
        minus, plus = btns["route_minus"].rect, btns["route_plus"].rect
        count = self.font_title.render(str(plan.count), True, TEXT_PRIMARY)
        surface.blit(count, count.get_rect(center=((minus.right + plus.x) // 2, minus.centery + 1)))
        for key in ROUTE_POPUP_KEYS:
            btns[key].draw(surface, self.font_title if key in ("route_minus", "route_plus") else self.font_body,
                           btns[key].rect.collidepoint(mouse), self._just_pressed(key))

    def handle_event(self, event: pygame.event.Event, size: tuple[int, int]) -> None:
        if self._wipe is not None and event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN,
                                                     pygame.MOUSEBUTTONUP, pygame.MOUSEWHEEL):
            return  # mid screen change: wait for the new screen
        if self.screen == "title":
            screens.title_event(self, event, size)
            return
        if self.screen == "credits":
            screens.credits_event(self, event, size)
            return
        if event.type == pygame.KEYUP:
            self._keys_held.discard(event.key)
            if self._step_hold and self._step_hold["key"] == event.key:
                self._step_hold = None
            if event.key == pygame.K_s and self._skip_armed:
                self._skip_armed = False
                self.skip_level()  # Ctrl+S on its own
            return
        if event.type == pygame.KEYDOWN:
            self._keys_held.add(event.key)
            if self._pex_combo(event) or self._bear_combo(event):
                return

        top_bar, viewport = self.layout_rects(*size)
        btns = self.buttons(top_bar, size)
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self._step_hold \
                and self._step_hold["key"] == "mouse":
            self._step_hold = None

        if (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self._moon_at
                and not self.settings_open and viewport.collidepoint(event.pos)
                and not any(b.rect.collidepoint(event.pos) for b in btns.values())
                and math.hypot(event.pos[0] - self._moon_at[0], event.pos[1] - self._moon_at[1]) <= self._moon_at[2]):
            self._click_moon()
            return

        if event.type == pygame.MOUSEMOTION:
            self.mouse = event.pos
            self.hovered_node, self.hovered_edge = self.hit_test(event.pos, viewport)
            self.hover_cat = None if self.over else self._cat_at(event.pos, viewport)
            drawing = self.drawing_back or len(self.route) > 1
            on_button = any(b.rect.collidepoint(event.pos) for b in btns.values())
            if on_button:  # a button floating over the map takes the hover
                self.hovered_node = self.hovered_edge = self.hover_cat = None
            self.hover_lane = (None if (self.hovered_node or self.hover_cat or drawing or self.over or on_button)
                               else self._lane_at(event.pos, viewport))
            if self.drag is not None and math.dist(event.pos, self.drag["start"]) > 6:
                self.drag["moved"] = True

        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.drag is not None:
            d, self.drag = self.drag, None
            node, _ = self.hit_test(event.pos, viewport)
            plan, leg, i = d["plan"], d["leg"], d["i"]
            if plan not in self.plans:
                return
            if not d["moved"]:
                self.selected_plan = plan
                self.selected_at = event.pos
                self.status_message = (
                    f"Route {self.plans.index(plan) + 1} picked: set its pigeons and Send, drag its line onto "
                    "someone to reroute it, or Delete it."
                )
                return
            if node is None:
                self.status_message = "Drop the line on a person to reroute through them."
                return
            path = self._leg_path(plan, leg)
            if self._tutorial_blocks("drop", node, path[i].edge_to(path[i + 1]), leg):
                return
            new = self._splice(path, i, node, self._leg_full_edges(plan, leg))
            if new is None:
                self._error(f"Can't bend Route {self.plans.index(plan) + 1} through {node.name}" + (
                    f": that way uses a full line ({self.level.routes_per_line} lanes max per line)."
                    if self._splice(path, i, node) is not None else "."))
                return
            if new == self._leg_path(plan, leg):
                self.status_message = f"Route {self.plans.index(plan) + 1} already goes via {node.name}."
                return
            if leg == "out":
                ack = plan.ack_route if plan.ack_route is not None and plan.ack_route[0] is new[-1] else None
                back = ack if ack is not None else new[::-1]
                full = self._overfull_edge(new, back, ignore=plan)
            else:
                full = self._overfull_edge(plan.nodes, new, ignore=plan)
            if full is not None:
                self._error(f"Can't: {full.node_a.name}-{full.node_b.name} would have more than "
                            f"{self.level.routes_per_line} lanes.")
                return
            moved = self._apply_route_change(plan, leg, new)
            self.selected_plan = None  # a reroute isn't a pick: no route card afterwards
            self._popup("REROUTED!", plan.colour, ("node", node))
            self.status_message = (
                f"Route {self.plans.index(plan) + 1} now goes "
                + (f"to {node.name}" if self._is_hq(node) else f"via {node.name}")
                + (f" ({moved} pigeon{'s' if moved != 1 else ''} switched over)." if moved else ".")
            )

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.tutorial is not None and not self.over:
                if self._tut_skip_rect and self._tut_skip_rect.collidepoint(event.pos):
                    self.sfx.play("click")
                    self.transition(self.next_level, self.level_caption(self.level_index + 1))
                    return
                if self._tut_next_rect and self._tut_next_rect.collidepoint(event.pos):
                    self.sfx.play("click")
                    self.tutorial.next_pressed()
                    return
            clicked = next((k for k, b in btns.items() if b.rect.collidepoint(event.pos)), None)
            if self.wake_choice and not (clicked or "").startswith("wake_"):
                self.wake_choice = None  # clicked away from the "wake via" card: never mind
                if not (self._wake_card and self._wake_card.collidepoint(event.pos)):
                    self.status_message = "Awaken cancelled."
                return
            if self.settings_open and clicked not in SETTINGS_KEYS + ("settings",):
                if not self._settings_panel(btns["settings"].rect).collidepoint(event.pos):
                    self.settings_open = False  # clicked away: close the menu, nothing else
                return
            on_card = self._popup_card is not None and self._popup_card.collidepoint(event.pos)
            if clicked not in ROUTE_POPUP_KEYS + ("send", "step") and not on_card:
                lane = None if self.over else self._lane_at(event.pos, viewport)
                if lane is None or lane[0] is not self.selected_plan:
                    self.selected_plan = None  # clicked away: the route's card goes
            for key, btn in btns.items():
                if btn.enabled and btn.rect.collidepoint(event.pos):
                    self.sfx.play("click")
                    self._press(key)
                    if key == "step":
                        self._hold_step("mouse")
                    return
            if self.over or on_card:
                return
            node, _ = self.hit_test(event.pos, viewport)
            drawing = self.drawing_back or len(self.route) > 1
            lane = None if (node or drawing) else self._lane_at(event.pos, viewport)
            if node is not None and self.reboot_mode:
                self.reboot(node)
                return
            if node is not None and self.halt_mode:
                self.halt(node)
                return
            if node is not None:
                self._click_person(node)
            elif lane is not None:
                if self._tutorial_blocks("drag"):
                    return
                plan, leg, i = lane
                self.drag = {"plan": plan, "leg": leg, "i": i, "start": event.pos, "moved": False}

        elif event.type == pygame.MOUSEWHEEL and not self.over:
            if self._popup_card is not None and self._popup_card.collidepoint(pygame.mouse.get_pos()):
                self.change_plan_count(self.selected_plan, event.y)

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3 and not self.over:
            if self.drag is not None:
                self.drag = None  # right-click aborts a drag
                return
            if self.wake_choice:
                self.wake_choice = None
                self.status_message = "Awaken cancelled."
                return
            if self.reboot_mode:
                self.toggle_reboot_mode()
                return
            if self.halt_mode:
                self.toggle_halt_mode()
                return
            self.selected_plan = None
            self.cancel_draft()

        elif event.type == pygame.KEYDOWN:
            key = event.key
            if key == pygame.K_s and event.mod & pygame.KMOD_CTRL:
                if self.debug_mode:  # dev key: skips when S is released, unless P joins in (Ctrl+S+P)
                    self._skip_armed = True
                return
            if key == pygame.K_m and event.mod & pygame.KMOD_CTRL:
                self.transition(self.return_to_menu)
                return
            if key == pygame.K_ESCAPE:
                self.escape()
                return
            if key == pygame.K_m:
                self._press("sound")
            elif key == pygame.K_r and self.over and self.elapsed >= self.won_at:
                self.transition(self.reset_level)  # win screen: Replay (R)
            elif key == pygame.K_n and self.over and self.elapsed >= self.won_at:
                self._next()
            elif (self.debug_mode and (pygame.K_1 <= key <= pygame.K_9 or key == pygame.K_0)
                  and (key - pygame.K_1 if key != pygame.K_0 else 9) + self._first_real_level()
                  < len(self.levels)):  # dev key: 1-9, then 0 for level 10 (like the keyboard's number row)
                self.start_level((key - pygame.K_1 if key != pygame.K_0 else 9) + self._first_real_level())  # a jump
            elif self.debug_mode and key == pygame.K_t and self._first_real_level():  # dev key
                self._daily_factory = self._custom_kind = None
                self.reset_level(0)
            elif self.over:
                return
            elif key == pygame.K_SPACE:
                self.send_all()
            elif key in (pygame.K_RETURN, pygame.K_RIGHT):
                if not (self.tutorial and self.tutorial.next_pressed()):
                    self.step()
                    self._hold_step(key)
            elif key == pygame.K_BACKSPACE:
                self.undo()
            elif key in (pygame.K_r, pygame.K_b):
                self.toggle_reboot_mode()
            elif key == pygame.K_h:
                self.toggle_halt_mode()
            elif key in (pygame.K_DELETE, pygame.K_x) and self.selected_plan in self.plans:
                self.remove_plan(self.selected_plan)
            elif key in (pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS) and self.selected_plan in self.plans:
                self.change_plan_count(self.selected_plan, 1)
            elif key in (pygame.K_MINUS, pygame.K_KP_MINUS) and self.selected_plan in self.plans:
                self.change_plan_count(self.selected_plan, -1)

    def _press(self, key: str) -> None:
        self._pressed_btn = (key, self.elapsed)
        if key == "send":
            self.send_all()
        elif key == "step":
            self.step()
        elif key == "reboot":
            self.toggle_reboot_mode()
        elif key == "halt":
            self.toggle_halt_mode()
        elif key in ("sound", "set_mute"):
            muted = self.sfx.toggle_mute()
            self.music.set_muted(muted)
            settings.save(self.sfx.muted, self.sfx.volume)
            self.status_message = "Sound and music off." if muted else "Sound and music on."
        elif key == "settings":
            self.settings_open = not self.settings_open
            self._menu_confirm_at = -99.0
        elif key in ("set_vol_minus", "set_vol_plus"):
            v = self.sfx.change_volume(0.1 if key == "set_vol_plus" else -0.1)
            self.music.refresh_volume()
            settings.save(self.sfx.muted, self.sfx.volume)
            self.status_message = f"Volume {round(v * 100)}%."
        elif key == "set_restart":
            self.settings_open = False
            self.transition(self.reset_level)
        elif key == "tip_next" and self.route_tips is not None:
            self.route_tips["next"] = True
            self._update_route_tips()
        elif key == "tip_skip":
            self.route_tips = None
        elif key == "set_debug":
            self.debug_mode = not self.debug_mode
        elif key == "set_menu":
            if self.level.tutorial or self.elapsed - self._menu_confirm_at < 3.0:
                self.settings_open = False
                self.transition(self.return_to_menu)
            else:
                self._menu_confirm_at = self.elapsed  # a level's in progress: ask once more
        elif key in ("restart", "replay"):
            self.transition(self.reset_level)
        elif key == "delete" and self.selected_plan in self.plans:
            self.remove_plan(self.selected_plan)
        elif key in ("route_minus", "route_plus") and self.selected_plan in self.plans:
            self.change_plan_count(self.selected_plan, 1 if key == "route_plus" else -1)
        elif key.startswith("wake_") and self.wake_choice:
            node, options = self.wake_choice
            self.wake_choice = None
            if key != "wake_cancel":
                self.reboot(node, options[int(key[5:])][1])
            else:
                self.status_message = "Awaken cancelled."
        elif key == "draw_cancel":
            self.cancel_draft()
        elif key == "draw_undo":
            self.undo()
        elif key == "route_send" and self.selected_plan in self.plans:
            self.send_all(only=self.selected_plan)
        elif key == "next":
            self._next()
        elif key == "win_menu":
            self.transition(self.return_to_menu)

    # -------------------------------------------------------------- effects

    def _popup(self, text: str, colour, anchor, big: bool = False, dur: float = POPUP_SECONDS) -> None:
        # One popup per spot: a new one replaces whatever was showing there
        self.popups = [p for p in self.popups if p["anchor"] != anchor]
        self.popups.append({"text": text, "colour": colour, "anchor": anchor, "start": self.elapsed,
                            "big": big, "dur": dur})

    def _burst(self, anchor, colour, n: int, sparkle: bool) -> None:
        for _ in range(n):
            ang = random.uniform(0, 2 * math.pi)
            speed = random.uniform(60, 150) if sparkle else random.uniform(15, 40)
            self.particles.append({
                "anchor": anchor, "start": self.elapsed, "life": random.uniform(0.6, 1.0),
                "vx": math.cos(ang) * speed, "vy": math.sin(ang) * speed - (0 if sparkle else 40),
                "grav": 160 if sparkle else -30, "colour": colour, "sparkle": sparkle,
                "size": random.uniform(3, 6) if sparkle else random.uniform(7, 12),
            })

    # ---- easter egg: Ctrl+S+P = sigeon pex mode

    def _pex_combo(self, event: pygame.event.Event) -> bool:
        """Debug mode only: Ctrl held with S and P both down (either order) toggles sigeon pex mode."""
        if not self.debug_mode or event.key not in (pygame.K_s, pygame.K_p):
            return False
        ctrl = (event.mod & pygame.KMOD_CTRL) or self._keys_held & {pygame.K_LCTRL, pygame.K_RCTRL}
        if not ctrl or not {pygame.K_s, pygame.K_p} <= self._keys_held:
            return False
        self._skip_armed = False  # this was Ctrl+S+P, not Ctrl+S
        self.pex_mode = not self.pex_mode
        if self.pex_mode:
            self.pex_since = self.elapsed
            self.sfx.play("win")
            self.status_message = "SIGEON PEX TIME! Every step is 2 ticks now. Ctrl+S+P again to stop."
        else:
            self.status_message = "Sigeon pex mode off."
        return True

    def _pex_image(self, size: tuple[int, int], mode: str) -> pygame.Surface | None:
        """image.png scaled for the mode: 'cover' fills `size` (cropped, faded for the map),
        'bird' is a small framed portrait to fly instead of a pigeon. None if missing."""
        key = (size, mode)
        if key not in self._pex_cache:
            try:
                photo = pygame.image.load(str(EGG_IMAGE)).convert()
            except (pygame.error, FileNotFoundError):
                photo = None
            img = None
            if photo is not None:
                pw, ph = photo.get_size()
                if mode == "cover":  # the whole picture, full height, over a blurred zoom of itself
                    k = max(size[0] / pw, size[1] / ph)
                    big = pygame.transform.smoothscale(photo, (max(1, int(pw * k / 12)), max(1, int(ph * k / 12))))
                    big = pygame.transform.smoothscale(big, (int(pw * k) + 1, int(ph * k) + 1))  # (cheap blur)
                    img = pygame.Surface(size)
                    img.blit(big, big.get_rect(center=(size[0] // 2, size[1] // 2)))
                    fit = min(size[0] / pw, size[1] / ph)
                    whole = pygame.transform.smoothscale(photo, (int(pw * fit), int(ph * fit)))
                    img.blit(whole, whole.get_rect(center=(size[0] // 2, size[1] // 2)))
                    fade = pygame.Surface(size, pygame.SRCALPHA)
                    fade.fill((255, 255, 255, 70))  # keep the network readable on top
                    img.blit(fade, (0, 0))
                else:
                    k = min(size[0] / pw, size[1] / ph)
                    w, h = int(pw * k), int(ph * k)
                    img = pygame.Surface((w + 4, h + 4), pygame.SRCALPHA)
                    pygame.draw.rect(img, OUTLINE, img.get_rect(), border_radius=3)
                    img.blit(pygame.transform.smoothscale(photo, (w, h)), (2, 2))
            self._pex_cache[key] = img
        return self._pex_cache[key]

    def _bird_sprite(self, is_ack: bool, frame: int, facing_right: bool, reboot: bool = False) -> pygame.Surface:
        """The bird to draw for a pigeon: the level's species, or the image in pex mode."""
        if self.pex_mode:
            img = self._pex_image((30, 46), "bird")
            if img is not None:
                return img
        return self.sprites.get_pigeon(is_ack, frame, facing_right, self.bird_species, reboot=reboot)

    # ---- easter egg: bear mode. Hidden: click the moon on Midnight Rooftops 3 times.
    #      Debug mode: Ctrl+P+B. You becomes Isaac, the HQs Phoebe HQ (1, 2...), all bears in love.

    def _bear_combo(self, event: pygame.event.Event) -> bool:
        """Debug mode only: Ctrl held with P and B both down (either order) toggles bear mode."""
        if not self.debug_mode or event.key not in (pygame.K_p, pygame.K_b):
            return False
        ctrl = (event.mod & pygame.KMOD_CTRL) or self._keys_held & {pygame.K_LCTRL, pygame.K_RCTRL}
        if not ctrl or not {pygame.K_p, pygame.K_b} <= self._keys_held:
            return False
        self.reboot_mode = False  # (B on its own arms Awaken)
        self.toggle_bear_mode()
        return True

    def _click_moon(self) -> None:
        """A click on the moon: a soft tick and a heart, and the third quick one flips bear mode."""
        self._moon_clicks = [t for t in self._moon_clicks if self.elapsed - t < 1.5] + [self.elapsed]
        x, y, _ = self._moon_at
        self.particles.append({"anchor": ("point", (x, y - 30)), "start": self.elapsed, "life": 1.0,
                               "vx": self._fx_rng.uniform(-30, 30), "vy": -70, "grav": -20,
                               "colour": HEART_RED, "sparkle": False, "heart": True, "size": 9})
        if len(self._moon_clicks) >= BEAR_MOON_CLICKS:
            self._moon_clicks = []
            self.toggle_bear_mode()
        else:
            self.sfx.play("count")

    def toggle_bear_mode(self) -> None:
        self.bear_mode = not self.bear_mode
        self._apply_bear_names()
        if self.bear_mode:
            self.bear_since = self.elapsed
            self.sfx.play("win")
            self.status_message = f"Bear hugs! {self.level.source.name} is sending love to {self._hq_names()}."
        else:
            self.status_message = "Bears off. Back to work."

    def _apply_bear_names(self) -> None:
        """Bear mode renames You to Isaac and the HQs to Phoebe HQ (numbered when there are
        several); off, everyone gets their real names back. Names are only ever shown, never
        looked up, so the game itself doesn't notice."""
        names = getattr(self, "_real_names", {})
        for node, real in names.items():
            node.name = real
        if self.bear_mode and names:
            self.level.source.name = "Isaac"
            many = len(self.level.dests) > 1
            for i, hq in enumerate(self.level.dests, 1):
                hq.name = f"Phoebe HQ {i}" if many else "Phoebe HQ"

    def _draw_bear_hearts(self, surface: pygame.Surface, pos: tuple[int, int], seed: int) -> None:
        """Little hearts floating up from a bear (solid shapes: cheap in the browser too)."""
        for k in range(3):
            t = (self.elapsed * 0.45 + k / 3 + seed * 0.13) % 1.0
            x = pos[0] + 22 * math.sin(t * 5 + k * 2 + seed) + (k - 1) * 8
            y = pos[1] - 80 - t * 46
            r = 7 * (1 - t) + 2
            _draw_heart(surface, (x, y), r, HEART_RED if k != 1 else (250, 140, 180), outline=r > 4)

    def _draw_bear_popup(self, surface: pygame.Surface, vp: pygame.Rect) -> None:
        """A "BEARY IN LOVE" banner, with hearts, when bear mode switches on."""
        age = self.elapsed - self.bear_since
        if not self.bear_mode or age > PEX_POPUP_SECONDS:
            return
        pop = ease_out_back(min(1.0, age / 0.4))
        text = "BEARY IN LOVE"
        title = self._big_font.render(text, True, (250, 140, 180))
        outline = self._big_font.render(text, True, OUTLINE)
        card = pygame.Surface((title.get_width() + 120, title.get_height() + 16), pygame.SRCALPHA)
        for dx, dy in ((-4, 0), (4, 0), (0, -4), (0, 4), (6, 7)):
            card.blit(outline, (68 + dx, 8 + dy))
        card.blit(title, (68, 8))
        for hx in (30, card.get_width() - 30):
            _draw_heart(card, (hx, card.get_height() / 2), 24, HEART_RED)
        scale = min(1.0, (vp.w - 60) / card.get_width()) * max(0.05, pop * (1 + 0.05 * math.sin(self.elapsed * 9)))
        card = pygame.transform.rotozoom(card, math.sin(self.elapsed * 2.4) * 3, scale)
        fade = PEX_POPUP_SECONDS - age
        if fade < 0.5:
            card.set_alpha(int(255 * fade / 0.5))
        surface.blit(card, card.get_rect(center=vp.center))

    def _draw_pex_popup(self, surface: pygame.Surface, vp: pygame.Rect) -> None:
        """Big "SIGEON PEX TIME" banner when the mode switches on."""
        age = self.elapsed - self.pex_since
        if not self.pex_mode or age > PEX_POPUP_SECONDS:
            return
        pop = ease_out_back(min(1.0, age / 0.4))
        beat = 1 + 0.05 * math.sin(self.elapsed * 9)
        title = self._big_font.render("SIGEON PEX TIME", True, HEART_RED)
        outline = self._big_font.render("SIGEON PEX TIME", True, OUTLINE)
        card = pygame.Surface((title.get_width() + 16, title.get_height() + 16), pygame.SRCALPHA)
        for dx, dy in ((-4, 0), (4, 0), (0, -4), (0, 4), (6, 7)):
            card.blit(outline, (8 + dx, 8 + dy))
        card.blit(title, (8, 8))
        scale = min(1.0, (vp.w - 60) / card.get_width()) * max(0.05, pop * beat)
        card = pygame.transform.rotozoom(card, math.sin(self.elapsed * 2.4) * 4, scale)
        fade = PEX_POPUP_SECONDS - age
        if fade < 0.5:
            card.set_alpha(int(255 * fade / 0.5))
        surface.blit(card, card.get_rect(center=vp.center))

    def _anchor_pos(self, anchor, vp: pygame.Rect) -> tuple[float, float]:
        kind, obj = anchor
        if kind == "node":
            x, y = self.node_pos(obj, vp)
            return x, y - 60
        if kind == "feet":  # (particles are drawn 30px below their anchor)
            x, y = self.node_pos(obj, vp)
            return x, y - 26
        if kind == "between":  # a point along the line a-b
            a, b, k = obj
            (ax, ay), (bx, by) = self.node_pos(a, vp), self.node_pos(b, vp)
            return ax + (bx - ax) * k, ay + (by - ay) * k - 30
        if kind == "cat":
            x, y = self._cat_seat(obj, vp)
            return x, y - 34
        return obj

    def update(self, dt: float) -> None:
        self.elapsed += dt
        self.music.update()  # (the backdrop's soundscape builds itself a slice per frame)
        if self._wipe is not None and not self._wipe.tick(self.elapsed):
            self._wipe = None
        if self.screen == "title" and self._wipe is None:  # work out today's Daily Flight par meanwhile
            self.daily_builder().step(0.003)
        elif (self.screen == "game" and self.over and self._next_random is not None and self._wipe is None
              and self.elapsed > self.won_at + 2.0):  # ...or, on a win card, the next Random Flight's
            self._next_random.step(0.003)
        if self.screen != "game":
            return  # title / credits animate off `elapsed` alone
        self.since_step += dt
        self._update_entrance()
        self._update_step_hold()
        self._update_idle(dt)
        if self.over:
            self._update_win_fx()
        if self.tutorial is not None and not self.over:
            self.tutorial.update()
        self._update_route_tips()
        self.shake = max(0.0, self.shake - dt * 30)
        now = self.elapsed
        self.popups = [p for p in self.popups if now - p["start"] < p["dur"]]
        self.particles = [p for p in self.particles if now - p["start"] < p["life"]]
        self.pounces = [p for p in self.pounces if now - p["start"] < POUNCE_SECONDS]
        self.cat_exits = [c for c in self.cat_exits if now - c["start"] < CAT_LEAP_SECONDS]
        for c in self.confetti:
            c["vy"] += 90 * dt
            c["x"] += (c["vx"] + math.sin(now * 3 + c["phase"]) * 30) * dt
            c["y"] += c["vy"] * dt
            c["rot"] += c["vr"] * dt
        self.confetti = [c for c in self.confetti if c["y"] < c["floor"]]

    # ------------------------------------------------------------- drawing

    def draw(self, surface: pygame.Surface) -> None:
        if self._wipe is None or not self._wipe.opaque(self.elapsed, surface.get_width()):
            self._draw_screen(surface)  # (not while the wipe hides it all)
        if self._wipe is not None:  # changing screen: the cloud wipe goes over everything
            self._wipe.draw(surface, self.elapsed, self.sprites, self._big_font_mid, self.font_title)

    def _draw_screen(self, surface: pygame.Surface) -> None:
        if self.screen == "title":
            screens.draw_title(self, surface)
            return
        if self.screen == "credits":
            screens.draw_credits(self, surface)
            return
        size = surface.get_size()
        surface.fill(BG_COLOR)
        top_bar, viewport = self.layout_rects(*size)
        btns = self.buttons(top_bar, size)
        mouse_pos = pygame.mouse.get_pos()
        self._wake_hover = next((int(k[5:]) for k, b in btns.items()
                                 if k.startswith("wake_") and k != "wake_cancel" and b.rect.collidepoint(mouse_pos)), None)

        self._draw_top_bar(surface, top_bar, btns, mouse_pos)
        self._draw_viewport(surface, viewport)
        self._draw_ack_fliers(surface, viewport)
        self._draw_route_popup(surface, btns, mouse_pos)
        self._draw_wake_card(surface, btns, mouse_pos)
        for key in ("draw_cancel", "draw_undo"):
            if key in btns:
                btns[key].draw(surface, self.font_body, btns[key].rect.collidepoint(mouse_pos))
        self._draw_level_intro(surface, viewport)
        self._tut_card_rect = None
        if self.tutorial is not None and not self.over:
            self._draw_tutorial(surface, viewport, btns)
        self._draw_route_tips(surface, viewport, btns, mouse_pos)
        self._draw_milestone(surface, viewport)
        self._draw_error_toast(surface, viewport)

        if self.over and self.elapsed >= self.won_at:
            self._draw_game_over(surface, size, btns, mouse_pos)
        elif self.over:
            self._draw_all_home(surface, viewport)
        self._draw_settings(surface, btns, mouse_pos)
        self._draw_button_tip(surface, btns, mouse_pos)
        self._update_cursor(btns, mouse_pos)

    def _draw_error_toast(self, surface: pygame.Surface, vp: pygame.Rect) -> None:
        """The last error, big and red at the bottom of the map (above the tutorial card),
        with a shake when it appears; fades after a few seconds."""
        age = self.elapsed - self.error_at
        if age > 3.4 or not self.error_text or self.over:
            return
        text = self.font_tut_body.render(self.error_text, True, (255, 255, 255))
        if text.get_width() > vp.w - 80:  # long ones wrap onto two lines
            words, lines = self.error_text.split(" "), [""]
            for word in words:
                trial = (lines[-1] + " " + word).strip()
                if self.font_tut_body.size(trial)[0] > vp.w * 0.6 and lines[-1]:
                    lines.append(word)
                else:
                    lines[-1] = trial
            surfs = [self.font_tut_body.render(t, True, (255, 255, 255)) for t in lines]
            text = pygame.Surface((max(t.get_width() for t in surfs), sum(t.get_height() for t in surfs)),
                                  pygame.SRCALPHA)
            yy = 0
            for t in surfs:
                text.blit(t, t.get_rect(centerx=text.get_width() // 2, top=yy))
                yy += t.get_height()
        pill = text.get_rect().inflate(36, 18)
        above = self._tut_card_rect.y - 10 if self._tut_card_rect else vp.bottom - 22
        pill.midbottom = (vp.centerx, above)
        if age < 0.4:
            pill.x += int(math.sin(age * 55) * 10 * (1 - age / 0.4))
        pill.clamp_ip(vp.inflate(-8, -8))
        card = pygame.Surface((pill.w, pill.h + 4), pygame.SRCALPHA)
        pygame.draw.rect(card, (*PANEL_SHADOW, 255), (0, 4, pill.w, pill.h), border_radius=12)
        pygame.draw.rect(card, OUTLINE, (0, 0, pill.w, pill.h), border_radius=12)
        pygame.draw.rect(card, ACCENT_RED, (3, 3, pill.w - 6, pill.h - 6), border_radius=10)
        card.blit(text, text.get_rect(center=(pill.w // 2, pill.h // 2)))
        if age > 2.8:
            card.set_alpha(int(255 * (3.4 - age) / 0.6))
        surface.blit(card, pill.topleft)

    def _draw_button_tip(self, surface: pygame.Surface, btns: dict, mouse_pos: tuple[int, int]) -> None:
        """After a short hover, a tooltip under the button: its name and key, and what it does."""
        key = next((k for k, b in btns.items() if b.rect.collidepoint(mouse_pos) and k in BUTTON_TIPS), None)
        if self.over and key not in ("next", "replay", "win_menu", "settings") + SETTINGS_KEYS:
            key = None  # the rest sit under the win card's shade
        chip = None
        self._hover_packet = None
        if key is None and not self.over and self.screen == "game" and not self.settings_open:
            hit = next(((n, r) for n, r in getattr(self, "_strip_rects", []) if r.inflate(3, 6).collidepoint(mouse_pos)),
                       None)
            if hit is not None:
                self._hover_packet, chip = hit  # its pigeons get a ring on the map
                key = ("chip", chip.x)
        if key != self._tip_key:
            self._tip_key, self._tip_since = key, self.elapsed
        if key is None or self.elapsed - self._tip_since < TOOLTIP_DELAY * (0.4 if chip else 1):
            return
        if chip is not None:
            head, body = self._packet_tip(mouse_pos)
            self._draw_tip_box(surface, chip, head, body)
            return
        head, body = BUTTON_TIPS[key]
        if key == "send" and self.plans:  # what this Send will launch, route by route
            body = (f"Sends {self.planned_send()}: "
                    + ", ".join(f"Route {k + 1} {p.count}" for k, p in enumerate(self.plans))
                    + ". Click a route to change its number (0 = it sits out).")
        if key == "halt" and self.halt_mode:
            head, body = "Cancel halt  (H)", "Or right-click."
        elif key == "reboot" and self.reboot_mode:
            head, body = "Cancel awaken  (R)", "Or right-click."
        self._draw_tip_box(surface, btns[key].rect, head, body)

    def _draw_tip_box(self, surface: pygame.Surface, btn: pygame.Rect, head: str, body: str) -> None:
        """A tooltip card hanging under `btn`: a bold heading and a line of text."""
        head_s = self.font_heading.render(head, True, OUTLINE)
        body_s = self.font_small.render(body, True, (60, 70, 90))
        box = pygame.Rect(0, 0, max(head_s.get_width(), body_s.get_width()) + 20,
                          head_s.get_height() + body_s.get_height() + 14)
        box.midtop = (btn.centerx, btn.bottom + 12)
        box.clamp_ip(surface.get_rect().inflate(-12, -12))
        tail = [(btn.centerx - 7, box.y + 1), (btn.centerx + 7, box.y + 1), (btn.centerx, box.y - 7)]
        pygame.draw.rect(surface, PANEL_SHADOW, box.move(0, 3), border_radius=8)
        pygame.draw.polygon(surface, (255, 252, 236), tail)
        pygame.draw.polygon(surface, OUTLINE, tail, 2)
        pygame.draw.rect(surface, (255, 252, 236), box, border_radius=8)
        pygame.draw.rect(surface, OUTLINE, box, width=2, border_radius=8)
        pygame.draw.line(surface, (255, 252, 236), tail[0], tail[1], 3)
        surface.blit(head_s, (box.x + 10, box.y + 6))
        surface.blit(body_s, (box.x + 10, box.y + 8 + head_s.get_height()))

    def _update_cursor(self, btns: dict, mouse_pos: tuple[int, int]) -> None:
        """Own the system pointer: a hand over anything clickable, the normal arrow
        everywhere else. Re-applied every second so a pointer shape changed by the
        OS/window system (e.g. while drawing a route) can never stay stuck."""
        clickable = (
            any(b.enabled and b.rect.collidepoint(mouse_pos) for b in btns.values())
            or (not self.over and (self.hovered_node or self.hover_cat or self.hover_lane
                                   or self.drag is not None)))
        want = pygame.SYSTEM_CURSOR_HAND if clickable else pygame.SYSTEM_CURSOR_ARROW
        if (self.reboot_mode or self.halt_mode) and not self.over:
            want = pygame.SYSTEM_CURSOR_CROSSHAIR
        if want != self._cursor or self.elapsed - self._cursor_set_at > 1.0:
            try:
                pygame.mouse.set_cursor(want)
            except pygame.error:
                pass  # no cursor support (e.g. headless)
            self._cursor, self._cursor_set_at = want, self.elapsed

    def _draw_top_bar(self, surface, rect, btns, mouse_pos) -> None:
        draw_cartoon_panel(surface, rect, bg=PANEL_BG, radius=12, shadow_offset=4)
        title = self.font_title.render("PIGEON LOSS", True, TEXT_PRIMARY)
        surface.blit(title, (rect.x + 16, rect.y + 8))
        title_right = rect.x + 16 + title.get_width()
        if self.debug_mode:
            title_right = self.draw_debug_badge(surface, (title_right + 10, rect.y + 10))

        stats = [
            ("LEVEL", "TUT" if self.level.tutorial else "DAILY" if self.is_daily else "RANDOM" if self.is_random else
             f"{self.level_index + 1 - self._first_real_level()}/{len(self.levels) - self._first_real_level()}",
             ACCENT_AMBER),
            ("ROUTES", f"{len(self.plans)}/{self.level.route_limit}",
             ACCENT_RED if self._routes_full() else ROUTE_COLOURS[0]),
            ("TICK", str(self.sim.tick), ACCENT_CYAN) if self.level.par_ticks is None else
            ("TICK / PAR", f"{self.sim.tick} / {self.level.par_ticks}", self._pace_colour()),
            ("ACKED", f"{len(self.sim.acked)}/{self.sim.num_packets}", ACCENT_GREEN),
        ]
        sx = btns["send"].rect.x - 14
        pills_left = sx
        tick_pop = max(0.0, 1.0 - self.since_step / 0.25)
        self._stat_rects: dict[str, pygame.Rect] = {}  # where each counter is (tips point at them)
        for label, val, accent in reversed(stats):
            pill_w = 78
            sx -= pill_w
            if sx < title_right + 12:
                break
            pills_left = sx
            pill_rect = pygame.Rect(sx, rect.y + 11, pill_w, 42)
            self._stat_rects[label] = pill_rect
            if label.startswith("TICK") and tick_pop > 0:
                pill_rect = pill_rect.inflate(int(6 * tick_pop), int(4 * tick_pop))
            if label == "ACKED":  # pops as each ACK reaches the tracker
                since = self.elapsed - max(self.ack_flash.values(), default=-99.0)
                if 0 <= since < 0.3:
                    grow = math.sin(since / 0.3 * math.pi)
                    pill_rect = pill_rect.inflate(int(8 * grow), int(6 * grow))
            pygame.draw.rect(surface, PANEL_INNER, pill_rect, border_radius=9)
            pygame.draw.rect(surface, OUTLINE, pill_rect, width=2, border_radius=9)
            lbl_s = self.font_badge.render(label, True, TEXT_DIM)
            val_s = self.font_heading.render(val, True, accent)
            surface.blit(lbl_s, lbl_s.get_rect(centerx=pill_rect.centerx, top=pill_rect.y + 4))
            surface.blit(val_s, val_s.get_rect(centerx=pill_rect.centerx, top=pill_rect.y + 19))
            sx -= 8

        self._draw_packet_strip(surface, title_right + 22, pills_left - 14, rect.y + 9)
        old_clip = surface.get_clip()
        surface.set_clip(pygame.Rect(rect.x + 16, rect.y + 32, max(10, pills_left - rect.x - 24), 24))
        if self.status_message != getattr(self, "_status_seen", None):  # a new message slides in
            self._status_seen, self._status_at = self.status_message, self.elapsed
        k = min(1.0, (self.elapsed - self._status_at) / 0.22)
        status = self.font_body.render(self.status_message, True, ACCENT_CYAN)
        if k < 1:
            status.set_alpha(int(255 * k))
        surface.blit(status, (rect.x + 16 - int((1 - k) ** 2 * 14), rect.y + 35))
        surface.set_clip(old_clip)

        for key in ("send", "step", "halt", "reboot", "settings"):
            btns[key].draw(surface, self.font_body, btns[key].rect.collidepoint(mouse_pos), self._just_pressed(key))

    # ---- the packet tracker: a chip per message in the top bar, showing what the sender
    #      can actually know (never sent / waiting for its ACK / overdue / ACKed)

    def _packet_state(self, number: int) -> str:
        st = self.sim.packets[number]
        if st.acked:
            return "acked"
        if not st.times_sent:
            return "new"
        if self.sim.tick - (st.last_sent or 0) >= self.sim.ack_timeout:
            return "late"
        return "out"

    def _packet_chip(self, number: int, state: str, w: int, h: int, show_num: bool) -> pygame.Surface:
        key = ("chip", number, state, w, h, show_num)
        chip = self._tag_cache.get(key)
        if chip is None:
            fill, ink = {"new": ((44, 60, 88), TEXT_DIM), "out": ((228, 236, 248), OUTLINE),
                         "late": (ACCENT_RED, (255, 255, 255)), "acked": (ACCENT_GREEN, OUTLINE)}[state]
            chip = pygame.Surface((w, h + 2), pygame.SRCALPHA)
            pygame.draw.rect(chip, PANEL_SHADOW, (0, 2, w, h), border_radius=5)
            pygame.draw.rect(chip, fill, (0, 0, w, h), border_radius=5)
            pygame.draw.rect(chip, OUTLINE if state != "new" else PANEL_BORDER, (0, 0, w, h), width=1 if state == "new" else 2,
                             border_radius=5)
            if show_num:
                txt = self.font_badge.render(str(number), True, ink)
                chip.blit(txt, txt.get_rect(center=(w // 2, h // 2)))
            self._tag_cache[key] = chip
        return chip

    def _packet_strip_layout(self, x0: int, x1: int, y: int) -> list[tuple[int, pygame.Rect]]:
        n = self.sim.num_packets
        room = max(0, x1 - x0)
        pitch = min(24, room // max(1, n))
        if pitch < 9:
            return []
        w = pitch - 3
        return [(k + 1, pygame.Rect(x0 + k * pitch, y, w, 18)) for k in range(n)]

    def _draw_packet_strip(self, surface: pygame.Surface, x0: int, x1: int, y: int) -> None:
        """One chip per message, in number order: dim = not sent yet, white = flying (the
        amber bar under it fills as it gets older), red = overdue (no ACK after the level's
        ack timeout: probably lost, so Send will resend it), green = ACKed. Hover for more."""
        chips = self._packet_strip_layout(x0, x1, y)
        self._strip_rects = chips
        if not chips:
            return
        show_num = chips[0][1].w >= 16
        flying = self._acks_in_flight()
        for number, r in chips:
            state = self._packet_state(number)
            if state == "acked" and number in flying:
                state = "out"  # its ACK is still on its way up here
            rr = r
            flash = self.elapsed - self.ack_flash.get(number, -99.0)
            if state == "acked" and flash < 0.35:  # just ACKed: it pops
                grow = int(6 * math.sin(flash / 0.35 * math.pi))
                rr = r.inflate(grow, grow)
            elif state == "late":  # overdue: it throbs
                grow = int(2 + 2 * math.sin(self.elapsed * 7 + number))
                rr = r.inflate(grow, grow)
            chip = self._packet_chip(number, state, rr.w, rr.h, show_num)
            surface.blit(chip, rr.topleft)
            if state == "out":  # how long it's been out, against the ack timeout
                st = self.sim.packets[number]
                frac = min(1.0, (self.sim.tick - (st.last_sent or 0)) / max(1, self.sim.ack_timeout))
                bar = pygame.Rect(r.x + 3, r.bottom - 4, max(1, int((r.w - 6) * frac)), 2)
                pygame.draw.rect(surface, ACCENT_AMBER if frac < 0.75 else ACCENT_RED, bar)

    def _packet_tip(self, mouse_pos) -> tuple[str, str] | None:
        """(heading, text) for the chip under the mouse, if any."""
        for number, r in getattr(self, "_strip_rects", []):
            if r.inflate(3, 6).collidepoint(mouse_pos):
                st = self.sim.packets[number]
                state = self._packet_state(number)
                ago = self.sim.tick - (st.last_sent or 0)
                sent = f"sent {st.times_sent}x" if st.times_sent > 1 else "sent once"
                text = {
                    "new": "Not sent yet. Send launches never-sent pigeons first.",
                    "out": f"Waiting for its ACK: {sent}, last {ago} tick{'s' if ago != 1 else ''} ago.",
                    "late": f"Overdue! {sent}, last {ago} ticks ago and still no ACK: it may have been lost. "
                            "Send resends the oldest un-ACKed pigeons.",
                    "acked": f"ACK home: this message is done ({sent}).",
                }[state]
                return f"Pigeon #{number}", text
        return None

    def _just_pressed(self, key: str) -> bool:
        """Was this button pressed a moment ago? (It's drawn pushed in.)"""
        return self._pressed_btn[0] == key and self.elapsed - self._pressed_btn[1] < 0.11

    def _acks_in_flight(self) -> set[int]:
        """Packets whose ACK is still flying up to its tracker chip (shown not yet ACKed)."""
        return {f["num"] for f in self._ack_fliers if self.elapsed < f["start"] + ACK_FLY_SECONDS}

    def _draw_ack_fliers(self, surface: pygame.Surface, viewport: pygame.Rect) -> None:
        """Each ACK that lands home flies as a little green token from You up to its chip in
        the top bar's tracker, on an arc with a sparkly trail; the chip pops when it lands."""
        if not self._ack_fliers:
            return
        chips = dict(getattr(self, "_strip_rects", []))
        sx, sy = self.node_pos(self.level.source, viewport)
        sy -= 40
        keep = []
        for f in self._ack_fliers:
            age = self.elapsed - f["start"]
            if age >= ACK_FLY_SECONDS:
                self.sfx.play("count", 2.0)  # tick as it lands
                continue
            keep.append(f)
            chip = chips.get(f["num"])
            if age < 0 or chip is None:
                continue
            tx, ty = chip.center
            cx, cy = (sx + tx) / 2 - 120, min(sy, ty) - 60  # bows up and out on its way
            for trail in (0.12, 0.06, 0.0):
                k = max(0.0, age / ACK_FLY_SECONDS - trail)
                k = k * k * (3 - 2 * k)
                x = (1 - k) ** 2 * sx + 2 * (1 - k) * k * cx + k * k * tx
                y = (1 - k) ** 2 * sy + 2 * (1 - k) * k * cy + k * k * ty
                if trail:
                    pygame.draw.circle(surface, (210, 255, 226), (int(x), int(y)), int(5 - trail * 20))
                else:
                    pygame.draw.circle(surface, OUTLINE, (int(x), int(y)), 11)
                    pygame.draw.circle(surface, ACCENT_GREEN, (int(x), int(y)), 9)
                    pygame.draw.lines(surface, OUTLINE, False, [(x - 4, y), (x - 1, y + 3), (x + 4, y - 3)], 3)
        self._ack_fliers = keep

    def _pace_colour(self) -> tuple[int, int, int]:
        """The TICK / PAR counter's colour: green while 3 stars are still on, amber once
        it's 2 at best, red once it's down to 1."""
        par = self.level.par_ticks
        if par is None or self.sim.tick <= par:
            return ACCENT_GREEN
        return ACCENT_AMBER if self.sim.tick <= par * 1.5 else ACCENT_RED

    def _draw_viewport(self, surface: pygame.Surface, viewport: pygame.Rect) -> None:
        # The map's panel, drawn only where it shows: the backdrop covers everything inside
        # (`inner` below), so just its edge strips (outline, rounded corners, the shadow
        # under it) get painted. Same pixels as drawing it all, a fraction of the work.
        old_clip = surface.get_clip()
        r, sh = 14, 4
        for strip in (pygame.Rect(viewport.x, viewport.y, viewport.w, r),
                      pygame.Rect(viewport.x, viewport.bottom - r, viewport.w, r + sh),
                      pygame.Rect(viewport.x, viewport.y, r, viewport.h),
                      pygame.Rect(viewport.right - r, viewport.y, r, viewport.h)):
            surface.set_clip(strip.clip(old_clip))
            draw_cartoon_panel(surface, viewport, bg=SEA_BG, radius=r, shadow_offset=sh)
        surface.set_clip(old_clip)
        corners = self._save_corners(surface, viewport, 14)
        old_clip = surface.get_clip()
        inner = viewport.inflate(-4, -4)
        surface.set_clip(inner)
        self._draw_level_backdrop(surface, inner)

        # Screen shake: everything on the map is drawn against a jiggled viewport
        s = self.shake
        vp = viewport.move(random.uniform(-s, s), random.uniform(-s, s)) if s > 0.5 else viewport

        route_edges = self.route_edges()
        valid_next = self.valid_next_nodes()

        for edge in self.level.graph.edges:
            self._draw_edge(surface, vp, edge, edge in route_edges)
        self._draw_route_poofs(surface, vp)
        self._draw_plan_lanes(surface, vp)
        self._segs = self._lane_segments(vp)
        self._draw_route_runs(surface)
        self._draw_cat_danger(surface, vp)
        self._draw_wake_preview(surface, vp)
        self._draw_drag(surface, vp, under=True)
        self._draw_preview(surface, vp)
        if self.drawing_back:
            self._draw_back_draft(surface, vp)
        for edge in self.level.graph.edges:
            self._draw_edge_label(surface, vp, edge, edge in route_edges)

        ordered_nodes = sorted(self.level.graph.nodes.values(), key=lambda n: n.y)
        for node in ordered_nodes:
            self._draw_node(surface, vp, node, node in valid_next)

        for edge in self.level.graph.edges:
            for i, (packet, dest) in enumerate(edge.in_transit):
                self._draw_packet_pigeon(surface, vp, edge, packet, dest, i)

        self._draw_cats(surface, vp)

        for node in ordered_nodes:
            self._draw_thought_bubble(surface, vp, node)

        self._draw_drag(surface, vp, under=False)
        self._draw_hints(surface, vp)
        self._draw_particles(surface, vp)
        self._draw_popups(surface, vp)
        self._draw_pex_popup(surface, viewport)
        self._draw_bear_popup(surface, viewport)
        self._draw_cursor_tip(surface, vp)

        surface.set_clip(old_clip)
        for patch, at in corners:  # the square backdrop never pokes out past the rounded frame
            surface.blit(patch, at)
        pygame.draw.rect(surface, OUTLINE, viewport, width=2, border_radius=14)

    # ---- level backdrops (Level.theme): 0 park, 1 beach, 2 rainy town green, 3 container port,
    #      4 flooded town at sunset, 5 blizzard, 6 chalkboard (tutorial), 7 volcano, 8 space,
    #      9 night rooftops, 10 sky islands

    @property
    def bird_species(self) -> str:
        """The messenger bird that suits this level's backdrop."""
        return self.level.bird

    def _draw_level_backdrop(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        self._moon_at = None  # (Midnight Rooftops' backdrop sets it again: the bear egg's moon)
        if self.pex_mode:
            art = self._pex_image(rect.size, "cover")
            if art is not None:
                surface.blit(art, rect.topleft)
                return
        self.draw_theme(surface, rect, self.level.theme)

    def draw_theme(self, surface: pygame.Surface, rect: pygame.Rect, theme, scenery_only: bool = False,
                   shade: int = 0) -> None:
        """Draw backdrop `theme` (a Level.theme, or "title") into `rect`. With `scenery_only`
        it's laid out with no network to keep clear of (the title screen and the credits);
        otherwise around the current level's people and links. Cached per theme and size.
        `shade` bakes a dimming wash into the cached scenery (under the animated bits)."""
        render, animate = {
            0: (self._render_park, self._animate_park),
            1: (self._render_beach, self._animate_beach),
            2: (self._render_storm, self._animate_storm),   # rainy town green (Level 3: Thunder Green)
            3: (self._render_port, self._animate_port),
            4: (self._render_flood, self._animate_flood),
            5: (self._render_blizzard, self._animate_blizzard),
            6: (self._render_chalkboard, self._animate_chalkboard),
            7: (self._render_volcano, self._animate_volcano),
            8: (self._render_space, self._animate_space),
            9: (self._render_rooftops, self._animate_rooftops),  # night rooftops (Level 4)
            10: (self._render_sky, self._animate_sky),           # sky islands (Level 9)
            "title": (self._render_title_scene, self._animate_title_scene),
        }[theme]
        key = (theme, rect.size, None if scenery_only else id(self.level), shade)
        if key not in self._scenes:
            if len(self._scenes) >= 12:
                self._scenes.clear()
            self._scenery_only = scenery_only
            try:
                base, extra = render(rect)
            finally:
                self._scenery_only = False
            base = self._vignette(base, theme)
            if shade:  # a dimming wash baked in (cheaper than washing the screen every frame)
                base.blit(flat_overlay(base.get_size(), (10, 16, 30), shade), (0, 0))
            self._scenes[key] = (base, extra)
        base, extra = self._scenes[key]
        surface.blit(base, rect.topleft)
        animate(surface, rect, extra)

    @staticmethod
    def _vignette(base: pygame.Surface, theme) -> pygame.Surface:
        """Darken a backdrop gently towards its edges and corners (baked in once, when the
        backdrop is drawn, so it costs nothing per frame): it frames the map and pulls the
        eye to the middle. Bright scenes get a little more, dark ones less."""
        strength = {5: 70, 1: 62, 0: 58, 6: 46, 8: 40, 7: 44, 9: 44, 10: 60, "title": 0}.get(theme, 54)
        if not strength:
            return base
        gw, gh = 64, 36
        mask = pygame.Surface((gw, gh), pygame.SRCALPHA)
        for y in range(gh):
            for x in range(gw):
                dx, dy = (x + 0.5) / gw * 2 - 1, (y + 0.5) / gh * 2 - 1
                d = math.sqrt(dx * dx * 0.9 + dy * dy * 1.1)
                k = max(0.0, (d - 0.62) / 0.6)
                mask.set_at((x, y), (8, 14, 26, min(255, int(strength * k ** 1.5))))
        base.blit(pygame.transform.smoothscale(mask, base.get_size()), (0, 0))
        return base

    def _backdrop_clearance(self, rect: pygame.Rect):
        """Distance from a local point to the nearest person (minus their footprint)
        or link, so scenery can stay out of the way of the network."""
        vp = rect.inflate(4, 4)
        if self._scenery_only:  # title / credits: no network to keep clear of
            return lambda x, y: 1e9
        nodes = [(x - rect.x, y - rect.y)
                 for x, y in (self.node_pos(n, vp) for n in self.level.graph.nodes.values())]
        segs = []
        for e in self.level.graph.edges:
            ax, ay = self.node_pos(e.node_a, vp)
            bx, by = self.node_pos(e.node_b, vp)
            segs.append((ax - rect.x, ay - rect.y, bx - rect.x, by - rect.y))

        def clearance(x: float, y: float) -> float:
            d = 1e9
            for nx, ny in nodes:  # a person's whole body, head to name tag, not just their feet
                d = min(d, dist_point_to_segment(x, y, nx, ny - 64, nx, ny + 20) - 34)
            for s in segs:  # links, with room for the route lanes drawn along them
                d = min(d, dist_point_to_segment(x, y, *s) - 8)
            return d
        return clearance

    @staticmethod
    def _scatter(rng: random.Random, w: int, h: int, count: int, radius, clearance, taken: list,
                 footprint=None, ok=None, tries: int = 900, gap: float = 5,
                 margin: float = 4) -> list[tuple[float, float, float]]:
        """Up to `count` spots (x, y, r) for a piece of scenery. Its footprint (circles
        (cx, cy, cr) covering everything it draws; default just (x, y, r)) must sit wholly
        inside the w x h map, stay `margin` clear of people and links, and not touch any
        circle in `taken` (the rest of the scenery). Each footprint used is added to
        `taken`. `ok(footprint)` is any extra rule (off the sea, off the path...)."""
        spots: list[tuple[float, float, float]] = []
        for _ in range(tries):
            if len(spots) >= count:
                break
            x, y, r = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(*radius)
            fp = footprint(x, y, r) if footprint else [(x, y, r)]
            if not all(cr + 2 <= cx <= w - cr - 2 and cr + 2 <= cy <= h - cr - 2 for cx, cy, cr in fp):
                continue
            if not all(clearance(cx, cy) > cr + margin for cx, cy, cr in fp):
                continue
            if any(math.hypot(cx - tx, cy - ty) < cr + tr + gap for cx, cy, cr in fp for tx, ty, tr in taken):
                continue
            if ok is not None and not ok(fp):
                continue
            spots.append((x, y, r))
            taken.extend(fp)
        return spots

    def _render_beach(self, rect: pygame.Rect) -> tuple[pygame.Surface, dict]:
        """Level 2: a beach with the surging sea along the top."""
        w, h = rect.size
        surf = pygame.Surface((w, h))
        rng = random.Random(f"beach-{w}x{h}")
        clearance = self._backdrop_clearance(rect)

        top, bottom = (244, 222, 168), (228, 198, 138)
        for y in range(h):
            pygame.draw.line(surf, lerp_colour(top, bottom, y / max(1, h - 1)), (0, y), (w, y))
        for _ in range(w * h // 220):  # sand grain
            x, y = rng.uniform(0, w), rng.uniform(0, h)
            surf.set_at((int(x), int(y)), (214, 184, 124) if rng.random() < 0.6 else (252, 236, 196))

        # The sea, with a wavy shoreline; people sit at least ~110px below the top
        def shore_y(x: float) -> float:
            return 58 + math.sin(x * 0.012) * 9 + math.sin(x * 0.031 + 1) * 5

        shore = [(x, shore_y(x)) for x in range(-10, w + 20, 10)]
        pygame.draw.polygon(surf, (206, 178, 120), [(-10, 0), (w + 20, 0)] + [(x, y + 14) for x, y in shore[::-1]])
        pygame.draw.polygon(surf, (52, 136, 190), [(-10, 0), (w + 20, 0)] + shore[::-1])
        for y in range(0, 50, 2):
            pygame.draw.line(surf, lerp_colour((40, 104, 160), (64, 156, 206), y / 50), (0, y), (w, y))
        pygame.draw.polygon(surf, (64, 156, 206), [(-10, 48), (w + 20, 48)] + shore[::-1])

        taken: list = []

        def on_sand(fp) -> bool:  # clear of the sea and its lapping foam
            return all(cy - cr > shore_y(cx) + 22 for cx, cy, cr in fp)

        # Beach umbrellas with towels: footprint = towel + canopy
        umbrellas = self._scatter(rng, w, h, max(4, w * h // 110000), (26, 32), clearance, taken,
                                  lambda x, y, r: [(x, y + r * 0.55, r * 0.75), (x + r * 0.55, y - r, r)],
                                  on_sand)
        # Palm trees: footprint = trunk base and shadow + the whole canopy
        palms = self._scatter(rng, w, h, max(6, w * h // 60000), (26, 36), clearance, taken,
                              lambda x, y, r: [(x, y, r * 0.9), (x, y - r * 1.6, r * 1.6 + 6)], on_sand)
        # Shells and starfish in the gaps
        shells = self._scatter(rng, w, h, w * h // 9000, (4, 6), clearance, taken,
                               lambda x, y, r: [(x, y, 8)], on_sand, gap=2)

        for x, y, _ in shells:
            if rng.random() < 0.5:
                pts = [(x + math.cos(a) * (7 if k % 2 == 0 else 3), y + math.sin(a) * (7 if k % 2 == 0 else 3))
                       for k, a in enumerate(i * math.pi / 5 - math.pi / 2 for i in range(10))]
                pygame.draw.polygon(surf, (236, 120, 90), pts)
                pygame.draw.polygon(surf, OUTLINE, pts, 1)
            else:
                pygame.draw.ellipse(surf, (252, 232, 226), (x - 5, y - 4, 10, 8))
                pygame.draw.ellipse(surf, OUTLINE, (x - 5, y - 4, 10, 8), 1)

        for x, y, r in umbrellas:
            towel = pygame.Rect(x - r * 0.4, y - r * 0.1, r * 0.8, r * 1.3)
            col = rng.choice([(236, 92, 104), (76, 170, 236), (252, 200, 74), (120, 200, 120)])
            pygame.draw.rect(surf, OUTLINE, towel.inflate(4, 4), border_radius=4)
            pygame.draw.rect(surf, col, towel, border_radius=3)
            for k in range(1, 4):
                yy = towel.y + towel.h * k / 4
                pygame.draw.line(surf, (255, 255, 255), (towel.x + 2, yy), (towel.right - 3, yy), 2)
            pygame.draw.line(surf, OUTLINE, (x + r * 0.55, y + r * 0.2), (x + r * 0.55, y - r * 0.9), 4)
            pygame.draw.line(surf, (240, 240, 240), (x + r * 0.55, y + r * 0.2), (x + r * 0.55, y - r * 0.9), 2)
            cx, cy = x + r * 0.55, y - r * 0.9
            canopy = [(cx + math.cos(a) * r, cy + math.sin(a) * r * 0.55)
                      for a in (math.pi + math.pi * k / 12 for k in range(13))]
            stripe = rng.choice([(236, 92, 104), (76, 170, 236), (252, 200, 74)])
            for k in range(12):
                c = stripe if k % 2 == 0 else (255, 250, 240)
                pygame.draw.polygon(surf, c, [(cx, cy), canopy[k], canopy[k + 1]])
            pygame.draw.lines(surf, OUTLINE, False, canopy, 3)
            pygame.draw.line(surf, OUTLINE, canopy[0], canopy[-1], 2)

        # Palm trees, back to front
        for x, y, r in sorted(palms, key=lambda p: p[1]):
            lean = rng.choice([-1, 1]) * rng.uniform(0.1, 0.25)
            pygame.draw.ellipse(surf, (210, 178, 116), (x - r * 0.9, y - 4, r * 1.8, 12))
            pts = [(x + lean * r * (k / 6) ** 1.5 * 1.6, y - r * 1.6 * k / 6) for k in range(7)]
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                pygame.draw.line(surf, OUTLINE, (ax, ay), (bx, by), 11)
            for k, (ax, ay) in enumerate(pts):
                pygame.draw.circle(surf, (168, 120, 72) if k % 2 else (190, 140, 88), (ax, ay), 4)
            tx, ty = pts[-1]
            for a in (-2.7, -2.1, -1.57, -1.0, -0.45, 0.4, 2.75):
                ex, ey = tx + math.cos(a) * r * 1.2, ty + math.sin(a) * r * 0.75 + r * 0.25
                mx, my = (tx + ex) / 2 - math.sin(a) * 6, (ty + ey) / 2 + math.cos(a) * 6 - 6
                frond = [(tx, ty), (mx, my - 5), (ex, ey), (mx, my + 4)]
                pygame.draw.polygon(surf, (52, 150, 72), frond)
                pygame.draw.polygon(surf, OUTLINE, frond, 2)
            for dx in (-4, 4):
                pygame.draw.circle(surf, (120, 82, 46), (tx + dx, ty + 4), 4)
                pygame.draw.circle(surf, OUTLINE, (tx + dx, ty + 4), 4, 1)
        return surf, {"shore": shore}

    def _animate_beach(self, surface: pygame.Surface, rect: pygame.Rect, extra: dict) -> None:
        lap = math.sin(self.elapsed * 1.4) * 5 + 4
        foam = [(rect.x + x, rect.y + y + lap) for x, y in extra["shore"]]
        pygame.draw.lines(surface, WAVE_FOAM, False, foam, 4)
        pygame.draw.lines(surface, (150, 210, 236), False, [(x, y - 7) for x, y in foam], 2)
        for k in range(14):  # glints on the water
            x = rect.x + ((k * 137.5 + self.elapsed * 18) % (rect.w + 40)) - 20
            y = rect.y + 10 + (k * 23) % 34
            if math.sin(self.elapsed * 3 + k) > 0.3:
                pygame.draw.line(surface, (220, 244, 255), (x, y), (x + 10, y), 2)

    def _render_blizzard(self, rect: pygame.Rect) -> tuple[pygame.Surface, dict]:
        """Level 7 (Blizzard Pass): a snowed-in mountain pass in a blizzard. Snowdrifts,
        frozen ponds, rocks and snowy pines; snow drives across it sideways."""
        w, h = rect.size
        surf = pygame.Surface((w, h))
        rng = random.Random(f"blizzard-{w}x{h}")
        clearance = self._backdrop_clearance(rect)

        for y in range(h):  # cold snow, a touch bluer further down
            pygame.draw.line(surf, lerp_colour((232, 240, 250), (200, 216, 236), y / max(1, h - 1)), (0, y), (w, y))
        drifts = pygame.Surface((w, h), pygame.SRCALPHA)
        for _ in range(w * h // 9000):  # soft drift shadows and highlights
            x, y = rng.uniform(-40, w), rng.uniform(0, h)
            dw = rng.uniform(60, 160)
            pygame.draw.arc(drifts, (150, 176, 214, 70), (x, y, dw, dw * 0.35), 0.3, math.pi - 0.3, 3)
            pygame.draw.arc(drifts, (255, 255, 255, 140), (x + 4, y + 3, dw - 8, dw * 0.3), 0.4, math.pi - 0.4, 2)
        surf.blit(drifts, (0, 0))
        for _ in range(w * h // 500):  # sparkle in the snow
            surf.set_at((int(rng.uniform(0, w)), int(rng.uniform(0, h))), (255, 255, 255))

        taken: list = []
        ponds = self._scatter(rng, w, h, max(4, w * h // 110000), (26, 44), clearance, taken,
                              lambda x, y, r: [(x, y, r * 1.1 + 5)])
        rocks = self._scatter(rng, w, h, max(6, w * h // 60000), (12, 20), clearance, taken,
                              lambda x, y, r: [(x, y, r + 4)])
        pines = self._scatter(rng, w, h, max(10, w * h // 40000), (18, 28), clearance, taken,
                              lambda x, y, r: [(x, y + r * 0.2, r * 1.2), (x, y - r * 1.35, r * 0.95)])

        cracks = []
        for x, y, r in ponds:  # frozen ponds with cracks in the ice
            pr = pygame.Rect(0, 0, r * 2.2, r * 0.9)
            pr.center = (x, y)
            pygame.draw.ellipse(surf, (176, 198, 222), pr.inflate(10, 8))
            pygame.draw.ellipse(surf, (164, 214, 240), pr)
            pygame.draw.ellipse(surf, (206, 236, 250), pr.inflate(-pr.w * 0.45, -pr.h * 0.55).move(-pr.w * 0.14, -pr.h * 0.12))
            for _ in range(3):
                sx, sy = x + rng.uniform(-r * 0.6, r * 0.6), y + rng.uniform(-r * 0.2, r * 0.2)
                pts = [(sx, sy)]
                for _ in range(3):
                    sx += rng.uniform(-r * 0.3, r * 0.3)
                    sy += rng.uniform(-r * 0.12, r * 0.12)
                    pts.append((min(max(sx, pr.x + 6), pr.right - 6), min(max(sy, pr.y + 4), pr.bottom - 4)))
                pygame.draw.lines(surf, (120, 160, 196), False, pts, 1)
            cracks.append(pr)

        for x, y, r in rocks:  # rocks poking out, capped with snow
            pts = [(x + math.cos(a) * r * rng.uniform(0.8, 1.1), y + math.sin(a) * r * 0.7 * rng.uniform(0.8, 1.1))
                   for a in (k * math.pi / 4 for k in range(8))]
            pygame.draw.polygon(surf, (112, 118, 134), pts)
            pygame.draw.polygon(surf, OUTLINE, pts, 2)
            cap = [(x - r * 0.8, y - r * 0.15), (x - r * 0.4, y - r * 0.6), (x + r * 0.3, y - r * 0.7),
                   (x + r * 0.85, y - r * 0.2), (x + r * 0.3, y - r * 0.05), (x - r * 0.3, y - r * 0.1)]
            pygame.draw.polygon(surf, (250, 252, 255), cap)

        for x, y, r in sorted(pines, key=lambda p: p[1]):  # snowy pines, back to front
            pygame.draw.ellipse(surf, (176, 192, 216), (x - r, y + r * 0.4, r * 2, r * 0.6))
            pygame.draw.rect(surf, OUTLINE, (x - 4, y, 8, r * 0.7))
            shade = rng.choice([(40, 92, 82), (34, 82, 76), (48, 102, 88)])
            for k in range(3):
                ty = y - k * r * 0.62
                tw = r * (1.15 - k * 0.25)
                tri = [(x - tw, ty + r * 0.2), (x + tw, ty + r * 0.2), (x, ty - r * 0.9)]
                pygame.draw.polygon(surf, OUTLINE, [(px + (2 if px > x else -2 if px < x else 0),
                                                     py + (2 if py > ty else -2)) for px, py in tri])
                pygame.draw.polygon(surf, shade, tri)
                snow = [(x - tw * 0.55, ty - r * 0.18), (x, ty - r * 0.9), (x + tw * 0.55, ty - r * 0.18),
                        (x + tw * 0.2, ty - r * 0.3), (x - tw * 0.2, ty - r * 0.26)]
                pygame.draw.polygon(surf, (248, 252, 255), snow)

        flakes = [(rng.uniform(0, w), rng.uniform(0, h), rng.uniform(90, 170), rng.uniform(1.5, 3.2),
                   rng.uniform(0, 6.28)) for _ in range(max(90, w * h // 7000))]
        return surf, {"flakes": flakes, "ponds": cracks, "seed": rng.random() * 100}

    def _animate_blizzard(self, surface: pygame.Surface, rect: pygame.Rect, extra: dict) -> None:
        t = self.elapsed
        pen = _FxPen(rect.size)
        gust = 0.6 + 0.4 * math.sin(t * 0.7 + extra["seed"])  # the wind picks up and eases off
        for x0, y0, speed, size, phase in extra["flakes"]:
            x = (x0 + t * speed * (1.2 + gust)) % (rect.w + 40) - 20
            y = (y0 + t * speed * 0.55 + math.sin(t * 2 + phase) * 6) % (rect.h + 40) - 20
            pen.circle((140, 166, 204, 110), (x, y), size + 1)  # faint edge: visible on snow
            pen.circle((255, 255, 255, 230), (x, y), size)
        for k in range(6):  # streaks of wind-driven snow
            yy = (k * 131 + t * 40) % rect.h
            xx = (k * 257 + t * 520 * gust) % (rect.w + 300) - 150
            pen.line((255, 255, 255, int(70 * gust)), (xx, yy), (xx + 120, yy + 18), 2)
        pen.flush(surface, rect.topleft)

    def _render_chalkboard(self, rect: pygame.Rect) -> tuple[pygame.Surface, dict]:
        """Tutorial (Pigeon School): the map is drawn on a classroom chalkboard, with chalk
        doodles, sums and smudges, in a wooden frame."""
        w, h = rect.size
        surf = pygame.Surface((w, h))
        rng = random.Random(f"chalk-{w}x{h}")
        clearance = self._backdrop_clearance(rect)

        for y in range(h):
            pygame.draw.line(surf, lerp_colour((44, 82, 64), (34, 66, 52), y / max(1, h - 1)), (0, y), (w, y))
        smudge = pygame.Surface((w, h), pygame.SRCALPHA)
        for _ in range(max(8, w * h // 50000)):  # old rubbed-out chalk
            x, y, sw = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(80, 220)
            for k in range(6):
                pygame.draw.line(smudge, (230, 240, 230, 10), (x, y + k * 6), (x + sw, y + k * 6 + rng.uniform(-8, 8)), 9)
        for _ in range(w * h // 300):  # chalk dust
            smudge.set_at((int(rng.uniform(0, w)), int(rng.uniform(0, h))), (230, 240, 230, rng.randint(20, 60)))
        surf.blit(smudge, (0, 0))

        chalk = [(246, 246, 238), (250, 236, 150), (250, 180, 196), (170, 214, 250), (190, 240, 180)]
        font = pygame.font.SysFont(["comicsansms", "dejavusans", "verdana", "sans"], 26, bold=True)
        small = pygame.font.SysFont(["comicsansms", "dejavusans", "verdana", "sans"], 18, bold=True)
        taken: list = []

        def chalk_text(text, f, x, y, colour, angle):
            img = f.render(text, True, colour)
            img = pygame.transform.rotate(img, angle)
            img.set_alpha(165)
            surf.blit(img, img.get_rect(center=(x, y)))

        # The lesson title, big, in the clearest spot along the top
        title = font.render("PIGEON SCHOOL", True, chalk[0])
        tw = title.get_width()
        spots = self._scatter(rng, w, h, 1, (tw / 2, tw / 2), clearance, taken,
                              lambda x, y, r: [(x + d * (r - 22), y, 24) for d in (-1, -0.5, 0, 0.5, 1)],
                              ok=lambda fp: fp[0][1] < h * 0.4, tries=1500)
        for x, y, _ in spots:
            chalk_text("PIGEON SCHOOL", font, x, y, chalk[0], rng.uniform(-3, 3))
            pygame.draw.line(surf, lerp_colour(chalk[1], (44, 82, 64), 0.3), (x - tw / 2, y + 20), (x + tw / 2, y + 22), 3)

        words = ["ACK!", "coo coo", "1 + 1 = 2", "A B C", "hop hop!", "no cats!", "send > step", "8 x ACK",
                 "x = coo", "homework:", "fly safe"]
        rng.shuffle(words)
        for (x, y, r), word in zip(self._scatter(rng, w, h, len(words), (44, 64), clearance, taken,
                                                 lambda x, y, r: [(x - r * 0.5, y, 18), (x + r * 0.5, y, 18)]), words):
            chalk_text(word, small, x, y, rng.choice(chalk), rng.uniform(-8, 8))

        def pigeon_doodle(x, y, s, col):
            c = (*col, 170)
            layer = pygame.Surface((int(s * 4), int(s * 3)), pygame.SRCALPHA)
            ox, oy = s * 2, s * 1.6
            pygame.draw.ellipse(layer, c, (ox - s, oy - s * 0.6, s * 2, s * 1.2), 3)        # body
            pygame.draw.circle(layer, c, (ox + s * 1.1, oy - s * 0.7), s * 0.45, 3)        # head
            pygame.draw.line(layer, c, (ox + s * 1.5, oy - s * 0.7), (ox + s * 1.85, oy - s * 0.55), 3)  # beak
            pygame.draw.arc(layer, c, (ox - s * 0.6, oy - s * 1.2, s * 1.2, s * 1.0), 0.2, math.pi - 0.2, 3)  # wing
            pygame.draw.line(layer, c, (ox - s, oy), (ox - s * 1.6, oy - s * 0.3), 3)      # tail
            pygame.draw.circle(layer, c, (ox + s * 1.2, oy - s * 0.8), 2)                  # eye
            surf.blit(layer, layer.get_rect(center=(x, y)))

        for x, y, r in self._scatter(rng, w, h, max(4, w * h // 120000), (16, 22), clearance, taken,
                                     lambda x, y, r: [(x, y, r * 2)]):
            pigeon_doodle(x, y, r, rng.choice(chalk))
        for x, y, r in self._scatter(rng, w, h, max(10, w * h // 45000), (10, 16), clearance, taken,
                                     lambda x, y, r: [(x, y, r + 4)], gap=8):
            col, kind = (*rng.choice(chalk), 160), rng.random()
            layer = pygame.Surface((int(r * 2 + 8), int(r * 2 + 8)), pygame.SRCALPHA)
            cx = cy = r + 4
            if kind < 0.3:  # star
                pts = [(cx + math.cos(-math.pi / 2 + k * math.pi / 5) * (r if k % 2 == 0 else r * 0.45),
                        cy + math.sin(-math.pi / 2 + k * math.pi / 5) * (r if k % 2 == 0 else r * 0.45)) for k in range(10)]
                pygame.draw.polygon(layer, col, pts, 2)
            elif kind < 0.5:  # heart (the classic heart curve)
                pts = [(cx + r / 17 * 16 * math.sin(a) ** 3,
                        cy - r / 17 * (13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)))
                       for a in (k * math.pi / 16 for k in range(32))]
                pygame.draw.polygon(layer, col, pts, 2)
            elif kind < 0.7:  # smiley
                pygame.draw.circle(layer, col, (cx, cy), r, 2)
                pygame.draw.circle(layer, col, (cx - r * 0.35, cy - r * 0.25), 2)
                pygame.draw.circle(layer, col, (cx + r * 0.35, cy - r * 0.25), 2)
                pygame.draw.arc(layer, col, (cx - r * 0.55, cy - r * 0.3, r * 1.1, r * 0.9), math.pi + 0.3, -0.3, 2)
            elif kind < 0.85:  # tally marks
                for k in range(4):
                    pygame.draw.line(layer, col, (cx - r * 0.6 + k * r * 0.35, cy - r * 0.6),
                                     (cx - r * 0.6 + k * r * 0.35, cy + r * 0.6), 2)
                pygame.draw.line(layer, col, (cx - r * 0.8, cy + r * 0.4), (cx + r * 0.7, cy - r * 0.4), 2)
            else:  # swirl
                pygame.draw.lines(layer, col, False, [(cx + math.cos(a) * a * r / 10, cy + math.sin(a) * a * r / 10)
                                                      for a in (k * 0.4 for k in range(26))], 2)
            surf.blit(layer, (x - r - 4, y - r - 4))

        # Wooden frame round the board (inside the map's rounded border)
        fw = 10
        for k in range(fw):
            col = lerp_colour((150, 96, 54), (112, 70, 40), k / fw)
            pygame.draw.rect(surf, col, (k, k, w - 2 * k, h - 2 * k), 1)
        pygame.draw.rect(surf, (70, 44, 28), (fw, fw, w - 2 * fw, h - 2 * fw), 2)
        motes = [(rng.uniform(0, w), rng.uniform(0, h), rng.uniform(4, 10), rng.uniform(0, 6.28)) for _ in range(30)]
        return surf, {"motes": motes}

    def _animate_chalkboard(self, surface: pygame.Surface, rect: pygame.Rect, extra: dict) -> None:
        t = self.elapsed
        for x0, y0, speed, phase in extra["motes"]:  # chalk dust drifting down
            x = rect.x + (x0 + math.sin(t * 0.5 + phase) * 14) % rect.w
            y = rect.y + (y0 + t * speed) % rect.h
            pygame.draw.circle(surface, (214, 226, 214), (x, y), 1)

    def _render_volcano(self, rect: pygame.Rect) -> tuple[pygame.Surface, dict]:
        """Level 8 (Volcano Ridge): dark basalt with glowing cracks, lava pools, rocks lit
        orange from below and smoking vents (smoke, bubbles and embers move each frame)."""
        w, h = rect.size
        surf = pygame.Surface((w, h))
        rng = random.Random(f"volcano-{w}x{h}")
        clearance = self._backdrop_clearance(rect)

        for y in range(h):  # basalt, a little warmer towards the bottom
            pygame.draw.line(surf, lerp_colour((46, 38, 44), (58, 40, 40), y / max(1, h - 1)), (0, y), (w, y))
        for _ in range(w * h // 260):  # grit
            x, y = int(rng.uniform(0, w)), int(rng.uniform(0, h))
            surf.set_at((x, y), (70, 58, 62) if rng.random() < 0.6 else (34, 28, 32))
        glow = pygame.Surface((w, h), pygame.SRCALPHA)
        for _ in range(max(10, w * h // 26000)):  # cracks glowing through the rock
            x, y = rng.uniform(0, w), rng.uniform(0, h)
            pts = [(x, y)]
            for _ in range(rng.randint(3, 6)):
                x += rng.uniform(-40, 40)
                y += rng.uniform(-28, 28)
                pts.append((x, y))
            pygame.draw.lines(glow, (255, 110, 40, 60), False, pts, 6)
            pygame.draw.lines(glow, (255, 170, 70, 170), False, pts, 2)
        surf.blit(glow, (0, 0))

        taken: list = []
        pools = self._scatter(rng, w, h, max(3, w * h // 120000), (26, 46), clearance, taken,
                              lambda x, y, r: [(x, y, r * 1.1 + 8)])
        vents = self._scatter(rng, w, h, max(4, w * h // 90000), (12, 16), clearance, taken,
                              lambda x, y, r: [(x, y, r + 6), (x, y - 40, 22)])
        rocks = self._scatter(rng, w, h, max(10, w * h // 30000), (10, 22), clearance, taken,
                              lambda x, y, r: [(x, y, r + 4)])

        for x, y, r in pools:  # lava pools in a dark crust
            pr = pygame.Rect(0, 0, r * 2.2, r * 1.2)
            pr.center = (x, y)
            pygame.draw.ellipse(surf, (30, 24, 28), pr.inflate(16, 12))
            pygame.draw.ellipse(surf, OUTLINE, pr.inflate(6, 6))
            pygame.draw.ellipse(surf, (210, 60, 30), pr)
            pygame.draw.ellipse(surf, (252, 140, 40), pr.inflate(-pr.w * 0.3, -pr.h * 0.35))
            pygame.draw.ellipse(surf, (255, 214, 110), pr.inflate(-pr.w * 0.65, -pr.h * 0.7))
        for x, y, r in vents:  # little cones that smoke
            cone = [(x - r * 1.3, y + r * 0.5), (x - r * 0.45, y - r * 0.5), (x + r * 0.45, y - r * 0.5), (x + r * 1.3, y + r * 0.5)]
            pygame.draw.polygon(surf, (70, 58, 62), cone)
            pygame.draw.polygon(surf, OUTLINE, cone, 2)
            pygame.draw.ellipse(surf, (255, 130, 50), (x - r * 0.45, y - r * 0.62, r * 0.9, r * 0.26))
        for x, y, r in rocks:  # boulders, rim-lit by the lava
            pts = [(x + math.cos(a) * r * rng.uniform(0.75, 1.1), y + math.sin(a) * r * 0.75 * rng.uniform(0.8, 1.1))
                   for a in (k * math.pi / 4 for k in range(8))]
            pygame.draw.polygon(surf, (62, 52, 58), pts)
            pygame.draw.lines(surf, (226, 110, 50), False, pts[1:4], 3)  # the glow along the underside
            pygame.draw.polygon(surf, OUTLINE, pts, 2)
            pygame.draw.circle(surf, (84, 72, 78), (x - r * 0.3, y - r * 0.3), r * 0.22)

        embers = [(rng.uniform(0, w), rng.uniform(0, h), rng.uniform(18, 40), rng.uniform(0, 6.28))
                  for _ in range(max(40, w * h // 18000))]
        return surf, {"pools": pools, "vents": vents, "embers": embers}

    def _animate_volcano(self, surface: pygame.Surface, rect: pygame.Rect, extra: dict) -> None:
        t = self.elapsed
        ox, oy = rect.topleft
        pen = _FxPen(rect.size)
        for k, (x, y, r) in enumerate(extra["pools"]):  # pools pulse, bubbles rise and pop
            pulse = 0.5 + 0.5 * math.sin(t * 1.6 + k)
            pen.ellipse((255, 150, 60, int(40 + 40 * pulse)), (x - r * 1.5, y - r * 0.9, r * 3, r * 1.8))
            for j in range(3):
                f = (t * 0.7 + j / 3 + k * 0.17) % 1.0
                bx = x + math.sin(k * 3 + j * 2.1) * r * 0.6
                pen.circle((255, 220, 130, int(220 * (1 - f))), (bx, y - f * 6), 2 + 4 * f, 2)
        for k, (x, y, r) in enumerate(extra["vents"]):  # smoke curling up from the vents
            for j in range(5):
                f = (t * 0.25 + j / 5 + k * 0.13) % 1.0
                sx = x + math.sin(t * 0.8 + j + k) * 10 * f
                pen.circle((90, 84, 90, int(120 * (1 - f))), (sx, y - r * 0.5 - f * 90), 6 + 16 * f)
        for x0, y0, speed, phase in extra["embers"]:  # embers drifting up
            y = (y0 - t * speed) % (rect.h + 20) - 10
            x = x0 + math.sin(t * 1.3 + phase) * 8
            a = int(160 + 90 * math.sin(t * 5 + phase))
            pen.circle((255, 170, 70, max(0, min(255, a))), (x, y), 2)
        pen.flush(surface, (ox, oy))

    # Comet Causeway's rainbow road: seven stripes, red at the top edge to violet at the bottom
    SPACE_ROAD = [(240, 70, 96), (250, 150, 60), (250, 222, 80), (96, 212, 120),
                  (70, 164, 240), (112, 100, 232), (190, 100, 232)]

    def _render_space(self, rect: pygame.Rect) -> tuple[pygame.Surface, dict]:
        """Level 10 (Comet Causeway): deep space. Soft nebulae, stars, ringed planets and
        cratered moons, and a glowing rainbow ribbon road winding across the map (the
        network rides on top of it). Stars twinkle, sparkles race along the road and the
        odd shooting star streaks by."""
        w, h = rect.size
        surf = pygame.Surface((w, h))
        rng = random.Random(f"space-{w}x{h}")
        clearance = self._backdrop_clearance(rect)

        for y in range(h):  # inky blue at the top to deep purple at the bottom
            pygame.draw.line(surf, lerp_colour((12, 10, 38), (38, 16, 66), y / max(1, h - 1)), (0, y), (w, y))
        neb = pygame.Surface((w, h), pygame.SRCALPHA)
        for _ in range(max(4, w * h // 220000)):  # nebulae: big soft clouds of colour
            cx, cy, big = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(140, 260)
            col = rng.choice([(150, 70, 230), (60, 140, 230), (230, 80, 180), (70, 200, 200)])
            for k in range(14, 0, -1):
                pygame.draw.circle(neb, (*col, 7), (cx + rng.uniform(-30, 30), cy + rng.uniform(-20, 20)), big * k / 14)
        surf.blit(neb, (0, 0))
        for _ in range(w * h // 700):  # the starfield
            x, y = int(rng.uniform(0, w)), int(rng.uniform(0, h))
            b = rng.randint(110, 255)
            if rng.random() < 0.12:
                pygame.draw.circle(surf, (b, b, min(255, b + 20)), (x, y), 1)
            else:
                surf.set_at((x, y), (b, b, min(255, b + 30)))

        # The rainbow road: a ribbon along a gentle S-curve, stripes offset along its normal
        def road_y(x: float) -> float:
            return h * 0.5 + math.sin(x * 0.0042 + 0.7) * h * 0.26 + math.sin(x * 0.013) * 14

        sw = 8  # stripe width
        centre, normals = [], []
        for x in range(-30, w + 40, 10):
            y = road_y(x)
            dy = road_y(x + 1) - y
            n = math.hypot(1, dy)
            centre.append((x, y))
            normals.append((-dy / n, 1 / n))
        half = sw * len(self.SPACE_ROAD) / 2

        def offset(d: float) -> list[tuple[float, float]]:
            return [(x + nx * d, y + ny * d) for (x, y), (nx, ny) in zip(centre, normals)]

        road = pygame.Surface((w, h), pygame.SRCALPHA)
        for k in range(5, 0, -1):  # glow around it
            pygame.draw.lines(road, (200, 160, 255, 10), False, centre, int(half * 2 + k * 12))
        for i, col in enumerate(self.SPACE_ROAD):
            pygame.draw.lines(road, (*col, 175), False, offset(-half + sw * (i + 0.5)), sw + 1)
        for side in (-1, 1):  # bright rails along both edges
            pygame.draw.lines(road, (255, 255, 255, 210), False, offset(side * (half + 1)), 3)
        surf.blit(road, (0, 0))

        def off_road(fp) -> bool:
            return all(abs(cy - road_y(cx)) > half + 18 + cr for cx, cy, cr in fp)

        taken: list = []
        planets = self._scatter(rng, w, h, max(3, w * h // 160000), (22, 44), clearance, taken,
                                lambda x, y, r: [(x, y, r + 4), (x - r * 1.25, y, r * 0.55), (x + r * 1.25, y, r * 0.55)],
                                off_road)
        moons = self._scatter(rng, w, h, max(6, w * h // 70000), (8, 16), clearance, taken,
                              lambda x, y, r: [(x, y, r + 3)], off_road)

        for k, (x, y, r) in enumerate(planets):
            base = rng.choice([(236, 136, 90), (110, 170, 240), (230, 200, 120), (170, 110, 220), (110, 210, 170)])
            ringed = k % 2 == 0
            ring = pygame.Rect(0, 0, r * 3.2, r * 0.9)
            ring.center = (x, y)
            if ringed:  # the back half of the ring, behind the planet
                pygame.draw.arc(surf, lerp_colour(base, (255, 255, 255), 0.4), ring, 0, math.pi, 4)
            pygame.draw.circle(surf, OUTLINE, (x, y), r + 3)
            pygame.draw.circle(surf, base, (x, y), r)
            for b in range(-2, 3):  # bands across it
                by = y + b * r * 0.32
                bw = math.sqrt(max(0.0, r * r - (by - y) ** 2))
                pygame.draw.line(surf, lerp_colour(base, (0, 0, 0), 0.14 if b % 2 else 0.0),
                                 (x - bw + 2, by), (x + bw - 2, by), max(2, int(r * 0.14)))
            pygame.draw.circle(surf, lerp_colour(base, (255, 255, 255), 0.45), (x - r * 0.35, y - r * 0.35), r * 0.28)
            shade = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)  # night side
            pygame.draw.circle(shade, (0, 0, 20, 90), (r + 1 + r * 0.45, r + 1 + r * 0.35), r)
            mask = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
            pygame.draw.circle(mask, (255, 255, 255, 255), (r + 1, r + 1), r)
            shade.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
            surf.blit(shade, (x - r - 1, y - r - 1))
            if ringed:  # the front half of the ring
                pygame.draw.arc(surf, OUTLINE, ring.inflate(4, 4), math.pi, 2 * math.pi, 2)
                pygame.draw.arc(surf, lerp_colour(base, (255, 255, 255), 0.55), ring, math.pi, 2 * math.pi, 5)
        for x, y, r in moons:  # little cratered moons
            pygame.draw.circle(surf, OUTLINE, (x, y), r + 2)
            pygame.draw.circle(surf, (178, 176, 196), (x, y), r)
            for _ in range(3):
                pygame.draw.circle(surf, (140, 138, 160),
                                   (x + rng.uniform(-r * 0.5, r * 0.5), y + rng.uniform(-r * 0.5, r * 0.5)),
                                   max(1, r * rng.uniform(0.15, 0.3)))
            pygame.draw.circle(surf, (214, 212, 230), (x - r * 0.35, y - r * 0.4), max(1, r * 0.22))

        twinkle = [(rng.uniform(0, w), rng.uniform(0, h), rng.uniform(0, 6.28), rng.uniform(1.5, 3.5))
                   for _ in range(max(40, w * h // 16000))]
        return surf, {"twinkle": twinkle, "centre": centre, "normals": normals, "half": half,
                      "seed": rng.random() * 100}

    def _animate_space(self, surface: pygame.Surface, rect: pygame.Rect, extra: dict) -> None:
        t = self.elapsed
        pen = _FxPen(rect.size)
        for x, y, phase, size in extra["twinkle"]:  # twinkling stars: a little cross that pulses
            a = 0.5 + 0.5 * math.sin(t * 2.2 + phase)
            col = (255, 255, 255, int(60 + 180 * a))
            r = size * (0.6 + 0.6 * a)
            pen.line(col, (x - r, y), (x + r, y), 1)
            pen.line(col, (x, y - r), (x, y + r), 1)
        centre, normals, half = extra["centre"], extra["normals"], extra["half"]
        n = len(centre)
        for k in range(22):  # sparkles racing along the rainbow road
            u = (t * 0.06 + k / 22) % 1.0
            i = min(n - 1, int(u * n))
            (x, y), (nx, ny) = centre[i], normals[i]
            lane = math.sin(k * 2.7) * half * 0.8
            px, py = x + nx * lane, y + ny * lane
            pen.circle((255, 255, 255, 220), (px, py), 2)
            pen.circle((255, 255, 255, 60), (px, py), 6)
        period = 7.0  # a shooting star every few seconds
        cycle = (t + extra["seed"]) % period
        if cycle < 1.0:
            r = random.Random(int((t + extra["seed"]) // period))
            x0, y0 = r.uniform(rect.w * 0.1, rect.w * 0.9), r.uniform(0, rect.h * 0.4)
            f = cycle
            hx, hy = x0 + f * 420, y0 + f * 160
            for j in range(12):
                g = j / 12
                pen.line((255, 255, 255, int(200 * (1 - g) * (1 - f * 0.6))),
                                 (hx - g * 90, hy - g * 34), (hx - (g + 0.09) * 90, hy - (g + 0.09) * 34), 3)
        pen.flush(surface, rect.topleft)

    def _render_rooftops(self, rect: pygame.Rect) -> tuple[pygame.Surface, dict]:
        """Level 4 (Midnight Rooftops): the town's flat roofs from above at night, dark streets
        between them, a big moon in the clearest corner. Skylights glow (a few flicker on and
        off), chimneys smoke and the antennas' red lights blink."""
        w, h = rect.size
        surf = pygame.Surface((w, h))
        rng = random.Random(f"rooftops-{w}x{h}")
        clearance = self._backdrop_clearance(rect)

        for y in range(h):  # moonlit streets: deep indigo, a touch lighter at the bottom
            pygame.draw.line(surf, lerp_colour((24, 26, 52), (34, 34, 66), y / max(1, h - 1)), (0, y), (w, y))
        for gx in range(int(rng.uniform(60, 140)), w, 230):  # a street grid, with dashed centre lines
            pygame.draw.line(surf, (40, 42, 74), (gx, 0), (gx, h), 26)
            for y in range(0, h, 26):
                pygame.draw.line(surf, (92, 90, 110), (gx, y), (gx, y + 11), 2)
        for gy in range(int(rng.uniform(60, 120)), h, 210):
            pygame.draw.line(surf, (40, 42, 74), (0, gy), (w, gy), 26)
            for x in range(0, w, 26):
                pygame.draw.line(surf, (92, 90, 110), (x, gy), (x + 11, gy), 2)

        taken: list = []
        moon = None  # the moon in whichever corner is clearest of the network
        best = None
        for cx, cy in ((90, 90), (w - 90, 90), (90, h - 90), (w - 90, h - 90)):
            c = clearance(cx, cy) - 58
            if best is None or c > best[0]:
                best = (c, cx, cy)
        if best and best[0] > 0:
            _, mx, my = best
            taken.append((mx, my, 58))
            glow = pygame.Surface((240, 240), pygame.SRCALPHA)
            for k in range(10, 0, -1):
                pygame.draw.circle(glow, (200, 214, 255, 9), (120, 120), 40 + k * 8)
            surf.blit(glow, (mx - 120, my - 120))
            pygame.draw.circle(surf, OUTLINE, (mx, my), 44)
            pygame.draw.circle(surf, (246, 244, 222), (mx, my), 41)
            for dx, dy, cr in ((-12, -8, 9), (14, 6, 7), (-4, 16, 5), (10, -18, 4)):
                pygame.draw.circle(surf, (222, 218, 196), (mx + dx, my + dy), cr)
            moon = (mx, my)

        roofs = self._scatter(rng, w, h, max(8, w * h // 42000), (24, 40), clearance, taken,
                              lambda x, y, r: [(x, y, r * 1.12 + 4)], gap=10)
        tanks = self._scatter(rng, w, h, max(2, w * h // 220000), (14, 18), clearance, taken,
                              lambda x, y, r: [(x, y - 10, r + 6), (x, y + 10, r)])
        flicker, smoke, beacons = [], [], []
        for x, y, r in roofs:
            roof = pygame.Rect(0, 0, r * 1.6, r * 1.25)
            roof.center = (x, y)
            col = rng.choice([(70, 76, 110), (86, 74, 100), (62, 84, 104), (92, 86, 96)])
            pygame.draw.rect(surf, (16, 18, 36), roof.move(5, 6), border_radius=4)  # shadow
            pygame.draw.rect(surf, OUTLINE, roof.inflate(6, 6), border_radius=5)
            pygame.draw.rect(surf, lerp_colour(col, (255, 255, 255), 0.18), roof, border_radius=4)  # parapet
            pygame.draw.rect(surf, col, roof.inflate(-8, -8), border_radius=3)
            for k in range(rng.randint(1, 2)):  # skylights, glowing
                sky = pygame.Rect(0, 0, r * 0.42, r * 0.3)
                sky.center = (x + rng.uniform(-r * 0.4, r * 0.4), y + rng.uniform(-r * 0.3, r * 0.3))
                lit = rng.random() < 0.7
                pygame.draw.rect(surf, OUTLINE, sky.inflate(4, 4), border_radius=2)
                pygame.draw.rect(surf, (255, 214, 120) if lit else (40, 46, 72), sky, border_radius=2)
                pygame.draw.line(surf, OUTLINE, sky.midtop, sky.midbottom, 1)
                if rng.random() < 0.35:
                    flicker.append((sky, rng.uniform(0, 30), rng.uniform(3, 7)))
            kind = rng.random()
            if kind < 0.45:  # a chimney, smoking
                ch = pygame.Rect(0, 0, r * 0.26, r * 0.26)
                ch.center = (roof.right - r * 0.3, roof.y + r * 0.3)
                pygame.draw.rect(surf, OUTLINE, ch.inflate(4, 4))
                pygame.draw.rect(surf, (150, 80, 70), ch)
                pygame.draw.rect(surf, (30, 26, 34), ch.inflate(-ch.w * 0.5, -ch.h * 0.5))
                smoke.append((ch.centerx, ch.centery))
            elif kind < 0.8:  # an aerial with a blinking red light
                ax, ay = roof.x + r * 0.35, roof.y + r * 0.35
                pygame.draw.line(surf, OUTLINE, (ax - r * 0.25, ay), (ax + r * 0.25, ay), 3)
                pygame.draw.line(surf, OUTLINE, (ax - r * 0.18, ay + 6), (ax + r * 0.18, ay + 6), 2)
                pygame.draw.circle(surf, (120, 40, 50), (ax, ay), 3)
                beacons.append((ax, ay, rng.uniform(0, 6.28)))
            else:  # an air-con box
                ac = pygame.Rect(0, 0, r * 0.4, r * 0.32)
                ac.bottomright = (roof.right - 8, roof.bottom - 8)
                pygame.draw.rect(surf, OUTLINE, ac.inflate(4, 4), border_radius=2)
                pygame.draw.rect(surf, (176, 182, 196), ac, border_radius=2)
                pygame.draw.circle(surf, (110, 116, 132), ac.center, ac.h * 0.32)
        for x, y, r in tanks:  # water towers on stilts
            for dx in (-r * 0.6, r * 0.6):
                pygame.draw.line(surf, OUTLINE, (x + dx, y - 6), (x + dx * 1.2, y + 18), 3)
            pygame.draw.ellipse(surf, (16, 18, 36), (x - r, y + 12, r * 2, 10))
            body = pygame.Rect(0, 0, r * 2, r * 1.5)
            body.midbottom = (x, y + 2)
            pygame.draw.rect(surf, OUTLINE, body.inflate(4, 4), border_radius=6)
            pygame.draw.rect(surf, (128, 96, 76), body, border_radius=5)
            for k in range(1, 3):
                pygame.draw.line(surf, (96, 70, 56), (body.x, body.y + body.h * k / 3), (body.right, body.y + body.h * k / 3), 2)
            roof = [(body.x - 3, body.y), (body.right + 3, body.y), (x, body.y - r * 0.8)]
            pygame.draw.polygon(surf, (92, 70, 60), roof)
            pygame.draw.polygon(surf, OUTLINE, roof, 2)
        return surf, {"flicker": flicker, "smoke": smoke, "beacons": beacons, "moon": moon}

    def _animate_rooftops(self, surface: pygame.Surface, rect: pygame.Rect, extra: dict) -> None:
        t = self.elapsed
        ox, oy = rect.topleft
        for sky, phase, period in extra["flicker"]:  # someone switching their light off and on
            if (t + phase) % period < 0.9:
                pygame.draw.rect(surface, (40, 46, 72), sky.move(ox, oy), border_radius=2)
                pygame.draw.line(surface, OUTLINE, (sky.centerx + ox, sky.y + oy), (sky.centerx + ox, sky.bottom + oy), 1)
        pen = _FxPen(rect.size)
        if extra["moon"] is not None:  # the moon's halo breathing
            mx, my = extra["moon"]
            self._moon_at = (ox + mx, oy + my, 44)  # (click it three times...)
            pen.circle((210, 220, 255, int(26 + 14 * math.sin(t * 0.8))), (mx, my), 58, 8)
        for k, (x, y) in enumerate(extra["smoke"]):
            for j in range(4):
                f = (t * 0.22 + j / 4 + k * 0.21) % 1.0
                pen.circle((150, 150, 176, int(110 * (1 - f))), (x + f * 30 + math.sin(t + j) * 4, y - f * 46), 4 + 10 * f)
        for x, y, phase in extra["beacons"]:
            if math.sin(t * 2.2 + phase) > 0.55:
                pen.circle((255, 70, 80, 90), (x, y), 9)
        pen.flush(surface, rect.topleft)
        for x, y, phase in extra["beacons"]:
            if math.sin(t * 2.2 + phase) > 0.55:
                pygame.draw.circle(surface, (255, 90, 96), (ox + x, oy + y), 3)

    def _render_sky(self, rect: pygame.Rect) -> tuple[pygame.Surface, dict]:
        """Level 9 (Cloud Kingdom): islands floating in a bright sky above the storm. Grassy
        tops with rocky roots hanging below, little trees and cottages, cloud banks, a faint
        rainbow; puffs of cloud drift by, wind streaks blow across and balloons float past."""
        w, h = rect.size
        surf = pygame.Surface((w, h))
        rng = random.Random(f"sky-{w}x{h}")
        clearance = self._backdrop_clearance(rect)

        for y in range(h):  # deep blue up top to a hazy white near the bottom
            pygame.draw.line(surf, lerp_colour((112, 170, 236), (206, 228, 248), y / max(1, h - 1)), (0, y), (w, y))
        haze = pygame.Surface((w, h), pygame.SRCALPHA)
        rx, ry = rng.uniform(w * 0.2, w * 0.8), h * 1.15  # a faint rainbow, mostly off the bottom
        for i, col in enumerate(self.SPACE_ROAD):
            pygame.draw.circle(haze, (*col, 34), (rx, ry), h * 0.75 - i * 9, 9)
        for _ in range(max(6, w * h // 90000)):  # soft cloud banks, far away
            cx, cy, big = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(60, 130)
            for k in range(7):
                pygame.draw.circle(haze, (255, 255, 255, 40),
                                   (cx + rng.uniform(-big, big), cy + rng.uniform(-big * 0.25, big * 0.25)),
                                   big * rng.uniform(0.3, 0.6))
        surf.blit(haze, (0, 0))

        taken: list = []
        islands = self._scatter(rng, w, h, max(5, w * h // 80000), (26, 46), clearance, taken,
                                lambda x, y, r: [(x - r * 0.7, y, r * 0.75), (x + r * 0.7, y, r * 0.75),
                                                 (x, y + r * 0.55, r * 0.7), (x, y - r * 0.5, r * 0.55)], gap=12)
        for k, (x, y, r) in enumerate(sorted(islands, key=lambda p: p[1])):
            # the rocky root hanging underneath, then the grassy top
            root = [(x - r * 1.25, y), (x - r * 0.8, y + r * 0.5), (x - r * 0.3, y + r * 0.7),
                    (x, y + r * 1.15), (x + r * 0.35, y + r * 0.75), (x + r * 0.9, y + r * 0.45), (x + r * 1.25, y)]
            pygame.draw.polygon(surf, (126, 98, 84), root)
            pygame.draw.polygon(surf, (100, 76, 66), [(x - r * 0.3, y + r * 0.2), (x, y + r * 1.15), (x + r * 0.2, y + r * 0.3)])
            pygame.draw.polygon(surf, OUTLINE, root, 3)
            top = pygame.Rect(0, 0, r * 2.6, r * 0.9)
            top.center = (x, y)
            pygame.draw.ellipse(surf, OUTLINE, top.inflate(6, 6))
            pygame.draw.ellipse(surf, (96, 176, 92), top)
            pygame.draw.ellipse(surf, (132, 206, 112), top.inflate(-top.w * 0.25, -top.h * 0.4).move(-r * 0.15, -r * 0.08))
            if k % 3 == 0:  # a little cottage
                hx = x + r * 0.35
                wall = pygame.Rect(0, 0, r * 0.55, r * 0.4)
                wall.midbottom = (hx, y + r * 0.05)
                pygame.draw.rect(surf, OUTLINE, wall.inflate(4, 4))
                pygame.draw.rect(surf, (250, 240, 220), wall)
                pygame.draw.rect(surf, (90, 150, 220), wall.inflate(-wall.w * 0.6, -wall.h * 0.5))
                roof = [(wall.x - 4, wall.y), (wall.right + 4, wall.y), (hx, wall.y - r * 0.38)]
                pygame.draw.polygon(surf, (222, 92, 84), roof)
                pygame.draw.polygon(surf, OUTLINE, roof, 2)
            for j in range(1 if k % 3 == 0 else 2):  # round trees
                tx = x - r * 0.45 + j * r * 0.7
                pygame.draw.line(surf, OUTLINE, (tx, y + 2), (tx, y - r * 0.3), 4)
                pygame.draw.circle(surf, OUTLINE, (tx, y - r * 0.42), r * 0.26 + 2)
                pygame.draw.circle(surf, rng.choice([(70, 150, 84), (60, 136, 90), (86, 164, 80)]), (tx, y - r * 0.42), r * 0.26)
                pygame.draw.circle(surf, (150, 214, 130), (tx - r * 0.08, y - r * 0.5), r * 0.08)
            # a little waterfall spilling off the edge of the odd island
            if k % 4 == 1:
                fx = x - r * 0.9
                pygame.draw.line(surf, (200, 232, 255), (fx, y + 2), (fx - 2, y + r * 0.7), 4)
                pygame.draw.line(surf, (255, 255, 255), (fx + 1, y + 2), (fx - 1, y + r * 0.6), 1)

        puffs = [(rng.uniform(0, w), rng.uniform(0, h), rng.uniform(18, 34), rng.uniform(6, 14))
                 for _ in range(max(5, w * h // 140000))]
        streaks = [(rng.uniform(0, w), rng.uniform(0, h), rng.uniform(60, 130), rng.uniform(30, 70))
                   for _ in range(max(14, w * h // 40000))]
        balloons = [(rng.uniform(0, 1), rng.uniform(0.15, 0.85), rng.uniform(5, 9),
                     rng.choice([(236, 92, 104), (250, 196, 70), (120, 170, 240)])) for _ in range(2)]
        return surf, {"puffs": puffs, "streaks": streaks, "balloons": balloons}

    def _animate_sky(self, surface: pygame.Surface, rect: pygame.Rect, extra: dict) -> None:
        t = self.elapsed
        ox, oy = rect.topleft
        w, h = rect.size
        pen = _FxPen(rect.size)
        for x0, y, length, speed in extra["streaks"]:  # wind blowing across
            x = (x0 + t * speed * 3) % (w + length * 2) - length
            wob = math.sin(t * 1.5 + x0) * 4
            pen.line((255, 255, 255, 90), (x, y + wob), (x + length, y + wob * 0.4), 2)
        for x0, y, size, speed in extra["puffs"]:  # little clouds drifting by
            x = (x0 + t * speed) % (w + size * 4) - size * 2
            for dx, dy, r in ((0, 0, 1.0), (-0.9, 0.25, 0.7), (0.9, 0.2, 0.75), (0.3, -0.45, 0.65)):
                pen.circle((255, 255, 255, 150), (x + dx * size, y + dy * size), r * size)
        pen.flush(surface, rect.topleft)
        for u0, v, speed, col in extra["balloons"]:  # hot-air balloons floating past
            x = ox + ((u0 * (w + 80) + t * speed) % (w + 80)) - 40
            y = oy + v * h + math.sin(t * 0.7 + u0 * 9) * 6
            pygame.draw.line(surface, OUTLINE, (x - 8, y + 10), (x - 5, y + 22), 2)
            pygame.draw.line(surface, OUTLINE, (x + 8, y + 10), (x + 5, y + 22), 2)
            pygame.draw.rect(surface, OUTLINE, (x - 7, y + 21, 14, 10), border_radius=2)
            pygame.draw.rect(surface, (176, 120, 70), (x - 5, y + 23, 10, 6), border_radius=2)
            pygame.draw.circle(surface, OUTLINE, (x, y), 16)
            pygame.draw.circle(surface, col, (x, y), 14)
            pygame.draw.ellipse(surface, (255, 255, 255), (x - 4, y - 14, 8, 28), 2)
            pygame.draw.circle(surface, lerp_colour(col, (255, 255, 255), 0.5), (x - 6, y - 6), 4)

    def _render_storm(self, rect: pygame.Rect) -> tuple[pygame.Surface, dict]:
        """Level 3: a dark, rain-lashed town green with puddles, pines and street lamps."""
        w, h = rect.size
        surf = pygame.Surface((w, h))
        rng = random.Random(f"storm-{w}x{h}")
        clearance = self._backdrop_clearance(rect)

        top, bottom = (70, 96, 92), (48, 70, 70)
        for y in range(h):
            pygame.draw.line(surf, lerp_colour(top, bottom, y / max(1, h - 1)), (0, y), (w, y))
        for _ in range(w * h // 500):  # dark tufts
            x, y = rng.uniform(0, w), rng.uniform(0, h)
            pygame.draw.line(surf, (56, 80, 76), (x, y), (x + rng.uniform(-2, 2), y - 4), 2)

        taken: list = []
        lamp_spots = self._scatter(rng, w, h, max(3, w * h // 220000), (16, 18), clearance, taken,
                                   lambda x, y, r: [(x, y, 26), (x, y - 40, 20), (x, y - 68, 14)])
        puddle_spots = self._scatter(rng, w, h, max(6, w * h // 70000), (22, 46), clearance, taken,
                                     lambda x, y, r: [(x, y, r * 1.1 + 5)])
        pines = self._scatter(rng, w, h, max(10, w * h // 40000), (18, 28), clearance, taken,
                              lambda x, y, r: [(x, y + r * 0.2, r * 1.2), (x, y - r * 1.35, r * 0.95)])

        puddles = []
        for x, y, r in puddle_spots:
            pr = pygame.Rect(0, 0, r * 2.2, r * 0.9)
            pr.center = (x, y)
            pygame.draw.ellipse(surf, (40, 58, 62), pr.inflate(8, 6))
            pygame.draw.ellipse(surf, (78, 108, 128), pr)
            pygame.draw.ellipse(surf, (110, 140, 160), pr.inflate(-pr.w * 0.5, -pr.h * 0.6).move(-pr.w * 0.12, -pr.h * 0.12))
            puddles.append(pr)

        lamps = []
        for x, y, r in lamp_spots:
            glow = pygame.Surface((140, 140), pygame.SRCALPHA)
            for k in range(6, 0, -1):
                pygame.draw.circle(glow, (255, 220, 140, 14), (70, 70), k * 11)
            surf.blit(glow, (x - 70, y - 62 - 70))
            pygame.draw.ellipse(surf, (255, 226, 150), (x - 26, y - 6, 52, 14))
            pygame.draw.rect(surf, OUTLINE, (x - 3, y - 60, 6, 62))
            pygame.draw.rect(surf, OUTLINE, (x - 9, y - 72, 18, 16), border_radius=4)
            pygame.draw.rect(surf, (255, 226, 140), (x - 6, y - 69, 12, 10), border_radius=3)
            lamps.append((x, y))

        for x, y, r in sorted(pines, key=lambda p: p[1]):
            pygame.draw.ellipse(surf, (40, 58, 58), (x - r, y + r * 0.4, r * 2, r * 0.6))
            pygame.draw.rect(surf, OUTLINE, (x - 4, y, 8, r * 0.7))
            shade = rng.choice([(36, 96, 72), (30, 84, 66), (44, 106, 80)])
            for k in range(3):
                ty = y - k * r * 0.62
                tw = r * (1.15 - k * 0.25)
                tri = [(x - tw, ty + r * 0.2), (x + tw, ty + r * 0.2), (x, ty - r * 0.9)]
                pygame.draw.polygon(surf, OUTLINE, [(px + (2 if px > x else -2 if px < x else 0), py + (2 if py > ty else -2)) for px, py in tri])
                pygame.draw.polygon(surf, shade, tri)
                pygame.draw.line(surf, lerp_colour(shade, (180, 220, 200), 0.35), tri[2], (x - tw * 0.5, ty), 2)

        rain = [(rng.uniform(0, w), rng.uniform(0, h), rng.uniform(380, 520), rng.uniform(10, 18))
                for _ in range(max(60, w * h // 9000))]
        return surf, {"puddles": puddles, "rain": rain, "seed": rng.random() * 100}

    def _animate_storm(self, surface: pygame.Surface, rect: pygame.Rect, extra: dict) -> None:
        t = self.elapsed
        for k, pr in enumerate(extra["puddles"]):  # raindrop rings
            phase = (t * 0.9 + k * 0.37) % 1.0
            ring = pr.inflate(-pr.w * (1 - phase) * 0.8, -pr.h * (1 - phase) * 0.8).move(rect.topleft)
            pygame.draw.ellipse(surface, lerp_colour((180, 210, 230), (90, 122, 142), phase), ring, 1)
        pen = _FxPen(rect.size)
        for x0, y0, speed, length in extra["rain"]:
            y = (y0 + t * speed) % (rect.h + 40) - 20
            x = (x0 - t * speed * 0.25) % (rect.w + 40) - 20
            pen.line((200, 222, 240, 120), (x, y), (x - length * 0.25, y - length), 1)
        pen.flush(surface, rect.topleft)
        # Lightning: a double flicker every ~9 seconds
        cycle = (t + extra["seed"]) % 9.0
        if cycle < 0.08 or 0.16 < cycle < 0.22:
            surface.blit(flat_overlay(rect.size, (235, 240, 255), 70), rect.topleft)

    @staticmethod
    def _clear_box(clearance, x: float, y: float, bw: float, bh: float) -> float:
        """Smallest clearance over a 3x3 grid of points covering a bw x bh box at (x, y)."""
        return min(clearance(x + dx * bw / 2, y + dy * bh / 2)
                   for dx in (-1, 0, 1) for dy in (-1, 0, 1))

    @staticmethod
    def _draw_boat(surface, x: float, y: float, length: float, colour, facing: int) -> None:
        """Top-down cartoon boat centred on (x, y); facing = 1 (bow right) or -1."""
        L, W = length, length * 0.42

        def pts(scale: float) -> list[tuple[float, float]]:
            l, wd = L * scale, W * scale
            raw = [(-l / 2, -wd / 2), (l / 4, -wd / 2), (l / 2, 0), (l / 4, wd / 2), (-l / 2, wd / 2)]
            return [(x + px * facing, y + py) for px, py in raw]

        pygame.draw.polygon(surface, OUTLINE, pts(1.08))
        pygame.draw.polygon(surface, colour, pts(1.0))
        pygame.draw.polygon(surface, (226, 196, 146), pts(0.72))
        cabin = pygame.Rect(0, 0, L * 0.26, W * 0.5)
        cabin.center = (x - L * 0.12 * facing, y)
        pygame.draw.rect(surface, OUTLINE, cabin.inflate(4, 4), border_radius=4)
        pygame.draw.rect(surface, (250, 250, 244), cabin, border_radius=3)
        pygame.draw.rect(surface, (120, 190, 230), cabin.inflate(-cabin.w * 0.4, -cabin.h * 0.4), border_radius=2)

    CONTAINER_COLOURS = [(214, 72, 64), (52, 118, 196), (64, 160, 96), (236, 148, 48),
                         (40, 160, 170), (236, 206, 70), (150, 90, 170)]

    def _draw_container(self, surf, rect: pygame.Rect, colour) -> None:
        """A shipping container from above: corrugated roof, darker door end."""
        dark = lerp_colour(colour, OUTLINE, 0.35)
        pygame.draw.rect(surf, colour, rect, border_radius=2)
        if rect.w >= rect.h:
            for x in range(rect.x + 4, rect.right - 3, 4):
                pygame.draw.line(surf, dark, (x, rect.y + 2), (x, rect.bottom - 3), 1)
            pygame.draw.rect(surf, dark, (rect.right - 5, rect.y, 5, rect.h))
        else:
            for y in range(rect.y + 4, rect.bottom - 3, 4):
                pygame.draw.line(surf, dark, (rect.x + 2, y), (rect.right - 3, y), 1)
            pygame.draw.rect(surf, dark, (rect.x, rect.bottom - 5, rect.w, 5))
        pygame.draw.line(surf, lerp_colour(colour, (255, 255, 255), 0.4), rect.topleft, rect.topright, 1)
        pygame.draw.rect(surf, OUTLINE, rect, 2, border_radius=2)

    def _render_port(self, rect: pygame.Rect) -> tuple[pygame.Surface, dict]:
        """Level 5: a container port from above. A concrete yard with slab joints and
        painted lanes, stacks of shipping containers under gantry cranes, and the harbour
        along the top where a container ship and a tug go by."""
        w, h = rect.size
        surf = pygame.Surface((w, h))
        rng = random.Random(f"port-{w}x{h}")
        clearance = self._backdrop_clearance(rect)
        quay = 46  # water above this line

        # Concrete yard: gradient, slab joints, speckle and oil stains
        for y in range(h):
            pygame.draw.line(surf, lerp_colour((178, 182, 184), (146, 152, 158), y / max(1, h - 1)), (0, y), (w, y))
        for x in range(0, w, 64):
            pygame.draw.line(surf, (132, 138, 144), (x, quay), (x, h), 1)
        for y in range(quay + 64, h, 64):
            pygame.draw.line(surf, (132, 138, 144), (0, y), (w, y), 1)
        for _ in range(w * h // 900):
            surf.set_at((int(rng.uniform(0, w)), int(rng.uniform(quay, h))),
                        (124, 130, 136) if rng.random() < 0.5 else (198, 202, 204))
        stains = pygame.Surface((w, h), pygame.SRCALPHA)
        for _ in range(max(6, w * h // 60000)):
            x, y, r = rng.uniform(0, w), rng.uniform(quay + 20, h), rng.uniform(10, 26)
            pygame.draw.ellipse(stains, (60, 64, 72, 38), (x - r, y - r * 0.6, r * 2, r * 1.2))
        surf.blit(stains, (0, 0))

        # Painted yellow lane lines, broken wherever they'd run under people or links
        for k in range(1, 4):
            y = quay + (h - quay) * k / 4
            for x in range(0, w, 34):
                if clearance(x + 10, y) > 8:
                    pygame.draw.line(surf, (226, 192, 70), (x, y), (x + 20, y), 3)

        def box_ok(cx, cy, bw, bh, taken):
            r = pygame.Rect(0, 0, bw, bh)
            r.center = (cx, cy)
            if r.top < quay + 24 or r.bottom > h - 6 or r.left < 6 or r.right > w - 6:
                return None
            if any(r.inflate(30, 30).colliderect(t) for t in taken):
                return None
            pad = r.inflate(14, 14)  # sample every ~10px so no line can slip between samples
            nx, ny = max(2, pad.w // 10 + 1), max(2, pad.h // 10 + 1)
            clear = all(clearance(pad.x + pad.w * a / (nx - 1), pad.y + pad.h * b / (ny - 1)) > 4
                        for a in range(nx) for b in range(ny))
            return r if clear else None

        # Hatched no-parking zones
        taken: list[pygame.Rect] = []
        for _ in range(max(2, w * h // 300000)):
            for _ in range(200):
                r = box_ok(rng.uniform(0, w), rng.uniform(quay, h), rng.uniform(60, 100), rng.uniform(34, 50), taken)
                if r:
                    zone = pygame.Surface(r.size, pygame.SRCALPHA)
                    for d in range(-r.h, r.w, 14):
                        pygame.draw.line(zone, (226, 192, 70, 200), (d, r.h), (d + r.h, 0), 5)
                    surf.blit(zone, r.topleft)
                    pygame.draw.rect(surf, (226, 192, 70), r, 3)
                    taken.append(r)
                    break

        # Container stacks, some under a gantry crane
        cranes = []
        for _ in range(max(5, w * h // 60000)):
            rows, cols = rng.choice([(2, 1), (3, 1), (2, 2), (3, 2), (4, 1)])
            long = rng.random() < 0.7
            cw, ch = (46, 17) if long else (24, 17)
            bw, bh = cols * (cw + 2), rows * (ch + 2)
            for _ in range(200):
                r = box_ok(rng.uniform(0, w), rng.uniform(quay, h), bw, bh + 24, taken)
                if r:
                    block = pygame.Rect(0, 0, bw, bh)
                    block.center = r.center
                    pygame.draw.rect(surf, (118, 124, 130), block.inflate(8, 8), border_radius=3)
                    for i in range(rows):
                        for j in range(cols):
                            c = pygame.Rect(block.x + j * (cw + 2), block.y + i * (ch + 2), cw, ch)
                            self._draw_container(surf, c, rng.choice(self.CONTAINER_COLOURS))
                    if rng.random() < 0.6:
                        cranes.append((block, rng.uniform(0, 6.28), rng.uniform(0.3, 0.6)))
                    taken.append(r)
                    break

        # The quay: water, a concrete lip with bollards and tyre fenders
        for y in range(quay):
            pygame.draw.line(surf, lerp_colour((28, 86, 118), (46, 124, 156), y / quay), (0, y), (w, y))
        pygame.draw.rect(surf, (104, 108, 116), (0, quay - 2, w, 8))
        pygame.draw.line(surf, OUTLINE, (0, quay - 3), (w, quay - 3), 2)
        pygame.draw.line(surf, (236, 200, 70), (0, quay + 10), (w, quay + 10), 3)
        for x in range(30, w, 120):
            pygame.draw.rect(surf, OUTLINE, (x + 50, quay - 12, 10, 12), border_radius=3)
            pygame.draw.rect(surf, (40, 40, 46), (x + 52, quay - 10, 6, 8), border_radius=2)
            pygame.draw.circle(surf, OUTLINE, (x, quay + 2), 6)
            pygame.draw.circle(surf, (90, 96, 108), (x, quay + 2), 4)

        ship = [rng.choice(self.CONTAINER_COLOURS) for _ in range(24)]
        return surf, {"quay": quay, "cranes": cranes, "ship": ship}

    def _animate_port(self, surface: pygame.Surface, rect: pygame.Rect, extra: dict) -> None:
        t = self.elapsed
        ox, oy = rect.topleft
        quay = extra["quay"]
        old_clip = surface.get_clip()
        surface.set_clip(pygame.Rect(ox, oy, rect.w, quay - 3).clip(old_clip))
        for k in range(16):  # ripples drifting on the harbour
            x = ox + (k * 97 + t * 12) % (rect.w + 40) - 20
            y = oy + 8 + (k * 13) % (quay - 16)
            pygame.draw.line(surface, (110, 176, 206), (x, y), (x + 12, y), 2)
        # A container ship sliding along the harbour, and a tug going the other way
        length, beam = 300, 30
        sx = ox + (t * 16) % (rect.w + length + 200) - length - 100
        sy = oy + quay / 2 - 2
        for k in range(3):  # wake
            pygame.draw.line(surface, WAVE_FOAM, (sx - 20 - k * 22, sy - 8 + k * 2), (sx - 4 - k * 22, sy - 8 + k * 2), 2)
            pygame.draw.line(surface, WAVE_FOAM, (sx - 20 - k * 22, sy + 8 - k * 2), (sx - 4 - k * 22, sy + 8 - k * 2), 2)
        hull = [(sx, sy - beam / 2), (sx + length - 40, sy - beam / 2), (sx + length, sy),
                (sx + length - 40, sy + beam / 2), (sx, sy + beam / 2)]
        pygame.draw.polygon(surface, (150, 44, 52), hull)
        pygame.draw.polygon(surface, OUTLINE, hull, 3)
        bridge = pygame.Rect(sx + 8, sy - 10, 26, 20)
        pygame.draw.rect(surface, (244, 244, 238), bridge, border_radius=3)
        pygame.draw.rect(surface, OUTLINE, bridge, 2, border_radius=3)
        for i, colour in enumerate(extra["ship"]):
            col, row = divmod(i, 2)
            c = pygame.Rect(sx + 40 + col * 18, sy - 11 + row * 11, 17, 10)
            if c.right < sx + length - 44:
                pygame.draw.rect(surface, colour, c)
                pygame.draw.rect(surface, OUTLINE, c, 1)
        tx = ox + rect.w - (t * 26 + 400) % (rect.w + 160) + 80
        self._draw_boat(surface, tx, oy + quay / 2 + 4, 44, (236, 150, 48), -1)
        surface.set_clip(old_clip)
        # Gantry cranes rolling back and forth over their stacks, trolley going up and down
        for block, phase, speed in extra["cranes"]:
            span = max(0, block.w - 26)
            cx = ox + block.x + 13 + span * (0.5 + 0.5 * math.sin(t * speed + phase))
            top, bottom = oy + block.y - 9, oy + block.bottom + 9
            for x in (cx - 13, cx + 13):  # legs / girders
                pygame.draw.line(surface, OUTLINE, (x, top), (x, bottom), 7)
                pygame.draw.line(surface, (252, 196, 52), (x, top), (x, bottom), 3)
            for y in (top, bottom):
                pygame.draw.line(surface, OUTLINE, (cx - 15, y), (cx + 15, y), 7)
                pygame.draw.line(surface, (252, 196, 52), (cx - 13, y), (cx + 13, y), 3)
            ty = top + 6 + (bottom - top - 12) * (0.5 + 0.5 * math.sin(t * speed * 1.7 + phase * 2))
            trolley = pygame.Rect(0, 0, 20, 10)
            trolley.center = (cx, ty)
            pygame.draw.rect(surface, (60, 66, 78), trolley, border_radius=2)
            pygame.draw.rect(surface, OUTLINE, trolley, 2, border_radius=2)

    def _render_flood(self, rect: pygame.Rect) -> tuple[pygame.Surface, dict]:
        """Level 6: a flooded seaside town at sunset; rooftops and treetops poke out of
        the water, junk floats about and a lighthouse sweeps its beam over everything."""
        w, h = rect.size
        surf = pygame.Surface((w, h))
        rng = random.Random(f"flood-{w}x{h}")
        clearance = self._backdrop_clearance(rect)

        # Sunset-tinted floodwater: warm at the top, deep dusk blue at the bottom
        stops = [(0.0, (238, 150, 118)), (0.35, (176, 104, 142)), (0.7, (92, 84, 146)), (1.0, (52, 60, 118))]
        for y in range(h):
            f = y / max(1, h - 1)
            for (f0, c0), (f1, c1) in zip(stops, stops[1:]):
                if f <= f1:
                    pygame.draw.line(surf, lerp_colour(c0, c1, (f - f0) / (f1 - f0)), (0, y), (w, y))
                    break
        for _ in range(w * h // 2600):  # glinting reflection streaks
            x, y = rng.uniform(0, w), rng.uniform(0, h)
            warm = lerp_colour((255, 214, 160), (170, 170, 230), y / max(1, h))
            pygame.draw.line(surf, warm, (x, y), (x + rng.uniform(8, 30), y), 1)

        # Lighthouse on a rocky islet in the clearest corner
        def lighthouse_fp(lx: float, ly: float) -> list:
            return [(lx, ly + 6, 60), (lx, ly - 40, 24), (lx, ly - 80, 20)]

        taken: list = []
        lighthouse = None
        best = None
        for cx, cy in ((80, 130), (w - 80, 130), (80, h - 50), (w - 80, h - 50), (w / 2, 130), (w / 2, h - 50)):
            c = min(clearance(fx, fy) - fr for fx, fy, fr in lighthouse_fp(cx, cy))
            if best is None or c > best[0]:
                best = (c, cx, cy)
        if best and best[0] > 4:
            _, lx, ly = best
            taken.extend(lighthouse_fp(lx, ly))
            # A low, wide, jagged islet (flat slabs, not round boulders)
            islet = [(lx - 50, ly + 10), (lx - 42, ly - 2), (lx - 28, ly - 6), (lx - 16, ly - 3),
                     (lx - 4, ly - 8), (lx + 12, ly - 5), (lx + 26, ly - 9), (lx + 40, ly - 2),
                     (lx + 52, ly + 8), (lx + 30, ly + 14), (lx + 6, ly + 12), (lx - 22, ly + 15)]
            pygame.draw.ellipse(surf, (246, 236, 236), (lx - 60, ly + 4, 120, 18), 2)  # foam
            pygame.draw.polygon(surf, (112, 106, 120), islet)
            for facet in ([(lx - 40, ly), (lx - 28, ly - 4), (lx - 18, ly + 1), (lx - 32, ly + 4)],
                          [(lx + 14, ly - 3), (lx + 26, ly - 7), (lx + 36, ly - 1), (lx + 22, ly + 2)]):
                pygame.draw.polygon(surf, (146, 140, 152), facet)
            pygame.draw.polygon(surf, OUTLINE, islet, 3)
            tower = [(lx - 13, ly), (lx + 13, ly), (lx + 8, ly - 66), (lx - 8, ly - 66)]
            pygame.draw.polygon(surf, OUTLINE, [(x + (2 if x > lx else -2), y + (2 if y >= ly else -2)) for x, y in tower])
            pygame.draw.polygon(surf, (250, 246, 238), tower)
            for k in range(3):  # red stripes
                y0, y1 = ly - 8 - k * 20, ly - 18 - k * 20
                f0, f1 = (ly - y0) / 66, (ly - y1) / 66
                pygame.draw.polygon(surf, (222, 70, 80), [(lx - 13 + 5 * f0, y0), (lx + 13 - 5 * f0, y0),
                                                          (lx + 13 - 5 * f1, y1), (lx - 13 + 5 * f1, y1)])
            pygame.draw.rect(surf, OUTLINE, (lx - 12, ly - 84, 24, 20), border_radius=4)
            pygame.draw.rect(surf, (255, 232, 140), (lx - 9, ly - 81, 18, 14), border_radius=3)
            pygame.draw.polygon(surf, OUTLINE, [(lx - 14, ly - 84), (lx + 14, ly - 84), (lx, ly - 98)])
            pygame.draw.polygon(surf, (222, 70, 80), [(lx - 10, ly - 86), (lx + 10, ly - 86), (lx, ly - 95)])
            lighthouse = (lx, ly - 74)

        # Half-sunk houses (roof, chimney, a window above the waterline), back to front
        houses = self._scatter(rng, w, h, max(6, w * h // 70000), (20, 30), clearance, taken,
                               lambda x, y, r: [(x, y - r * 0.6, r * 1.3 + 6)], gap=12)
        rings = []
        for x, y, r in sorted(houses, key=lambda p: p[1]):
            wall = pygame.Rect(0, 0, r * 1.8, r * 0.8)
            wall.midbottom = (x, y)
            col = rng.choice([(246, 226, 190), (200, 226, 240), (240, 200, 206), (214, 236, 200)])
            pygame.draw.rect(surf, OUTLINE, wall.inflate(4, 4))
            pygame.draw.rect(surf, col, wall)
            win = pygame.Rect(0, 0, r * 0.5, r * 0.4)
            win.center = (x + rng.choice([-1, 1]) * r * 0.4, wall.centery - 1)
            pygame.draw.rect(surf, OUTLINE, win.inflate(4, 4), border_radius=2)
            pygame.draw.rect(surf, (255, 224, 140), win, border_radius=2)
            roof = [(wall.x - r * 0.25, wall.y), (wall.right + r * 0.25, wall.y), (x, wall.y - r * 1.05)]
            ch = pygame.Rect(0, 0, r * 0.3, r * 0.6)
            ch.bottomleft = (x + r * 0.35, wall.y - r * 0.25)
            pygame.draw.rect(surf, OUTLINE, ch.inflate(4, 4))
            pygame.draw.rect(surf, (150, 84, 70), ch)
            pygame.draw.polygon(surf, OUTLINE, [(px + (3 if px > x else -3 if px < x else 0), py + (2 if py >= wall.y else -3))
                                                for px, py in roof])
            pygame.draw.polygon(surf, rng.choice([(196, 78, 70), (92, 104, 140), (170, 100, 60)]), roof)
            pygame.draw.line(surf, (255, 200, 170), roof[2], ((roof[0][0] + roof[2][0]) / 2, (roof[0][1] + roof[2][1]) / 2), 2)
            # waterline across the bottom of the wall
            pygame.draw.ellipse(surf, (64, 70, 128), (wall.x - 8, y - 6, wall.w + 16, 12))
            pygame.draw.line(surf, (246, 236, 236), (wall.x - 6, y), (wall.right + 6, y), 2)
            rings.append((x, y, wall.w / 2 + 10))

        # Treetops poking out of the water
        for x, y, r in self._scatter(rng, w, h, max(6, w * h // 60000), (12, 20), clearance, taken,
                                     lambda x, y, r: [(x, y + r * 0.1, r * 1.45)], gap=12):
            pygame.draw.ellipse(surf, (64, 70, 128), (x - r * 1.3, y + r * 0.3, r * 2.6, r * 0.9))
            for dx, dy, br in ((0, -r * 0.3, r), (-r * 0.6, r * 0.1, r * 0.7), (r * 0.6, r * 0.1, r * 0.7)):
                pygame.draw.circle(surf, OUTLINE, (x + dx, y + dy), br + 2)
            shade = rng.choice([(64, 132, 84), (52, 118, 92), (80, 140, 76)])
            for dx, dy, br in ((0, -r * 0.3, r), (-r * 0.6, r * 0.1, r * 0.7), (r * 0.6, r * 0.1, r * 0.7)):
                pygame.draw.circle(surf, shade, (x + dx, y + dy), br)
            pygame.draw.circle(surf, lerp_colour(shade, (250, 210, 160), 0.4), (x - r * 0.3, y - r * 0.6), r * 0.35)
            rings.append((x, y + r * 0.6, r * 1.4))

        # Floating junk that bobs and drifts (drawn each frame; footprint covers the drift)
        debris = []
        for x, y, r in self._scatter(rng, w, h, max(8, w * h // 50000), (10, 14), clearance, taken,
                                     lambda x, y, r: [(x, y, r + 14)]):
            debris.append((x, y, rng.choice(["duck", "plank", "barrel", "ball"]), rng.uniform(0, 6.28),
                           rng.choice([(252, 214, 64), (236, 92, 104), (76, 170, 236)])))
        return surf, {"debris": debris, "lighthouse": lighthouse, "rings": rings}

    def _animate_flood(self, surface: pygame.Surface, rect: pygame.Rect, extra: dict) -> None:
        t = self.elapsed
        ox, oy = rect.topleft
        # Lighthouse beam sweeping round (soft, under everything else)
        if extra["lighthouse"] is not None:
            lx, ly = ox + extra["lighthouse"][0], oy + extra["lighthouse"][1]
            pen = _FxPen(rect.size)
            reach = math.hypot(rect.w, rect.h)
            a = t * 0.6
            for spread, alpha in ((0.17, 34), (0.08, 44)):
                pts = [(lx - ox, ly - oy),
                       (lx - ox + math.cos(a - spread) * reach, ly - oy + math.sin(a - spread) * reach),
                       (lx - ox + math.cos(a + spread) * reach, ly - oy + math.sin(a + spread) * reach)]
                pen.polygon((255, 240, 190, alpha), pts)
            pen.circle((255, 236, 160, 70), (lx - ox, ly - oy), 22)
            pen.flush(surface, rect.topleft)
        # Ripple rings round everything poking out of the water
        for k, (x, y, r) in enumerate(extra["rings"]):
            phase = (t * 0.5 + k * 0.29) % 1.0
            rr = r * (0.9 + 0.5 * phase)
            ring = pygame.Rect(0, 0, rr * 2, rr * 0.5)
            ring.center = (ox + x, oy + y)
            pygame.draw.ellipse(surface, lerp_colour((255, 230, 220), (120, 110, 170), phase), ring, 1)
        # Bobbing, gently circling junk
        for x, y, kind, phase, col in extra["debris"]:
            cx = ox + x + math.cos(t * 0.25 + phase) * 10
            cy = oy + y + math.sin(t * 0.25 + phase) * 6 + math.sin(t * 2 + phase) * 1.5
            pygame.draw.ellipse(surface, (210, 200, 230), (cx - 14, cy + 4, 28, 7), 1)
            if kind == "duck":
                pygame.draw.ellipse(surface, OUTLINE, (cx - 11, cy - 6, 22, 14))
                pygame.draw.ellipse(surface, (252, 214, 64), (cx - 9, cy - 4, 18, 10))
                pygame.draw.circle(surface, OUTLINE, (cx + 6, cy - 7), 6)
                pygame.draw.circle(surface, (252, 214, 64), (cx + 6, cy - 7), 4)
                pygame.draw.polygon(surface, (240, 130, 50), [(cx + 9, cy - 8), (cx + 15, cy - 6), (cx + 9, cy - 5)])
                pygame.draw.circle(surface, OUTLINE, (cx + 7, cy - 8), 1)
            elif kind == "plank":
                tilt = math.sin(t * 0.6 + phase) * 0.3
                dx, dy = math.cos(tilt) * 16, math.sin(tilt) * 16
                pygame.draw.line(surface, OUTLINE, (cx - dx, cy - dy), (cx + dx, cy + dy), 9)
                pygame.draw.line(surface, (196, 146, 96), (cx - dx, cy - dy), (cx + dx, cy + dy), 5)
            elif kind == "barrel":
                pygame.draw.circle(surface, OUTLINE, (cx, cy), 10)
                pygame.draw.circle(surface, (150, 92, 56), (cx, cy), 8)
                pygame.draw.circle(surface, (96, 96, 104), (cx, cy), 6, 2)
            else:  # beach ball
                pygame.draw.circle(surface, OUTLINE, (cx, cy), 10)
                pygame.draw.circle(surface, (252, 250, 244), (cx, cy), 8)
                spin = t * 0.8 + phase
                for k in range(3):
                    a = spin + k * 2.09
                    pygame.draw.polygon(surface, col if k == 0 else ((76, 170, 236) if k == 1 else (236, 92, 104)),
                                        [(cx, cy), (cx + math.cos(a) * 8, cy + math.sin(a) * 8),
                                         (cx + math.cos(a + 0.7) * 8, cy + math.sin(a + 0.7) * 8)])
                pygame.draw.circle(surface, OUTLINE, (cx, cy), 8, 1)

    def _animate_park(self, surface: pygame.Surface, rect: pygame.Rect, pond) -> None:
        """Ripples on the park pond."""
        if pond is not None:
            px, py, pw, ph = pond
            for i in range(2):
                t = (self.elapsed * 0.35 + i * 0.5) % 1.0
                rw, rh = pw * (0.2 + 0.6 * t), ph * (0.2 + 0.6 * t)
                ripple = pygame.Rect(0, 0, rw, rh)
                ripple.center = (rect.x + px, rect.y + py)
                col = lerp_colour((200, 232, 250), (110, 178, 218), t)
                pygame.draw.ellipse(surface, col, ripple, 2)

    def _render_title_scene(self, rect: pygame.Rect) -> tuple[pygame.Surface, dict]:
        """The title screen's own scene: the coast at a stormy dusk, a toppled phone mast and
        a snapped internet cable sparking on the shore."""
        w, h = rect.size
        surf = pygame.Surface((w, h))
        rng = random.Random(f"title-{w}x{h}")
        hy = int(h * 0.6)  # horizon

        stops = [(0.0, (24, 26, 60)), (0.5, (66, 50, 102)), (0.85, (168, 84, 110)), (1.0, (246, 150, 96))]
        for y in range(hy):
            f = y / max(1, hy - 1)
            for (f0, c0), (f1, c1) in zip(stops, stops[1:]):
                if f <= f1:
                    pygame.draw.line(surf, lerp_colour(c0, c1, (f - f0) / (f1 - f0)), (0, y), (w, y))
                    break
        for _ in range(w * hy // 4000):  # a few stars still showing up top
            x, y = rng.uniform(0, w), rng.uniform(0, hy * 0.35)
            surf.set_at((int(x), int(y)), lerp_colour((255, 255, 255), (66, 50, 102), y / (hy * 0.35)))
        # The low sun, half sunk, with a glow
        sx, sr = int(w * 0.3), int(h * 0.09)
        glow = pygame.Surface((sr * 6, sr * 6), pygame.SRCALPHA)
        for k in range(10, 0, -1):
            pygame.draw.circle(glow, (255, 170, 110, 9), (sr * 3, sr * 3), sr * 0.3 * k)
        surf.blit(glow, (sx - sr * 3, hy - sr * 3))
        pygame.draw.circle(surf, (255, 196, 120), (sx, hy), sr)
        # Sea: dusky, the sun's reflection breaking up in streaks
        for y in range(hy, h):
            pygame.draw.line(surf, lerp_colour((64, 70, 118), (14, 30, 54), (y - hy) / max(1, h - hy)), (0, y), (w, y))
        for k in range(26):
            y = hy + 4 + k * k * 0.5
            if y > h * 0.9:
                break
            half = sr * (1.1 - k * 0.03) * rng.uniform(0.6, 1.0)
            pygame.draw.line(surf, lerp_colour((255, 190, 120), (120, 90, 120), k / 26),
                             (sx - half + rng.uniform(-8, 8), y), (sx + half + rng.uniform(-8, 8), y), 2)

        # The shore in front, with the wreckage of the internet
        shore = [(-10, h + 10), (-10, h * 0.86)] + [(x, h * 0.86 + math.sin(x * 0.01) * 10 + math.sin(x * 0.033) * 5)
                                                    for x in range(0, w + 20, 20)] + [(w + 10, h + 10)]
        pygame.draw.polygon(surf, (82, 64, 80), shore)
        pygame.draw.lines(surf, (120, 96, 110), False, shore[2:-1], 3)
        for _ in range(w // 12):
            x, y = rng.uniform(0, w), rng.uniform(h * 0.9, h)
            pygame.draw.circle(surf, (104, 84, 100), (x, y), rng.uniform(1, 3))
        # Toppled phone mast lying across the beach, bottom-left
        ax, ay, bx, by = w * 0.04, h * 0.965, w * 0.27, h * 0.87
        length = math.hypot(bx - ax, by - ay)
        ux, uy = (bx - ax) / length, (by - ay) / length
        nx, ny = -uy, ux
        half = h * 0.022
        rails = [((ax + nx * half, ay + ny * half), (bx + nx * half * 0.5, by + ny * half * 0.5)),
                 ((ax - nx * half, ay - ny * half), (bx - nx * half * 0.5, by - ny * half * 0.5))]
        for (p0, p1) in rails:
            pygame.draw.line(surf, OUTLINE, p0, p1, 7)
        segs = 9
        for k in range(segs):  # red and white lattice
            t0, t1 = k / segs, (k + 1) / segs
            col = (222, 70, 80) if k % 2 == 0 else (240, 236, 230)
            a0 = (rails[0][0][0] + (rails[0][1][0] - rails[0][0][0]) * t0, rails[0][0][1] + (rails[0][1][1] - rails[0][0][1]) * t0)
            a1 = (rails[0][0][0] + (rails[0][1][0] - rails[0][0][0]) * t1, rails[0][0][1] + (rails[0][1][1] - rails[0][0][1]) * t1)
            b0 = (rails[1][0][0] + (rails[1][1][0] - rails[1][0][0]) * t0, rails[1][0][1] + (rails[1][1][1] - rails[1][0][1]) * t0)
            b1 = (rails[1][0][0] + (rails[1][1][0] - rails[1][0][0]) * t1, rails[1][0][1] + (rails[1][1][1] - rails[1][0][1]) * t1)
            pygame.draw.line(surf, col, a0, a1, 4)
            pygame.draw.line(surf, col, b0, b1, 4)
            pygame.draw.line(surf, (200, 196, 196), a0, b1, 2)
            pygame.draw.line(surf, (200, 196, 196), b0, a1, 2)
        for t, side in ((0.55, 1), (0.8, -1)):  # dishes and antennas
            cx, cy = ax + (bx - ax) * t + nx * half * side * 1.6, ay + (by - ay) * t + ny * half * side * 1.6
            pygame.draw.circle(surf, OUTLINE, (cx, cy), h * 0.017 + 2)
            pygame.draw.circle(surf, (214, 220, 228), (cx, cy), h * 0.017)
            pygame.draw.circle(surf, (150, 160, 176), (cx - 2, cy - 2), h * 0.006)
        pygame.draw.line(surf, OUTLINE, (bx, by), (bx + ux * h * 0.05, by + uy * h * 0.05), 4)
        pygame.draw.circle(surf, (255, 90, 90), (bx + ux * h * 0.05, by + uy * h * 0.05), 4)  # dead warning light
        # Snapped internet cable snaking out of the sand on the right, frayed end sparking
        cable = [(w + 10, h * 0.93)] + [(w * (1 - 0.03 * k), h * 0.93 + math.sin(k * 0.9) * h * 0.012) for k in range(1, 9)]
        pygame.draw.lines(surf, OUTLINE, False, cable, 11)
        pygame.draw.lines(surf, (50, 58, 70), False, cable, 7)
        end = cable[-1]
        for k in range(5):
            a = math.pi + (k - 2) * 0.35
            pygame.draw.line(surf, (214, 160, 80), end, (end[0] + math.cos(a) * 14, end[1] + math.sin(a) * 14), 2)

        clouds = [(rng.uniform(0, w), rng.uniform(h * 0.04, h * 0.32), rng.uniform(90, 200), rng.uniform(4, 10))
                  for _ in range(9)]
        return surf, {"hy": hy, "spark": (end[0] - 12, end[1]), "clouds": clouds,
                      "seed": rng.random() * 50}

    def _animate_title_scene(self, surface: pygame.Surface, rect: pygame.Rect, extra: dict) -> None:
        t = self.elapsed
        ox, oy = rect.topleft
        w, h = rect.size
        pen = _FxPen(rect.size)
        for x0, y, cw, speed in extra["clouds"]:  # storm clouds drifting
            x = (x0 + t * speed) % (w + cw * 2) - cw
            for dx, dy, r in ((0, 0, 0.5), (-0.35, 0.12, 0.36), (0.35, 0.1, 0.4), (0.12, -0.12, 0.34)):
                pen.circle((40, 34, 70, 150), (x + dx * cw, y + dy * cw), r * cw)
        pen.flush(surface, rect.topleft)
        hy = extra["hy"]
        for k in range(18):  # swell rolling in
            y = hy + 10 + ((k * 37 + t * 14) % (h * 0.26))
            x = ox + (k * 211 + t * 25) % (w + 80) - 40
            pygame.draw.line(surface, (110, 140, 190), (x, oy + y), (x + 26 + (y - hy) * 0.2, oy + y), 2)
        sx, sy = extra["spark"]  # the snapped cable sparking
        if (t * 3) % 1.0 < 0.55:
            for j in range(6):
                a = t * 23 + j * 1.3
                r = 6 + (a * 7 % 14)
                pygame.draw.line(surface, (255, 236, 120), (ox + sx, oy + sy),
                                 (ox + sx + math.cos(a) * r, oy + sy + math.sin(a) * r - 4), 2)
            pygame.draw.circle(surface, (255, 255, 220), (ox + sx, oy + sy), 4)

    def _render_park(self, rect: pygame.Rect) -> tuple[pygame.Surface, tuple | None]:
        w, h = rect.size
        park = pygame.Surface((w, h))
        rng = random.Random(f"park-{w}x{h}-{len(self.level.graph.nodes)}")

        # Lawn: gradient plus diagonal mowing stripes
        top, bottom = (126, 196, 100), (88, 160, 80)
        for y in range(h):
            pygame.draw.line(park, lerp_colour(top, bottom, y / max(1, h - 1)), (0, y), (w, y))
        stripes = pygame.Surface((w, h), pygame.SRCALPHA)
        band = 70
        for i in range(-h // band - 2, w // band + 2, 2):
            x0 = i * band
            pygame.draw.polygon(stripes, (255, 255, 255, 18),
                                [(x0, 0), (x0 + band, 0), (x0 + band - h * 0.4, h), (x0 - h * 0.4, h)])
        park.blit(stripes, (0, 0))

        clearance = self._backdrop_clearance(rect)  # keeps decorations off people and links

        # Winding gravel path across the lawn
        def path_y(x: float) -> float:
            return h * 0.78 + math.sin(x * 0.006 + 1.0) * h * 0.08 + math.sin(x * 0.017) * 10

        pts = [(x, path_y(x)) for x in range(-20, w + 30, 12)]
        pygame.draw.lines(park, (150, 132, 98), False, pts, 46)
        pygame.draw.lines(park, (222, 204, 160), False, pts, 38)
        for _ in range(w // 6):
            x, y = rng.choice(pts)
            pygame.draw.circle(park, (196, 176, 134), (x + rng.uniform(-8, 8), y + rng.uniform(-14, 14)), 2)

        # Pond in the clearest spot we can find
        pond = None
        pw, ph = min(220, w * 0.2), min(120, h * 0.14)
        best = None
        for _ in range(300):
            x, y = rng.uniform(pw * 0.6, w - pw * 0.6), rng.uniform(ph * 0.8, h * 0.66)
            c = min(clearance(x + dx * pw / 2, y + dy * ph / 2)
                    for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)))
            if best is None or c > best[0]:
                best = (c, x, y)
        if best and best[0] > 0:
            _, x, y = best
            pond = (x, y, pw, ph)
            body = pygame.Rect(0, 0, pw, ph)
            body.center = (x, y)
            pygame.draw.ellipse(park, (70, 120, 70), body.inflate(16, 14))
            pygame.draw.ellipse(park, (150, 140, 110), body.inflate(8, 8))
            pygame.draw.ellipse(park, (84, 156, 204), body)
            pygame.draw.ellipse(park, (120, 186, 226), body.inflate(-pw * 0.25, -ph * 0.35).move(-pw * 0.08, -ph * 0.08))
            for _ in range(4):
                lx = x + rng.uniform(-pw * 0.35, pw * 0.35)
                ly = y + rng.uniform(-ph * 0.3, ph * 0.3)
                pygame.draw.circle(park, (70, 150, 80), (lx, ly), 7)
                pygame.draw.polygon(park, (84, 156, 204), [(lx, ly), (lx + 8, ly - 3), (lx + 8, ly + 3)])

        def free(fp) -> bool:  # off the pond and the gravel path
            for cx, cy, cr in fp:
                if abs(cy - path_y(cx)) < 26 + cr:
                    return False
                if pond and ((cx - pond[0]) / (pond[2] / 2 + cr + 8)) ** 2 + \
                        ((cy - pond[1]) / (pond[3] / 2 + cr + 8)) ** 2 < 1:
                    return False
            return True

        taken: list = []
        trees = self._scatter(rng, w, h, max(8, w * h // 45000), (22, 34), clearance, taken,
                              lambda x, y, r: [(x, y, r * 1.35)], free)
        beds = self._scatter(rng, w, h, w * h // 16000, (10, 10), clearance, taken,
                             lambda x, y, r: [(x, y - 2, 18)], free, gap=3)

        # Flower beds and bushes
        for x, y, _ in beds:
            if rng.random() < 0.35:
                for dx, dy, r in ((-8, 2, 10), (8, 2, 10), (0, -5, 11)):
                    pygame.draw.circle(park, OUTLINE, (x + dx, y + dy), r + 2)
                for dx, dy, r in ((-8, 2, 10), (8, 2, 10), (0, -5, 11)):
                    pygame.draw.circle(park, (64, 140, 70), (x + dx, y + dy), r)
                pygame.draw.circle(park, (96, 176, 92), (x - 2, y - 8), 4)
            else:
                col = rng.choice([(255, 236, 120), (255, 150, 190), (255, 255, 255), (190, 160, 255)])
                for _ in range(5):
                    fx, fy = x + rng.uniform(-10, 10), y + rng.uniform(-6, 6)
                    pygame.draw.circle(park, col, (fx, fy), 3)
                    pygame.draw.circle(park, (250, 200, 70), (fx, fy), 1)

        # Trees, drawn back to front so lower ones overlap higher ones
        for x, y, r in sorted(trees, key=lambda t: t[1]):
            pygame.draw.ellipse(park, (66, 128, 62), (x - r, y + r * 0.55, r * 2, r * 0.7))
            pygame.draw.rect(park, OUTLINE, (x - 6, y, 12, r * 0.9), border_radius=3)
            pygame.draw.rect(park, (130, 88, 56), (x - 4, y + 1, 8, r * 0.9 - 2), border_radius=2)
            blobs = ((0, -r * 0.35, r), (-r * 0.55, 0, r * 0.7), (r * 0.55, 0, r * 0.7))
            for dx, dy, br in blobs:
                pygame.draw.circle(park, OUTLINE, (x + dx, y + dy), br + 2)
            shade = rng.choice([(58, 138, 70), (70, 150, 66), (52, 124, 76)])
            for dx, dy, br in blobs:
                pygame.draw.circle(park, shade, (x + dx, y + dy), br)
            pygame.draw.circle(park, lerp_colour(shade, (200, 240, 160), 0.35), (x - r * 0.3, y - r * 0.6), r * 0.35)

        return park, pond

    def _draw_coastal_backdrop(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        """Open sea between two coasts: You's beach on the left, HQ's on the right."""
        if self._sea_cache is None or self._sea_cache[0] != rect.size:
            sea = pygame.Surface(rect.size)
            top, bottom = (60, 140, 192), (28, 86, 140)
            for y in range(rect.h):
                pygame.draw.line(sea, lerp_colour(top, bottom, y / max(1, rect.h - 1)), (0, y), (rect.w, y))
            self._sea_cache = (rect.size, sea)
        surface.blit(self._sea_cache[1], rect.topleft)

        mark = (88, 164, 212)
        spacing_x, spacing_y = 110, 52
        drift = (self.elapsed * 7.0) % spacing_x
        for row, y in enumerate(range(rect.y + 30, rect.bottom, spacing_y)):
            offset = (spacing_x / 2 if row % 2 else 0) + drift
            bob = math.sin(self.elapsed * 1.3 + row) * 2
            x = rect.x - spacing_x + offset
            while x < rect.right:
                pygame.draw.arc(surface, mark, (x, y + bob, 16, 10), 0.3, math.pi - 0.3, 2)
                pygame.draw.arc(surface, mark, (x + 14, y + bob, 16, 10), 0.3, math.pi - 0.3, 2)
                x += spacing_x

        self._draw_shore(surface, rect, left=True)
        self._draw_shore(surface, rect, left=False)

    def _draw_shore(self, surface: pygame.Surface, rect: pygame.Rect, left: bool) -> None:
        width = 34
        lap = math.sin(self.elapsed * 1.8) * 4

        def edge_x(y: float, extra: float) -> float:
            wobble = math.sin(y * 0.03 + (0 if left else 2.0)) * 7 + math.sin(y * 0.011) * 5
            d = width + wobble + extra
            return rect.x + d if left else rect.right - d

        ys = list(range(rect.y - 10, rect.bottom + 20, 12))
        outer = rect.x - 2 if left else rect.right + 2
        for extra, colour in ((10 + lap, (126, 196, 222)), (4, (214, 182, 124)), (0, SAND_COL)):
            pts = [(outer, ys[0])] + [(edge_x(y, extra), y) for y in ys] + [(outer, ys[-1])]
            pygame.draw.polygon(surface, colour, pts)
        pygame.draw.lines(surface, WAVE_FOAM, False, [(edge_x(y, 10 + lap), y) for y in ys], 3)

    def _draw_edge(self, surface, viewport, edge: Edge, in_route: bool) -> None:
        grow, start = self._edge_grow(edge)  # the level's entrance: lines draw themselves out
        if grow <= 0:
            return
        ux, uy = self.node_pos(start, viewport)
        vx, vy = self.node_pos(edge.other(start), viewport)
        if grow < 1:
            k = 1 - (1 - grow) ** 3
            vx, vy = ux + (vx - ux) * k, uy + (vy - uy) * k
            pygame.draw.line(surface, OUTLINE, (ux, uy), (vx, vy), 3 + min(5, edge.capacity) + 4)
            pygame.draw.line(surface, EDGE_IDLE, (ux, uy), (vx, vy), 3 + min(5, edge.capacity))
            pygame.draw.circle(surface, (255, 255, 255), (int(vx), int(vy)), 5)  # the pen tip
            return
        load_ratio = len(edge.current_packets) / edge.capacity
        if in_route:
            color = EDGE_ROUTE
        elif edge is self.selected_edge or edge is self.hovered_edge:
            color = EDGE_HOVER
        elif load_ratio > 0:
            color = lerp_colour(EDGE_IDLE, EDGE_BUSY, load_ratio)
        else:
            color = EDGE_IDLE
        width = 3 + min(5, edge.capacity) + (3 if in_route else 0)

        if edge.has_cat:  # danger glow while a cat is hunting here
            glow = width + 10 + int(3 * math.sin(self.elapsed * 6))
            pygame.draw.line(surface, EDGE_CAT_GLOW, (ux, uy), (vx, vy), glow)
        pygame.draw.line(surface, OUTLINE, (ux, uy), (vx, vy), width + 4)
        pygame.draw.line(surface, color, (ux, uy), (vx, vy), width)

        if in_route:
            path = self.draft_out()
            for a, b in zip(path, path[1:]):
                if a.edge_to(b) is edge:
                    self._draw_airwave_pulses(surface, self.node_pos(a, viewport), self.node_pos(b, viewport),
                                              (255, 255, 255), fast=True)
                    break
        else:
            self._draw_airwave_pulses(surface, (ux, uy), (vx, vy), (218, 242, 255), fast=False)

    def _draw_plan_lanes(self, surface: pygame.Surface, viewport: pygame.Rect) -> None:
        """Saved routes as thick outlined lanes, each with its ACK route beside it: a thinner
        lane in the same colour with chevrons pointing the way the ACKs fly (shown even when
        the ACKs come back the same way). The lane under the mouse / selected / being
        dragged is drawn fatter."""
        focus = {(self.selected_plan, "out"), (self.selected_plan, "back")}
        if self.hover_lane:
            focus.add(self.hover_lane[:2])
        if self.drag:
            focus.add((self.drag["plan"], self.drag["leg"]))
        segs = self._lane_segments(viewport)
        for loud in (False, True):  # focused routes on top
            for plan, leg, i, p0, p1 in segs:
                if ((plan, leg) in focus) != loud:
                    continue
                w = self._lane_width.get((plan, leg, i), LANE_W) + (LANE_FOCUS_EXTRA if loud else 0)
                colour = self.lane_colour(plan, leg)
                pygame.draw.line(surface, OUTLINE, p0, p1, w + 4)
                pygame.draw.line(surface, colour, p0, p1, w)
                if loud:  # light centre stripe marks the focused route
                    pygame.draw.line(surface, lerp_colour(colour, (255, 255, 255), 0.6), p0, p1, 3)
                if leg == "back":
                    self._draw_chevrons(surface, p0, p1, w)

    def _draw_route_poofs(self, surface: pygame.Surface, vp: pygame.Rect) -> None:
        """A deleted route's line thins away to nothing over a third of a second."""
        if not self._route_poofs:
            return
        keep = []
        for plan, start in self._route_poofs:
            k = (self.elapsed - start) / 0.32
            if k >= 1:
                continue
            keep.append((plan, start))
            w = max(1, int(LANE_W * (1 - k) ** 2))
            for a, b in zip(plan.nodes, plan.nodes[1:]):
                p0, p1 = self.node_pos(a, vp), self.node_pos(b, vp)
                pygame.draw.line(surface, OUTLINE, p0, p1, w + 4)
                pygame.draw.line(surface, lerp_colour(plan.colour, (255, 255, 255), k), p0, p1, w)
        self._route_poofs = keep

    ROUTE_RUN_SECONDS = 0.9

    def _draw_route_runs(self, surface: pygame.Surface) -> None:
        """A just-saved route lights up: a bright spark with a fading trail races out along
        its lane to HQ and back home along its ACK lane."""
        if not self._route_runs:
            return
        keep = []
        for plan, start in self._route_runs:
            age = self.elapsed - start
            if age > self.ROUTE_RUN_SECONDS or plan not in self.plans:
                continue
            keep.append((plan, start))
            pts = []
            for leg in ("out", "back"):  # the lanes in travel order, out then home
                hops = sorted((sg for sg in self._segs if sg[0] is plan and sg[1] == leg), key=lambda sg: sg[2])
                for _, _, _, p0, p1 in hops:
                    pts += [p0, p1]
            if len(pts) < 2:
                continue
            lens = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
            total = sum(lens) or 1.0
            for j, trail in reversed(list(enumerate((0.0, 0.03, 0.06, 0.09, 0.12)))):  # tail first, spark on top
                d = max(0.0, age / self.ROUTE_RUN_SECONDS - trail) * total
                for (a, b), ln in zip(zip(pts, pts[1:]), lens):
                    if d <= ln:
                        k = d / ln if ln else 0
                        x, y = a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k
                        r = 11 - j * 1.8
                        col = (255, 255, 255) if j == 0 else lerp_colour((255, 255, 255), plan.colour, j / 5)
                        pygame.draw.circle(surface, OUTLINE, (int(x), int(y)), int(r) + 2)
                        pygame.draw.circle(surface, col, (int(x), int(y)), max(2, int(r)))
                        break
                    d -= ln
        self._route_runs = keep

    def _draw_chevrons(self, surface: pygame.Surface, p0, p1, w: int) -> None:
        """Little arrowheads marching along an ACK route, pointing the way ACKs fly."""
        length = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        if length < 70:
            return
        ux, uy = (p1[0] - p0[0]) / length, (p1[1] - p0[1]) / length
        px, py = -uy, ux
        size = max(2.5, w * 0.55)          # shrinks with the lane on a busy line
        spacing = 44 if w >= 8 else 34
        thick = w >= 8                       # thin lanes: one dark stroke, no white core
        d = 34 + (self.elapsed * 16) % spacing
        while d < length - 30:
            cx, cy = p0[0] + ux * d, p0[1] + uy * d
            pts = [(cx + ux * size, cy + uy * size),
                   (cx - ux * size + px * size, cy - uy * size + py * size),
                   (cx - ux * size - px * size, cy - uy * size - py * size)]
            chevron = [pts[1], pts[0], pts[2]]
            if thick:
                pygame.draw.lines(surface, OUTLINE, False, chevron, 4)
                pygame.draw.lines(surface, (255, 255, 255), False, chevron, 2)
            else:
                pygame.draw.lines(surface, OUTLINE, False, chevron, 2)
            d += spacing

    def _free_colour(self) -> tuple[int, int, int]:
        """A route colour no route or ACK route is using (cycling once they're all taken)."""
        used = {p.colour for p in self.plans}
        for _ in range(len(ROUTE_COLOURS)):
            colour = ROUTE_COLOURS[self.next_colour % len(ROUTE_COLOURS)]
            self.next_colour += 1
            if colour not in used:
                return colour
        return ROUTE_COLOURS[self.next_colour % len(ROUTE_COLOURS)]

    def lane_colour(self, plan: RoutePlan, leg: str) -> tuple[int, int, int]:
        """ACK lanes share their sender's colour; their arrows and thinner line set them apart."""
        return plan.colour
    def _draw_drag(self, surface: pygame.Surface, vp: pygame.Rect, under: bool) -> None:
        """Rubber band while dragging a route line, previewing the reroute. Drawn in two
        layers: the preview path under the people (`under`), labels and cursor on top."""
        if self.drag is None or not self.drag["moved"]:
            return
        plan, leg, i = self.drag["plan"], self.drag["leg"], self.drag["i"]
        path = self._leg_path(plan, leg)
        mx, my = self.mouse
        node, _ = self.hit_test(self.mouse, vp)
        preview = self._splice(path, i, node, self._leg_full_edges(plan, leg)) if node is not None else None
        if preview is not None:
            if under:
                for x, y in zip(preview, preview[1:]):
                    p0, p1 = self.node_pos(x, vp), self.node_pos(y, vp)
                    pygame.draw.line(surface, OUTLINE, p0, p1, 11)
                    draw_dashed_line(surface, (255, 255, 255), p0, p1, 7, dash=14, gap=6, offset=self.elapsed * 50)
                    draw_dashed_line(surface, plan.colour, p0, p1, 3, dash=14, gap=6, offset=self.elapsed * 50)
            else:
                nx, ny = self.node_pos(node, vp)
                self._draw_bubble(surface, nx, ny - 78, f"Drop: route via {node.name}", vp)
        elif not under:
            a, b = self.node_pos(path[i], vp), self.node_pos(path[i + 1], vp)
            for end in (a, b):
                draw_dashed_line(surface, plan.colour, end, (mx, my), 3, offset=self.elapsed * 40)
            pygame.draw.circle(surface, OUTLINE, (int(mx), int(my)), 9)
            pygame.draw.circle(surface, plan.colour if node is None else ACCENT_RED, (int(mx), int(my)), 6)
            if node is not None:
                nx, ny = self.node_pos(node, vp)
                self._draw_bubble(surface, nx, ny - 78, f"Can't route via {node.name}", vp)

    def _draw_preview(self, surface: pygame.Surface, vp: pygame.Rect) -> None:
        """Ghost of the path you'd add by clicking the person under the mouse."""
        sub_path = self.preview_path()
        if not sub_path:
            return
        colour = BACK_COLOUR if self.drawing_back else EDGE_ROUTE
        for a, b in zip(sub_path, sub_path[1:]):
            p0, p1 = self.node_pos(a, vp), self.node_pos(b, vp)
            pygame.draw.line(surface, OUTLINE, p0, p1, 8)
            draw_dashed_line(surface, colour, p0, p1, 4, dash=12, gap=7, offset=self.elapsed * 45)

    def _draw_cursor_tip(self, surface: pygame.Surface, vp: pygame.Rect) -> None:
        if self.hovered_node is None:
            self._hover_seen = None  # (so the person tooltip waits again next time)
        if self.drag is not None or self.over or not vp.collidepoint(self.mouse):
            return
        mx, my = self.mouse
        if self.halt_mode:
            node = self.hovered_node
            if node is None:
                tip = "Click someone to halt them for a step"
            elif node in self.sim.halted:
                tip = f"Halt {node.name} for another step ({self.sim.halted[node]} so far)"
            else:
                tip = f"Halt {node.name}: they hold their pigeons next step"
        elif self.reboot_mode:
            node = self.hovered_node
            if node is None:
                tip = "Click someone asleep to awaken them"
            elif node is self.level.source or self._is_hq(node):
                tip = f"{node.name} never falls asleep"
            elif self.reboot_path(node) is None:
                tip = f"No route goes through {node.name}"
            else:
                n_ways = len(self.reboot_options(node))
                tip = (f"{node.name} is awake" if not node.is_down else
                       f"Awaken {node.name} (pick which route next)" if n_ways > 1 else f"Awaken {node.name}")
        elif self.hover_cat is not None:
            n = self.hover_cat.cat_ticks
            tip = f"Cat! Snatches a pigeon a tick for {n} more tick{'s' if n != 1 else ''}"
            if self.hover_cat.cat_fresh:
                tip += " (pigeons already flying here are safe)"
        elif self.hover_lane is not None and self.hover_lane[0] is not self.selected_plan:
            n = self.plans.index(self.hover_lane[0]) + 1
            tip = (f"Click to pick Route {n}  ·  drag onto someone to send its ACKs that way"
                   if self.hover_lane[1] == "back" else
                   f"Click to pick Route {n}  ·  drag onto someone to send it that way")
        elif self.hovered_node is not None:  # after a moment: who they are and how they're doing
            node = self.hovered_node
            if node is not getattr(self, "_hover_seen", None):
                self._hover_seen, self._hover_since = node, self.elapsed
            if self.elapsed - self._hover_since < 0.55:
                return
            tip = self._person_tip(node)
        else:
            return
        txt = self.font_small.render(tip, True, OUTLINE)
        box = txt.get_rect(topleft=(mx + 16, my + 18)).inflate(14, 8)
        box.clamp_ip(vp.inflate(-8, -8))
        pygame.draw.rect(surface, PANEL_SHADOW, box.move(0, 2), border_radius=7)
        pygame.draw.rect(surface, (255, 252, 236), box, border_radius=7)
        pygame.draw.rect(surface, OUTLINE, box, width=2, border_radius=7)
        surface.blit(txt, txt.get_rect(center=box.center))

    def _person_tip(self, node: Node) -> str:
        """One line about a person: how fast they pass pigeons on, and what they're up to."""
        r = node.process_rate
        speed = (f"handles {r:g} pigeon{'s' if r != 1 else ''} a tick" if r >= 1
                 else f"handles a pigeon every {1 / r:g} ticks")
        if node is self.level.source:
            return f"{node.name}  ·  your pigeons leave the moment you Send, and ACKs count as they land"
        if node.is_down:
            return f"{node.name} is asleep: pigeons sent to them now are lost. Awaken them (R, then click them)"
        if self._is_hq(node):
            role = f"{node.name}  ·  {speed}, then sends an ACK home for each message"
        else:
            role = f"{node.name}  ·  {speed}"
        held = len(node.current_packets)
        if node in self.sim.halted:
            role += f"  ·  halted for {self.sim.halted[node]} step{'s' if self.sim.halted[node] != 1 else ''}"
        if node.processing:
            left = max(1, math.ceil((len(node.processing) - node.progress) / r - 1e-9))
            role += (f"  ·  holding {held}: this batch of {len(node.processing)} goes on in "
                     f"{left} tick{'s' if left != 1 else ''}")
        elif held:
            role += f"  ·  holding {held}"
        else:
            role += "  ·  free"
        return role

    def _draw_back_draft(self, surface: pygame.Surface, viewport: pygame.Rect) -> None:
        """The way back being drawn: marching green dashes heading home."""
        path = self.ack_draw_route
        for a, b in zip(path, path[1:]):
            ax, ay = self.node_pos(a, viewport)
            bx, by = self.node_pos(b, viewport)
            length = math.hypot(bx - ax, by - ay) or 1.0
            nx, ny = -(by - ay) / length * BACK_OFFSET, (bx - ax) / length * BACK_OFFSET
            pygame.draw.line(surface, OUTLINE, (ax + nx, ay + ny), (bx + nx, by + ny), 7)
            draw_dashed_line(surface, BACK_COLOUR, (ax + nx, ay + ny), (bx + nx, by + ny), 4,
                             dash=12, gap=6, offset=self.elapsed * 40)

    def text(self, font: pygame.font.Font, text: str, colour) -> pygame.Surface:
        """font.render(text, True, colour), cached: rendering text every frame adds up (in the
        browser build especially). Shared, so never draw onto what it returns."""
        key = (id(font), text, tuple(colour))
        surf = self._text_cache.get(key)
        if surf is None:
            if len(self._text_cache) > 600:
                self._text_cache.clear()
            surf = self._text_cache[key] = font.render(text, True, colour)
        return surf

    def _pill(self, font, text: str, colour, fill, border, radius: int = 8, pad=(16, 8),
              border_w: int = 2, shadow: bool = True) -> pygame.Surface:
        """A text label in a rounded pill with a drop shadow, made once and cached. Its corners
        are a colour key, not per-pixel alpha, so blitting it is cheap."""
        key = ("pill", id(font), text, tuple(colour), tuple(fill), tuple(border), radius, pad, border_w, shadow)
        surf = self._text_cache.get(key)
        if surf is None:
            t = font.render(text, True, colour)
            w, h = t.get_width() + pad[0], t.get_height() + pad[1]
            surf = pygame.Surface((w, h + (2 if shadow else 0)))
            surf.fill((255, 0, 255))
            surf.set_colorkey((255, 0, 255))
            body = pygame.Rect(0, 0, w, h)
            if shadow:
                pygame.draw.rect(surf, OUTLINE, body.move(0, 2), border_radius=radius)
            pygame.draw.rect(surf, fill, body, border_radius=radius)
            pygame.draw.rect(surf, border, body, width=border_w, border_radius=radius)
            surf.blit(t, t.get_rect(center=body.center))
            self._text_cache[key] = surf
        return surf

    def _draw_edge_label(self, surface, viewport, edge: Edge, in_route: bool) -> None:
        if self._edge_grow(edge)[0] < 1:
            return  # still drawing itself in
        ux, uy = self.node_pos(edge.node_a, viewport)
        vx, vy = self.node_pos(edge.node_b, viewport)
        load_ratio = len(edge.current_packets) / edge.capacity
        if in_route:
            color = EDGE_ROUTE
        elif edge is self.selected_edge or edge is self.hovered_edge:
            color = EDGE_HOVER
        elif load_ratio > 0:
            color = lerp_colour(EDGE_IDLE, EDGE_BUSY, load_ratio)
        else:
            color = EDGE_IDLE
        text_color = TEXT_PRIMARY if (in_route or load_ratio > 0) else TEXT_MUTED
        pill = self._pill(self.font_heading, f"{len(edge.current_packets)}/{edge.capacity}", text_color,
                          (24, 38, 60), color)
        surface.blit(pill, pill.get_rect(center=(int((ux + vx) / 2), int((uy + vy) / 2) + 1)))  # (+1: its shadow)

    def _draw_airwave_pulses(self, surface, start, end, color, fast: bool) -> None:
        dx, dy = end[0] - start[0], end[1] - start[1]
        length = math.hypot(dx, dy)
        if length < 1:
            return
        ux, uy = dx / length, dy / length
        nx, ny = -uy, ux
        count = 3 if fast else 1
        speed = 0.48 if fast else 0.18
        for i in range(count):
            t = (self.elapsed * speed + i / count) % 1.0
            if t < 0.16 or t > 0.84:
                continue
            cx, cy = start[0] + dx * t, start[1] + dy * t
            span = 6 if fast else 4
            pygame.draw.lines(surface, color, False, [
                (cx + nx * span - ux * 3, cy + ny * span - uy * 3),
                (cx + ux * 3, cy + uy * 3),
                (cx - nx * span - ux * 3, cy - ny * span - uy * 3),
            ], 2)

    @staticmethod
    def _save_corners(surface: pygame.Surface, rect: pygame.Rect, radius: int) -> list[tuple]:
        """Copies of what's just outside each rounded corner of `rect` (the page behind),
        to paste back after drawing square things inside it."""
        key = (255, 0, 255)
        r = radius + 2
        out = []
        for x, y in ((rect.x, rect.y), (rect.right - r, rect.y), (rect.x, rect.bottom - r),
                     (rect.right - r, rect.bottom - r)):
            area = pygame.Rect(x, y, r, r).clip(surface.get_rect())
            if area.w <= 0 or area.h <= 0:
                continue
            patch = surface.subsurface(area).copy()
            pygame.draw.rect(patch, key, rect.move(-area.x, -area.y), border_radius=radius)  # inside: see-through
            patch.set_colorkey(key)
            out.append((patch, area.topleft))
        return out

    def _draw_cat_danger(self, surface: pygame.Surface, vp: pygame.Rect) -> None:
        """A line with a cat on it glows red right over its route lanes, so the danger
        shows even when the lanes cover the line."""
        cat_edges = [e for e in self.level.graph.edges if e.has_cat]
        if not cat_edges:
            return
        pulse = 0.5 + 0.5 * math.sin(self.elapsed * 6)
        pen = _FxPen(surface.get_size())
        for edge in cat_edges:
            ax, ay = self.node_pos(edge.node_a, vp)
            bx, by = self.node_pos(edge.node_b, vp)
            length = math.hypot(bx - ax, by - ay) or 1.0
            ux, uy = (bx - ax) / length, (by - ay) / length
            nx, ny = -uy, ux
            half = self._lane_band.get(edge, 6) + 5 + 2 * pulse
            a0, b0 = (ax + ux * 30, ay + uy * 30), (bx - ux * 30, by - uy * 30)  # clear of the people
            band = [(a0[0] + nx * half, a0[1] + ny * half), (b0[0] + nx * half, b0[1] + ny * half),
                    (b0[0] - nx * half, b0[1] - ny * half), (a0[0] - nx * half, a0[1] - ny * half)]
            pen.polygon((255, 70, 60, int(70 + 60 * pulse)), band)
            d = (self.elapsed * 30) % 22  # hazard stripes marching across the band
            while d < length - 70:
                cx, cy = a0[0] + ux * d, a0[1] + uy * d
                pen.line((255, 230, 220, int(90 + 60 * pulse)),
                                 (cx + nx * half, cy + ny * half),
                                 (cx + ux * 10 - nx * half, cy + uy * 10 - ny * half), 3)
                d += 22
            for side in (1, -1):
                pen.line((*EDGE_CAT_GLOW, 255), (a0[0] + nx * half * side, a0[1] + ny * half * side),
                                 (b0[0] + nx * half * side, b0[1] + ny * half * side), 3)
        pen.flush(surface, (0, 0))

    def _draw_node(self, surface, viewport, node: Node, is_valid_next: bool) -> None:
        pad_k, drop = self._intro_person(node)  # the level's entrance: popping in / dropping in
        if pad_k <= 0.02:
            return
        cx, cy = self.node_pos(node, viewport)
        pos = (int(cx), int(cy))
        in_route = node in self.draft_out() or node in self.ack_draw_route
        is_hovered = node is self.hovered_node
        is_selected = node is self.selected_node
        asleep = node.is_down
        shown_count, _ = self._apparent_load(node)
        busy = bool(node.processing) and not asleep

        if asleep:
            ring_color, role, sprite_state = ASLEEP_COL, "relay", "asleep"
        elif node is self.level.source:
            ring_color, role = ACCENT_GREEN, "source"
            sprite_state = "working" if busy else "normal"
        elif self._is_hq(node):
            ring_color, role = ACCENT_AMBER, "destination"
            sprite_state = "working" if busy else "normal"
        else:
            ring_color, role = (ACCENT_CYAN if in_route else ACCENT_BLUE), "relay"
            sprite_state = "working" if busy else "normal"

        pad_rx, pad_ry = max(7, 34 * pad_k), max(3, 14 * pad_k)
        water_shadow = pygame.Rect(0, 0, pad_rx * 2 + 8, pad_ry * 2 + 6)
        water_shadow.center = (pos[0], pos[1] + 5)
        pygame.draw.ellipse(surface, (18, 52, 86), water_shadow)

        if is_valid_next:
            pulse = 5 + int(3 * math.sin(self.elapsed * 5.5))
            ring_rect = pygame.Rect(0, 0, (pad_rx + pulse) * 2, (pad_ry + pulse * 0.5) * 2)
            ring_rect.center = (pos[0], pos[1] + 2)
            glow = BACK_COLOUR if self.drawing_back else ACCENT_CYAN
            pygame.draw.ellipse(surface, OUTLINE, ring_rect.inflate(2, 2), width=5)
            pygame.draw.ellipse(surface, glow, ring_rect, width=3)

        if is_selected or is_hovered:
            sel_rect = pygame.Rect(0, 0, (pad_rx + 6) * 2, (pad_ry + 4) * 2)
            sel_rect.center = (pos[0], pos[1] + 2)
            pygame.draw.ellipse(surface, (255, 240, 140), sel_rect, width=3)

        sand_rect = pygame.Rect(0, 0, pad_rx * 2, pad_ry * 2)
        sand_rect.center = (pos[0], pos[1] + 2)
        pygame.draw.ellipse(surface, SAND_COL, sand_rect)
        pygame.draw.ellipse(surface, OUTLINE, sand_rect, width=2)
        turf_rect = pygame.Rect(0, 0, max(2, (pad_rx - 6) * 2), max(2, (pad_ry - 4) * 2))
        turf_rect.center = (pos[0], pos[1] + 1)
        pygame.draw.ellipse(surface, (112, 100, 176) if asleep else GRASS_COL, turf_rect)
        pygame.draw.ellipse(surface, ring_color, sand_rect, width=3)

        high = min(0.75, drop / 300)  # still falling in: a smaller shadow under them
        foot_shadow = pygame.Rect(0, 0, 36 * (1 - high) * min(1.0, pad_k), 10 * (1 - high))
        foot_shadow.center = (pos[0], pos[1] + 1)
        pygame.draw.ellipse(surface, (48, 114, 62) if not asleep else (80, 70, 136), foot_shadow)

        bob = int(math.sin(self.elapsed * 9.0) * 2) if busy else (int(math.sin(self.elapsed * 1.6) * 2) if asleep else 0)
        hop = self.elapsed - self._idle_hops.get(node, -9.0)
        if 0 <= hop < 0.34 and not busy and not asleep:  # an idle hop: up and back down
            bob -= int(math.sin(hop / 0.34 * math.pi) * 5)
        bear = self.bear_mode and role in ("source", "destination")
        person_sprite = (self.sprites.get_bear("isaac" if role == "source" else "phoebe", sprite_state) if bear
                         else self.sprites.get_person(node.name, role=role, state=sprite_state))
        sx, sy = self._bump_scale(node)
        if sx != 1.0 or sy != 1.0:  # squash and stretch
            w0, h0 = person_sprite.get_size()
            person_sprite = pygame.transform.smoothscale(person_sprite, (max(1, int(w0 * sx)), max(1, int(h0 * sy))))
        surface.blit(person_sprite, person_sprite.get_rect(midbottom=(pos[0], pos[1] + 4 + bob - int(drop))))
        if pad_k < 1.0:
            return  # tags and labels appear once they've landed
        if bear:
            self._draw_bear_hearts(surface, pos, sum(map(ord, node.name)))

        if node is self.level.source or self._is_hq(node):
            tag = "SRC" if node is self.level.source else "HQ"
            tag_surf = self.text(self.font_badge, tag, OUTLINE)
            tag_rect = tag_surf.get_rect(center=(pos[0] - 34, pos[1] - 6))
            pill = tag_rect.inflate(8, 4)
            pygame.draw.rect(surface, ring_color, pill, border_radius=6)
            pygame.draw.rect(surface, OUTLINE, pill, width=2, border_radius=6)
            surface.blit(tag_surf, tag_rect)

        if shown_count:
            q_txt = self.text(self.font_badge, str(shown_count), OUTLINE)
            q_pos = (pos[0] + 30, pos[1] - 12)
            pygame.draw.circle(surface, ACCENT_AMBER, q_pos, 10)
            pygame.draw.circle(surface, OUTLINE, q_pos, 10, width=2)
            surface.blit(q_txt, q_txt.get_rect(center=q_pos))

        if node in self.sim.halted:  # stop sign above their head until the step happens
            sx, sy = pos[0] - 34, pos[1] - 62
            octo = [(sx + 19 * math.cos(math.pi / 8 + k * math.pi / 4),
                     sy + 19 * math.sin(math.pi / 8 + k * math.pi / 4)) for k in range(8)]
            pygame.draw.polygon(surface, (214, 48, 58), octo)
            pygame.draw.polygon(surface, OUTLINE, octo, 3)
            st = self.font_body.render("HALT", True, (255, 255, 255))
            surface.blit(st, st.get_rect(center=(sx, sy)))
            steps = self.sim.halted[node]
            if steps > 1:  # stacked halts: how many steps they'll hold for
                n_txt = self.font_heading.render(f"x{steps}", True, OUTLINE)
                n_pos = (int(sx + 18), int(sy + 15))
                pygame.draw.circle(surface, (255, 255, 255), n_pos, 13)
                pygame.draw.circle(surface, OUTLINE, n_pos, 13, 3)
                surface.blit(n_txt, n_txt.get_rect(center=n_pos))

        tag_y = pos[1] + 48
        if asleep:  # snoring Zs drifting up, and an ASLEEP tag under their name
            for k in range(3):
                t = (self.elapsed * 0.6 + k / 3) % 1.0
                zx, zy = pos[0] + 18 + t * 22, pos[1] - 78 - t * 34
                font = (self.font_body, self.font_heading, self.font_title)[k]
                z = font.render("z" if k < 2 else "Z", True, (255, 255, 255))
                zo = font.render("z" if k < 2 else "Z", True, OUTLINE)
                alpha = int(255 * min(1.0, (1 - t) * 2.5))
                z.set_alpha(alpha)
                zo.set_alpha(alpha)
                for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
                    surface.blit(zo, (zx + ox, zy + oy))
                surface.blit(z, (zx, zy))
            sl = self.text(self.font_heading, "ASLEEP", OUTLINE)
            sl_rect = sl.get_rect(center=(pos[0], tag_y))
            pygame.draw.rect(surface, ASLEEP_COL, sl_rect.inflate(14, 6), border_radius=8)
            pygame.draw.rect(surface, OUTLINE, sl_rect.inflate(14, 6), width=2, border_radius=8)
            surface.blit(sl, sl_rect)
            tag_y += 22
        if node.reboot_pending:
            rb_surf = self.font_badge.render("⟳ WAKE-UP COMING", True, OUTLINE)
            rb_rect = rb_surf.get_rect(center=(pos[0], tag_y))
            rb_pill = rb_rect.inflate(10, 4)
            pygame.draw.rect(surface, ACCENT_AMBER, rb_pill, border_radius=6)
            pygame.draw.rect(surface, OUTLINE, rb_pill, width=2, border_radius=6)
            surface.blit(rb_surf, rb_rect)

        name_pill = self._pill(self.font_body, node.name, TEXT_PRIMARY, PANEL_BG,
                               ring_color if in_route else OUTLINE, radius=7, pad=(12, 4))
        surface.blit(name_pill, name_pill.get_rect(center=(pos[0], pos[1] + 28)))

    def _apparent_load(self, node: Node) -> tuple[int, float]:
        """(pigeons the person holds, batch progress 0..1). Asleep people keep what
        they held, frozen."""
        if node.is_down:
            return len(node.current_packets), node.stuck_frac
        frac = node.progress / len(node.processing) if node.processing else 0.0
        return len(node.current_packets), min(1.0, frac)

    def _draw_thought_bubble(self, surface, viewport, node: Node) -> None:
        if node.is_down:
            return  # asleep: snoring, not thinking
        count, frac = self._apparent_load(node)
        if not count or not (node.processing or node.inbox or node.is_down):
            return
        cx, cy = self.node_pos(node, viewport)
        pos = (int(cx), int(cy))
        side = -1 if (pos[0] + 108 > viewport.right) else 1
        head_x, head_y = pos[0] + side * 16, pos[1] - 66
        for px, py, r in [(head_x + side * 4, head_y - 2, 4), (head_x + side * 13, head_y - 10, 6)]:
            pygame.draw.circle(surface, (248, 250, 255), (px, py), r)
            pygame.draw.circle(surface, OUTLINE, (px, py), r, 2)
        text_surf = self.font_badge.render(f"x{count}", True, OUTLINE)
        bw, bh = max(64, text_surf.get_width() + 40), 34
        bx = head_x + side * 20 if side == 1 else head_x + side * 20 - bw
        bubble = pygame.Rect(bx, head_y - 14 - bh, bw, bh)
        pygame.draw.rect(surface, PANEL_SHADOW, bubble.move(0, 3), border_radius=13)
        pygame.draw.rect(surface, (250, 252, 255), bubble, border_radius=13)
        pygame.draw.rect(surface, OUTLINE, bubble, width=2, border_radius=13)
        spin_c = (bubble.x + 15, bubble.y + 13)
        head = int(self.elapsed * 10) % 8
        for k in range(8):
            ang = k * math.pi / 4 - math.pi / 2
            fade = (k - head) % 8
            pygame.draw.circle(surface, lerp_colour(OUTLINE, (214, 224, 238), fade / 7),
                               (int(spin_c[0] + math.cos(ang) * 7), int(spin_c[1] + math.sin(ang) * 7)),
                               2 if fade else 3)
        surface.blit(text_surf, text_surf.get_rect(midleft=(bubble.x + 28, bubble.y + 13)))
        bar_bg = pygame.Rect(bubble.x + 8, bubble.bottom - 10, bubble.w - 16, 5)
        pygame.draw.rect(surface, (214, 224, 238), bar_bg, border_radius=3)
        if frac > 0:
            pygame.draw.rect(surface, ACCENT_AMBER, pygame.Rect(bar_bg.x, bar_bg.y, max(3, int(bar_bg.w * frac)), bar_bg.h),
                             border_radius=3)
        pygame.draw.rect(surface, OUTLINE, bar_bg, width=1, border_radius=3)

    def _pigeon_lane(self, start: Node, dest: Node, packet: Packet):
        """The lane (p0, p1) a pigeon flying start -> dest is on: its own route's lane
        (way out, ACK way back, or the route a reboot pigeon follows), else None."""
        trip = self.sim.trips.get(packet)
        best, best_rank = None, 9
        for plan, leg, i, p0, p1 in self._segs:
            path = self._leg_path(plan, leg)
            if path[i] is not start or path[i + 1] is not dest:
                continue
            rank = 3
            if trip is not None:
                route = trip.route
                if path == route:
                    rank = 0
                elif len(route) <= len(path) and any(path[k:k + len(route)] == route for k in range(len(path))):
                    rank = 1  # a reboot pigeon following part of this route
                elif any(route == h or route == h[::-1] for h in plan.history):
                    rank = 2
            if rank < best_rank:
                best, best_rank = (p0, p1), rank
        return best

    def _draw_packet_pigeon(self, surface, viewport, edge: Edge, packet: Packet, dest: Node, index: int) -> None:
        start = edge.other(dest)
        lane = self._pigeon_lane(start, dest, packet)
        if lane is not None:
            (sx, sy), (dx, dy) = lane
        else:
            sx, sy = self.node_pos(start, viewport)
            dx, dy = self.node_pos(dest, viewport)
        flight = min(1.0, self.since_step / self._flight_secs)
        flight = 1 - (1 - flight) ** 2.2  # a quick take-off that settles into its spot
        t = max(0.12, flight * 0.82 - index * 0.09)
        px = sx + (dx - sx) * t
        ground = sy + (dy - sy) * t
        lift = self._flight_lift(t)  # up off the lane, its shadow left on the line below
        py = ground - lift + math.sin(self.elapsed * 9.0 + packet.number) * 3.0
        shadow_w = int(22 - lift * 0.35)
        pygame.draw.ellipse(surface, (18, 48, 76), (int(px) - shadow_w // 2, int(ground) + 15, shadow_w, 6))
        is_ack = self.sim.is_ack(packet)
        is_reboot = self.sim.is_reboot(packet)
        facing_right = dx >= sx
        sprite = self._bird_sprite(is_ack, int((self.elapsed * 11.0 + packet.number) % 3), facing_right,
                                   reboot=is_reboot)
        angle = -math.degrees(math.atan2(dy - sy, abs(dx - sx) + 1e-6)) * 0.35
        angle = max(-22.0, min(22.0, angle if facing_right else -angle))
        rotated = pygame.transform.rotozoom(sprite, angle, 1.0)
        if packet.number and packet.number == getattr(self, "_hover_packet", None):  # its tracker chip is hovered
            ring = 26 + 3 * math.sin(self.elapsed * 10)
            pygame.draw.circle(surface, OUTLINE, (int(px), int(py)), int(ring) + 2, 5)
            pygame.draw.circle(surface, (255, 236, 120), (int(px), int(py)), int(ring), 3)
        if is_ack or is_reboot:  # pulsing halo: green = ack coming home, amber = reboot
            r = 21 + 2 * math.sin(self.elapsed * 6 + packet.number)
            ring = ACCENT_AMBER if is_reboot else ACCENT_GREEN
            halo = pygame.Surface((64, 64), pygame.SRCALPHA)
            pygame.draw.circle(halo, (255, 255, 255, 110), (32, 32), r)
            pygame.draw.circle(halo, (*OUTLINE, 230), (32, 32), r + 1, 2)
            pygame.draw.circle(halo, (*ring, 255), (32, 32), r - 1, 3)
            surface.blit(halo, halo.get_rect(center=(int(px), int(py))))
        surface.blit(rotated, rotated.get_rect(center=(int(px), int(py) - 2)))
        if is_reboot:
            tag = self._pigeon_tag(0, False, None, reboot=True)
        else:
            tag = self._pigeon_tag(packet.number, is_ack, self.plan_colour_for(packet))
        surface.blit(tag, tag.get_rect(midbottom=(int(px), int(py) - 16)))

    @staticmethod
    def _flight_lift(t: float) -> float:
        """How high a pigeon flies above its lane, `t` of the way along it: it climbs as it
        takes off, then cruises."""
        k = max(0.0, min(1.0, (t - 0.04) / 0.3))
        return 13.0 * k * k * (3 - 2 * k)

    def _pigeon_tag(self, number: int, is_ack: bool, plan_col, reboot: bool = False) -> pygame.Surface:
        """Number tag flown above each pigeon: '#7' (white, edged in its route's colour)
        for data, 'ACK #7' (solid green) for acks, 'REBOOT' (amber) for reboot pigeons. Cached."""
        key = (number, is_ack, plan_col, reboot)
        tag = self._tag_cache.get(key)
        if tag is None:
            text = "WAKE UP" if reboot else (f"ACK #{number}" if is_ack else f"#{number}")
            txt = self.font_small.render(text, True, OUTLINE)
            w, h = txt.get_width() + 10, txt.get_height() + 2
            tag = pygame.Surface((w, h + 2), pygame.SRCALPHA)
            fill = ACCENT_AMBER if reboot else ACCENT_GREEN if is_ack else (250, 250, 244)
            edge = OUTLINE if is_ack or reboot or plan_col is None else plan_col
            pygame.draw.rect(tag, OUTLINE, (0, 2, w, h), border_radius=6)
            pygame.draw.rect(tag, fill, (0, 0, w, h), border_radius=6)
            pygame.draw.rect(tag, edge, (0, 0, w, h), width=2, border_radius=6)
            tag.blit(txt, txt.get_rect(center=(w // 2, h // 2)))
            self._tag_cache[key] = tag
        return tag

    # ---- cats

    def _cat_seat(self, edge: Edge, vp: pygame.Rect) -> tuple[float, float]:
        """Where a cat sits on a line: a third of the way along, perched on top."""
        ax, ay = self.node_pos(edge.node_a, vp)
        bx, by = self.node_pos(edge.node_b, vp)
        t = 0.34
        return ax + (bx - ax) * t, ay + (by - ay) * t - 24

    def _blit_cat(self, surface, x: float, y: float, scale: float = 1.0,
                  tail_phase: float = 0.0, squash: float = 1.0) -> None:
        s = max(0.2, scale)
        coat = getattr(self.level, "cat", "ginger")  # each level has its own cat colour
        coat = coat if coat in CAT_COATS else "ginger"
        fur, fur_light = CAT_COATS[coat]["fur"], CAT_COATS[coat]["light"]
        pts = []
        for k in range(8):
            u = k / 7
            pts.append((x + (14 + 12 * u) * s,
                        y + (20 - 30 * u) * s + math.sin(tail_phase + u * 3) * 7 * u * s))
        pygame.draw.lines(surface, OUTLINE, False, pts, max(2, int(9 * s)))
        pygame.draw.lines(surface, fur, False, pts, max(1, int(5 * s)))
        body = pygame.Rect(0, 0, int(38 * s / squash), int(26 * s * squash))
        body.midbottom = (int(x), int(y + 26 * s))
        pygame.draw.ellipse(surface, fur, body)
        if CAT_COATS[coat].get("muzzle"):  # tuxedo: a white bib down the front
            bib = pygame.Rect(0, 0, max(2, int(16 * s)), max(2, int(18 * s * squash)))
            bib.midbottom = body.midbottom
            pygame.draw.ellipse(surface, CAT_COATS[coat]["muzzle"], bib)
        pygame.draw.ellipse(surface, OUTLINE, body, 2)
        for dx in (-8, 8):
            paw = pygame.Rect(0, 0, max(2, int(11 * s)), max(2, int(7 * s)))
            paw.center = (int(x + dx * s), int(y + 25 * s))
            pygame.draw.ellipse(surface, fur_light, paw)
            pygame.draw.ellipse(surface, OUTLINE, paw, 1)
        head = self.sprites.get_cat(46, coat)
        if abs(s - 1.0) > 0.01:
            head = pygame.transform.rotozoom(head, 0, s)
        surface.blit(head, head.get_rect(center=(int(x), int(y))))

    def _draw_cats(self, surface: pygame.Surface, vp: pygame.Rect) -> None:
        pouncing = {p["edge"] for p in self.pounces}

        # Cats sitting on lines (or still jumping up onto them)
        for edge, rec in self.cats.items():
            if edge in pouncing:
                continue
            sx, sy = self._cat_seat(edge, vp)
            age = self.elapsed - rec["arrive"]
            k = min(1.0, age / CAT_LEAP_SECONDS)
            sea = (sx + 30, sy + 120)
            x = sea[0] + (sx - sea[0]) * k
            y = sea[1] + (sy - sea[1]) * k - math.sin(k * math.pi) * 50
            if k >= 1.0:
                y = sy + math.sin(self.elapsed * 2.5 + rec["seed"]) * 1.5
            self._blit_cat(surface, x, y, 0.5 + 0.5 * k, self.elapsed * 3 + rec["seed"])
            if k >= 1.0 and edge.has_cat:
                # Hunting countdown: one paw dot per tick left on this line
                n = edge.cat_ticks
                for i in range(n):
                    dot = (int(sx - (n - 1) * 7 + i * 14), int(sy - 34))
                    pygame.draw.circle(surface, OUTLINE, dot, 6)
                    pygame.draw.circle(surface, EDGE_CAT_GLOW, dot, 4)

        # Pounces: leap at the pigeon, CHOMP, feathers, hop back
        for p in self.pounces:
            edge, age = p["edge"], self.elapsed - p["start"]
            sx, sy = self._cat_seat(edge, vp)
            src, dst, t0, _, _ = p["prey"][0]
            ax, ay = self.node_pos(src, vp)
            bx, by = self.node_pos(dst, vp)
            tx, ty = ax + (bx - ax) * t0, ay + (by - ay) * t0 - 10
            if age < 0.22:
                k = age / 0.22
                x, y = sx + (tx - sx) * k, sy + (ty - sy) * k - math.sin(k * math.pi) * 40
                for src_n, dst_n, t, is_ack, num in p["prey"]:
                    qx, qy = self._lerp_nodes(src_n, dst_n, t, vp)
                    pig = self._bird_sprite(is_ack, int((self.elapsed * 11.0 + num) % 3), qx <= self.node_pos(dst_n, vp)[0])
                    surface.blit(pig, pig.get_rect(center=(int(qx), int(qy - self._flight_lift(t)) - 2)))
                self._blit_cat(surface, x, y, 1.0, self.elapsed * 8)
            elif age < 0.55:
                self._blit_cat(surface, tx, ty, 1.0, self.elapsed * 12, squash=0.8)
                burst = (age - 0.22) / 0.33
                for src_n, dst_n, t, is_ack, num in p["prey"]:
                    qx, qy = self._lerp_nodes(src_n, dst_n, t, vp)
                    for j in range(7):
                        ang = j * (2 * math.pi / 7) + num
                        r = 10 + burst * 36
                        fx, fy = qx + math.cos(ang) * r, qy + math.sin(ang) * r * 0.7 + burst * 12
                        size = max(2, int(8 * (1.0 - burst)) + 2)
                        box = (int(fx) - size, int(fy) - size // 2, size * 2, size)
                        pygame.draw.ellipse(surface, (170, 240, 200) if is_ack else (245, 248, 255), box)
                        pygame.draw.ellipse(surface, OUTLINE, box, 1)
                n = len(p["prey"])
                txt = self.font_title.render("CHOMP!" if n == 1 else f"CHOMP x{n}!", True, OUTLINE)
                tag = txt.get_rect(center=(int(tx), int(ty) - 46))
                pygame.draw.rect(surface, ACCENT_AMBER, tag.inflate(14, 6), border_radius=8)
                pygame.draw.rect(surface, OUTLINE, tag.inflate(14, 6), width=2, border_radius=8)
                surface.blit(txt, tag)
            else:
                k = min(1.0, (age - 0.55) / 0.25)
                x, y = tx + (sx - tx) * k, ty + (sy - ty) * k - math.sin(k * math.pi) * 30
                self._blit_cat(surface, x, y, 1.0, self.elapsed * 4)

        # Cats leaving: hop back into the sea with a splash
        for c in self.cat_exits:
            age = self.elapsed - c["start"]
            if age < 0:
                continue
            sx, sy = self._cat_seat(c["edge"], vp)
            k = min(1.0, age / CAT_LEAP_SECONDS)
            x = sx + 40 * k
            y = sy + 120 * k - math.sin(k * math.pi) * 40
            self._blit_cat(surface, x, y, 1.0 - 0.5 * k, self.elapsed * 6)
            if k > 0.7:
                r = int(10 + (k - 0.7) * 60)
                pygame.draw.ellipse(surface, WAVE_FOAM, (x - r, y + 10, r * 2, r // 2 + 2), 2)

    def _lerp_nodes(self, a: Node, b: Node, t: float, vp: pygame.Rect) -> tuple[float, float]:
        ax, ay = self.node_pos(a, vp)
        bx, by = self.node_pos(b, vp)
        return ax + (bx - ax) * t, ay + (by - ay) * t

    # ---- juice

    def _draw_popups(self, surface: pygame.Surface, vp: pygame.Rect) -> None:
        for p in self.popups:
            age = self.elapsed - p["start"]
            x, y = self._anchor_pos(p["anchor"], vp)
            y -= age * 34
            pop = ease_out_back(age / 0.18)
            alpha = 255 if age < p["dur"] * 0.6 else int(255 * max(0.0, 1 - (age - p["dur"] * 0.6) / (p["dur"] * 0.4)))
            font = self.font_title if p["big"] else self.font_heading
            txt = font.render(p["text"], True, OUTLINE)
            w, h = txt.get_width() + 18, txt.get_height() + 8
            card = pygame.Surface((w, h + 3), pygame.SRCALPHA)
            pygame.draw.rect(card, OUTLINE, (0, 3, w, h), border_radius=9)
            pygame.draw.rect(card, p["colour"], (0, 0, w, h), border_radius=9)
            pygame.draw.rect(card, OUTLINE, (0, 0, w, h), width=2, border_radius=9)
            card.blit(txt, (9, 4))
            if abs(pop - 1) > 0.001:
                card = pygame.transform.rotozoom(card, 0, max(0.1, pop))
            card.set_alpha(alpha)
            surface.blit(card, card.get_rect(center=(int(x), int(y))))

    def _draw_particles(self, surface: pygame.Surface, vp: pygame.Rect) -> None:
        pen = None  # puffs are see-through: drawn on the shared effects layer, blended once
        for p in self.particles:
            age = self.elapsed - p["start"]
            ox, oy = self._anchor_pos(p["anchor"], vp)
            x = ox + p["vx"] * age
            y = oy + 30 + p["vy"] * age + 0.5 * p["grav"] * age * age
            fade = 1.0 - age / p["life"]
            if p.get("heart"):  # the bear egg's moon hearts
                _draw_heart(surface, (x, y), max(2.0, p["size"] * (0.4 + 0.6 * fade)), p["colour"])
            elif p["sparkle"]:
                r = max(1, int(p["size"] * fade))
                pygame.draw.line(surface, p["colour"], (x - r * 2, y), (x + r * 2, y), 2)
                pygame.draw.line(surface, p["colour"], (x, y - r * 2), (x, y + r * 2), 2)
                pygame.draw.circle(surface, (255, 255, 255), (int(x), int(y)), max(1, r // 2))
            else:
                r = max(2, int(p["size"] * (0.6 + age)))
                if pen is None:
                    pen = _FxPen(surface.get_size())
                pen.circle((*p["colour"], int(170 * fade)), (x, y), r)
        if pen is not None:
            pen.flush(surface, (0, 0))

    def _draw_bubble(self, surface, x: float, y: float, text: str, vp: pygame.Rect) -> None:
        """A bobbing speech bubble with its tail pointing at (x, y)."""
        bob = math.sin(self.elapsed * 3) * 3
        lines = text.split("\n")
        surfs = [self.font_body.render(t, True, OUTLINE) for t in lines]
        w = max(s.get_width() for s in surfs) + 22
        h = sum(s.get_height() for s in surfs) + 14
        box = pygame.Rect(0, 0, w, h)
        box.midbottom = (int(x), int(y - 16 + bob))
        box.clamp_ip(vp.inflate(-20, -20))
        tail = [(box.centerx - 8, box.bottom - 2), (box.centerx + 8, box.bottom - 2), (int(x), int(y + bob))]
        pygame.draw.rect(surface, PANEL_SHADOW, box.move(0, 3), border_radius=12)
        pygame.draw.polygon(surface, (255, 252, 236), tail)
        pygame.draw.polygon(surface, OUTLINE, tail, 2)
        pygame.draw.rect(surface, (255, 252, 236), box, border_radius=12)
        pygame.draw.rect(surface, OUTLINE, box, width=2, border_radius=12)
        pygame.draw.line(surface, (255, 252, 236), tail[0], tail[1], 3)
        yy = box.y + 7
        for s in surfs:
            surface.blit(s, s.get_rect(centerx=box.centerx, top=yy))
            yy += s.get_height()

    def _draw_hints(self, surface: pygame.Surface, vp: pygame.Rect) -> None:
        if self.over or self.tutorial is not None or not self._entrance_done():
            return
        if self.drawing_back and len(self.ack_draw_route) == 1:
            x, y = self.node_pos(self.ack_draw_route[0], vp)
            self._draw_bubble(surface, x - 10, y - 80,
                              "Click me again: acks come back the same way\nor click people to pick a different way home", vp)
        elif not self.plans and len(self.route) == 1 and not self.drawing_back:
            x, y = self.node_pos(self.level.source, vp)
            self._draw_bubble(surface, x + 10, y - 82, "Click HQ for the quickest route,\nor click people to go via them", vp)
        elif self.plans and self.sim.tick == 0 and not any(s.times_sent for s in self.sim.packets.values()):
            x, y = self.node_pos(self.level.source, vp)
            self._draw_bubble(surface, x + 10, y - 82, "Press Space to send,\nthen Enter to step!", vp)

    def _banner_art(self, text: str, colour, font) -> pygame.Surface:
        key = ("banner", text, colour, id(font))
        art = self._tag_cache.get(key)
        if art is None:
            top = font.render(text, True, colour)
            edge = font.render(text, True, OUTLINE)
            art = pygame.Surface((top.get_width() + 14, top.get_height() + 15), pygame.SRCALPHA)
            for dx, dy in ((-4, 0), (4, 0), (0, -4), (0, 4), (-3, -3), (3, 3), (-3, 3), (3, -3), (5, 7)):
                art.blit(edge, (7 + dx, 4 + dy))
            art.blit(top, (7, 4))
            self._tag_cache[key] = art
        return art

    def _draw_milestone(self, surface: pygame.Surface, vp: pygame.Rect) -> None:
        """HALFWAY THERE! / ONE TO GO! popping up near the top of the map for a moment."""
        if self._milestone is None or self.over:
            return
        text, at = self._milestone
        age = self.elapsed - at
        if age > MILESTONE_SECONDS:
            self._milestone = None
            return
        art = self._banner_art(text, ACCENT_AMBER, self.font_big)
        pop = ease_out_back(age / 0.3)
        if age > MILESTONE_SECONDS - 0.3:
            pop = max(0.0, (MILESTONE_SECONDS - age) / 0.3)
        if pop <= 0.02:
            return
        img = pygame.transform.rotozoom(art, math.sin(age * 5) * 3, pop)
        surface.blit(img, img.get_rect(center=(vp.centerx, vp.y + 150)))

    def _draw_all_home(self, surface: pygame.Surface, vp: pygame.Rect) -> None:
        """The moment the last ACK lands: a flash and ALL HOME! slamming onto the map, a
        beat before the win card."""
        age = self.elapsed - self.beat_at
        if age < 0.12:  # (three steps, so only three washes are ever made)
            surface.blit(flat_overlay(surface.get_size(), (255, 255, 255), (110, 70, 35)[min(2, int(age / 0.04))]),
                         (0, 0))
        text = "SCHOOL'S OUT!" if self.level.tutorial else "ALL HOME!"
        art = self._banner_art(text, (255, 255, 255), self._big_font_mid)
        if age < 0.16:
            scale = 2.2 - 1.2 * (age / 0.16) ** 2
        else:
            scale = 1 + 0.06 * math.sin((age - 0.16) * 30) * math.exp(-(age - 0.16) * 8)
        img = pygame.transform.rotozoom(art, -4, scale)
        surface.blit(img, img.get_rect(center=vp.center))

    def _draw_level_intro(self, surface: pygame.Surface, viewport: pygame.Rect) -> None:
        age = self.elapsed - self.level_started
        if age > INTRO_SECONDS or age < 0:
            return
        slide = ease_out_back(age / 0.5)
        alpha = 255 if age < INTRO_SECONDS - 0.6 else int(255 * (INTRO_SECONDS - age) / 0.6)
        title = self.font_big.render(self.level.name, True, OUTLINE)
        tag = self.font_heading.render(self.level.tagline, True, OUTLINE)
        par = self.level.par_ticks
        facts = None
        if par is not None:  # what to aim for: par, and your best so far
            rec = self.records.levels.get(self.level.key)
            facts = self.font_body.render(
                f"Par {par} ticks for 3 stars  ·  " + (f"your best: {rec['ticks']}" if rec else "no best time yet"),
                True, (90, 60, 10))
        w = max(title.get_width(), tag.get_width()) + 60
        hh = 90 + (22 if facts else 0)
        card = pygame.Surface((w, hh + 6), pygame.SRCALPHA)
        pygame.draw.rect(card, OUTLINE, (0, 4, w, hh), border_radius=16)
        pygame.draw.rect(card, ACCENT_AMBER, (0, 0, w, hh), border_radius=16)
        pygame.draw.rect(card, OUTLINE, (0, 0, w, hh), width=3, border_radius=16)
        card.blit(title, title.get_rect(centerx=w // 2, top=10))
        card.blit(tag, tag.get_rect(centerx=w // 2, top=60))
        if facts:
            card.blit(facts, facts.get_rect(centerx=w // 2, top=84))
        card.set_alpha(alpha)
        surface.blit(card, card.get_rect(centerx=viewport.centerx, top=int(viewport.y - 100 + 130 * slide)))

    # ---- overlays

    def _draw_game_over(self, surface, size, btns, mouse_pos) -> None:
        w, h = size
        age_all = self.elapsed - self.won_at
        shade = 170 if age_all > 0.24 else 120 if age_all > 0.12 else 70  # the map dims...
        surface.blit(flat_overlay(size, (10, 16, 26), shade), (0, 0))
        oy = int((1 - ease_out_back(age_all / 0.5)) * 220)  # ...as the card springs up into place

        if not self._confetti_spawned:
            self._confetti_spawned = True
            colours = ROUTE_COLOURS + [ACCENT_CYAN, ACCENT_GREEN, ACCENT_RED, (255, 255, 255)]
            for _ in range(220):
                self.confetti.append({
                    "x": random.uniform(0, w), "y": random.uniform(-h * 0.6, -10),
                    "vx": random.uniform(-40, 40), "vy": random.uniform(60, 200),
                    "rot": random.uniform(0, 6.28), "vr": random.uniform(-8, 8),
                    "phase": random.uniform(0, 6.28), "colour": random.choice(colours),
                    "w": random.uniform(6, 11), "h": random.uniform(3, 6), "floor": h + 20,
                })

        last = self.level_index + 1 >= len(self.levels) and not self.is_generated
        self._draw_fireworks(surface)
        card = pygame.Rect(w // 2 - 260, h // 2 - 190 + oy, 520, 360)
        draw_cartoon_panel(surface, card, bg=PANEL_BG, radius=18, shadow_offset=6)
        pygame.draw.rect(surface, ACCENT_AMBER, card.inflate(-8, -8), width=3, border_radius=15)
        no_par = self.level.par_ticks is None  # the tutorial: no par, no stars
        heading = ("Tutorial complete!" if no_par else "Daily Flight done!" if self.is_daily
                   else "Random Flight done!" if self.is_random
                   else "The coast is connected!" if last else "Network Restored!")
        t = self.font_big.render(heading, True, TEXT_PRIMARY)
        surface.blit(t, t.get_rect(center=(w // 2, card.y + 46)))

        if not no_par:  # what each star needs: 1 for finishing, 2 within 1.5x par, 3 at or under par
            par_now = self.level.par_ticks
            needs = ["Finish", f"\u2264 {int(par_now * 1.5)} ticks", f"\u2264 {par_now} ticks"]
        for i in range(0 if no_par else 3):
            appear = self.won_at + 0.3 + i * 0.28
            age = self.elapsed - appear
            k = ease_out_back(age / 0.35)
            if k <= 0.001 or age <= 0:
                continue
            filled = i < self.stars
            cx, cy = w // 2 + (i - 1) * 96, card.y + 116 - (10 if i == 1 else 0)
            r = 36 * k * (1.18 if i == 1 else 1.0)
            if filled and 0 < age < 0.7:  # burst of rays as an earned star pops in
                f = age / 0.7
                for j in range(10):
                    a = j * math.pi / 5 + i
                    r0, r1 = r * (1.1 + f * 0.6), r * (1.3 + f * 1.1)
                    pygame.draw.line(surface, lerp_colour((255, 236, 140), PANEL_BG, f),
                                     (cx + math.cos(a) * r0, cy + math.sin(a) * r0),
                                     (cx + math.cos(a) * r1, cy + math.sin(a) * r1), 3)
            sway = math.sin(self.elapsed * 2.2 + i) * 0.06 if filled and age > 0.4 else 0.0
            draw_fancy_star(surface, (cx, cy), r, filled, spin=sway)
            cap = self.font_badge.render(needs[i], True, ACCENT_GREEN if filled else TEXT_DIM)
            surface.blit(cap, cap.get_rect(center=(cx, cy + 46 + (10 if i == 1 else 0))))

        par = self.level.par_ticks
        self._draw_result_pills(surface, w // 2, card.y + (170 if no_par else 226))
        best_line = ("NEW BEST TIME!" + (f"  (was {self._prev_best})" if self._prev_best else "")
                     if self.new_best else f"Your best: {self.records.levels.get(self.level.key, {}).get('ticks')} ticks")
        lines = [
            (self.font_title, f"Finished in {self._shown_ticks()} ticks" + ("" if no_par else f"  (par {par})"),
             ACCENT_AMBER, card.y + (130 if no_par else 190)),
            (self.font_title, "You've got the hang of it. Next up: Level 1!", ACCENT_GREEN, card.y + 220)
            if no_par else
            (self.font_small, ["Beat par for 3 stars!", "So close. Under par gets 3 stars.", "Flawless."][
                0 if self.stars == 1 else 1 if self.stars == 2 else 2], TEXT_DIM, card.y + 252)
            if self._skipped or self.level.key not in self.records.levels else
            (self.font_heading, best_line + ("  ·  NEW BEST TOTAL!" if self.new_best_total else ""),
             ACCENT_GREEN if self.new_best or self.new_best_total else ACCENT_CYAN,
             card.y + 254),
        ]
        for font, text, col, cy in lines:
            s = font.render(text, True, col)
            surface.blit(s, s.get_rect(center=(w // 2, cy)))
        for key in ("replay", "win_menu", "next"):
            if key not in btns:
                continue
            b = btns[key]
            if oy:  # still springing up: the buttons ride along with the card
                b = Button(b.rect.move(0, oy), b.label, b.enabled, b.accent)
            b.draw(surface, self.font_heading, b.rect.collidepoint(mouse_pos))
        if self.new_best and not self._skipped:
            self._draw_stamp(surface, card)

        for c in self.confetti:
            cx, cy = c["x"], c["y"]
            ca, sa = math.cos(c["rot"]), math.sin(c["rot"])
            hw, hh = c["w"] / 2, c["h"] / 2
            pts = [(cx + ca * dx - sa * dy, cy + sa * dx + ca * dy) for dx, dy in
                   ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))]
            pygame.draw.polygon(surface, c["colour"], pts)

    STAMP_AT = 1.35  # seconds after the win that NEW BEST! is stamped on the card

    def _shown_ticks(self) -> int:
        """The finishing time on the win card, counting up from 0 as the card arrives."""
        n = self.sim.tick
        dur = min(1.0, 0.3 + n * 0.01)
        k = max(0.0, min(1.0, (self.elapsed - self.won_at - 0.2) / dur))
        return round(n * (1 - (1 - k) ** 3))

    def _update_win_fx(self) -> None:
        """The win card's sounds, in time with its animation: a bell per earned star (a knock
        for a missed one), ticks as the time counts up, the stamp."""
        fx = getattr(self, "_win_fx", None)
        if fx is None:
            return
        age = self.elapsed - self.won_at
        if self.level.par_ticks is not None:
            for i in range(3):
                if i not in fx["stars"] and age >= 0.3 + i * 0.28:
                    fx["stars"].add(i)
                    self.sfx.play(f"star{i}" if i < self.stars else "star_miss")
        shown = self._shown_ticks()
        if shown != fx["count"] and self.elapsed - fx["count_at"] > 0.045:
            fx["count"], fx["count_at"] = shown, self.elapsed
            self.sfx.play("count")
        if self.new_best and not self._skipped and not fx["stamp"] and age >= self.STAMP_AT + 0.12:
            fx["stamp"] = True
            self.sfx.play("stamp")
        self._update_fireworks()

    def _celebrate(self) -> bool:
        """Fireworks behind the win card: for a 3-star finish, and always for the finale."""
        return not self._skipped and (self.stars == 3 or (self.level_index + 1 >= len(self.levels)
                                                          and not self.is_generated))

    def _update_fireworks(self) -> None:
        if not self._celebrate():
            return
        size = pygame.display.get_surface().get_size() if pygame.display.get_surface() else (1600, 900)
        w, h = size
        rng = self._fx_rng
        if self.elapsed >= self._next_rocket and self.elapsed - self.won_at < 14:
            self._next_rocket = self.elapsed + rng.uniform(0.45, 1.1)
            x = rng.uniform(w * 0.08, w * 0.92)
            if abs(x - w / 2) < 300:  # mostly off to the sides of the card
                x += 300 if x > w / 2 else -300
            self._fireworks.append({"x": x, "y": rng.uniform(h * 0.12, h * 0.42), "start": self.elapsed,
                                    "colour": rng.choice(ROUTE_COLOURS + [ACCENT_GREEN, (255, 255, 255)]),
                                    "n": rng.randint(18, 28), "spin": rng.uniform(0, 6.28),
                                    "popped": False})
        for fw in self._fireworks:
            if not fw["popped"] and self.elapsed - fw["start"] >= 0.55:
                fw["popped"] = True
                self.sfx.play("firework", 0.8)
        self._fireworks = [fw for fw in self._fireworks if self.elapsed - fw["start"] < 1.9]

    def _draw_fireworks(self, surface: pygame.Surface) -> None:
        """Rockets streak up from the bottom and burst into falling, fading sparks (plain
        circles: no see-through layers)."""
        h = surface.get_height()
        for fw in self._fireworks:
            age = self.elapsed - fw["start"]
            x0, y0, col = fw["x"], fw["y"], fw["colour"]
            if age < 0.55:  # the rocket climbing, with a little trail
                k = 1 - (1 - age / 0.55) ** 2
                y = h + 10 + (y0 - h - 10) * k
                for j in range(4):
                    pygame.draw.circle(surface, lerp_colour((255, 236, 180), (60, 50, 40), j / 4),
                                       (int(x0), int(y + j * 9)), 3 - j * 0.6)
                continue
            t = age - 0.55
            fade = max(0.0, 1 - t / 1.35)
            for j in range(fw["n"]):
                ang = fw["spin"] + j * 2 * math.pi / fw["n"]
                speed = 210 * (0.75 + 0.25 * math.sin(j * 2.3))
                dist = speed * (1 - math.exp(-t * 3.2)) * 0.8  # a quick burst, then drifting
                x = x0 + math.cos(ang) * dist
                y = y0 + math.sin(ang) * dist + 60 * t * t  # sagging as they fall
                r = max(1, int(4 * fade + 0.5))
                pygame.draw.circle(surface, lerp_colour((24, 30, 44), col, 0.35 + 0.65 * fade), (int(x), int(y)), r)
                if fade > 0.6:  # a white-hot core early on
                    pygame.draw.circle(surface, (255, 255, 240), (int(x), int(y)), max(1, r - 2))

    def _draw_result_pills(self, surface: pygame.Surface, cx: int, cy: int) -> None:
        """The run's numbers as a row of pills; a clean run gets gold ones."""
        n = self.sim.num_packets
        sends = sum(st.times_sent for st in self.sim.packets.values())
        lost = self.sim.lost
        pills = [(f"All {n} pigeons home", False),
                 ("No resends!" if sends <= n else f"{sends} sends", sends <= n),
                 ("Nothing lost!" if lost == 0 else f"{lost} lost on the way", lost == 0)]
        arts = []
        for text, gold in pills:
            txt = self.font_body.render(("★ " if gold else "") + text, True, OUTLINE if gold else TEXT_MUTED)
            arts.append((txt, gold))
        gap = 8
        total = sum(t.get_width() + 20 for t, _ in arts) + gap * (len(arts) - 1)
        x = cx - total // 2
        for txt, gold in arts:
            pill = pygame.Rect(x, cy - 12, txt.get_width() + 20, 24)
            pygame.draw.rect(surface, PANEL_SHADOW, pill.move(0, 2), border_radius=12)
            pygame.draw.rect(surface, ACCENT_AMBER if gold else PANEL_INNER, pill, border_radius=12)
            pygame.draw.rect(surface, OUTLINE, pill, width=2, border_radius=12)
            surface.blit(txt, txt.get_rect(center=pill.center))
            x = pill.right + gap

    def _draw_stamp(self, surface: pygame.Surface, card: pygame.Rect) -> None:
        """NEW BEST! slammed onto the card's corner like a rubber stamp."""
        age = self.elapsed - self.won_at - self.STAMP_AT
        if age < 0:
            return
        art = self._tag_cache.get("stamp")
        if art is None:
            txt = self.font_tut_title.render("NEW BEST!", True, ACCENT_GREEN)
            box = pygame.Rect(0, 0, txt.get_width() + 30, txt.get_height() + 16)
            art = pygame.Surface(box.inflate(8, 8).size, pygame.SRCALPHA)
            r = box.move(4, 4)
            pygame.draw.rect(art, (16, 40, 34), r, border_radius=10)
            pygame.draw.rect(art, ACCENT_GREEN, r, width=4, border_radius=10)
            pygame.draw.rect(art, ACCENT_GREEN, r.inflate(-12, -12), width=1, border_radius=6)
            art.blit(txt, txt.get_rect(center=r.center))
            self._tag_cache["stamp"] = art
        if age < 0.12:  # coming down hard
            scale = 2.6 - 1.6 * (age / 0.12) ** 2
        else:  # then a little wobble as it settles
            scale = 1 + 0.07 * math.sin((age - 0.12) * 34) * math.exp(-(age - 0.12) * 9)
        if age > 0.8:  # settled: the same picture every frame from now on
            img = self._tag_cache.get("stamp_still")
            if img is None:
                img = self._tag_cache["stamp_still"] = pygame.transform.rotozoom(art, 11, 1.0)
        else:
            img = pygame.transform.rotozoom(art, 11, scale)
        if age < 0.12:
            img.set_alpha(int(110 + 145 * age / 0.12))
        surface.blit(img, img.get_rect(center=(card.right - 30, card.y + 6)))

    # ---- tutorial

    def _draw_tutorial(self, surface: pygame.Surface, vp: pygame.Rect, btns: dict) -> None:
        """Lesson card at the bottom of the map, plus a pulsing ring and arrow on whatever
        the lesson wants you to use."""
        tut = self.tutorial
        self._tut_next_rect = self._tut_skip_rect = None
        for target in tut.highlights():
            self._draw_tut_highlight(surface, vp, btns, target)

        w = min(820, vp.w - 40)
        pad = 18
        text_w = w - pad * 2
        body = pygame.Surface((text_w, 400), pygame.SRCALPHA)
        body_h = self._draw_wrapped_text(body, tut.text, self.font_tut_body, TEXT_PRIMARY, 0, 0, text_w)
        needs_next = tut.lesson.needs_next and not tut.finished
        h = pad + 18 + 36 + body_h + (52 if needs_next else 26) + pad // 2  # room for "Skip tutorial"
        card = pygame.Rect(0, 0, w, h)
        card.midbottom = (vp.centerx, vp.bottom - 14)
        since_nudge = self.elapsed - tut.nudged_at
        if since_nudge < 0.45:  # tried something the lesson doesn't want: shake
            card.x += int(math.sin(since_nudge * 55) * 9 * (1 - since_nudge / 0.45))
        draw_cartoon_panel(surface, card, bg=PANEL_BG, radius=14, shadow_offset=5)
        pygame.draw.rect(surface, ACCENT_RED if since_nudge < 0.6 else ACCENT_AMBER, card, width=3, border_radius=14)
        self._tut_card_rect = card

        n, total = tut.number
        x, y = card.x + pad, card.y + pad
        surface.blit(self.font_badge.render(f"TUTORIAL  ·  {n}/{total}", True, ACCENT_AMBER), (x, y))
        dots_x = card.right - pad - total * 14
        for i in range(total):
            col = ACCENT_GREEN if i < n - 1 else (ACCENT_AMBER if i == n - 1 else PANEL_BORDER)
            pygame.draw.circle(surface, col, (dots_x + i * 14 + 5, y + 7), 5)
        y += 18
        surface.blit(self.font_tut_title.render(tut.title, True, TEXT_PRIMARY), (x, y))
        if self.elapsed - tut.completed_at < 1.2 and n > 1 and not tut.waiting:  # the lesson before was just done
            nice = self.font_heading.render("✓ Nice!", True, OUTLINE)
            pill = nice.get_rect(midright=(card.right - pad, y + 16)).inflate(14, 6)
            pygame.draw.rect(surface, ACCENT_GREEN, pill, border_radius=9)
            pygame.draw.rect(surface, OUTLINE, pill, width=2, border_radius=9)
            surface.blit(nice, nice.get_rect(center=pill.center))
        y += 36
        surface.blit(body, (x, y))
        y += body_h

        mouse = pygame.mouse.get_pos()
        skip = self.font_small.render("Skip tutorial", True, TEXT_DIM)
        skip_rect = skip.get_rect(bottomright=(card.right - pad, card.bottom - 8))
        if skip_rect.collidepoint(mouse):
            skip = self.font_small.render("Skip tutorial", True, TEXT_PRIMARY)
        surface.blit(skip, skip_rect)
        pygame.draw.line(surface, TEXT_DIM, skip_rect.bottomleft, skip_rect.bottomright, 1)
        self._tut_skip_rect = skip_rect.inflate(8, 8)
        if needs_next:
            btn = Button(pygame.Rect(x, y + 8, 150, 34), "Next  ▸  (Enter)", True, ACCENT_GREEN)
            btn.draw(surface, self.font_body, btn.rect.collidepoint(mouse))
            self._tut_next_rect = btn.rect

    def _draw_tut_highlight(self, surface, vp: pygame.Rect, btns: dict, target) -> None:
        pulse = 0.5 + 0.5 * math.sin(self.elapsed * 6)
        kind = target[0]
        if kind in ("button", "rect"):  # a button by key, or any rectangle (e.g. a top-bar counter)
            box = target[1] if kind == "rect" else getattr(btns.get(target[1]), "rect", None)
            if box is None:
                return
            ring = box.inflate(10 + 6 * pulse, 10 + 6 * pulse)
            pygame.draw.rect(surface, ACCENT_AMBER, ring, width=4, border_radius=14)
            self._draw_tut_arrow(surface, (box.centerx, box.bottom + 10), up=True)
            return
        if kind == "point":  # a spot on the map (e.g. a route's line)
            centre, r = target[1], 30 + 5 * pulse
            pygame.draw.circle(surface, OUTLINE, centre, r + 2, 6)
            pygame.draw.circle(surface, ACCENT_AMBER, centre, r, 4)
            self._draw_tut_arrow(surface, (centre[0], centre[1] - r - 6))
            return
        if kind == "node":
            cx, cy = self.node_pos(target[1], vp)
            centre, r = (cx, cy - 30), 52 + 6 * pulse
        else:  # cat
            cx, cy = self._cat_seat(target[1], vp)
            centre, r = (cx, cy), 34 + 5 * pulse
        pygame.draw.circle(surface, OUTLINE, centre, r + 2, 6)
        pygame.draw.circle(surface, ACCENT_AMBER, centre, r, 4)
        self._draw_tut_arrow(surface, (centre[0], centre[1] - r - 6))

    def _draw_tut_arrow(self, surface, tip: tuple[float, float], up: bool = False, left: bool = False) -> None:
        """A bouncing amber arrow whose point is at `tip` (pointing down unless told)."""
        k = ARROW_SCALE
        bob = abs(math.sin(self.elapsed * 5)) * 10 * k
        x, y = tip
        if left:
            x -= bob
            pts = [(x, y), (x - 22 * k, y - 16 * k), (x - 22 * k, y - 7 * k), (x - 46 * k, y - 7 * k),
                   (x - 46 * k, y + 7 * k), (x - 22 * k, y + 7 * k), (x - 22 * k, y + 16 * k)]
        else:
            s = 1 if up else -1
            y += s * bob
            pts = [(x, y), (x - 16 * k, y + s * 22 * k), (x - 7 * k, y + s * 22 * k), (x - 7 * k, y + s * 46 * k),
                   (x + 7 * k, y + s * 46 * k), (x + 7 * k, y + s * 22 * k), (x + 16 * k, y + s * 22 * k)]
        pygame.draw.polygon(surface, ACCENT_AMBER, pts)
        pygame.draw.polygon(surface, OUTLINE, pts, 4)

    def _draw_wrapped_text(self, surface, text: str, font, color, x: int, y: int, max_width: int) -> int:
        words = text.split(" ")
        line = ""
        curr_y = y
        for word in words:
            candidate = f"{line} {word}".strip()
            if font.size(candidate)[0] <= max_width:
                line = candidate
            else:
                if line:
                    surface.blit(font.render(line, True, color), (x, curr_y))
                    curr_y += font.get_linesize() + 2
                line = word
        if line:
            surface.blit(font.render(line, True, color), (x, curr_y))
            curr_y += font.get_linesize() + 2
        return curr_y
