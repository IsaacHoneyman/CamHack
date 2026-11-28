from __future__ import annotations

import math
import random
from pathlib import Path

import pygame

from edge import Edge
from game.sfx import Sfx
from game.sprites import CartoonSpriteBank
from game.tutorial import Tutorial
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
GRASS_DOWN = (196, 92, 98)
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
TUTORIAL_CARD_SPACE = 190  # map space kept free at the bottom for the tutorial's lesson card
PEX_POPUP_SECONDS = 2.6   # how long "SIGEON PEX TIME" stays up
HEART_RED = (238, 72, 110)
INTRO_SECONDS = 3.2            # level title banner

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
ACK_ROW_H = 46                # panel row for a route's own ACK route
BACK_COLOUR = ACCENT_GREEN     # the way-back (ack) path while you draw it
DEFAULT_ROUTE_COUNT = 5
PLAN_ROW_H = 64
MAX_PLAN_ROWS = 5

# Packet chip states for the selector grid
CHIP_UNSENT = (96, 118, 148)      # never sent
CHIP_INFLIGHT = (248, 190, 72)    # sent, waiting
CHIP_DELIVERED = (96, 168, 255)   # reached HQ, ack not home yet
CHIP_ACKED = (86, 224, 146)       # ack home: done
CHIP_SELECTED = (255, 255, 255)   # picked for the next send
CHIP_TIMEDOUT = (242, 96, 108)    # overdue ring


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

    def draw(self, surface: pygame.Surface, font: pygame.font.Font, hovered: bool) -> None:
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
        draw_rect = self.rect.move(0, 1) if (hovered and self.enabled) else self.rect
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
        self.font_heading = pygame.font.SysFont(family, 14, bold=True)
        self.font_body = pygame.font.SysFont(family, 13, bold=True)
        self.font_small = pygame.font.SysFont(family, 12)
        self.font_badge = pygame.font.SysFont(family, 11, bold=True)
        self.sprites = CartoonSpriteBank(person_size=(68, 88), pigeon_size=(48, 40))
        self.sfx = Sfx()
        self.elapsed = 0.0
        self.debug = False
        self.show_help = True  # how-to-play card on first launch
        self._sea_cache: tuple | None = None
        self._park_cache: tuple | None = None
        self._backdrop_cache: tuple | None = None  # beach / storm levels
        self.reset_level(0)
        if self.level.tutorial:
            self.show_help = False  # the tutorial teaches it step by step instead

    # ------------------------------------------------------------------ state

    def reset_level(self, index: int | None = None) -> None:
        if index is not None:
            self.level_index = index
        self.level = self.levels[self.level_index]()
        self.sim = self.level.new_simulation()
        self.route: list[Node] = [self.level.source]   # out leg being drawn
        self.ack_draw_route: list[Node] = []           # way-back leg being drawn
        self.drawing_back = False
        self.editing_plan: RoutePlan | None = None     # redrawing an existing route's way back
        self.plans: list[RoutePlan] = []
        self.next_colour = 0
        self.selected_packets: set[int] = set()
        self.hovered_node: Node | None = None
        self.hovered_edge: Edge | None = None
        self.selected_node: Node | None = None
        self.selected_edge: Edge | None = None
        self.drag: dict | None = None            # dragging a route line to reroute it
        self.reboot_mode = False                 # armed by R: next person clicked gets rebooted
        self.halt_mode = False                   # armed by H: next person clicked holds for a step
        self.hover_lane: tuple | None = None     # (plan, leg, hop) under the mouse
        self.hover_cat: Edge | None = None
        self.selected_plan: RoutePlan | None = None
        self.mouse = (0, 0)
        self.over = False
        self.won_at = 0.0
        self.since_step = PIGEON_FLIGHT_SECONDS
        self.level_started = self.elapsed
        # animation state
        self.cats: dict[Edge, dict] = {}      # cats sitting on lines
        self.pounces: list[dict] = []
        self.cat_exits: list[dict] = []
        self.popups: list[dict] = []
        self.particles: list[dict] = []
        self.pex_mode = False      # sigeon pex mode (Ctrl+S+P): 1 step = 2 ticks, image everywhere
        self.pex_since = -99.0     # when it was last switched on (for the big popup)
        self._keys_held: set[int] = set()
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
        self.shake = 0.0
        # hit-test rects recorded while drawing the (dynamically laid out) panel
        self._packet_grid_y: int | None = None
        self._confetti_spawned = False
        self._same_way_btn_rect: pygame.Rect | None = None
        self._cancel_btn_rect: pygame.Rect | None = None
        self.status_message = (
            f"Click {self._hq_names()} for the quickest route, or click people first to go via them."
        )
        self._compute_bounds()
        self._tut_next_rect: pygame.Rect | None = None
        self._tut_skip_rect: pygame.Rect | None = None
        self.tutorial = Tutorial(self) if self.level.tutorial else None

    def next_level(self) -> None:
        nxt = self.level_index + 1
        self.reset_level(nxt if nxt < len(self.levels) else self._first_real_level())

    def _first_real_level(self) -> int:
        """Index of Level 1 (the tutorial, if any, comes before it)."""
        return 1 if self.levels and self.levels[0]().tutorial else 0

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
        if self.sim.tick <= par:
            return 3
        if self.sim.tick <= par * 1.5:
            return 2
        return 1

    def _compute_bounds(self) -> None:
        xs = [n.x for n in self.level.graph.nodes.values()]
        ys = [n.y for n in self.level.graph.nodes.values()]
        self._bounds = (min(xs), max(1.0, max(xs) - min(xs)), min(ys), max(1.0, max(ys) - min(ys)))

    def layout_rects(self, width: int, height: int) -> tuple[pygame.Rect, pygame.Rect, pygame.Rect]:
        top_bar = pygame.Rect(16, 12, width - 32, 64)
        panel_w = min(330, max(270, int(width * 0.25)))
        viewport = pygame.Rect(16, 88, width - panel_w - 44, height - 106)
        inspector = pygame.Rect(viewport.right + 12, 88, panel_w, height - 106)
        return top_bar, viewport, inspector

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
        """The out leg shown while drawing (an existing route's, if redrawing its way back)."""
        return self.editing_plan.nodes if self.editing_plan is not None else self.route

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

    def _waypoint_path(self, path: list[Node], node: Node) -> list[Node] | None:
        """Shortest way from the end of `path` to `node` without doubling back over
        people already on it (or passing through a finish unless it's the target)."""
        avoid = set(path[:-1]) | (self.goals() - {node})
        return self._bfs(path[-1], {node}, avoid, set())

    def preview_path(self) -> list[Node] | None:
        """The bit that would be added if you clicked the person under the mouse."""
        node = self.hovered_node
        path = self.active_path()
        if node is None or self.over or self.drag is not None or self.reboot_mode or self.halt_mode or node in path:
            return None
        return self._waypoint_path(path, node)

    def route_edges(self) -> set[Edge]:
        path = self.draft_out()
        return {a.edge_to(b) for a, b in zip(path, path[1:]) if a.edge_to(b) is not None}

    def _click_person(self, node: Node) -> None:
        self.selected_node = node
        self.selected_edge = None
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
            self.status_message = f"Can't reach {node.name} from here without doubling back."
            return
        self.route += sub_path[1:]
        self.sfx.play("click")
        if self._is_hq(node):
            self.drawing_back = True
            self.ack_draw_route = [node]
            self.sfx.play("save")
            self.status_message = (
                f"Way back for the acks: click {node.name} again to come back the same way, "
                f"or click people to choose a different way home."
            )
        else:
            self.status_message = f"Route goes via {node.name}. Click more stops, or {self._hq_names()} to finish."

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
        sub_path = self._waypoint_path(path, node)
        if sub_path is None:
            self.status_message = f"Can't reach {node.name} on the way back without doubling back."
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
        if self.editing_plan is not None:
            plan = self.editing_plan
            plan.ack_route = back
            self.status_message = f"Route {self.plans.index(plan) + 1} now comes home: {plan.back_label}."
        elif any(p.nodes == out and p.ack_route == back for p in self.plans):
            self.status_message = "You already have that exact round trip."
        else:
            colour = self._free_colour()
            count = min(DEFAULT_ROUTE_COUNT, self.level.num_packets)
            self.plans.append(RoutePlan(list(out), count, colour, back))
            self.status_message = (
                f"Route {len(self.plans)} ready! Set its pigeons with +/-, then Send (Space)."
            )
        self.sfx.play("save")
        self._reset_draft()

    def _reset_draft(self) -> None:
        self.route = [self.level.source]
        self.ack_draw_route = []
        self.drawing_back = False
        self.editing_plan = None

    def cancel_draft(self) -> None:
        if self.drawing_back or len(self.route) > 1:
            self._reset_draft()
            self.status_message = "Drawing cancelled."

    def undo(self) -> None:
        if self.drawing_back:
            if len(self.ack_draw_route) > 1:
                self.ack_draw_route.pop()
            elif self.editing_plan is not None:
                self._reset_draft()
            else:
                self.drawing_back = False
                self.ack_draw_route = []
                self.route.pop()  # un-reach HQ
        elif len(self.route) > 1:
            self.route.pop()

    def edit_way_back(self, plan: RoutePlan) -> None:
        self._reset_draft()
        self.editing_plan = plan
        self.drawing_back = True
        hq = plan.nodes[-1]
        self.ack_draw_route = [hq]
        self.status_message = (
            f"New way back for Route {self.plans.index(plan) + 1}: click from "
            f"{hq.name} to {self.level.source.name} ({hq.name} again = same way)."
        )

    def plan_rows(self, inspector: pygame.Rect) -> list[tuple[RoutePlan, dict[str, pygame.Rect]]]:
        """Rects for each saved route row and its controls (shared by draw + input).
        A route with its own ACK route gets a second row ("ack_row") right under it."""
        x, w = inspector.x + 16, inspector.w - 32
        y = inspector.y + 72
        rows = []
        for plan in self.plans[:MAX_PLAN_ROWS]:
            row = pygame.Rect(x, y, w, PLAN_ROW_H - 6)
            by = row.y + 4
            rects = {
                "row": row,
                "minus": pygame.Rect(row.right - 112, by, 24, 20),
                "count": pygame.Rect(row.right - 88, by, 34, 20),
                "plus": pygame.Rect(row.right - 54, by, 24, 20),
                "remove": pygame.Rect(row.right - 28, by, 24, 20),
                "split": pygame.Rect(row.right - 160, by, 44, 20),
                "back": pygame.Rect(row.x + 10, row.y + 40, row.w - 16, 16),
                "warn": pygame.Rect(row.x + 76, row.y + 5, 56, 18),  # shown when a cat's on it
            }
            y += PLAN_ROW_H
            if plan.ack_route:
                ack = pygame.Rect(x + 14, y - 4, w - 14, ACK_ROW_H - 4)
                rects["ack_row"] = ack
                rects["ack_remove"] = pygame.Rect(ack.right - 28, ack.y + 4, 24, 20)
                rects["ack_redraw"] = pygame.Rect(ack.right - 90, ack.y + 4, 58, 20)
                y += ACK_ROW_H
            rects["bottom"] = pygame.Rect(x, y - 6, w, 0)
            rows.append((plan, rects))
        return rows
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

    def _splice(self, path: list[Node], i: int, via: Node) -> list[Node] | None:
        """A new version of `path` that goes through `via`, for dragging hop i onto them.

        Keeps as much of the old route as it can: bends at hop i if possible, else at
        an earlier hop, else takes the shortest simple path start -> via -> end.
        Cat-free lines are preferred. Returns `path` unchanged if it already visits
        `via` at/before the dragged hop, None if no simple path through `via` exists.
        Cached (the drag preview asks every frame)."""
        cats = self._cat_edges()
        key = (tuple(path), i, via, frozenset(cats))
        if key not in self._splice_cache:
            if len(self._splice_cache) > 256:
                self._splice_cache.clear()
            result = None
            for avoid in (cats, set()) if cats else (set(),):
                result = self._splice_avoiding(path, i, via, avoid)
                if result is not None:
                    break
            self._splice_cache[key] = result
        return self._splice_cache[key]

    def _splice_avoiding(self, path: list[Node], i: int, via: Node, avoid: set) -> list[Node] | None:
        on_path = set(path)
        others = set(self.level.dests) - on_path  # other HQs: never used as relays
        if via in others:
            # Dropped on a different HQ: the trip out now finishes there instead.
            if not self._is_hq(path[-1]):
                return None  # a way back has to start from the HQ it left
            for k in range(i, -1, -1):
                sub = self._bfs(path[k], {via}, (set(path[:k]) | others) - {via}, avoid)
                if sub:
                    return path[:k] + sub
            return None
        if via in on_path:
            j = path.index(via)
            if j <= i + 1:
                return path  # already goes via them
            # Dragged onto a later stop: a shortcut from hop i (or earlier) straight there.
            for k in range(i, -1, -1):
                sub = self._bfs(path[k], {via}, (on_path | others) - {path[k], via}, avoid)
                if sub:
                    return path[:k] + sub + path[j + 1:]
            return self._through(path[0], via, path[-1], avoid, others)
        # Bend out at hop k (latest first), visit `via`, rejoin the old route after k.
        for k in range(i, -1, -1):
            prefix = path[: k + 1]
            sub1 = self._bfs(path[k], {via}, (on_path | others) - {path[k]}, avoid)
            if not sub1:
                continue
            sub2 = self._bfs(via, set(path[k + 1:]), (set(prefix) | set(sub1) | others) - {via}, avoid)
            if not sub2:
                continue
            j = path.index(sub2[-1])
            return prefix + sub1[1:] + sub2[1:] + path[j + 1:]
        return self._through(path[0], via, path[-1], avoid, others)

    @staticmethod
    def _through(start: Node, via: Node, end: Node, avoid_edges: set,
                 blocked: set = frozenset()) -> list[Node] | None:
        """Shortest simple path start -> ... -> via -> ... -> end (exhaustive; maps are small),
        never visiting anyone in `blocked`."""
        best: list[Node] | None = None

        def dfs(path: list[Node], seen: set, visited_via: bool) -> None:
            nonlocal best
            if best is not None and len(path) >= len(best):
                return
            u = path[-1]
            if u is end:
                if visited_via:
                    best = list(path)
                return
            for e in u.edges:
                v = e.other(u)
                if v in seen or e in avoid_edges:
                    continue
                seen.add(v)
                path.append(v)
                dfs(path, seen, visited_via or v is via)
                path.pop()
                seen.discard(v)

        dfs([start], {start} | set(blocked), start is via)
        return best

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
        cats = self._cat_edges()
        hops = list(zip(plan.nodes, plan.nodes[1:])) + list(zip(plan.back_nodes, plan.back_nodes[1:]))
        return {a.edge_to(b) for a, b in hops} & cats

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
        for edge, users in shared.items():
            ux, uy = self.node_pos(edge.node_a, vp)
            vx, vy = self.node_pos(edge.node_b, vp)
            length = math.hypot(vx - ux, vy - uy) or 1.0
            nx, ny = -(vy - uy) / length, (vx - ux) / length
            # Busy lines squeeze: the whole band of lanes never gets wider than LINE_BAND_MAX
            pitch = min(LANE_GAP, LINE_BAND_MAX / len(users))
            width = max(LANE_MIN_W, min(LANE_W, round(pitch) - 5))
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

    def send_all(self) -> None:
        """Send every route its count of pigeons (picked chips first, if any)."""
        if self.over:
            return
        if not self.plans:
            self.status_message = "Draw a route first: click HQ (or anyone you want to go via) on the map."
            return
        total = used = 0
        if self.selected_packets:
            remaining = sorted(self.selected_packets)
            for plan in self.plans:
                if not remaining:
                    break
                batch, remaining = remaining[: plan.count], remaining[plan.count:]
                n = self.sim.send(plan.nodes, batch, ack_route=plan.ack_route)
                plan.sent += n
                total += n
                used += n > 0
            self.selected_packets.clear()
        else:
            if not self.sim.unsent:
                return
            for plan in self.plans:
                n = self.sim.send(plan.nodes, plan.count, ack_route=plan.ack_route)
                plan.sent += n
                total += n
                used += n > 0
        if total:
            self.sfx.play("send")
            self._popup(f"{total} pigeon{'s' if total != 1 else ''} away!", ACCENT_AMBER,
                        ("node", self.level.source))
            self.status_message = (
                f"{total} pigeon{'s' if total != 1 else ''} queued on {used} "
                f"route{'s' if used != 1 else ''}. Step (Enter) to fly."
            )

    def change_plan_count(self, plan: RoutePlan, delta: int) -> None:
        plan.count = max(1, min(self.level.num_packets, plan.count + delta))

    def split_plan(self, plan: RoutePlan) -> None:
        """Copy a route and share its pigeons with the copy, ready to drag somewhere else."""
        colour = self._free_colour()
        twin = RoutePlan(list(plan.nodes), max(1, plan.count // 2), colour,
                         None if plan.ack_route is None else list(plan.ack_route))
        plan.count = max(1, plan.count - twin.count)
        self.plans.insert(self.plans.index(plan) + 1, twin)
        self.selected_plan = twin
        self.sfx.play("save")
        self.status_message = (
            f"Split! Route {self.plans.index(twin) + 1} is a copy. Drag its line onto someone "
            "to send it a different way."
        )

    def remove_plan(self, plan: RoutePlan) -> None:
        if self.editing_plan is plan:
            self._reset_draft()
        self.plans.remove(plan)
        self.status_message = f"Removed route {plan.label}."

    def toggle_halt_mode(self) -> None:
        """H / the Halt button: arm (or disarm) halt mode; the next person clicked holds
        their pigeons for one step."""
        if self.over:
            return
        self.halt_mode = not self.halt_mode
        self.reboot_mode = False
        self.status_message = (
            "Halt: click the person who should hold their pigeons for one step (H or right-click to cancel)."
            if self.halt_mode else "Halt cancelled.")

    def halt(self, node: Node) -> None:
        """Halt `node` for one more step (halt mode's click); halts stack."""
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
        if self.over:
            return
        self.reboot_mode = not self.reboot_mode
        self.halt_mode = False
        self.status_message = (
            "Reboot: click the person to send a reboot pigeon to (R or right-click to cancel)."
            if self.reboot_mode else "Reboot cancelled.")

    def reboot(self, node: Node) -> None:
        """Send a reboot pigeon to `node` (reboot mode's click)."""
        self.reboot_mode = False
        if node is self.level.source or self._is_hq(node):
            self.status_message = f"{node.name} never crashes - no reboot needed."
            return
        if not self.sim.reboot(node):
            self.status_message = f"A reboot pigeon is already on its way to {node.name}."
            return
        self.sfx.play("reboot")
        self._popup("REBOOT SENT", ACCENT_AMBER, ("node", self.level.source))
        self.status_message = (
            f"Reboot pigeon heading for {node.name}. It skips every queue and always works "
            "when it gets there. Step to fly it."
        )

    def step(self) -> None:
        """Advance one tick (two in sigeon pex mode)."""
        for _ in range(2 if self.pex_mode else 1):
            self._step_once()

    def _step_once(self) -> None:
        if self.over:
            return
        self.sim.step()
        self.since_step = 0.0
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
            self.sfx.play("deliver")
        if self.sim.new_acks:
            n = len(self.sim.new_acks)
            for num in self.sim.new_acks:
                self.ack_flash[num] = self.elapsed
            self._popup(f"+{n} ACK{'S' if n != 1 else ''}!", ACCENT_GREEN, ("node", self.level.source), big=True)
            self._burst(("node", self.level.source), ACCENT_GREEN, 14, sparkle=True)
            self.sfx.play("ack")
            events.append(f"{n} ack{'s' if n != 1 else ''} home")

        # Reboot results
        for node in self.sim.reboot_results:  # same show whether or not they'd crashed
            self._popup("REBOOTED!", ACCENT_GREEN, ("node", node))
            self._burst(("node", node), ACCENT_AMBER, 16, sparkle=True)
            self.sfx.play("online")
            events.append(f"{node.name} rebooted")

        if events:
            self.status_message = f"Tick {self.sim.tick}: " + "; ".join(events) + "."

        if self.sim.won and (self.tutorial is None or self.tutorial.finished):
            self._win()

    def _win(self) -> None:
        self.over = True
        self.won_at = self.elapsed
        self.confetti = []
        self.sfx.play("win")

    def skip_level(self) -> None:
        """Ctrl+S: act as if the level was just completed (debug/demo shortcut)."""
        if self.over:
            return
        self.sim.force_win()
        self.status_message = "Level skipped (Ctrl+S)."
        self._win()

    # --------------------------------------------------------------- input

    def buttons(self, top_bar: pygame.Rect, size: tuple[int, int]) -> dict[str, Button]:
        if self.selected_packets:
            planned = min(sum(p.count for p in self.plans), len(self.selected_packets))
            send_label = f"Send Picked ({planned})"
        else:
            planned = min(sum(p.count for p in self.plans), len(self.sim.unsent))
            send_label = f"Send ({planned})"
        live = not self.over
        y, x = top_bar.y + 14, top_bar.right - 14
        btns: dict[str, Button] = {}
        for key, w, label, enabled, accent in (
            ("help", 40, "?", True, ACCENT_BLUE),
            ("restart", 82, "Restart", True, ACCENT_BLUE),
            ("sound", 80, "Muted" if self.sfx.muted else "Sound", self.sfx.enabled, ACCENT_BLUE),
            ("reboot", 86, "Cancel" if self.reboot_mode else "Reboot", live,
             ACCENT_RED if self.reboot_mode else ACCENT_AMBER),
            ("halt", 70, "Cancel" if self.halt_mode else "Halt", live,
             ACCENT_RED if self.halt_mode else ACCENT_AMBER),
            ("step", 70, "Step", live, ACCENT_CYAN),
            ("send", 150, send_label, planned > 0 and live, ACCENT_GREEN),
        ):
            x -= w
            btns[key] = Button(pygame.Rect(x, y, w, 36), label, enabled, accent)
            x -= 8
        if self.over:
            w, h = size
            last = self.level_index + 1 >= len(self.levels)
            btns["next"] = Button(pygame.Rect(w // 2 + 8, h // 2 + 96, 210, 46),
                                  "Play from Level 1" if last else "Next Level  →", True, ACCENT_GREEN)
            btns["replay"] = Button(pygame.Rect(w // 2 - 218, h // 2 + 96, 210, 46), "Replay (R)", True, ACCENT_BLUE)
        return btns

    def handle_event(self, event: pygame.event.Event, size: tuple[int, int]) -> None:
        if event.type == pygame.KEYUP:
            self._keys_held.discard(event.key)
            if event.key == pygame.K_s and self._skip_armed:
                self._skip_armed = False
                self.skip_level()  # Ctrl+S on its own
            return
        if event.type == pygame.KEYDOWN:
            self._keys_held.add(event.key)
            if self._pex_combo(event):
                return
        if self.show_help:
            if event.type in (pygame.MOUSEBUTTONDOWN, pygame.KEYDOWN):
                self.show_help = False
                self.sfx.play("click")
            return

        top_bar, viewport, inspector = self.layout_rects(*size)
        btns = self.buttons(top_bar, size)

        if event.type == pygame.MOUSEMOTION:
            self.mouse = event.pos
            self.hovered_node, self.hovered_edge = self.hit_test(event.pos, viewport)
            self.hover_cat = None if self.over else self._cat_at(event.pos, viewport)
            drawing = self.drawing_back or len(self.route) > 1
            self.hover_lane = (None if (self.hovered_node or self.hover_cat or drawing or self.over)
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
                self.status_message = (
                    f"Route {self.plans.index(plan) + 1}: drag its line onto a person to send it that way."
                )
                return
            if node is None:
                self.status_message = "Drop the line on a person to reroute through them."
                return
            new = self._splice(self._leg_path(plan, leg), i, node)
            if new is None:
                self.status_message = f"Can't bend Route {self.plans.index(plan) + 1} through {node.name}."
                self.sfx.play("fail")
                return
            if new == self._leg_path(plan, leg):
                self.status_message = f"Route {self.plans.index(plan) + 1} already goes via {node.name}."
                return
            moved = self._apply_route_change(plan, leg, new)
            self.selected_plan = plan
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
                    self.next_level()
                    return
                if self._tut_next_rect and self._tut_next_rect.collidepoint(event.pos):
                    self.sfx.play("click")
                    self.tutorial.next_pressed()
                    return
            for key, btn in btns.items():
                if btn.enabled and btn.rect.collidepoint(event.pos):
                    self.sfx.play("click")
                    self._press(key)
                    return
            if self.over:
                return
            for plan, r in self.plan_rows(inspector):
                if r["minus"].collidepoint(event.pos):
                    self.change_plan_count(plan, -1)
                    return
                if r["plus"].collidepoint(event.pos):
                    self.change_plan_count(plan, 1)
                    return
                if r["remove"].collidepoint(event.pos):
                    self.remove_plan(plan)
                    return
                if r["split"].collidepoint(event.pos):
                    self.split_plan(plan)
                    return
                if "ack_row" in r:
                    if r["ack_remove"].collidepoint(event.pos):
                        moved = self._apply_route_change(plan, "back", plan.nodes[::-1])
                        self.status_message = (f"Route {self.plans.index(plan) + 1}'s ACKs come back the same way again"
                                               + (f" ({moved} switched over)." if moved else "."))
                        return
                    if r["ack_redraw"].collidepoint(event.pos):
                        self.edit_way_back(plan)
                        return
                    if r["ack_row"].collidepoint(event.pos):
                        self.selected_plan = plan
                        self.status_message = (f"Route {self.plans.index(plan) + 1} ACKs: drag their line on the map "
                                               "onto someone to reroute just the ACKs.")
                        return
                if r["back"].collidepoint(event.pos):
                    self.edit_way_back(plan)
                    return
            if self._same_way_btn_rect and self._same_way_btn_rect.collidepoint(event.pos):
                self._finish_round_trip(None)
                return
            if self._cancel_btn_rect and self._cancel_btn_rect.collidepoint(event.pos):
                self.cancel_draft()
                return
            if self._handle_packet_chip_click(event.pos, inspector):
                return
            node, edge = self.hit_test(event.pos, viewport)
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
                plan, leg, i = lane
                self.drag = {"plan": plan, "leg": leg, "i": i, "start": event.pos, "moved": False}
            elif edge is not None:
                self.selected_edge, self.selected_node = edge, None
            else:
                self.selected_plan = None

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3 and not self.over:
            if self.drag is not None:
                self.drag = None  # right-click aborts a drag
                return
            if self.reboot_mode:
                self.toggle_reboot_mode()
                return
            if self.halt_mode:
                self.toggle_halt_mode()
                return
            self.cancel_draft()

        elif event.type == pygame.MOUSEWHEEL and not self.over:
            mouse = pygame.mouse.get_pos()
            for plan, r in self.plan_rows(inspector):
                if r["row"].collidepoint(mouse):
                    self.change_plan_count(plan, event.y)

        elif event.type == pygame.KEYDOWN:
            key = event.key
            if key == pygame.K_s and event.mod & pygame.KMOD_CTRL:
                self._skip_armed = True  # skips when S is released, unless P joins in (Ctrl+S+P)
                return
            if key in (pygame.K_SLASH, pygame.K_QUESTION):
                self.show_help = True
            elif key == pygame.K_m:
                self._press("sound")
            elif key == pygame.K_r and self.over:
                self.reset_level()  # win screen: Replay (R)
            elif key == pygame.K_n and self.over:
                self.next_level()
            elif key == pygame.K_d:
                self.debug = not self.debug
                self.status_message = "Debug view ON: crashed people show red." if self.debug else "Debug view OFF."
            elif pygame.K_1 <= key <= pygame.K_9 and key - pygame.K_1 + self._first_real_level() < len(self.levels):
                self.reset_level(key - pygame.K_1 + self._first_real_level())
            elif key in (pygame.K_0, pygame.K_t) and self._first_real_level():
                self.reset_level(0)
            elif self.over:
                return
            elif key == pygame.K_SPACE:
                self.send_all()
            elif key in (pygame.K_RETURN, pygame.K_RIGHT):
                if not (self.tutorial and self.tutorial.next_pressed()):
                    self.step()
            elif key == pygame.K_BACKSPACE:
                self.undo()
            elif key in (pygame.K_r, pygame.K_b):
                self.toggle_reboot_mode()
            elif key == pygame.K_h:
                self.toggle_halt_mode()

    def _press(self, key: str) -> None:
        if key == "send":
            self.send_all()
        elif key == "step":
            self.step()
        elif key == "reboot":
            self.toggle_reboot_mode()
        elif key == "halt":
            self.toggle_halt_mode()
        elif key == "sound":
            muted = self.sfx.toggle_mute()
            self.status_message = "Sound off." if muted else "Sound on."
        elif key in ("restart", "replay"):
            self.reset_level()
        elif key == "help":
            self.show_help = True
        elif key == "next":
            self.next_level()

    def _packet_chip_rects(self, inspector: pygame.Rect) -> list[tuple[int, pygame.Rect]]:
        if self._packet_grid_y is None:
            return []
        x, w = inspector.x + 16, inspector.w - 32
        size, gap = 26, 4
        cols = max(1, w // (size + gap))
        return [
            (i + 1, pygame.Rect(x + (i % cols) * (size + gap), self._packet_grid_y + (i // cols) * (size + gap), size, size))
            for i in range(self.sim.num_packets)
        ]

    def _handle_packet_chip_click(self, pos: tuple[int, int], inspector: pygame.Rect) -> bool:
        for num, rect in self._packet_chip_rects(inspector):
            if rect.collidepoint(pos):
                if self.sim.packets[num].acked:
                    self.status_message = f"Pigeon #{num} is already home and acked."
                elif num in self.selected_packets:
                    self.selected_packets.discard(num)
                else:
                    self.selected_packets.add(num)
                    self.status_message = f"Picked #{num}. Send now sends just your picked pigeons."
                self.sfx.play("click")
                return True
        return False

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
        """Ctrl held with S and P both down (either order) toggles sigeon pex mode."""
        if event.key not in (pygame.K_s, pygame.K_p):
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
                if mode == "cover":
                    k = max(size[0] / pw, size[1] / ph)
                    big = pygame.transform.smoothscale(photo, (int(pw * k) + 1, int(ph * k) + 1))
                    img = pygame.Surface(size)
                    img.blit(big, big.get_rect(center=(size[0] // 2, size[1] // 2)))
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
        if kind == "cat":
            x, y = self._cat_seat(obj, vp)
            return x, y - 34
        return obj

    def update(self, dt: float) -> None:
        self.elapsed += dt
        self.since_step += dt
        if self.tutorial is not None and not self.over and not self.show_help:
            self.tutorial.update()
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
        size = surface.get_size()
        surface.fill(BG_COLOR)
        top_bar, viewport, inspector = self.layout_rects(*size)
        btns = self.buttons(top_bar, size)
        mouse_pos = pygame.mouse.get_pos()

        self._draw_top_bar(surface, top_bar, btns, mouse_pos)
        self._draw_viewport(surface, viewport)
        self._draw_inspector(surface, inspector)
        self._draw_level_intro(surface, viewport)
        if self.tutorial is not None and not self.over:
            self._draw_tutorial(surface, viewport, inspector, btns)

        if self.over:
            self._draw_game_over(surface, size, btns, mouse_pos)
        if self.show_help:
            self._draw_help(surface, size)
        self._update_cursor(btns, mouse_pos)

    def _update_cursor(self, btns: dict, mouse_pos: tuple[int, int]) -> None:
        """Own the system pointer: a hand over anything clickable, the normal arrow
        everywhere else. Re-applied every second so a pointer shape changed by the
        OS/window system (e.g. while drawing a route) can never stay stuck."""
        clickable = not self.show_help and (
            any(b.enabled and b.rect.collidepoint(mouse_pos) for b in btns.values())
            or (not self.over and (self.hovered_node or self.hover_cat or self.hover_lane
                                   or self.drag is not None)))
        want = pygame.SYSTEM_CURSOR_HAND if clickable else pygame.SYSTEM_CURSOR_ARROW
        if (self.reboot_mode or self.halt_mode) and not self.over and not self.show_help:
            want = pygame.SYSTEM_CURSOR_CROSSHAIR
        if want != self._cursor or self.elapsed - self._cursor_set_at > 1.0:
            try:
                pygame.mouse.set_cursor(want)
            except pygame.error:
                pass  # no cursor support (e.g. headless)
            self._cursor, self._cursor_set_at = want, self.elapsed

    def _draw_top_bar(self, surface, rect, btns, mouse_pos) -> None:
        draw_cartoon_panel(surface, rect, bg=PANEL_BG, radius=12, shadow_offset=4)
        title = self.font_title.render("PIGEON AIRWAVE NETWORK", True, TEXT_PRIMARY)
        surface.blit(title, (rect.x + 16, rect.y + 8))
        title_right = rect.x + 16 + title.get_width()

        stats = [
            ("LEVEL", "TUT" if self.level.tutorial else
             f"{self.level_index + 1 - self._first_real_level()}/{len(self.levels) - self._first_real_level()}",
             ACCENT_AMBER),
            ("TICK", str(self.sim.tick), ACCENT_CYAN),
            ("ACKED", f"{len(self.sim.acked)}/{self.sim.num_packets}", ACCENT_GREEN),
        ]
        sx = btns["send"].rect.x - 14
        pills_left = sx
        tick_pop = max(0.0, 1.0 - self.since_step / 0.25)
        for label, val, accent in reversed(stats):
            pill_w = 78
            sx -= pill_w
            if sx < title_right + 12:
                break
            pills_left = sx
            pill_rect = pygame.Rect(sx, rect.y + 11, pill_w, 42)
            if label == "TICK" and tick_pop > 0:
                pill_rect = pill_rect.inflate(int(6 * tick_pop), int(4 * tick_pop))
            pygame.draw.rect(surface, PANEL_INNER, pill_rect, border_radius=9)
            pygame.draw.rect(surface, OUTLINE, pill_rect, width=2, border_radius=9)
            lbl_s = self.font_badge.render(label, True, TEXT_DIM)
            val_s = self.font_heading.render(val, True, accent)
            surface.blit(lbl_s, lbl_s.get_rect(centerx=pill_rect.centerx, top=pill_rect.y + 4))
            surface.blit(val_s, val_s.get_rect(centerx=pill_rect.centerx, top=pill_rect.y + 19))
            sx -= 8

        old_clip = surface.get_clip()
        surface.set_clip(pygame.Rect(rect.x + 16, rect.y + 33, max(10, pills_left - rect.x - 24), 22))
        surface.blit(self.font_small.render(self.status_message, True, ACCENT_CYAN), (rect.x + 16, rect.y + 36))
        surface.set_clip(old_clip)

        for key in ("send", "step", "halt", "reboot", "sound", "restart", "help"):
            btns[key].draw(surface, self.font_body, btns[key].rect.collidepoint(mouse_pos))

    def _draw_viewport(self, surface: pygame.Surface, viewport: pygame.Rect) -> None:
        draw_cartoon_panel(surface, viewport, bg=SEA_BG, radius=14, shadow_offset=4)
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
        self._draw_plan_lanes(surface, vp)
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
        self._draw_cursor_tip(surface, vp)

        surface.set_clip(old_clip)
        pygame.draw.rect(surface, OUTLINE, viewport, width=2, border_radius=14)

    # ---- level backdrops: 1 = park, 2 = beach, 3 = storm, 4 = harbour docks,
    #      5 = flooded town at sunset (cycles for extra levels)

    @property
    def bird_species(self) -> str:
        """The messenger bird that suits this level's backdrop."""
        return ("pigeon", "seagull", "puffin", "seagull", "pigeon")[self.level.theme % 5]

    def _draw_level_backdrop(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        if self.pex_mode:
            art = self._pex_image(rect.size, "cover")
            if art is not None:
                surface.blit(art, rect.topleft)
                return
        theme = self.level.theme % 5
        if theme == 0:
            self._draw_park_backdrop(surface, rect)
            return
        render, animate = {
            1: (self._render_beach, self._animate_beach),
            2: (self._render_storm, self._animate_storm),
            3: (self._render_docks, self._animate_docks),
            4: (self._render_flood, self._animate_flood),
        }[theme]
        key = (rect.size, id(self.level), theme)
        if self._backdrop_cache is None or self._backdrop_cache[0] != key:
            self._backdrop_cache = (key, *render(rect))
        _, base, extra = self._backdrop_cache
        surface.blit(base, rect.topleft)
        animate(surface, rect, extra)

    def _backdrop_clearance(self, rect: pygame.Rect):
        """Distance from a local point to the nearest person (minus their footprint)
        or link, so scenery can stay out of the way of the network."""
        vp = rect.inflate(4, 4)
        nodes = [(x - rect.x, y - rect.y)
                 for x, y in (self.node_pos(n, vp) for n in self.level.graph.nodes.values())]
        segs = []
        for e in self.level.graph.edges:
            ax, ay = self.node_pos(e.node_a, vp)
            bx, by = self.node_pos(e.node_b, vp)
            segs.append((ax - rect.x, ay - rect.y, bx - rect.x, by - rect.y))

        def clearance(x: float, y: float) -> float:
            d = min((math.hypot(x - nx, y - ny) - 40 for nx, ny in nodes), default=1e9)
            for s in segs:
                d = min(d, dist_point_to_segment(x, y, *s))
            return d
        return clearance

    @staticmethod
    def _scatter(rng: random.Random, w: int, h: int, count: int, radius, ok, tries: int = 600,
                 y_min: float = 10) -> list[tuple[float, float, float]]:
        """Up to `count` non-overlapping (x, y, r) spots where ok(x, y, r) holds."""
        spots: list[tuple[float, float, float]] = []
        for _ in range(tries):
            if len(spots) >= count:
                break
            x, y, r = rng.uniform(10, w - 10), rng.uniform(y_min, h - 10), rng.uniform(*radius)
            if ok(x, y, r) and all(math.hypot(x - sx, y - sy) > r + sr for sx, sy, sr in spots):
                spots.append((x, y, r))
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
        shore = [(x, 58 + math.sin(x * 0.012) * 9 + math.sin(x * 0.031 + 1) * 5) for x in range(-10, w + 20, 10)]
        pygame.draw.polygon(surf, (206, 178, 120), [(-10, 0), (w + 20, 0)] + [(x, y + 14) for x, y in shore[::-1]])
        pygame.draw.polygon(surf, (52, 136, 190), [(-10, 0), (w + 20, 0)] + shore[::-1])
        for y in range(0, 50, 2):
            pygame.draw.line(surf, lerp_colour((40, 104, 160), (64, 156, 206), y / 50), (0, y), (w, y))
        pygame.draw.polygon(surf, (64, 156, 206), [(-10, 48), (w + 20, 48)] + shore[::-1])

        def ok(x, y, r):
            return y > 110 and clearance(x, y) > r + 6

        # Shells and starfish
        for x, y, _ in self._scatter(rng, w, h, w * h // 9000, (4, 6), ok, y_min=100):
            if rng.random() < 0.5:
                pts = [(x + math.cos(a) * (7 if k % 2 == 0 else 3), y + math.sin(a) * (7 if k % 2 == 0 else 3))
                       for k, a in enumerate(i * math.pi / 5 - math.pi / 2 for i in range(10))]
                pygame.draw.polygon(surf, (236, 120, 90), pts)
                pygame.draw.polygon(surf, OUTLINE, pts, 1)
            else:
                pygame.draw.ellipse(surf, (252, 232, 226), (x - 5, y - 4, 10, 8))
                pygame.draw.ellipse(surf, OUTLINE, (x - 5, y - 4, 10, 8), 1)

        # Beach umbrellas with towels
        def ok_umbrella(x, y, r):
            return ok(x, y, r) and clearance(x + r * 0.55, y - r * 0.9) > r + 4

        for x, y, r in self._scatter(rng, w, h, max(4, w * h // 110000), (26, 32), ok_umbrella, y_min=120):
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
        def ok_palm(x, y, r):  # trunk base and the canopy up top both stay clear
            return ok(x, y, r) and clearance(x, y - r * 0.8) > r * 0.6 + 4 and clearance(x, y - r * 1.6) > r * 1.5

        palms = self._scatter(rng, w, h, max(6, w * h // 60000), (26, 36), ok_palm, y_min=130)
        for x, y, r in sorted(palms, key=lambda p: p[1]):
            lean = rng.choice([-1, 1]) * rng.uniform(0.15, 0.4)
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

        def ok(x, y, r):
            return clearance(x, y) > r + 6

        puddles = []
        for x, y, r in self._scatter(rng, w, h, max(6, w * h // 70000), (22, 46), ok):
            pr = pygame.Rect(0, 0, r * 2.2, r * 0.9)
            pr.center = (x, y)
            pygame.draw.ellipse(surf, (40, 58, 62), pr.inflate(8, 6))
            pygame.draw.ellipse(surf, (78, 108, 128), pr)
            pygame.draw.ellipse(surf, (110, 140, 160), pr.inflate(-pr.w * 0.5, -pr.h * 0.6).move(-pr.w * 0.12, -pr.h * 0.12))
            puddles.append(pr)

        lamps = []
        for x, y, r in self._scatter(rng, w, h, max(3, w * h // 220000), (16, 18), lambda x, y, r: ok(x, y, r + 12)):
            glow = pygame.Surface((140, 140), pygame.SRCALPHA)
            for k in range(6, 0, -1):
                pygame.draw.circle(glow, (255, 220, 140, 14), (70, 70), k * 11)
            surf.blit(glow, (x - 70, y - 62 - 70))
            pygame.draw.ellipse(surf, (255, 226, 150), (x - 26, y - 6, 52, 14))
            pygame.draw.rect(surf, OUTLINE, (x - 3, y - 60, 6, 62))
            pygame.draw.rect(surf, OUTLINE, (x - 9, y - 72, 18, 16), border_radius=4)
            pygame.draw.rect(surf, (255, 226, 140), (x - 6, y - 69, 12, 10), border_radius=3)
            lamps.append((x, y))

        def ok_pine(x, y, r):
            return ok(x, y, r + 4) and clearance(x, y - r * 1.2) > r * 1.2 + 4

        pines = self._scatter(rng, w, h, max(10, w * h // 40000), (18, 28), ok_pine)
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
        layer = pygame.Surface(rect.size, pygame.SRCALPHA)
        for x0, y0, speed, length in extra["rain"]:
            y = (y0 + t * speed) % (rect.h + 40) - 20
            x = (x0 - t * speed * 0.25) % (rect.w + 40) - 20
            pygame.draw.line(layer, (200, 222, 240, 120), (x, y), (x - length * 0.25, y - length), 1)
        surface.blit(layer, rect.topleft)
        # Lightning: a double flicker every ~9 seconds
        cycle = (t + extra["seed"]) % 9.0
        if cycle < 0.08 or 0.16 < cycle < 0.22:
            flash = pygame.Surface(rect.size, pygame.SRCALPHA)
            flash.fill((235, 240, 255, 70))
            surface.blit(flash, rect.topleft)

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

    def _render_docks(self, rect: pygame.Rect) -> tuple[pygame.Surface, dict]:
        """Level 4: a harbour boardwalk with water slips, moored boats, crates and bollards."""
        w, h = rect.size
        surf = pygame.Surface((w, h))
        rng = random.Random(f"docks-{w}x{h}")
        clearance = self._backdrop_clearance(rect)
        seam = (96, 66, 44)

        # Boardwalk: horizontal planks with staggered seams and nails
        plank = 24
        for i, y in enumerate(range(0, h, plank)):
            base = lerp_colour((184, 136, 90), (160, 112, 72), (i * 7 % 3) / 2)
            base = lerp_colour(base, (128, 90, 60), y / max(1, h) * 0.35)
            pygame.draw.rect(surf, base, (0, y, w, plank))
            pygame.draw.line(surf, seam, (0, y), (w, y), 2)
            pygame.draw.line(surf, lerp_colour(base, (236, 200, 150), 0.35), (0, y + 2), (w, y + 2), 1)
            x = -rng.uniform(0, 180)
            while x < w:
                x += rng.uniform(130, 230)
                pygame.draw.line(surf, seam, (x, y), (x, y + plank), 2)
                for dx in (-6, 6):
                    for dy in (6, plank - 6):
                        pygame.draw.circle(surf, (86, 64, 50), (x + dx, y + dy), 1)
        for _ in range(w * h // 700):  # wood grain
            x, y = rng.uniform(0, w), rng.uniform(0, h)
            pygame.draw.line(surf, (146, 102, 66), (x, y), (x + rng.uniform(10, 30), y), 1)

        # Water slips (with boats) in the clearest open spots
        slips: list[pygame.Rect] = []
        for _ in range(max(3, w * h // 160000)):
            best = None
            for _ in range(260):
                sw, sh = rng.uniform(170, 240), rng.uniform(86, 116)
                x, y = rng.uniform(sw / 2 + 8, w - sw / 2 - 8), rng.uniform(sh / 2 + 8, h - sh / 2 - 8)
                cand = pygame.Rect(0, 0, sw, sh)
                cand.center = (x, y)
                if any(cand.inflate(40, 40).colliderect(s) for s in slips):
                    continue
                c = self._clear_box(clearance, x, y, sw + 16, sh + 16)
                if best is None or c > best[0]:
                    best = (c, cand)
            if best is None or best[0] < 6:
                break
            slips.append(best[1])
        boats = []
        for s in slips:
            pygame.draw.rect(surf, OUTLINE, s.inflate(8, 8), border_radius=6)
            pygame.draw.rect(surf, (44, 116, 168), s, border_radius=4)
            pygame.draw.rect(surf, (64, 150, 200), s.inflate(-14, -14), border_radius=4)
            for k in range(5):  # pilings along the long sides
                px = s.x + 6 + (s.w - 12) * k / 4
                for py in (s.top - 4, s.bottom + 4):
                    pygame.draw.circle(surf, OUTLINE, (px, py), 7)
                    pygame.draw.circle(surf, (120, 84, 56), (px, py), 5)
                    pygame.draw.circle(surf, (150, 110, 74), (px - 1, py - 1), 2)
            boats.append((s.centerx + rng.uniform(-s.w * 0.12, s.w * 0.12), s.centery,
                          min(s.w * 0.62, 130), rng.choice([(236, 92, 104), (76, 170, 236), (250, 250, 240),
                                                           (252, 200, 74)]),
                          rng.choice([-1, 1]), rng.uniform(0, 6.28)))

        def ok(x, y, r):
            if clearance(x, y) <= r + 6:
                return False
            return not any(s.inflate(r * 2 + 16, r * 2 + 16).collidepoint(x, y) for s in slips)

        # Clutter: crates, barrels, rope coils, life rings, bollards
        for x, y, r in sorted(self._scatter(rng, w, h, max(14, w * h // 26000), (9, 16), ok), key=lambda p: p[1]):
            kind = rng.random()
            if kind < 0.3:  # crate (sometimes a stack)
                for k in range(1 if rng.random() < 0.6 else 2):
                    c = pygame.Rect(0, 0, r * 1.7, r * 1.7)
                    c.center = (x + k * r * 0.5, y - k * r * 0.9)
                    pygame.draw.rect(surf, OUTLINE, c.inflate(4, 4), border_radius=3)
                    pygame.draw.rect(surf, (212, 160, 96), c, border_radius=2)
                    pygame.draw.rect(surf, (168, 120, 70), c, 2, border_radius=2)
                    pygame.draw.line(surf, (168, 120, 70), c.topleft, c.bottomright, 3)
                    pygame.draw.line(surf, (168, 120, 70), c.topright, c.bottomleft, 3)
            elif kind < 0.5:  # barrel, seen from above
                pygame.draw.circle(surf, OUTLINE, (x, y), r + 2)
                pygame.draw.circle(surf, (150, 92, 56), (x, y), r)
                pygame.draw.circle(surf, (96, 96, 104), (x, y), r * 0.82, 2)
                pygame.draw.circle(surf, (176, 116, 72), (x, y), r * 0.55)
            elif kind < 0.68:  # rope coil
                for k, rr in enumerate((r, r * 0.72, r * 0.45)):
                    pygame.draw.circle(surf, OUTLINE, (x, y), rr + 1, 3)
                    pygame.draw.circle(surf, (226, 200, 140) if k % 2 == 0 else (200, 170, 110), (x, y), rr, 2)
            elif kind < 0.84:  # life ring
                pygame.draw.circle(surf, OUTLINE, (x, y), r + 2)
                for k in range(8):
                    a0, a1 = k * math.pi / 4, (k + 1) * math.pi / 4
                    seg = [(x + math.cos(a0 + t * (a1 - a0) / 4) * r, y + math.sin(a0 + t * (a1 - a0) / 4) * r)
                           for t in range(5)]
                    seg += [(x + math.cos(a1 - t * (a1 - a0) / 4) * r * 0.55,
                             y + math.sin(a1 - t * (a1 - a0) / 4) * r * 0.55) for t in range(5)]
                    pygame.draw.polygon(surf, (236, 72, 80) if k % 2 == 0 else (252, 250, 244), seg)
                pygame.draw.circle(surf, OUTLINE, (x, y), r * 0.55 - 1, 2)
            else:  # bollard
                pygame.draw.circle(surf, OUTLINE, (x, y), r * 0.8 + 2)
                pygame.draw.circle(surf, (60, 66, 78), (x, y), r * 0.8)
                pygame.draw.circle(surf, (110, 118, 132), (x - r * 0.25, y - r * 0.25), r * 0.3)

        gulls = [(rng.uniform(0, w), rng.uniform(30, h - 30), rng.uniform(40, 70), rng.uniform(0, 6.28))
                 for _ in range(4)]
        return surf, {"slips": slips, "boats": boats, "gulls": gulls}

    def _animate_docks(self, surface: pygame.Surface, rect: pygame.Rect, extra: dict) -> None:
        t = self.elapsed
        ox, oy = rect.topleft
        for k, s in enumerate(extra["slips"]):  # ripples drifting across each slip
            for j in range(4):
                fx = ((t * 14 + j * s.w / 4 + k * 37) % (s.w - 30)) + 15
                fy = s.y + 14 + (j * 2 + 1) * (s.h - 28) / 8
                pygame.draw.line(surface, (150, 206, 236), (ox + s.x + fx, oy + fy), (ox + s.x + fx + 12, oy + fy), 2)
        for x, y, length, colour, facing, phase in extra["boats"]:
            bob = math.sin(t * 1.6 + phase) * 2.5
            sway = math.sin(t * 0.7 + phase) * 4
            self._draw_boat(surface, ox + x + sway, oy + y + bob, length, colour, facing)
        for x0, y0, speed, phase in extra["gulls"]:  # gulls gliding across
            x = ox + (x0 + t * speed) % (rect.w + 80) - 40
            y = oy + y0 + math.sin(t * 0.8 + phase) * 18
            flap = math.sin(t * 7 + phase) * 5
            wing = [(x - 11, y - 3 - flap), (x - 4, y + 1), (x, y - 1), (x + 4, y + 1), (x + 11, y - 3 - flap)]
            pygame.draw.lines(surface, OUTLINE, False, wing, 5)
            pygame.draw.lines(surface, (250, 250, 250), False, wing, 3)

    def _render_flood(self, rect: pygame.Rect) -> tuple[pygame.Surface, dict]:
        """Level 5: a flooded seaside town at sunset; rooftops and treetops poke out of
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

        def ok(x, y, r):
            return clearance(x, y) > r + 8

        # Lighthouse on a rocky islet in the clearest corner
        lighthouse = None
        best = None
        for cx, cy in ((70, 130), (w - 70, 130), (70, h - 50), (w - 70, h - 50), (w / 2, 130), (w / 2, h - 50)):
            c = self._clear_box(clearance, cx, cy - 40, 90, 130)
            if best is None or c > best[0]:
                best = (c, cx, cy)
        if best and best[0] > 0:
            _, lx, ly = best
            for dx, dy, r in ((-22, 6, 22), (18, 8, 20), (0, -2, 26)):
                pygame.draw.circle(surf, OUTLINE, (lx + dx, ly + dy), r + 2)
                pygame.draw.circle(surf, (112, 106, 120), (lx + dx, ly + dy), r)
                pygame.draw.circle(surf, (146, 140, 152), (lx + dx - r * 0.3, ly + dy - r * 0.3), r * 0.35)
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

        def ok_house(x, y, r):
            return ok(x, y, r) and clearance(x, y - r * 0.9) > r + 4 and (
                lighthouse is None or math.hypot(x - lighthouse[0], y - lighthouse[1] - 50) > r + 70)

        # Half-sunk houses (roof, chimney, a window above the waterline), back to front
        houses = self._scatter(rng, w, h, max(6, w * h // 70000), (20, 30), ok_house, y_min=60)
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

        # Treetops poking out of the water (not on top of the houses)
        def ok_tree(x, y, r):
            return ok_house(x, y, r) and all(math.hypot(x - hx, y - (hy - hr * 0.5)) > r + hr * 1.3
                                             for hx, hy, hr in houses)

        for x, y, r in self._scatter(rng, w, h, max(6, w * h // 60000), (12, 20), ok_tree, y_min=40):
            pygame.draw.ellipse(surf, (64, 70, 128), (x - r * 1.3, y + r * 0.3, r * 2.6, r * 0.9))
            for dx, dy, br in ((0, -r * 0.3, r), (-r * 0.6, r * 0.1, r * 0.7), (r * 0.6, r * 0.1, r * 0.7)):
                pygame.draw.circle(surf, OUTLINE, (x + dx, y + dy), br + 2)
            shade = rng.choice([(64, 132, 84), (52, 118, 92), (80, 140, 76)])
            for dx, dy, br in ((0, -r * 0.3, r), (-r * 0.6, r * 0.1, r * 0.7), (r * 0.6, r * 0.1, r * 0.7)):
                pygame.draw.circle(surf, shade, (x + dx, y + dy), br)
            pygame.draw.circle(surf, lerp_colour(shade, (250, 210, 160), 0.4), (x - r * 0.3, y - r * 0.6), r * 0.35)
            rings.append((x, y + r * 0.6, r * 1.4))

        # Floating junk that bobs and drifts (drawn each frame)
        taken = [(x, y, r) for x, y, r in houses]
        if lighthouse is not None:
            taken.append((lighthouse[0], lighthouse[1] + 74, 50))  # the rocky islet
        debris = []
        for x, y, r in self._scatter(rng, w, h, max(8, w * h // 50000), (10, 14),
                                     lambda x, y, r: ok(x, y, r + 10) and all(math.hypot(x - a, y - b) > r + c + 14
                                                                            for a, b, c in taken)):
            debris.append((x, y, rng.choice(["duck", "plank", "barrel", "ball"]), rng.uniform(0, 6.28),
                           rng.choice([(252, 214, 64), (236, 92, 104), (76, 170, 236)])))
        return surf, {"debris": debris, "lighthouse": lighthouse, "rings": rings}

    def _animate_flood(self, surface: pygame.Surface, rect: pygame.Rect, extra: dict) -> None:
        t = self.elapsed
        ox, oy = rect.topleft
        # Lighthouse beam sweeping round (soft, under everything else)
        if extra["lighthouse"] is not None:
            lx, ly = ox + extra["lighthouse"][0], oy + extra["lighthouse"][1]
            layer = pygame.Surface(rect.size, pygame.SRCALPHA)
            reach = math.hypot(rect.w, rect.h)
            a = t * 0.6
            for spread, alpha in ((0.17, 34), (0.08, 44)):
                pts = [(lx - ox, ly - oy),
                       (lx - ox + math.cos(a - spread) * reach, ly - oy + math.sin(a - spread) * reach),
                       (lx - ox + math.cos(a + spread) * reach, ly - oy + math.sin(a + spread) * reach)]
                pygame.draw.polygon(layer, (255, 240, 190, alpha), pts)
            pygame.draw.circle(layer, (255, 236, 160, 70), (lx - ox, ly - oy), 22)
            surface.blit(layer, rect.topleft)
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

    def _draw_park_backdrop(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        """A city park: striped lawn, gravel path, pond, trees. Static parts are cached
        per level and viewport size; decorations keep clear of people and links."""
        key = (rect.size, id(self.level))
        if self._park_cache is None or self._park_cache[0] != key:
            self._park_cache = (key, *self._render_park(rect))
        _, park, pond = self._park_cache
        surface.blit(park, rect.topleft)

        # Animated ripples on the pond
        if pond is not None:
            px, py, pw, ph = pond
            for i in range(2):
                t = (self.elapsed * 0.35 + i * 0.5) % 1.0
                rw, rh = pw * (0.2 + 0.6 * t), ph * (0.2 + 0.6 * t)
                ripple = pygame.Rect(0, 0, rw, rh)
                ripple.center = (rect.x + px, rect.y + py)
                col = lerp_colour((200, 232, 250), (110, 178, 218), t)
                pygame.draw.ellipse(surface, col, ripple, 2)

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

        # Where the people and links are (local coords), so decorations avoid them
        vp = rect.inflate(4, 4)
        nodes = [(x - rect.x, y - rect.y)
                 for x, y in (self.node_pos(n, vp) for n in self.level.graph.nodes.values())]
        segs = []
        for e in self.level.graph.edges:
            ax, ay = self.node_pos(e.node_a, vp)
            bx, by = self.node_pos(e.node_b, vp)
            segs.append((ax - rect.x, ay - rect.y, bx - rect.x, by - rect.y))

        def clearance(x: float, y: float) -> float:
            d = min((math.hypot(x - nx, y - ny) - 40 for nx, ny in nodes), default=1e9)
            for s in segs:
                d = min(d, dist_point_to_segment(x, y, *s))
            return d

        # Winding gravel path across the lawn
        path_y = h * 0.78
        pts = [(x, path_y + math.sin(x * 0.006 + 1.0) * h * 0.08 + math.sin(x * 0.017) * 10)
               for x in range(-20, w + 30, 12)]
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
        if best and best[0] > 10:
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

        def free(x: float, y: float, r: float) -> bool:
            if clearance(x, y) < r:
                return False
            if pond and ((x - pond[0]) / (pond[2] / 2 + r)) ** 2 + ((y - pond[1]) / (pond[3] / 2 + r)) ** 2 < 1:
                return False
            return min(abs(y - py) for px, py in pts if abs(px - x) < 12) > 26 + r * 0.5

        # Flower beds and bushes
        for _ in range(w * h // 9000):
            x, y = rng.uniform(0, w), rng.uniform(0, h)
            if not free(x, y, 10):
                continue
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
        trees = []
        for _ in range(500):
            if len(trees) >= max(8, w * h // 45000):
                break
            x, y = rng.uniform(10, w - 10), rng.uniform(10, h - 10)
            r = rng.uniform(22, 34)
            if free(x, y, r + 8) and all(math.hypot(x - tx, y - ty) > r + tr for tx, ty, tr in trees):
                trees.append((x, y, r))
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
        preview = self._splice(path, i, node) if node is not None else None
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
                tip = "Click someone to reboot them"
            elif node is self.level.source or self._is_hq(node):
                tip = f"{node.name} never crashes"
            else:
                tip = f"Reboot {node.name}"
        elif self.hover_cat is not None:
            n = self.hover_cat.cat_ticks
            tip = f"Cat! Snatches a pigeon a tick for {n} more tick{'s' if n != 1 else ''}"
        elif self.hover_lane is not None:
            n = self.plans.index(self.hover_lane[0]) + 1
            tip = (f"Drag Route {n}'s ACK route onto someone to send its ACKs that way"
                   if self.hover_lane[1] == "back" else f"Drag Route {n} onto someone to send it that way")
        else:
            return
        txt = self.font_small.render(tip, True, OUTLINE)
        box = txt.get_rect(topleft=(mx + 16, my + 18)).inflate(14, 8)
        box.clamp_ip(vp.inflate(-8, -8))
        pygame.draw.rect(surface, PANEL_SHADOW, box.move(0, 2), border_radius=7)
        pygame.draw.rect(surface, (255, 252, 236), box, border_radius=7)
        pygame.draw.rect(surface, OUTLINE, box, width=2, border_radius=7)
        surface.blit(txt, txt.get_rect(center=box.center))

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

    def _draw_edge_label(self, surface, viewport, edge: Edge, in_route: bool) -> None:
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
        text = self.font_badge.render(f"{len(edge.current_packets)}/{edge.capacity}", True, text_color)
        pill = text.get_rect(center=(int((ux + vx) / 2), int((uy + vy) / 2)))
        pill_bg = pill.inflate(12, 6)
        pygame.draw.rect(surface, OUTLINE, pill_bg.move(0, 2), border_radius=8)
        pygame.draw.rect(surface, (24, 38, 60), pill_bg, border_radius=8)
        pygame.draw.rect(surface, color, pill_bg, width=2, border_radius=8)
        surface.blit(text, pill)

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

    def _draw_node(self, surface, viewport, node: Node, is_valid_next: bool) -> None:
        cx, cy = self.node_pos(node, viewport)
        pos = (int(cx), int(cy))
        in_route = node in self.draft_out() or node in self.ack_draw_route
        is_hovered = node is self.hovered_node
        is_selected = node is self.selected_node
        is_down_debug = self.debug and node.is_down
        shown_count, _ = self._apparent_load(node)
        busy = bool(node.processing) or (node.is_down and shown_count > 0)

        if is_down_debug:
            ring_color, role, sprite_state = ACCENT_RED, "relay", "down"
        elif node is self.level.source:
            ring_color, role = ACCENT_GREEN, "source"
            sprite_state = "working" if busy else "normal"
        elif self._is_hq(node):
            ring_color, role = ACCENT_AMBER, "destination"
            sprite_state = "working" if busy else "normal"
        else:
            ring_color, role = (ACCENT_CYAN if in_route else ACCENT_BLUE), "relay"
            sprite_state = "working" if busy else "normal"

        pad_rx, pad_ry = 34, 14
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
        turf_rect = pygame.Rect(0, 0, (pad_rx - 6) * 2, (pad_ry - 4) * 2)
        turf_rect.center = (pos[0], pos[1] + 1)
        pygame.draw.ellipse(surface, GRASS_DOWN if is_down_debug else GRASS_COL, turf_rect)
        pygame.draw.ellipse(surface, ring_color, sand_rect, width=3)

        foot_shadow = pygame.Rect(0, 0, 36, 10)
        foot_shadow.center = (pos[0], pos[1] + 1)
        pygame.draw.ellipse(surface, (48, 114, 62) if not is_down_debug else (128, 54, 60), foot_shadow)

        bob = int(math.sin(self.elapsed * 9.0) * 2) if busy and not is_down_debug else 0
        person_sprite = self.sprites.get_person(node.name, role=role, state=sprite_state)
        surface.blit(person_sprite, person_sprite.get_rect(midbottom=(pos[0], pos[1] + 4 + bob)))

        if node is self.level.source or self._is_hq(node):
            tag = "SRC" if node is self.level.source else "HQ"
            tag_surf = self.font_badge.render(tag, True, OUTLINE)
            tag_rect = tag_surf.get_rect(center=(pos[0] - 34, pos[1] - 6))
            pill = tag_rect.inflate(8, 4)
            pygame.draw.rect(surface, ring_color, pill, border_radius=6)
            pygame.draw.rect(surface, OUTLINE, pill, width=2, border_radius=6)
            surface.blit(tag_surf, tag_rect)

        if shown_count:
            q_txt = self.font_badge.render(str(shown_count), True, OUTLINE)
            q_pos = (pos[0] + 30, pos[1] - 12)
            pygame.draw.circle(surface, ACCENT_AMBER, q_pos, 10)
            pygame.draw.circle(surface, OUTLINE, q_pos, 10, width=2)
            surface.blit(q_txt, q_txt.get_rect(center=q_pos))

        if node in self.sim.halted:  # stop sign above their head until the step happens
            sx, sy = pos[0] - 30, pos[1] - 58
            octo = [(sx + 13 * math.cos(math.pi / 8 + k * math.pi / 4),
                     sy + 13 * math.sin(math.pi / 8 + k * math.pi / 4)) for k in range(8)]
            pygame.draw.polygon(surface, (214, 48, 58), octo)
            pygame.draw.polygon(surface, OUTLINE, octo, 2)
            st = self.font_badge.render("HALT", True, (255, 255, 255))
            surface.blit(st, st.get_rect(center=(sx, sy)))
            steps = self.sim.halted[node]
            if steps > 1:  # stacked halts: how many steps they'll hold for
                n_txt = self.font_badge.render(f"x{steps}", True, OUTLINE)
                n_pos = (int(sx + 13), int(sy + 11))
                pygame.draw.circle(surface, (255, 255, 255), n_pos, 8)
                pygame.draw.circle(surface, OUTLINE, n_pos, 8, 2)
                surface.blit(n_txt, n_txt.get_rect(center=n_pos))

        if node.reboot_pending:
            rb_surf = self.font_badge.render("⟳ REBOOT COMING", True, OUTLINE)
            rb_rect = rb_surf.get_rect(center=(pos[0], pos[1] + 46))
            rb_pill = rb_rect.inflate(10, 4)
            pygame.draw.rect(surface, ACCENT_AMBER, rb_pill, border_radius=6)
            pygame.draw.rect(surface, OUTLINE, rb_pill, width=2, border_radius=6)
            surface.blit(rb_surf, rb_rect)

        name_surf = self.font_body.render(node.name, True, TEXT_PRIMARY)
        name_rect = name_surf.get_rect(center=(pos[0], pos[1] + 27))
        pill = name_rect.inflate(12, 4)
        pygame.draw.rect(surface, OUTLINE, pill.move(0, 2), border_radius=7)
        pygame.draw.rect(surface, PANEL_BG, pill, border_radius=7)
        pygame.draw.rect(surface, ring_color if in_route else OUTLINE, pill, width=2, border_radius=7)
        surface.blit(name_surf, name_rect)

    def _apparent_load(self, node: Node) -> tuple[int, float]:
        """(pigeons the person appears to hold, batch progress 0..1) as the player sees it.
        A crashed person keeps 'holding' what they had plus everything that flew into
        them since, progress frozen, so they look like they're buffering."""
        if node.is_down:
            return node.stuck_count, node.stuck_frac
        frac = node.progress / len(node.processing) if node.processing else 0.0
        return len(node.current_packets), min(1.0, frac)

    def _draw_thought_bubble(self, surface, viewport, node: Node) -> None:
        if self.debug and node.is_down:
            return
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

    def _draw_packet_pigeon(self, surface, viewport, edge: Edge, packet: Packet, dest: Node, index: int) -> None:
        start = edge.other(dest)
        sx, sy = self.node_pos(start, viewport)
        dx, dy = self.node_pos(dest, viewport)
        flight = min(1.0, self.since_step / PIGEON_FLIGHT_SECONDS)
        t = max(0.12, flight * 0.82 - index * 0.09)
        px = sx + (dx - sx) * t
        py = sy + (dy - sy) * t + math.sin(self.elapsed * 9.0 + packet.number) * 3.0
        pygame.draw.ellipse(surface, (18, 48, 76), (int(px) - 11, int(py) + 18, 22, 7))
        is_ack = self.sim.is_ack(packet)
        is_reboot = self.sim.is_reboot(packet)
        facing_right = dx >= sx
        sprite = self._bird_sprite(is_ack, int((self.elapsed * 11.0 + packet.number) % 3), facing_right,
                                   reboot=is_reboot)
        angle = -math.degrees(math.atan2(dy - sy, abs(dx - sx) + 1e-6)) * 0.35
        angle = max(-22.0, min(22.0, angle if facing_right else -angle))
        rotated = pygame.transform.rotozoom(sprite, angle, 1.0)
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

    def _pigeon_tag(self, number: int, is_ack: bool, plan_col, reboot: bool = False) -> pygame.Surface:
        """Number tag flown above each pigeon: '#7' (white, edged in its route's colour)
        for data, 'ACK #7' (solid green) for acks, 'REBOOT' (amber) for reboot pigeons. Cached."""
        key = (number, is_ack, plan_col, reboot)
        tag = self._tag_cache.get(key)
        if tag is None:
            text = "REBOOT" if reboot else (f"ACK #{number}" if is_ack else f"#{number}")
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
        pts = []
        for k in range(8):
            u = k / 7
            pts.append((x + (14 + 12 * u) * s,
                        y + (20 - 30 * u) * s + math.sin(tail_phase + u * 3) * 7 * u * s))
        pygame.draw.lines(surface, OUTLINE, False, pts, max(2, int(9 * s)))
        pygame.draw.lines(surface, CAT_FUR, False, pts, max(1, int(5 * s)))
        body = pygame.Rect(0, 0, int(38 * s / squash), int(26 * s * squash))
        body.midbottom = (int(x), int(y + 26 * s))
        pygame.draw.ellipse(surface, CAT_FUR, body)
        pygame.draw.ellipse(surface, OUTLINE, body, 2)
        for dx in (-8, 8):
            paw = pygame.Rect(0, 0, max(2, int(11 * s)), max(2, int(7 * s)))
            paw.center = (int(x + dx * s), int(y + 25 * s))
            pygame.draw.ellipse(surface, CAT_FUR_LIGHT, paw)
            pygame.draw.ellipse(surface, OUTLINE, paw, 1)
        head = self.sprites.get_cat(46)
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
                    surface.blit(pig, pig.get_rect(center=(int(qx), int(qy) - 2)))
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
        for p in self.particles:
            age = self.elapsed - p["start"]
            ox, oy = self._anchor_pos(p["anchor"], vp)
            x = ox + p["vx"] * age
            y = oy + 30 + p["vy"] * age + 0.5 * p["grav"] * age * age
            fade = 1.0 - age / p["life"]
            if p["sparkle"]:
                r = max(1, int(p["size"] * fade))
                pygame.draw.line(surface, p["colour"], (x - r * 2, y), (x + r * 2, y), 2)
                pygame.draw.line(surface, p["colour"], (x, y - r * 2), (x, y + r * 2), 2)
                pygame.draw.circle(surface, (255, 255, 255), (int(x), int(y)), max(1, r // 2))
            else:
                r = max(2, int(p["size"] * (0.6 + age)))
                puff = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
                pygame.draw.circle(puff, (*p["colour"], int(170 * fade)), (r, r), r)
                surface.blit(puff, (x - r, y - r))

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
        if self.over or self.tutorial is not None:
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

    def _draw_level_intro(self, surface: pygame.Surface, viewport: pygame.Rect) -> None:
        age = self.elapsed - self.level_started
        if age > INTRO_SECONDS or self.show_help:
            return
        slide = ease_out_back(age / 0.5)
        alpha = 255 if age < INTRO_SECONDS - 0.6 else int(255 * (INTRO_SECONDS - age) / 0.6)
        title = self.font_big.render(self.level.name, True, OUTLINE)
        tag = self.font_heading.render(self.level.tagline, True, OUTLINE)
        w = max(title.get_width(), tag.get_width()) + 60
        card = pygame.Surface((w, 96), pygame.SRCALPHA)
        pygame.draw.rect(card, OUTLINE, (0, 4, w, 90), border_radius=16)
        pygame.draw.rect(card, ACCENT_AMBER, (0, 0, w, 90), border_radius=16)
        pygame.draw.rect(card, OUTLINE, (0, 0, w, 90), width=3, border_radius=16)
        card.blit(title, title.get_rect(centerx=w // 2, top=10))
        card.blit(tag, tag.get_rect(centerx=w // 2, top=60))
        card.set_alpha(alpha)
        surface.blit(card, card.get_rect(centerx=viewport.centerx, top=int(viewport.y - 100 + 130 * slide)))

    # ---- side panel

    def _draw_inspector(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        draw_cartoon_panel(surface, rect, bg=PANEL_BG, radius=14, shadow_offset=4)
        x, y, w = rect.x + 16, rect.y + 14, rect.w - 32
        mouse = pygame.mouse.get_pos()

        surface.blit(self.font_badge.render(self.level.name.upper(), True, ACCENT_AMBER), (x, y))
        y += 18
        surface.blit(self.font_heading.render("ROUTES", True, TEXT_PRIMARY), (x, y))
        hint = self.font_small.render("+/- = pigeons per send", True, TEXT_DIM)
        surface.blit(hint, hint.get_rect(right=rect.right - 16, top=y + 2))
        y += 22
        planned = sum(p.count for p in self.plans)
        surface.blit(self.font_small.render(
            f"{planned} pigeons per send  ·  {len(self.sim.unsent)} still need an ack", True, TEXT_DIM), (x, y))
        y += 18

        rows = self.plan_rows(rect)
        for i, (plan, r) in enumerate(rows):
            row = r["row"]
            focused = plan is self.selected_plan or (self.hover_lane and self.hover_lane[:2] == (plan, "out"))
            pygame.draw.rect(surface, (34, 52, 80) if focused else PANEL_INNER, row, border_radius=8)
            editing = plan is self.editing_plan
            pygame.draw.rect(surface, BACK_COLOUR if editing else plan.colour, row,
                             width=3 if focused else 2, border_radius=8)
            pygame.draw.rect(surface, plan.colour, (row.x, row.y, 6, row.h), border_radius=3)
            title = self.font_heading.render(f"Route {i + 1}", True, plan.colour)
            surface.blit(title, (row.x + 12, row.y + 4))
            if self._plan_cat_edges(plan):
                warn = r["warn"]
                pulse = 0.5 + 0.5 * math.sin(self.elapsed * 6)
                pygame.draw.rect(surface, lerp_colour(ACCENT_RED, (255, 160, 150), pulse), warn, border_radius=6)
                pygame.draw.rect(surface, OUTLINE, warn, width=2, border_radius=6)
                t = self.font_badge.render("⚠ CAT", True, OUTLINE)
                surface.blit(t, t.get_rect(center=warn.center))
            else:
                surface.blit(self.font_small.render(f"{plan.sent} sent", True, TEXT_DIM),
                             (row.x + 18 + title.get_width(), row.y + 7))
            old_clip = surface.get_clip()
            surface.set_clip(pygame.Rect(row.x + 10, row.y, row.w - 16, row.h))
            surface.blit(self.font_small.render("→ " + plan.label, True, TEXT_MUTED), (row.x + 12, row.y + 25))
            back = r["back"]
            hover = back.collidepoint(mouse)
            if plan.ack_route:
                back_txt = "← ACKs fly their own route (below)"
                col = BACK_COLOUR if editing else TEXT_DIM
            else:
                back_txt = "← " + plan.back_label + ("   (click to give ACKs their own route)" if hover else "")
                col = BACK_COLOUR if (hover or editing) else TEXT_DIM
            surface.blit(self.font_small.render(back_txt, True, col), (row.x + 12, row.y + 41))
            surface.set_clip(old_clip)
            if "ack_row" in r:
                self._draw_ack_row(surface, plan, i, r, mouse)
            for key, text in (("split", "Split"), ("minus", "-"), ("plus", "+"), ("remove", "x")):
                b = r[key]
                accent = ACCENT_RED if key == "remove" else plan.colour
                pygame.draw.rect(surface, (42, 60, 88) if b.collidepoint(mouse) else (26, 40, 62), b, border_radius=5)
                pygame.draw.rect(surface, accent, b, width=2, border_radius=5)
                t = (self.font_badge if key == "split" else self.font_heading).render(text, True, TEXT_PRIMARY)
                surface.blit(t, t.get_rect(center=b.center))
            count = self.font_heading.render(str(plan.count), True, TEXT_PRIMARY)
            surface.blit(count, count.get_rect(center=r["count"].center))

        if rows:
            y = rows[-1][1]["bottom"].bottom + 6
        else:
            y = self._draw_wrapped_text(surface, "No routes yet. Click HQ on the map for the quickest route, or click people to go via them.",
                                        self.font_small, TEXT_MUTED, x, y + 2, w) + 4
        if len(self.plans) > MAX_PLAN_ROWS:
            surface.blit(self.font_small.render(f"+{len(self.plans) - MAX_PLAN_ROWS} more (remove some to edit)",
                                                True, TEXT_DIM), (x, y))
            y += 18

        y = self._draw_draft_card(surface, x, y + 4, w, mouse)

        pygame.draw.line(surface, PANEL_BORDER, (x, y), (rect.right - 16, y), 2)
        y += 12
        y = self._draw_packet_grid(surface, rect, x, y, w)
        pygame.draw.line(surface, PANEL_BORDER, (x, y), (rect.right - 16, y), 2)
        y += 12
        y = self._draw_selection_info(surface, x, y, w, mouse)

        footer_y = rect.bottom - 66
        if footer_y > y + 8:
            pygame.draw.line(surface, PANEL_BORDER, (x, footer_y - 8), (rect.right - 16, footer_y - 8), 2)
            for i, line in enumerate((
                "Click people: draw  ·  Drag a route: reroute",
                "Split: copy a route  ·  R + click: reboot",
                "Space send  ·  Enter step  ·  H + click: halt  ·  ? help",
            )):
                surface.blit(self.font_small.render(line, True, TEXT_DIM), (x, footer_y + i * 18))

    def _draw_ack_row(self, surface, plan: RoutePlan, i: int, r: dict, mouse) -> None:
        """A route's own ACK route, shown as a route row of its own under its sender."""
        row, colour = r["ack_row"], plan.colour
        focused = (self.hover_lane and self.hover_lane[:2] == (plan, "back")) or plan is self.selected_plan
        pygame.draw.rect(surface, (34, 52, 80) if focused else PANEL_INNER, row, border_radius=8)
        pygame.draw.rect(surface, colour, row, width=3 if focused else 2, border_radius=8)
        pygame.draw.rect(surface, colour, (row.x, row.y, 6, row.h), border_radius=3)
        # little elbow joining it to its sender's row
        pygame.draw.lines(surface, colour, False, [(row.x - 8, row.y - 6), (row.x - 8, row.centery), (row.x, row.centery)], 2)
        title = self.font_heading.render(f"Route {i + 1} ACKs", True, colour)
        surface.blit(title, (row.x + 12, row.y + 4))
        old_clip = surface.get_clip()
        surface.set_clip(pygame.Rect(row.x + 10, row.y, row.w - 16, row.h))
        surface.blit(self.font_small.render("← " + plan.back_label, True, TEXT_MUTED), (row.x + 12, row.y + 24))
        surface.set_clip(old_clip)
        for key, text, accent in (("ack_redraw", "Redraw", colour), ("ack_remove", "x", ACCENT_RED)):
            b = r[key]
            pygame.draw.rect(surface, (42, 60, 88) if b.collidepoint(mouse) else (26, 40, 62), b, border_radius=5)
            pygame.draw.rect(surface, accent, b, width=2, border_radius=5)
            t = (self.font_badge if key == "ack_redraw" else self.font_heading).render(text, True, TEXT_PRIMARY)
            surface.blit(t, t.get_rect(center=b.center))

    def _draw_draft_card(self, surface, x: int, y: int, w: int, mouse) -> int:
        """The route being drawn, with Same way back / Cancel while on the way home."""
        self._same_way_btn_rect = None
        self._cancel_btn_rect = None
        if self.editing_plan is not None:
            heading = f"NEW WAY BACK FOR ROUTE {self.plans.index(self.editing_plan) + 1}"
        elif self.drawing_back:
            heading = f"ROUTE {len(self.plans) + 1}: THE WAY BACK"
        elif len(self.route) > 1:
            heading = f"ROUTE {len(self.plans) + 1}: OUT TO " + (
                self.level.dest.name.upper() if len(self.level.dests) == 1 else "AN HQ")
        else:
            heading = "NEW ROUTE"
        surface.blit(self.font_heading.render(heading, True, TEXT_PRIMARY), (x, y))
        y += 20
        out = self.draft_out()
        if len(out) > 1:
            out_txt = "→ " + " › ".join(n.name for n in out) + ("" if self._is_hq(out[-1]) else " › ...")
            y = self._draw_wrapped_text(surface, out_txt, self.font_body,
                                        TEXT_MUTED if self.drawing_back else ACCENT_CYAN, x, y, w)
        if self.drawing_back:
            back_txt = "← " + " › ".join(n.name for n in self.ack_draw_route) + " › ..."
            y = self._draw_wrapped_text(surface, back_txt, self.font_body, BACK_COLOUR, x, y, w)
            y += 4
            same = Button(pygame.Rect(x, y, w - 92, 30), "↩ Same way back", True, BACK_COLOUR)
            cancel = Button(pygame.Rect(x + w - 84, y, 84, 30), "Cancel", True, ACCENT_RED)
            for b in (same, cancel):
                b.draw(surface, self.font_body, b.rect.collidepoint(mouse))
            self._same_way_btn_rect, self._cancel_btn_rect = same.rect, cancel.rect
            y += 38
            hint = (f"Or click people to bring the acks home a different way; "
                    f"click {self.level.source.name} to finish.")
        elif len(self.route) > 1:
            hint = f"Click more stops, or {self._hq_names()} to head back. Backspace undoes."
        else:
            hint = (f"Click anyone: the route finds its own way there. Click {self._hq_names()} "
                    "to finish the trip out, then choose the way back.")
        y = self._draw_wrapped_text(surface, hint, self.font_small, TEXT_DIM, x, y, w)
        return y + 8

    def _draw_packet_grid(self, surface, rect: pygame.Rect, x: int, y: int, w: int) -> int:
        picked = len(self.selected_packets)
        head = "PIGEONS" + (f"  ·  {picked} picked" if picked else "")
        surface.blit(self.font_heading.render(head, True, TEXT_PRIMARY), (x, y))
        y += 20
        s = self.sim
        in_air = sum(1 for p in s.packets.values() if p.times_sent and not p.acked)
        surface.blit(self.font_small.render(
            f"Home: {len(s.acked)}/{s.num_packets}  ·  delivered {len(s.delivered)}  ·  waiting {in_air}",
            True, ACCENT_GREEN), (x, y))
        y += 18
        lx = x
        for label, col in (("new", CHIP_UNSENT), ("sent", CHIP_INFLIGHT), ("at HQ", CHIP_DELIVERED), ("home", CHIP_ACKED)):
            pygame.draw.circle(surface, col, (lx + 5, y + 7), 5)
            pygame.draw.circle(surface, OUTLINE, (lx + 5, y + 7), 5, 1)
            t = self.font_small.render(label, True, TEXT_DIM)
            surface.blit(t, (lx + 13, y))
            lx += 22 + t.get_width()
        y += 20

        self._packet_grid_y = y
        chips = self._packet_chip_rects(rect)
        for num, chip in chips:
            st = s.packets[num]
            col = (CHIP_ACKED if st.acked else CHIP_DELIVERED if st.delivered
                   else CHIP_INFLIGHT if st.times_sent else CHIP_UNSENT)
            flash = self.elapsed - self.ack_flash.get(num, -99.0)
            if flash < 0.6:
                k = 1.0 - flash / 0.6
                chip = chip.inflate(int(10 * k), int(10 * k))
                pygame.draw.rect(surface, (255, 255, 255), chip.inflate(4, 4), border_radius=8)
            pygame.draw.rect(surface, col, chip, border_radius=6)
            overdue = st.times_sent and not st.acked and s.tick - st.last_sent >= s.ack_timeout
            if num in self.selected_packets:
                pygame.draw.rect(surface, CHIP_SELECTED, chip.inflate(4, 4), width=3, border_radius=7)
            elif overdue:
                pygame.draw.rect(surface, CHIP_TIMEDOUT, chip.inflate(2, 2), width=2, border_radius=7)
            else:
                pygame.draw.rect(surface, OUTLINE, chip, width=2, border_radius=6)
            t = self.font_badge.render(str(num), True, OUTLINE)
            surface.blit(t, t.get_rect(center=chip.center))
        if chips:
            y = chips[-1][1].bottom + 6
        hint = ("Send now sends only your picked pigeons." if picked
                else "Lost one? Click its chip, then Send to resend it. Red ring = overdue.")
        return self._draw_wrapped_text(surface, hint, self.font_small, TEXT_DIM, x, y, w) + 6

    def _draw_selection_info(self, surface, x: int, y: int, w: int, mouse) -> int:
        node = self.hovered_node or self.selected_node
        edge = None if node else (self.hovered_edge or self.selected_edge)
        if node is not None:
            role = "You (source)" if node is self.level.source else (
                "Headquarters" if self._is_hq(node) else "Relay")
            surface.blit(self.font_heading.render(f"{node.name.upper()}  ·  {role}", True, TEXT_PRIMARY), (x, y))
            y += 20
            count, _ = self._apparent_load(node)
            lines = [f"Handles {node.process_rate:g} pigeon{'s' if node.process_rate != 1 else ''} per tick",
                     f"Holding {count} pigeon{'s' if count != 1 else ''}" + ("  (buffering...)" if count else "")]
            if self.debug:
                lines.append(f"Debug: {'CRASHED' if node.is_down else 'online'}")
            for line in lines:
                surface.blit(self.font_small.render(line, True, TEXT_MUTED), (x, y))
                y += 17
            if node is not self.level.source and not self._is_hq(node) and not self.over:
                y += 4
                y = self._draw_wrapped_text(
                    surface, "Stuck buffering? Might be crashed. Reboot (R), then click them: a reboot pigeon "
                             "flies to them, skipping every queue, and always works.",
                    self.font_small, TEXT_DIM, x, y, w)
        elif edge is not None:
            surface.blit(self.font_heading.render(f"LINE  {edge.node_a.name} ↔ {edge.node_b.name}", True,
                                                  TEXT_PRIMARY), (x, y))
            y += 20
            lines = [f"Carries {edge.capacity} pigeon{'s' if edge.capacity != 1 else ''} per tick (both ways)",
                     f"Cat chance: {edge.fail_chance * 100:.0f}% per tick"]
            for line in lines:
                surface.blit(self.font_small.render(line, True, TEXT_MUTED), (x, y))
                y += 17
            if edge.has_cat:
                y = self._draw_wrapped_text(
                    surface, f"A cat is hunting here for {edge.cat_ticks} more tick{'s' if edge.cat_ticks != 1 else ''}. "
                             "It snatches a pigeon every tick!", self.font_small, EDGE_CAT_GLOW, x, y, w)
        return y

    # ---- overlays

    def _draw_game_over(self, surface, size, btns, mouse_pos) -> None:
        w, h = size
        shade = pygame.Surface(size, pygame.SRCALPHA)
        shade.fill((10, 16, 26, 170))
        surface.blit(shade, (0, 0))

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

        last = self.level_index + 1 >= len(self.levels)
        card = pygame.Rect(w // 2 - 260, h // 2 - 190, 520, 360)
        draw_cartoon_panel(surface, card, bg=PANEL_BG, radius=18, shadow_offset=6)
        pygame.draw.rect(surface, ACCENT_AMBER, card.inflate(-8, -8), width=3, border_radius=15)
        heading = "The coast is connected!" if last else "Network Restored!"
        t = self.font_big.render(heading, True, TEXT_PRIMARY)
        surface.blit(t, t.get_rect(center=(w // 2, card.y + 46)))

        for i in range(3):
            appear = self.won_at + 0.3 + i * 0.28
            k = ease_out_back((self.elapsed - appear) / 0.35)
            if k <= 0:
                continue
            filled = i < self.stars
            r = 34 * k * (1.15 if i == 1 else 1.0)
            draw_star(surface, (w // 2 + (i - 1) * 92, card.y + 120 - (10 if i == 1 else 0)), r,
                      ACCENT_AMBER if filled else (60, 76, 104))

        par = self.level.par_ticks
        lines = [
            (self.font_title, f"Finished in {self.sim.tick} ticks  (par {par})", ACCENT_AMBER, card.y + 190),
            (self.font_body, f"All {self.sim.num_packets} pigeons home  ·  "
                             f"{sum(s.times_sent for s in self.sim.packets.values())} sends  ·  "
                             f"{self.sim.lost} pigeons lost on the way", TEXT_MUTED, card.y + 226),
            (self.font_small, ["Beat par for 3 stars!", "So close. Under par gets 3 stars.", "Flawless."][
                0 if self.stars == 1 else 1 if self.stars == 2 else 2], TEXT_DIM, card.y + 252),
        ]
        for font, text, col, cy in lines:
            s = font.render(text, True, col)
            surface.blit(s, s.get_rect(center=(w // 2, cy)))
        for key in ("replay", "next"):
            btns[key].draw(surface, self.font_heading, btns[key].rect.collidepoint(mouse_pos))

        for c in self.confetti:
            cx, cy = c["x"], c["y"]
            ca, sa = math.cos(c["rot"]), math.sin(c["rot"])
            hw, hh = c["w"] / 2, c["h"] / 2
            pts = [(cx + ca * dx - sa * dy, cy + sa * dx + ca * dy) for dx, dy in
                   ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))]
            pygame.draw.polygon(surface, c["colour"], pts)

    def _draw_help(self, surface: pygame.Surface, size: tuple[int, int]) -> None:
        w, h = size
        shade = pygame.Surface(size, pygame.SRCALPHA)
        shade.fill((10, 16, 26, 190))
        surface.blit(shade, (0, 0))
        card = pygame.Rect(w // 2 - 400, h // 2 - 322, 800, 644)
        draw_cartoon_panel(surface, card, bg=PANEL_BG, radius=18, shadow_offset=6)
        pygame.draw.rect(surface, ACCENT_CYAN, card.inflate(-8, -8), width=3, border_radius=15)
        t = self.font_huge.render("Pigeon Airwave Network", True, TEXT_PRIMARY)
        surface.blit(t, t.get_rect(centerx=w // 2, top=card.y + 22))
        sub = self.font_heading.render(
            "A tsunami wrecked the internet. Keep the messages flying by pigeon.", True, ACCENT_CYAN)
        surface.blit(sub, sub.get_rect(centerx=w // 2, top=card.y + 84))

        steps = [
            (ACCENT_CYAN, "Draw routes",
             "Click HQ for the quickest route, or click people first to go via them. Click HQ twice "
             "to bring acks back the same way."),
            (ACCENT_GREEN, "Send & step",
             "Set pigeons per route with +/-, press Space to send, Enter (or Step) to move time on a tick."),
            (ACCENT_AMBER, "Every pigeon needs an ACK",
             "A pigeon only counts once its ack makes it home. Lost one? Click its chip and send it again."),
            (EDGE_CAT_GLOW, "Dodge the cats",
             "Cats sit on lines and snatch a pigeon a tick. Drag a route's line onto someone to bend "
             "it round them, or Split a route to spread your pigeons."),
            (ACCENT_AMBER, "Halt instead of detouring",
             "A cat leaving soon? Press H, then click the person before it: they hold their pigeons "
             "for one step instead of sending them into the cat."),
            (ACCENT_RED, "People crash... silently",
             "Crashed people look stuck buffering. Press R, then click someone: a reboot pigeon flies to them, skips queues and always works. They keep their pigeons."),
            (ACCENT_BLUE, "Beat par",
             "Get every ack home in as few ticks as you can for 3 stars."),
        ]
        y = card.y + 126
        for i, (col, head, body) in enumerate(steps):
            cx = card.x + 56
            pygame.draw.circle(surface, OUTLINE, (cx, y + 18), 19)
            pygame.draw.circle(surface, col, (cx, y + 18), 16)
            n = self.font_title.render(str(i + 1), True, OUTLINE)
            surface.blit(n, n.get_rect(center=(cx, y + 18)))
            surface.blit(self.font_title.render(head, True, TEXT_PRIMARY), (card.x + 92, y))
            self._draw_wrapped_text(surface, body, self.font_body, TEXT_MUTED, card.x + 92, y + 26, card.w - 130)
            y += 66
        k = self.font_body.render(
            "Space send  ·  Enter step  ·  H halt  ·  R reboot  ·  Backspace undo  ·  Right-click cancel  ·  M mute  ·  ? help",
            True, TEXT_DIM)
        surface.blit(k, k.get_rect(centerx=w // 2, bottom=card.bottom - 40))
        go = self.font_title.render("Click anywhere to play", True, ACCENT_AMBER)
        go.set_alpha(int(170 + 85 * math.sin(self.elapsed * 4)))
        surface.blit(go, go.get_rect(centerx=w // 2, bottom=card.bottom - 12))

    # ---- tutorial

    def _draw_tutorial(self, surface: pygame.Surface, vp: pygame.Rect, inspector: pygame.Rect, btns: dict) -> None:
        """Lesson card at the bottom of the map, plus a pulsing ring and arrow on whatever
        the lesson wants you to use."""
        tut = self.tutorial
        self._tut_next_rect = self._tut_skip_rect = None
        if self.show_help:
            return
        for target in tut.highlights():
            self._draw_tut_highlight(surface, vp, inspector, btns, target)

        w = min(700, vp.w - 40)
        pad = 18
        text_w = w - pad * 2
        body = pygame.Surface((text_w, 400), pygame.SRCALPHA)
        body_h = self._draw_wrapped_text(body, tut.text, self.font_body, TEXT_PRIMARY, 0, 0, text_w)
        needs_next = tut.lesson.needs_next and not tut.finished
        h = pad + 18 + 30 + body_h + (52 if needs_next else 10) + pad // 2
        card = pygame.Rect(0, 0, w, h)
        card.midbottom = (vp.centerx, vp.bottom - 14)
        draw_cartoon_panel(surface, card, bg=PANEL_BG, radius=14, shadow_offset=5)
        pygame.draw.rect(surface, ACCENT_AMBER, card, width=3, border_radius=14)

        n, total = tut.number
        x, y = card.x + pad, card.y + pad
        surface.blit(self.font_badge.render(f"TUTORIAL  ·  {n}/{total}", True, ACCENT_AMBER), (x, y))
        dots_x = card.right - pad - total * 14
        for i in range(total):
            col = ACCENT_GREEN if i < n - 1 else (ACCENT_AMBER if i == n - 1 else PANEL_BORDER)
            pygame.draw.circle(surface, col, (dots_x + i * 14 + 5, y + 7), 5)
        y += 18
        surface.blit(self.font_title.render(tut.title, True, TEXT_PRIMARY), (x, y))
        if self.elapsed - tut.completed_at < 1.2 and n > 1:  # the lesson before was just done
            nice = self.font_heading.render("✓ Nice!", True, OUTLINE)
            pill = nice.get_rect(midright=(card.right - pad, y + 13)).inflate(14, 6)
            pygame.draw.rect(surface, ACCENT_GREEN, pill, border_radius=9)
            pygame.draw.rect(surface, OUTLINE, pill, width=2, border_radius=9)
            surface.blit(nice, nice.get_rect(center=pill.center))
        y += 30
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

    def _draw_tut_highlight(self, surface, vp: pygame.Rect, inspector: pygame.Rect, btns: dict, target) -> None:
        pulse = 0.5 + 0.5 * math.sin(self.elapsed * 6)
        kind = target[0]
        if kind == "button":
            btn = btns.get(target[1])
            if btn is None:
                return
            ring = btn.rect.inflate(10 + 6 * pulse, 10 + 6 * pulse)
            pygame.draw.rect(surface, ACCENT_AMBER, ring, width=4, border_radius=14)
            tip = (btn.rect.centerx, btn.rect.bottom + 10)
            self._draw_tut_arrow(surface, tip, up=True)
            return
        if kind == "chips":
            rects = [r for _, r in self._packet_chip_rects(inspector)]
            if not rects:
                return
            area = rects[0].unionall(rects[1:]).inflate(12 + 6 * pulse, 12 + 6 * pulse)
            pygame.draw.rect(surface, ACCENT_AMBER, area, width=4, border_radius=10)
            self._draw_tut_arrow(surface, (area.left - 8, area.centery), left=True)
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
        bob = abs(math.sin(self.elapsed * 5)) * 10
        x, y = tip
        if left:
            x -= bob
            pts = [(x, y), (x - 22, y - 16), (x - 22, y - 7), (x - 46, y - 7),
                   (x - 46, y + 7), (x - 22, y + 7), (x - 22, y + 16)]
        else:
            s = 1 if up else -1
            y += s * bob
            pts = [(x, y), (x - 16, y + s * 22), (x - 7, y + s * 22), (x - 7, y + s * 46),
                   (x + 7, y + s * 46), (x + 7, y + s * 22), (x + 16, y + s * 22)]
        pygame.draw.polygon(surface, ACCENT_AMBER, pts)
        pygame.draw.polygon(surface, OUTLINE, pts, 3)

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
