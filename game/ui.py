from __future__ import annotations

import math
from dataclasses import dataclass, field

import pygame

from edge import Edge
from game.sprites import CartoonSpriteBank
from levels import Level
from node import Node
from packet import Packet
from simulation import Simulation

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

NODE_RADIUS = 28

PIGEON_FLIGHT_SECONDS = 0.45   # how long the flight animation takes after a step
AUTO_STEP_SECONDS = 0.6        # time between ticks while auto-play is on
CAT_STAY_TICKS = 3             # a cat appears on a failed link and stays this many ticks
CAT_LEAP_SECONDS = 0.32        # jump in / jump out animation length

# Each saved route gets its own colour on the map, in the panel and on its pigeons.
ROUTE_COLOURS = [
    (248, 190, 72),   # amber
    (196, 128, 255),  # violet
    (255, 118, 168),  # pink
    (120, 226, 120),  # green
    (255, 150, 84),   # orange
    (110, 170, 255),  # blue
]
DEFAULT_ROUTE_COUNT = 5
PLAN_ROW_H = 48
MAX_PLAN_ROWS = 6

EDGE_FAILED_COL = (255, 60, 60)  # debug-only flash for failed links

# Packet chip states for the selector grid
CHIP_UNSENT = (96, 118, 148)      # grey-blue: never sent
CHIP_INFLIGHT = (248, 190, 72)    # amber: sent, in flight
CHIP_DELIVERED = (96, 168, 255)   # blue: delivered but no ack yet
CHIP_ACKED = (86, 224, 146)       # green: acked
CHIP_SELECTED = (255, 255, 255)   # white outline: selected for manual send
CHIP_TIMEDOUT = (242, 96, 108)    # red ring: timed out (overdue)


def lerp_colour(
    a: tuple[int, int, int], b: tuple[int, int, int], t: float
) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(a[0] + (b[0] - a[0]) * t),
        int(a[1] + (b[1] - a[1]) * t),
        int(a[2] + (b[2] - a[2]) * t),
    )


def dist_point_to_segment(
    px: float, py: float, x1: float, y1: float, x2: float, y2: float
) -> float:
    """Return shortest Euclidean distance from point (px, py) to segment (x1, y1)-(x2, y2)."""
    dx = x2 - x1
    dy = y2 - y1
    len_sq = dx * dx + dy * dy
    if len_sq == 0:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / len_sq))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def draw_cartoon_panel(
    surface: pygame.Surface,
    rect: pygame.Rect,
    bg: tuple[int, int, int] = PANEL_BG,
    border: tuple[int, int, int] = OUTLINE,
    radius: int = 12,
    shadow_offset: int = 4,
) -> None:
    """Draw a rounded panel with a chunky comic outline and drop shadow."""
    shadow_rect = rect.move(0, shadow_offset)
    pygame.draw.rect(surface, PANEL_SHADOW, shadow_rect, border_radius=radius)
    pygame.draw.rect(surface, bg, rect, border_radius=radius)
    pygame.draw.rect(surface, border, rect, width=2, border_radius=radius)


@dataclass
class Button:
    rect: pygame.Rect
    label: str
    enabled: bool = True
    accent: tuple[int, int, int] = ACCENT_BLUE

    def draw(self, surface: pygame.Surface, font: pygame.font.Font, hovered: bool) -> None:
        if not self.enabled:
            bg = (42, 56, 80)
            lip = (28, 38, 56)
            fg = TEXT_DIM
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


@dataclass
class RoutePlan:
    """A saved route and how many pigeons to send down it each time you Send All."""

    nodes: list[Node]
    count: int
    colour: tuple[int, int, int]
    sent: int = 0
    ack_route: list[Node] | None = None  # None = reversed data route

    @property
    def label(self) -> str:
        return " > ".join(n.name for n in self.nodes)

    @property
    def ack_label(self) -> str:
        if self.ack_route is None:
            return "reverse"
        return " > ".join(n.name for n in self.ack_route)


@dataclass
class NetworkGameUI:
    """Cartoon coastal-airwave UI wrapped around the turn-based Simulation."""

    level_factory: object
    level: Level = field(init=False)
    sim: Simulation = field(init=False)
    route: list[Node] = field(default_factory=list)
    hovered_node: Node | None = None
    hovered_edge: Edge | None = None
    selected_node: Node | None = None
    selected_edge: Edge | None = None
    debug: bool = False
    over: bool = False
    elapsed: float = 0.0
    auto_play: bool = False
    since_step: float = 0.0
    plans: list[RoutePlan] = field(default_factory=list)
    next_colour: int = 0
    status_message: str = ""
    _bounds: tuple[float, float, float, float] = (0.0, 1.0, 0.0, 1.0)
    sprites: CartoonSpriteBank = field(init=False)
    # Packet selection for manual sends
    selected_packets: set[int] = field(default_factory=set)
    # Ack route drawing state
    drawing_ack_for: RoutePlan | None = None  # which plan we're drawing an ack route for
    ack_draw_route: list[Node] = field(default_factory=list)  # partial ack route being drawn
    # Hit-test rects recorded while drawing the (dynamically laid out) inspector
    _packet_grid_y: int | None = None
    _reboot_btn_rect: pygame.Rect | None = None
    # Active cat pounces: pigeons lost to a failed link on a recent step
    pounces: list[dict] = field(default_factory=list)

    def __post_init__(self) -> None:
        pygame.font.init()
        font_family = ["comicsansms", "dejavusans", "verdana", "sans"]
        self.font_big = pygame.font.SysFont(font_family, 36, bold=True)
        self.font_title = pygame.font.SysFont(font_family, 20, bold=True)
        self.font_heading = pygame.font.SysFont(font_family, 14, bold=True)
        self.font_body = pygame.font.SysFont(font_family, 13, bold=True)
        self.font_small = pygame.font.SysFont(font_family, 12)
        self.font_badge = pygame.font.SysFont(font_family, 11, bold=True)
        self.sprites = CartoonSpriteBank(person_size=(68, 88), pigeon_size=(48, 40))
        self.reset_level()

    def reset_level(self) -> None:
        self.level = self.level_factory()
        self.sim = self.level.new_simulation()
        self.route = [self.level.source]
        self.hovered_node = None
        self.hovered_edge = None
        self.selected_node = self.level.source
        self.selected_edge = None
        self.over = False
        self.auto_play = False
        self.since_step = PIGEON_FLIGHT_SECONDS
        self.plans = []
        self.next_colour = 0
        self.selected_packets = set()
        self.drawing_ack_for = None
        self.ack_draw_route = []
        self.pounces = []
        self.status_message = (
            f"Click people from {self.level.source.name} to {self.level.dest.name} to draw a "
            "route. Draw as many as you like, set counts, then Send All."
        )
        self._compute_bounds()

    def clear_route(self) -> None:
        """Abandon the route currently being drawn."""
        if self.drawing_ack_for is not None:
            self.drawing_ack_for = None
            self.ack_draw_route = []
            self.status_message = "Cancelled ack route drawing."
            return
        self.route = [self.level.source]
        self.status_message = "Stopped drawing. Click a neighbour of the source to start a route."

    def clear_all_routes(self) -> None:
        self.plans = []
        self.route = [self.level.source]
        self.status_message = "All routes removed."

    def plan_rows(self, inspector: pygame.Rect) -> list[tuple[RoutePlan, dict[str, pygame.Rect]]]:
        """Screen rects for each saved route row and its buttons (shared by draw + input)."""
        x = inspector.x + 16
        w = inspector.w - 32
        y = inspector.y + 14 + 18 + 22 + 18
        rows = []
        for i, plan in enumerate(self.plans[:MAX_PLAN_ROWS]):
            row = pygame.Rect(x, y + i * PLAN_ROW_H, w, PLAN_ROW_H - 6)
            by = row.y + 9
            rows.append((plan, {
                "row": row,
                "minus": pygame.Rect(row.right - 136, by, 24, 24),
                "count": pygame.Rect(row.right - 112, by, 34, 24),
                "plus": pygame.Rect(row.right - 78, by, 24, 24),
                "ack": pygame.Rect(row.right - 52, by, 24, 24),
                "remove": pygame.Rect(row.right - 28, by, 24, 24),
            }))
        return rows

    def plan_colour_for(self, packet: Packet) -> tuple[int, int, int] | None:
        trip = self.sim.trips.get(packet)
        if trip is None:
            return None
        for plan in self.plans:
            if trip.is_ack:
                ack_path = plan.ack_route if plan.ack_route is not None else plan.nodes[::-1]
                if ack_path == trip.route:
                    return plan.colour
            elif plan.nodes == trip.route:
                return plan.colour
        return None

    def active_path(self) -> list[Node]:
        """The path currently being drawn: an ack route if in ack mode, else a data route."""
        return self.ack_draw_route if self.drawing_ack_for is not None else self.route

    def _compute_bounds(self) -> None:
        xs = [n.x for n in self.level.graph.nodes.values()]
        ys = [n.y for n in self.level.graph.nodes.values()]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        self._bounds = (
            min_x,
            max(1.0, max_x - min_x),
            min_y,
            max(1.0, max_y - min_y),
        )

    def layout_rects(self, width: int, height: int) -> tuple[pygame.Rect, pygame.Rect, pygame.Rect]:
        top_bar = pygame.Rect(16, 12, width - 32, 64)
        panel_w = min(324, max(260, int(width * 0.25)))
        viewport = pygame.Rect(16, 88, width - panel_w - 44, height - 106)
        inspector = pygame.Rect(viewport.right + 12, 88, panel_w, height - 106)
        return top_bar, viewport, inspector

    def buttons(self, top_bar: pygame.Rect, size: tuple[int, int]) -> dict[str, Button]:
        if self.selected_packets:
            planned = min(sum(p.count for p in self.plans), len(self.selected_packets))
            send_label = f"Send Picked ({planned})"
        else:
            planned = min(sum(p.count for p in self.plans), len(self.sim.unsent))
            send_label = f"Send All ({planned})"
        can_send = planned > 0 and not self.over
        y = top_bar.y + 14
        r = top_bar.right
        btns = {
            "send": Button(pygame.Rect(r - 516, y, 134, 34), send_label, enabled=can_send, accent=ACCENT_GREEN),
            "step": Button(pygame.Rect(r - 372, y, 70, 34), "Step", enabled=not self.over, accent=ACCENT_CYAN),
            "play": Button(pygame.Rect(r - 296, y, 70, 34), "Pause" if self.auto_play else "Play", enabled=not self.over, accent=ACCENT_CYAN),
            "clear": Button(pygame.Rect(r - 216, y, 114, 34), "Clear Routes", enabled=bool(self.plans) and not self.over, accent=ACCENT_AMBER),
            "restart": Button(pygame.Rect(r - 92, y, 78, 34), "Restart", enabled=True, accent=ACCENT_BLUE),
        }
        if self.over:
            w, h = size
            btns["play_again"] = Button(
                pygame.Rect(w // 2 - 90, h // 2 + 86, 180, 42),
                "Play Again (R)",
                enabled=True,
                accent=ACCENT_GREEN,
            )
        return btns

    def node_pos(self, node: Node, viewport: pygame.Rect) -> tuple[float, float]:
        min_x, span_x, min_y, span_y = self._bounds
        pad_x = 78
        pad_top = 104
        pad_bottom = 58
        usable_w = max(1, viewport.w - pad_x * 2)
        usable_h = max(1, viewport.h - pad_top - pad_bottom)
        nx = (node.x - min_x) / span_x
        ny = (node.y - min_y) / span_y
        return (viewport.x + pad_x + nx * usable_w, viewport.y + pad_top + ny * usable_h)

    def hit_test(
        self, pos: tuple[int, int], viewport: pygame.Rect
    ) -> tuple[Node | None, Edge | None]:
        mx, my = pos
        if not viewport.collidepoint(mx, my):
            return None, None

        for node in sorted(self.level.graph.nodes.values(), key=lambda n: n.y, reverse=True):
            nx, ny = self.node_pos(node, viewport)
            on_body = abs(mx - nx) <= 28 and (ny - 74) <= my <= (ny + 16)
            on_pad = ((mx - nx) / 36.0) ** 2 + ((my - ny) / 16.0) ** 2 <= 1.0
            if on_body or on_pad:
                return node, None

        best_edge: Edge | None = None
        best_dist = 12.0
        for edge in self.level.graph.edges:
            ux, uy = self.node_pos(edge.node_a, viewport)
            vx, vy = self.node_pos(edge.node_b, viewport)
            d = dist_point_to_segment(mx, my, ux, uy, vx, vy)
            if d < best_dist:
                best_dist = d
                best_edge = edge
        return None, best_edge

    def valid_next_nodes(self) -> set[Node]:
        path = self.active_path()
        goal = self.level.source if self.drawing_ack_for is not None else self.level.dest
        if not path or path[-1] is goal or self.over:
            return set()
        tail = path[-1]
        return {n for n in tail.neighbours() if n not in path}

    def route_edges(self) -> set[Edge]:
        edges: set[Edge] = set()
        path = self.active_path()
        for a, b in zip(path, path[1:]):
            edge = a.edge_to(b)
            if edge is not None:
                edges.add(edge)
        return edges

    def send_all(self) -> None:
        """Send every saved route its count of pigeons (earlier routes get first pick).

        If specific packets are selected in the grid, those are sent instead of
        the auto-pick.  Ack routes from the plan are forwarded to `sim.send`.
        """
        if self.over:
            return
        if not self.plans:
            self.status_message = (
                f"Draw a route first: click people from {self.level.source.name} "
                f"to {self.level.dest.name}."
            )
            return

        use_selection = bool(self.selected_packets)
        if use_selection:
            # Manual packet selection: distribute selected packets across routes
            remaining = list(self.selected_packets)
            total = used = 0
            for plan in self.plans:
                if not remaining:
                    break
                batch = remaining[:plan.count]
                remaining = remaining[plan.count:]
                n = self.sim.send(plan.nodes, batch, ack_route=plan.ack_route)
                plan.sent += n
                total += n
                used += n > 0
            self.selected_packets.clear()
            self.status_message = (
                f"Sent {total} selected pigeon{'s' if total != 1 else ''} over {used} "
                f"route{'s' if used != 1 else ''}. Step (Enter) to fly them."
            )
        else:
            if not self.sim.unsent:
                self.status_message = "No pigeons left to send. Step until acks return or time out."
                return
            total = used = 0
            for plan in self.plans:
                n = self.sim.send(plan.nodes, plan.count, ack_route=plan.ack_route)
                plan.sent += n
                total += n
                used += n > 0
            self.status_message = (
                f"Dispatched {total} pigeon{'s' if total != 1 else ''} over {used} "
                f"route{'s' if used != 1 else ''}. Step (Enter) or Play to fly them."
            )

    def change_plan_count(self, plan: RoutePlan, delta: int) -> None:
        plan.count = max(1, min(self.level.num_packets, plan.count + delta))

    def remove_plan(self, plan: RoutePlan) -> None:
        self.plans.remove(plan)
        self.status_message = f"Removed route {plan.label}."

    def _save_drawn_route(self) -> None:
        """The drawn route reached the destination: save it and start a fresh one."""
        if any(p.nodes == self.route for p in self.plans):
            self.status_message = "You already have that route."
        else:
            colour = ROUTE_COLOURS[self.next_colour % len(ROUTE_COLOURS)]
            self.next_colour += 1
            self.plans.append(RoutePlan(list(self.route), DEFAULT_ROUTE_COUNT, colour))
            self.status_message = (
                f"Route {len(self.plans)} saved. Set its count with +/- in the panel, "
                "draw another, or Send All (Space)."
            )
        self.route = [self.level.source]

    def step(self) -> None:
        if self.over:
            return
        self.sim.step()
        self.since_step = 0.0

        # One cat per failed link pounces on the pigeons lost there, then sits on the
        # link for a couple of ticks before jumping back into the sea.
        caught: dict[Edge, dict] = {}
        for edge, packet, dest, is_ack in self.sim.edge_losses:
            rec = caught.get(edge)
            if rec is None:
                rec = caught[edge] = {
                    "tick": self.sim.tick,
                    "start": self.elapsed,
                    "src": edge.other(dest),
                    "dst": dest,
                    "pigeons": [],  # (t along src->dst, is_ack, number)
                }
            i = len(rec["pigeons"])
            # same spot _draw_packet_pigeon was showing it at
            rec["pigeons"].append((max(0.12, 0.82 - i * 0.09), is_ack, packet.number))
        # A fresh failure on a link that already has a cat replaces the old one.
        self.pounces = [p for p in self.pounces if p["src"].edge_to(p["dst"]) not in caught]
        self.pounces.extend(caught.values())
        if self.sim.edge_losses:
            n = len(self.sim.edge_losses)
            self.status_message = f"A cat pounced! {n} pigeon{'s' if n != 1 else ''} lost on a broken airwave."

        if self.sim.won:
            self.over = True
            self.auto_play = False

    def handle_event(self, event: pygame.event.Event, size: tuple[int, int]) -> None:
        top_bar, viewport, inspector = self.layout_rects(*size)
        btns = self.buttons(top_bar, size)

        if event.type == pygame.MOUSEMOTION:
            self.hovered_node, self.hovered_edge = self.hit_test(event.pos, viewport)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                for key, btn in btns.items():
                    if btn.enabled and btn.rect.collidepoint(event.pos):
                        if key == "send":
                            self.send_all()
                        elif key == "step":
                            self.step()
                        elif key == "play":
                            self.auto_play = not self.auto_play
                        elif key == "clear":
                            self.clear_all_routes()
                        elif key in ("restart", "play_again"):
                            self.reset_level()
                        return

                if self.over:
                    return

                for plan, rects in self.plan_rows(inspector):
                    if rects["minus"].collidepoint(event.pos):
                        self.change_plan_count(plan, -1)
                        return
                    if rects["plus"].collidepoint(event.pos):
                        self.change_plan_count(plan, 1)
                        return
                    if rects["ack"].collidepoint(event.pos):
                        self._start_ack_route_draw(plan)
                        return
                    if rects["remove"].collidepoint(event.pos):
                        self.remove_plan(plan)
                        return

                if self._reboot_btn_rect is not None and self._reboot_btn_rect.collidepoint(event.pos):
                    if self.selected_node is not None:
                        self._do_reboot(self.selected_node)
                    return

                # Packet chip grid click (handled before node clicks)
                if self._handle_packet_chip_click(event.pos, inspector):
                    return

                node, edge = self.hit_test(event.pos, viewport)
                if node is not None:
                    if self.drawing_ack_for is not None:
                        self._handle_ack_route_click(node)
                    else:
                        self._handle_node_click(node)
                elif edge is not None:
                    self.selected_edge = edge
                    self.selected_node = None
            elif event.button == 3 and not self.over:
                self.clear_route()
        elif event.type == pygame.MOUSEWHEEL and not self.over:
            mouse = pygame.mouse.get_pos()
            for plan, rects in self.plan_rows(inspector):
                if rects["row"].collidepoint(mouse):
                    self.change_plan_count(plan, event.y)
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_r:
                self.reset_level()
            elif event.key == pygame.K_d:
                self.debug = not self.debug
                self.status_message = (
                    "Debug view ON (showing crashed people)." if self.debug else "Debug view OFF."
                )
            elif event.key == pygame.K_SPACE:
                self.send_all()
            elif event.key in (pygame.K_RETURN, pygame.K_RIGHT):
                self.step()
            elif event.key == pygame.K_p and not self.over:
                self.auto_play = not self.auto_play
            elif event.key == pygame.K_BACKSPACE and not self.over and len(self.route) > 1:
                removed = self.route.pop()
                self.status_message = f"Stepped back from {removed.name}."
            elif event.key == pygame.K_b and not self.over:
                # Reboot the selected/hovered person
                node = self.hovered_node or self.selected_node
                if node is not None and node is not self.level.source and node is not self.level.dest:
                    self._do_reboot(node)

    def _handle_node_click(self, node: Node) -> None:
        self.selected_node = node
        self.selected_edge = None

        if node in self.route:
            idx = self.route.index(node)
            if idx == len(self.route) - 1 and idx > 0:
                self.route.pop()
                self.status_message = f"Stepped back from {node.name}."
            else:
                self.route = self.route[: idx + 1]
                self.status_message = f"Trimmed route back to {node.name}."
            return

        # Extend from the end of the route whenever the clicked person is next to it.
        # Only if they aren't, branch off from the latest route person who is.
        branch_idx = next(
            (
                i
                for i in range(len(self.route) - 1, -1, -1)
                if self.route[i] is not self.level.dest and self.route[i].edge_to(node) is not None
            ),
            None,
        )
        if branch_idx is None:
            self.status_message = f"Inspecting {node.name} (not next to your route)."
            return

        self.route = self.route[: branch_idx + 1] + [node]
        if node is self.level.dest:
            self._save_drawn_route()
        else:
            self.status_message = f"Added {node.name}. Keep going to {self.level.dest.name}."

    # ---- Reboot ----

    def _do_reboot(self, node: Node) -> None:
        """Request a reboot of a person. The player doesn't know if they're crashed."""
        if node is self.level.source or node is self.level.dest:
            self.status_message = f"Can't reboot {node.name} (source/destination)."
            return
        if self.sim.reboot(node):
            chance = int(self.sim.reboot_chance(node) * 100)
            self.status_message = (
                f"Rebooting {node.name}... attempt next tick ({chance}% chance). "
                "Warning: rebooting a healthy person knocks them offline!"
            )
        else:
            self.status_message = f"{node.name} already has a reboot pending."

    # ---- Ack route drawing ----

    def _start_ack_route_draw(self, plan: RoutePlan) -> None:
        """Ack button on a route row: start drawing a custom ack route (dest → source),
        cancel the drawing in progress, or reset a custom ack route back to 'reverse'."""
        idx = self.plans.index(plan) + 1
        if self.drawing_ack_for is plan:
            self.drawing_ack_for = None
            self.ack_draw_route = []
            self.status_message = f"Cancelled ack route for Route {idx}."
            return
        if plan.ack_route is not None:
            plan.ack_route = None
            self.status_message = (
                f"Route {idx} acks now come back the same way (reversed). Press A again to draw one."
            )
            return
        self.drawing_ack_for = plan
        self.ack_draw_route = [self.level.dest]
        self.status_message = (
            f"Drawing ACK route for Route {self.plans.index(plan) + 1}: "
            f"click people from {self.level.dest.name} to {self.level.source.name}."
        )

    def _handle_ack_route_click(self, node: Node) -> None:
        """Click a node while drawing an ack route."""
        if not self.ack_draw_route:
            return
        tail = self.ack_draw_route[-1]
        if node is tail:
            return
        if node in self.ack_draw_route:
            idx = self.ack_draw_route.index(node)
            self.ack_draw_route = self.ack_draw_route[:idx + 1]
            self.status_message = f"Ack route trimmed back to {node.name}."
            return
        if tail.edge_to(node) is None:
            self.status_message = f"{node.name} is not next to {tail.name}."
            return
        self.ack_draw_route.append(node)
        if node is self.level.source:
            # Ack route complete
            plan = self.drawing_ack_for
            plan.ack_route = list(self.ack_draw_route)
            idx = self.plans.index(plan) + 1
            self.status_message = f"Ack route set for Route {idx}: {plan.ack_label}"
            self.drawing_ack_for = None
            self.ack_draw_route = []
        else:
            self.status_message = (
                f"Ack route: {' > '.join(n.name for n in self.ack_draw_route)} > ... "
                f"(reach {self.level.source.name} to save)"
            )

    # ---- Packet selection grid ----

    def _packet_chip_rects(self, inspector: pygame.Rect) -> list[tuple[int, pygame.Rect]]:
        """Returns (packet_number, rect) for each chip in the grid."""
        # Position the grid below the telemetry section
        x = inspector.x + 16
        w = inspector.w - 32
        chip_size = 26
        gap = 4
        cols = max(1, w // (chip_size + gap))
        # We need to find where the grid actually starts; use a fixed offset from
        # the inspector top — the draw code puts it at a dynamic y, but for hit
        # testing we compute the same y. We store it on each draw frame instead.
        if self._packet_grid_y is None:  # grid not drawn yet / no room for it
            return []
        base_y = self._packet_grid_y
        rects = []
        for i in range(self.sim.num_packets):
            num = i + 1
            col = i % cols
            row = i // cols
            cx = x + col * (chip_size + gap)
            cy = base_y + row * (chip_size + gap)
            rects.append((num, pygame.Rect(cx, cy, chip_size, chip_size)))
        return rects

    def _handle_packet_chip_click(self, pos: tuple[int, int], inspector: pygame.Rect) -> bool:
        """Toggle packet selection when clicking a chip. Returns True if handled."""
        for num, rect in self._packet_chip_rects(inspector):
            if rect.collidepoint(pos):
                status = self.sim.packets[num]
                if status.acked:
                    self.status_message = f"Packet #{num} already acked."
                    return True
                if num in self.selected_packets:
                    self.selected_packets.discard(num)
                    self.status_message = f"Deselected packet #{num}."
                else:
                    self.selected_packets.add(num)
                    self.status_message = f"Selected packet #{num}. Send All to dispatch selected."
                return True
        return False

    def update(self, dt: float) -> None:
        self.elapsed += dt
        self.since_step += dt
        if self.auto_play and not self.over and self.since_step >= AUTO_STEP_SECONDS:
            self.step()

    def draw(self, surface: pygame.Surface) -> None:
        size = surface.get_size()
        surface.fill(BG_COLOR)
        top_bar, viewport, inspector = self.layout_rects(*size)
        btns = self.buttons(top_bar, size)
        mouse_pos = pygame.mouse.get_pos()

        self._draw_top_bar(surface, top_bar, btns, mouse_pos)
        self._draw_viewport(surface, viewport)
        self._draw_inspector(surface, inspector)

        if self.over:
            self._draw_game_over(surface, size, btns, mouse_pos)

    def _draw_top_bar(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        btns: dict[str, Button],
        mouse_pos: tuple[int, int],
    ) -> None:
        draw_cartoon_panel(surface, rect, bg=PANEL_BG, radius=12, shadow_offset=4)

        title = self.font_title.render("PIGEON AIRWAVE NETWORK", True, TEXT_PRIMARY)
        surface.blit(title, (rect.x + 16, rect.y + 8))
        title_right = rect.x + 16 + title.get_width()

        # Compact live stats pills left of the action buttons
        stats = [
            ("TICK", str(self.sim.tick), ACCENT_CYAN),
            ("UNACKED", str(len(self.sim.unsent)), ACCENT_AMBER),
            ("ACKED", f"{len(self.sim.acked)}/{self.sim.num_packets}", ACCENT_GREEN),
        ]
        sx = btns["send"].rect.x - 14
        pills_left = sx
        for label, val, accent in reversed(stats):
            pill_w = 78
            sx -= pill_w
            if sx < title_right + 12:
                break
            pills_left = sx
            pill_rect = pygame.Rect(sx, rect.y + 11, pill_w, 42)
            pygame.draw.rect(surface, PANEL_INNER, pill_rect, border_radius=9)
            pygame.draw.rect(surface, OUTLINE, pill_rect, width=2, border_radius=9)
            lbl_s = self.font_badge.render(label, True, TEXT_DIM)
            val_s = self.font_heading.render(val, True, accent)
            surface.blit(lbl_s, lbl_s.get_rect(centerx=pill_rect.centerx, top=pill_rect.y + 4))
            surface.blit(val_s, val_s.get_rect(centerx=pill_rect.centerx, top=pill_rect.y + 19))
            sx -= 8

        old_clip = surface.get_clip()
        surface.set_clip(pygame.Rect(rect.x + 16, rect.y + 33, max(10, pills_left - rect.x - 24), 22))
        sub = self.font_small.render(self.status_message, True, ACCENT_CYAN)
        surface.blit(sub, (rect.x + 16, rect.y + 36))
        surface.set_clip(old_clip)

        for key in ("send", "step", "play", "clear", "restart"):
            btn = btns[key]
            btn.draw(surface, self.font_body, btn.rect.collidepoint(mouse_pos))

    def _draw_viewport(self, surface: pygame.Surface, viewport: pygame.Rect) -> None:
        draw_cartoon_panel(surface, viewport, bg=SEA_BG, radius=14, shadow_offset=4)

        old_clip = surface.get_clip()
        inner = viewport.inflate(-4, -4)
        surface.set_clip(inner)

        self._draw_coastal_backdrop(surface, inner)

        route_edges = self.route_edges()
        valid_next = self.valid_next_nodes()

        for edge in self.level.graph.edges:
            self._draw_edge(surface, viewport, edge, edge in route_edges)

        self._draw_plan_lanes(surface, viewport)

        for edge in self.level.graph.edges:
            self._draw_edge_label(surface, viewport, edge, edge in route_edges)

        ordered_nodes = sorted(self.level.graph.nodes.values(), key=lambda n: n.y)
        for node in ordered_nodes:
            self._draw_node(surface, viewport, node, node in valid_next)

        for edge in self.level.graph.edges:
            for i, (packet, dest) in enumerate(edge.in_transit):
                self._draw_packet_pigeon(surface, viewport, edge, packet, dest, i)

        self._draw_pounces(surface, viewport)

        for node in ordered_nodes:
            self._draw_thought_bubble(surface, viewport, node)

        surface.set_clip(old_clip)
        pygame.draw.rect(surface, OUTLINE, viewport, width=2, border_radius=14)

    def _draw_coastal_backdrop(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        """Open sea between two coasts: You's beach on the left, HQ's on the right."""
        # Sea: smooth top-to-bottom gradient (cached per size)
        cache = getattr(self, "_sea_cache", None)
        if cache is None or cache[0] != rect.size:
            sea = pygame.Surface(rect.size)
            top, bottom = (60, 140, 192), (28, 86, 140)
            for y in range(rect.h):
                pygame.draw.line(sea, lerp_colour(top, bottom, y / max(1, rect.h - 1)), (0, y), (rect.w, y))
            self._sea_cache = (rect.size, sea)
        surface.blit(self._sea_cache[1], rect.topleft)

        # Gentle swell marks drifting across the water in staggered rows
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

        # Beaches on both sides with lapping foam
        self._draw_shore(surface, rect, left=True)
        self._draw_shore(surface, rect, left=False)

    def _draw_shore(self, surface: pygame.Surface, rect: pygame.Rect, left: bool) -> None:
        width = 34
        lap = math.sin(self.elapsed * 1.8) * 4  # water creeping in and out

        def edge_x(y: float, extra: float) -> float:
            wobble = math.sin(y * 0.03 + (0 if left else 2.0)) * 7 + math.sin(y * 0.011) * 5
            d = width + wobble + extra
            return rect.x + d if left else rect.right - d

        ys = list(range(rect.y - 10, rect.bottom + 20, 12))
        outer = rect.x - 2 if left else rect.right + 2
        for extra, colour in ((10 + lap, (126, 196, 222)), (4, (214, 182, 124)), (0, SAND_COL)):
            pts = [(outer, ys[0])] + [(edge_x(y, extra), y) for y in ys] + [(outer, ys[-1])]
            pygame.draw.polygon(surface, colour, pts)
        foam = [(edge_x(y, 10 + lap), y) for y in ys]
        pygame.draw.lines(surface, WAVE_FOAM, False, foam, 3)

    def _draw_edge(
        self, surface: pygame.Surface, viewport: pygame.Rect, edge: Edge, in_route: bool
    ) -> None:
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
        # Chunky dark cartoon outline beneath the airwave line
        pygame.draw.line(surface, OUTLINE, (ux, uy), (vx, vy), width + 4)
        pygame.draw.line(surface, color, (ux, uy), (vx, vy), width)

        # Debug only: flash links that are down this tick
        if self.debug and edge.failed:
            pygame.draw.line(surface, EDGE_FAILED_COL, (ux, uy), (vx, vy), max(3, width - 2))

        if in_route:
            path = self.active_path()
            for a, b in zip(path, path[1:]):
                if a.edge_to(b) is edge:
                    ax, ay = self.node_pos(a, viewport)
                    bx, by = self.node_pos(b, viewport)
                    self._draw_airwave_pulses(surface, (ax, ay), (bx, by), (255, 255, 255), fast=True)
                    break
        else:
            self._draw_airwave_pulses(surface, (ux, uy), (vx, vy), (218, 242, 255), fast=False)

    def _draw_plan_lanes(self, surface: pygame.Surface, viewport: pygame.Rect) -> None:
        """Draw each saved route as a coloured lane; shared edges get side-by-side lanes."""
        lanes: dict[Edge, list[RoutePlan]] = {}
        for plan in self.plans:
            for a, b in zip(plan.nodes, plan.nodes[1:]):
                lanes.setdefault(a.edge_to(b), []).append(plan)

        for edge, plans in lanes.items():
            ux, uy = self.node_pos(edge.node_a, viewport)
            vx, vy = self.node_pos(edge.node_b, viewport)
            length = math.hypot(vx - ux, vy - uy) or 1.0
            nx, ny = -(vy - uy) / length, (vx - ux) / length
            for j, plan in enumerate(plans):
                off = (j - (len(plans) - 1) / 2) * 6
                pygame.draw.line(
                    surface, plan.colour,
                    (ux + nx * off, uy + ny * off), (vx + nx * off, vy + ny * off), 3,
                )

        # Custom ack routes: dashed lane in the route's colour, set off to one side
        for plan in self.plans:
            if plan.ack_route is None:
                continue
            for a, b in zip(plan.ack_route, plan.ack_route[1:]):
                ax, ay = self.node_pos(a, viewport)
                bx, by = self.node_pos(b, viewport)
                length = math.hypot(bx - ax, by - ay) or 1.0
                nx, ny = -(by - ay) / length, (bx - ax) / length
                off = 11
                sx, sy = ax + nx * off, ay + ny * off
                dx, dy = (bx - ax) / length, (by - ay) / length
                dash, gap = 10, 7
                d = 0.0
                while d < length:
                    e = min(length, d + dash)
                    pygame.draw.line(
                        surface, plan.colour,
                        (sx + dx * d, sy + dy * d), (sx + dx * e, sy + dy * e), 2,
                    )
                    d = e + gap

    def _draw_edge_label(
        self, surface: pygame.Surface, viewport: pygame.Rect, edge: Edge, in_route: bool
    ) -> None:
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

        mx = (ux + vx) * 0.5
        my = (uy + vy) * 0.5
        label = f"{len(edge.current_packets)}/{edge.capacity}"
        text_color = TEXT_PRIMARY if (in_route or load_ratio > 0) else TEXT_MUTED
        text = self.font_badge.render(label, True, text_color)
        pill = text.get_rect(center=(int(mx), int(my)))
        pill_bg = pill.inflate(12, 6)
        pygame.draw.rect(surface, OUTLINE, pill_bg.move(0, 2), border_radius=8)
        pygame.draw.rect(surface, (24, 38, 60), pill_bg, border_radius=8)
        pygame.draw.rect(surface, color, pill_bg, width=2, border_radius=8)
        surface.blit(text, pill)


    def _draw_airwave_pulses(
        self,
        surface: pygame.Surface,
        start: tuple[float, float],
        end: tuple[float, float],
        color: tuple[int, int, int],
        fast: bool,
    ) -> None:
        dx = end[0] - start[0]
        dy = end[1] - start[1]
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
            cx = start[0] + dx * t
            cy = start[1] + dy * t
            span = 6 if fast else 4
            p1 = (cx + nx * span - ux * 3, cy + ny * span - uy * 3)
            p2 = (cx + ux * 3, cy + uy * 3)
            p3 = (cx - nx * span - ux * 3, cy - ny * span - uy * 3)
            pygame.draw.lines(surface, color, False, [p1, p2, p3], 2)

    def _draw_node(
        self, surface: pygame.Surface, viewport: pygame.Rect, node: Node, is_valid_next: bool
    ) -> None:
        cx, cy = self.node_pos(node, viewport)
        pos = (int(cx), int(cy))

        in_route = node in self.active_path()
        is_hovered = node is self.hovered_node
        is_selected = node is self.selected_node
        is_down_debug = self.debug and node.is_down
        # A crashed person that pigeons have flown into looks exactly like a busy one.
        shown_count, _ = self._apparent_load(node)
        busy = bool(node.processing) or (node.is_down and shown_count > 0)

        if is_down_debug:
            ring_color = ACCENT_RED
            role = "relay"
            sprite_state = "down"
        elif node is self.level.source:
            ring_color = ACCENT_GREEN
            role = "source"
            sprite_state = "working" if busy else "normal"
        elif node is self.level.dest:
            ring_color = ACCENT_AMBER
            role = "destination"
            sprite_state = "working" if busy else "normal"
        else:
            ring_color = ACCENT_CYAN if in_route else ACCENT_BLUE
            role = "relay"
            sprite_state = "working" if busy else "normal"

        # Flat 2.5D oval outpost island under the standing person's feet
        pad_rx, pad_ry = 34, 14
        water_shadow = pygame.Rect(0, 0, pad_rx * 2 + 8, pad_ry * 2 + 6)
        water_shadow.center = (pos[0], pos[1] + 5)
        pygame.draw.ellipse(surface, (18, 52, 86), water_shadow)

        if is_valid_next:
            pulse = 5 + int(3 * math.sin(self.elapsed * 5.5))
            ring_rect = pygame.Rect(0, 0, (pad_rx + pulse) * 2, (pad_ry + pulse * 0.5) * 2)
            ring_rect.center = (pos[0], pos[1] + 2)
            pygame.draw.ellipse(surface, OUTLINE, ring_rect.inflate(2, 2), width=5)
            pygame.draw.ellipse(surface, ACCENT_CYAN, ring_rect, width=3)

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
        pad_fill = GRASS_DOWN if is_down_debug else GRASS_COL
        pygame.draw.ellipse(surface, pad_fill, turf_rect)
        pygame.draw.ellipse(surface, ring_color, sand_rect, width=3)

        # Contact shadow directly beneath the person's shoes
        foot_shadow = pygame.Rect(0, 0, 36, 10)
        foot_shadow.center = (pos[0], pos[1] + 1)
        pygame.draw.ellipse(surface, (48, 114, 62) if not is_down_debug else (128, 54, 60), foot_shadow)

        # Full standing cartoon person sprite (bobs gently while processing)
        bob = int(math.sin(self.elapsed * 9.0) * 2) if busy and not is_down_debug else 0
        person_sprite = self.sprites.get_person(node.name, role=role, state=sprite_state)
        sprite_rect = person_sprite.get_rect(midbottom=(pos[0], pos[1] + 4 + bob))
        surface.blit(person_sprite, sprite_rect)

        # Role tag on top of nameplate / feet area for Source & Destination
        if node is self.level.source or node is self.level.dest:
            tag = "SRC" if node is self.level.source else "DST"
            tag_surf = self.font_badge.render(tag, True, OUTLINE)
            tag_rect = tag_surf.get_rect(center=(pos[0] - 32, pos[1] - 6))
            pill = tag_rect.inflate(8, 4)
            pygame.draw.rect(surface, ring_color, pill, border_radius=6)
            pygame.draw.rect(surface, OUTLINE, pill, width=2, border_radius=6)
            surface.blit(tag_surf, tag_rect)

        # Queue count badge on top-right beside the person if packets are waiting
        if shown_count:
            q_txt = self.font_badge.render(str(shown_count), True, OUTLINE)
            q_pos = (pos[0] + 30, pos[1] - 12)
            pygame.draw.circle(surface, ACCENT_AMBER, q_pos, 10)
            pygame.draw.circle(surface, OUTLINE, q_pos, 10, width=2)
            surface.blit(q_txt, q_txt.get_rect(center=q_pos))

        # Pending reboot tag (the player knows they asked; not whether it will work)
        if node.reboot_pending:
            rb_surf = self.font_badge.render("REBOOTING", True, OUTLINE)
            rb_rect = rb_surf.get_rect(center=(pos[0], pos[1] + 46))
            rb_pill = rb_rect.inflate(10, 4)
            pygame.draw.rect(surface, ACCENT_AMBER, rb_pill, border_radius=6)
            pygame.draw.rect(surface, OUTLINE, rb_pill, width=2, border_radius=6)
            surface.blit(rb_surf, rb_rect)

        # Comic nameplate pill below the island pad
        name_surf = self.font_body.render(node.name, True, TEXT_PRIMARY)
        name_rect = name_surf.get_rect(center=(pos[0], pos[1] + 27))
        pill = name_rect.inflate(12, 4)
        pygame.draw.rect(surface, OUTLINE, pill.move(0, 2), border_radius=7)
        pygame.draw.rect(surface, PANEL_BG, pill, border_radius=7)
        pygame.draw.rect(surface, ring_color if in_route else OUTLINE, pill, width=2, border_radius=7)
        surface.blit(name_surf, name_rect)

    def _apparent_load(self, node: Node) -> tuple[int, float]:
        """(packets the person appears to hold, batch progress 0..1) as the player sees it.

        A crashed person keeps showing what they held when they crashed plus every
        pigeon that has flown into them since, with progress frozen, so they look
        like they're buffering rather than visibly dead.
        """
        if node.is_down:
            return node.stuck_count, node.stuck_frac
        count = len(node.current_packets)
        frac = node.progress / len(node.processing) if node.processing else 0.0
        return count, min(1.0, frac)

    def _draw_thought_bubble(
        self, surface: pygame.Surface, viewport: pygame.Rect, node: Node
    ) -> None:
        """Buffering bubble over anyone who seems to be holding pigeons. Busy and
        crashed people look identical, apart from a crashed person's bar never moving."""
        if self.debug and node.is_down:
            return
        count, frac = self._apparent_load(node)
        if not count or not (node.processing or node.inbox or node.is_down):
            return

        cx, cy = self.node_pos(node, viewport)
        pos = (int(cx), int(cy))
        label = f"x{count}"

        # Flip bubble to the left if close to the right edge of the viewport
        side = -1 if (pos[0] + 108 > viewport.right) else 1
        head_x = pos[0] + side * 16
        head_y = pos[1] - 66

        # Trailing thought puffs
        for px, py, r in [
            (head_x + side * 4, head_y - 2, 4),
            (head_x + side * 13, head_y - 10, 6),
        ]:
            pygame.draw.circle(surface, (248, 250, 255), (px, py), r)
            pygame.draw.circle(surface, OUTLINE, (px, py), r, 2)

        text_surf = self.font_badge.render(label, True, OUTLINE)
        bw = max(64, text_surf.get_width() + 40)
        bh = 34
        bx = head_x + side * 20 if side == 1 else head_x + side * 20 - bw
        by = head_y - 14 - bh
        bubble = pygame.Rect(bx, by, bw, bh)

        # Puffy cartoon cloud bubble
        pygame.draw.rect(surface, PANEL_SHADOW, bubble.move(0, 3), border_radius=13)
        pygame.draw.rect(surface, (250, 252, 255), bubble, border_radius=13)
        pygame.draw.rect(surface, OUTLINE, bubble, width=2, border_radius=13)

        # Buffering spinner: ring of dots with a rotating bright head
        spin_c = (bubble.x + 15, bubble.y + 13)
        head = int(self.elapsed * 10) % 8
        for k in range(8):
            ang = k * math.pi / 4 - math.pi / 2
            fade = (k - head) % 8  # 0 = brightest
            col = lerp_colour(OUTLINE, (214, 224, 238), fade / 7)
            r = 2 if fade else 3
            pygame.draw.circle(
                surface, col,
                (int(spin_c[0] + math.cos(ang) * 7), int(spin_c[1] + math.sin(ang) * 7)), r,
            )
        surface.blit(text_surf, text_surf.get_rect(midleft=(bubble.x + 28, bubble.y + 13)))

        # Progress bar inside the thought bubble
        bar_bg = pygame.Rect(bubble.x + 8, bubble.bottom - 10, bubble.w - 16, 5)
        pygame.draw.rect(surface, (214, 224, 238), bar_bg, border_radius=3)
        if frac > 0:
            fill_w = max(3, int(bar_bg.w * frac))
            pygame.draw.rect(
                surface,
                ACCENT_AMBER,
                pygame.Rect(bar_bg.x, bar_bg.y, fill_w, bar_bg.h),
                border_radius=3,
            )
        pygame.draw.rect(surface, OUTLINE, bar_bg, width=1, border_radius=3)

    def _draw_packet_pigeon(
        self,
        surface: pygame.Surface,
        viewport: pygame.Rect,
        edge: Edge,
        packet: Packet,
        dest: Node,
        index: int,
    ) -> None:
        start = edge.other(dest)
        sx, sy = self.node_pos(start, viewport)
        dx, dy = self.node_pos(dest, viewport)
        flight = min(1.0, self.since_step / PIGEON_FLIGHT_SECONDS)
        t = max(0.12, flight * 0.82 - index * 0.09)
        px = sx + (dx - sx) * t
        py = sy + (dy - sy) * t + math.sin(self.elapsed * 9.0 + packet.number) * 3.0

        # Ground/water drop shadow below flying pigeon
        pygame.draw.ellipse(surface, (18, 48, 76), (int(px) - 11, int(py) + 18, 22, 7))

        is_ack = self.sim.is_ack(packet)
        wing_frame = int((self.elapsed * 11.0 + packet.number) % 3)
        facing_right = dx >= sx
        pigeon_sprite = self.sprites.get_pigeon(is_ack, wing_frame, facing_right)

        # Gentle tilt toward flight angle
        angle_deg = -math.degrees(math.atan2(dy - sy, abs(dx - sx) + 1e-6)) * 0.35
        if not facing_right:
            angle_deg = -angle_deg
        angle_deg = max(-22.0, min(22.0, angle_deg))
        rotated = pygame.transform.rotozoom(pigeon_sprite, angle_deg, 1.0)
        pigeon_rect = rotated.get_rect(center=(int(px), int(py) - 2))
        surface.blit(rotated, pigeon_rect)

        # Route-colour badge on the carried packet so saved routes stand out
        if not is_ack:
            plan_col = self.plan_colour_for(packet)
            if plan_col is not None:
                badge_pos = (int(px), int(py) + 10)
                pygame.draw.circle(surface, OUTLINE, badge_pos, 5)
                pygame.draw.circle(surface, plan_col, badge_pos, 3)

    def _draw_pounces(self, surface: pygame.Surface, viewport: pygame.Rect) -> None:
        """Cats on failed links: leap in and catch the pigeons, sit on the link for
        CAT_STAY_TICKS ticks, then hop back into the sea after the last one."""
        keep = []
        for p in self.pounces:
            ticks_alive = self.sim.tick - p["tick"]
            leaving = ticks_alive >= CAT_STAY_TICKS
            if leaving and (ticks_alive > CAT_STAY_TICKS or self.since_step >= CAT_LEAP_SECONDS):
                continue  # gone
            keep.append(p)
        self.pounces = keep

        cat = self.sprites.get_cat(54)
        for p in self.pounces:
            age = self.elapsed - p["start"]
            ticks_alive = self.sim.tick - p["tick"]
            sx, sy = self.node_pos(p["src"], viewport)
            dx, dy = self.node_pos(p["dst"], viewport)
            length = math.hypot(dx - sx, dy - sy) or 1.0
            nx, ny = -(dy - sy) / length, (dx - sx) / length
            if ny < 0:
                nx, ny = -nx, -ny  # always come from below the link

            t0 = p["pigeons"][0][0]
            px, py = sx + (dx - sx) * t0, sy + (dy - sy) * t0
            sea = (px + nx * 70, py + ny * 70)

            if ticks_alive >= CAT_STAY_TICKS:
                # Jumping back out into the sea
                k = min(1.0, self.since_step / CAT_LEAP_SECONDS)
                cx = px + (sea[0] - px) * k
                cy = py + (sea[1] - py) * k - math.sin(k * math.pi) * 30
                scale = 1.0 - 0.6 * k
            else:
                leap = min(1.0, age / CAT_LEAP_SECONDS)
                if leap < 1.0:
                    # Pigeons still flapping where they were, unaware
                    for t, is_ack, num in p["pigeons"]:
                        qx, qy = sx + (dx - sx) * t, sy + (dy - sy) * t
                        frame = int((self.elapsed * 11.0 + num) % 3)
                        pigeon = self.sprites.get_pigeon(is_ack, frame, dx >= sx)
                        surface.blit(pigeon, pigeon.get_rect(center=(int(qx), int(qy) - 2)))
                cx = sea[0] + (px - sea[0]) * leap
                cy = sea[1] + (py - sea[1]) * leap - math.sin(leap * math.pi) * 38
                if leap >= 1.0:
                    cy = py - 6 + math.sin(self.elapsed * 3.0) * 2  # sitting, smug bob
                scale = 0.4 + 0.6 * leap

            img = pygame.transform.rotozoom(cat, 0, scale)
            pygame.draw.ellipse(surface, (18, 48, 76), (int(cx) - 18, int(py) + 16, 36, 9))
            surface.blit(img, img.get_rect(center=(int(cx), int(cy))))

            # Feather puff for each pigeon caught + one CHOMP! (just after landing)
            burst = (age - CAT_LEAP_SECONDS) / 0.8
            if 0.0 <= burst < 1.0 and ticks_alive < CAT_STAY_TICKS:
                for t, is_ack, num in p["pigeons"]:
                    qx, qy = sx + (dx - sx) * t, sy + (dy - sy) * t
                    for k in range(7):
                        ang = k * (2 * math.pi / 7) + num
                        r = 10 + burst * 34
                        fx = qx + math.cos(ang) * r
                        fy = qy + math.sin(ang) * r * 0.7 + burst * 14
                        size = max(2, int(7 * (1.0 - burst)) + 2)
                        feather = (170, 240, 200) if is_ack else (245, 248, 255)
                        box = (int(fx) - size, int(fy) - size // 2, size * 2, size)
                        pygame.draw.ellipse(surface, feather, box)
                        pygame.draw.ellipse(surface, OUTLINE, box, 1)
                if burst < 0.75:
                    n = len(p["pigeons"])
                    txt = self.font_heading.render("CHOMP!" if n == 1 else f"CHOMP x{n}!", True, OUTLINE)
                    tag = txt.get_rect(center=(int(px), int(py) - 40))
                    pygame.draw.rect(surface, ACCENT_AMBER, tag.inflate(10, 4), border_radius=6)
                    pygame.draw.rect(surface, OUTLINE, tag.inflate(10, 4), width=2, border_radius=6)
                    surface.blit(txt, tag)

    def _draw_inspector(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        draw_cartoon_panel(surface, rect, bg=PANEL_BG, radius=14, shadow_offset=4)

        x = rect.x + 16
        y = rect.y + 14
        w = rect.w - 32

        surface.blit(self.font_badge.render(self.level.name.upper(), True, ACCENT_AMBER), (x, y))
        y += 18

        # Saved routes, each with its own count (layout must match plan_rows())
        surface.blit(self.font_heading.render("ROUTES", True, TEXT_PRIMARY), (x, y))
        y += 22
        planned = sum(p.count for p in self.plans)
        summary = f"{planned} planned per send  ·  {len(self.sim.unsent)} unacked"
        surface.blit(self.font_small.render(summary, True, TEXT_DIM), (x, y))
        y += 18

        rows = self.plan_rows(rect)
        mouse = pygame.mouse.get_pos()
        for i, (plan, r) in enumerate(rows):
            row = r["row"]
            pygame.draw.rect(surface, PANEL_INNER, row, border_radius=8)
            pygame.draw.rect(surface, plan.colour, row, width=2, border_radius=8)
            pygame.draw.rect(surface, plan.colour, (row.x, row.y, 6, row.h), border_radius=3)
            title = self.font_heading.render(f"Route {i + 1}", True, plan.colour)
            surface.blit(title, (row.x + 12, row.y + 5))
            # (The A button is filled when this route has its own ack path.)
            sent = self.font_small.render(f"{plan.sent} sent", True, TEXT_DIM)
            surface.blit(sent, (row.x + 18 + title.get_width(), row.y + 8))

            old_clip = surface.get_clip()
            surface.set_clip(pygame.Rect(row.x + 12, row.y, r["minus"].x - row.x - 16, row.h))
            surface.blit(self.font_small.render(plan.label, True, TEXT_MUTED), (row.x + 12, row.y + 24))
            surface.set_clip(old_clip)

            for key, text in (("minus", "-"), ("plus", "+"), ("ack", "A"), ("remove", "x")):
                b = r[key]
                hover = b.collidepoint(mouse)
                accent = ACCENT_RED if key == "remove" else plan.colour
                active_ack = key == "ack" and (
                    plan.ack_route is not None or self.drawing_ack_for is plan
                )
                fill = plan.colour if active_ack else ((42, 60, 88) if hover else (26, 40, 62))
                pygame.draw.rect(surface, fill, b, border_radius=5)
                pygame.draw.rect(surface, accent, b, width=2, border_radius=5)
                t = self.font_heading.render(text, True, TEXT_PRIMARY)
                surface.blit(t, t.get_rect(center=b.center))
            count = self.font_heading.render(str(plan.count), True, TEXT_PRIMARY)
            surface.blit(count, count.get_rect(center=r["count"].center))

        if rows:
            y = rows[-1][1]["row"].bottom + 6
        if len(self.plans) > MAX_PLAN_ROWS:
            more = f"+{len(self.plans) - MAX_PLAN_ROWS} more (remove some to edit)"
            surface.blit(self.font_small.render(more, True, TEXT_DIM), (x, y))
            y += 18

        # The route currently being drawn
        y += 4
        drawing = len(self.route) > 1
        if self.drawing_ack_for is not None:
            idx = self.plans.index(self.drawing_ack_for) + 1
            heading = f"DRAWING ACK PATH FOR ROUTE {idx}"
        else:
            heading = f"DRAWING ROUTE {len(self.plans) + 1}" if drawing else "NEW ROUTE"
        surface.blit(self.font_heading.render(heading, True, TEXT_PRIMARY), (x, y))
        y += 20
        if self.drawing_ack_for is not None:
            route_str = " > ".join(n.name for n in self.ack_draw_route) + " > ..."
            y = self._draw_wrapped_text(surface, route_str, self.font_body, ACCENT_CYAN, x, y, w)
            hint = (
                f"Click from {self.level.dest.name} back to {self.level.source.name}. "
                "Right-click or A cancels."
            )
        elif drawing:
            route_str = " > ".join(n.name for n in self.route) + " > ..."
            y = self._draw_wrapped_text(surface, route_str, self.font_body, ACCENT_CYAN, x, y, w)
            hint = f"Click a glowing person; reach {self.level.dest.name} to save."
        else:
            hint = (
                f"Click people from {self.level.source.name} to {self.level.dest.name}; "
                "it saves automatically."
            )
        y = self._draw_wrapped_text(surface, hint, self.font_small, TEXT_DIM, x, y, w)
        y += 6
        pygame.draw.line(surface, PANEL_BORDER, (x, y), (rect.right - 16, y), 2)
        y += 12

        # Ack telemetry
        surface.blit(self.font_heading.render("DELIVERY TELEMETRY", True, TEXT_PRIMARY), (x, y))
        y += 22
        summary = (
            f"Delivered: {len(self.sim.delivered)}   Acked: {len(self.sim.acked)}"
            f"/{self.sim.num_packets}"
        )
        surface.blit(self.font_small.render(summary, True, ACCENT_GREEN), (x, y))
        y += 20

        summary = f"Waiting on ack: {len(self.sim.awaiting_ack)}   Overdue: {self.sim.timed_out}"
        surface.blit(self.font_small.render(summary, True, TEXT_MUTED), (x, y))
        y += 22

        surface.blit(self.font_small.render("Longest waiting:", True, TEXT_DIM), (x, y))
        y += 18
        waiting = sorted(self.sim.awaiting_ack.items(), key=lambda kv: kv[1])[:4]
        if not waiting:
            surface.blit(self.font_small.render("None", True, TEXT_DIM), (x, y))
            y += 18
        else:
            for num, sent_at in waiting:
                age = self.sim.tick - sent_at
                col = TEXT_PRIMARY if age <= self.sim.ack_timeout * 0.66 else EDGE_BUSY
                bar_w = min(1.0, age / self.sim.ack_timeout)
                surface.blit(self.font_small.render(f"#{num:<3} {age:3d}t", True, col), (x, y))
                bar_bg = pygame.Rect(x + 86, y + 4, w - 86, 8)
                pygame.draw.rect(surface, PANEL_INNER, bar_bg, border_radius=4)
                pygame.draw.rect(surface, OUTLINE, bar_bg, width=1, border_radius=4)
                fill_w = max(3, int((bar_bg.w - 2) * bar_w))
                pygame.draw.rect(
                    surface, col, pygame.Rect(bar_bg.x + 1, bar_bg.y + 1, fill_w, bar_bg.h - 2), border_radius=3
                )
                y += 18

        y += 8
        pygame.draw.line(surface, PANEL_BORDER, (x, y), (rect.right - 16, y), 2)
        y += 12

        y = self._draw_packet_grid(surface, rect, x, y, w)

        pygame.draw.line(surface, PANEL_BORDER, (x, y), (rect.right - 16, y), 2)
        y += 12

        # Node / Edge inspector
        self._reboot_btn_rect = None
        node = self.hovered_node or self.selected_node
        edge = None if node else (self.hovered_edge or self.selected_edge)
        if node is not None:
            role = (
                "Source"
                if node is self.level.source
                else ("Destination" if node is self.level.dest else "Relay")
            )
            surface.blit(self.font_heading.render(f"PERSON: {node.name}", True, TEXT_PRIMARY), (x, y))
            y += 22
            info = [
                f"Role: {role}",
                f"Processes: {node.process_rate:g} pigeons/tick",
                (
                    f"Inbox 0  ·  Working {node.stuck_count}  ·  Out 0"  # crashed: looks stuck
                    if node.is_down and not self.debug
                    else f"Inbox {len(node.inbox)}  ·  Working {len(node.processing)}  ·  Out {len(node.outbox)}"
                ),
                f"Airwave links: {len(node.edges)}",
            ]
            if self.debug:
                info.append(f"Debug status: {'DOWN' if node.is_down else 'ONLINE'}")
            for line in info:
                surface.blit(self.font_small.render(line, True, TEXT_MUTED), (x, y))
                y += 18

            # Reboot button for the clicked (selected) relay person
            sel = self.selected_node
            if sel is node and sel not in (self.level.source, self.level.dest) and not self.over:
                y += 4
                pending = sel.reboot_pending
                btn = Button(
                    pygame.Rect(x, y, w, 30),
                    "Reboot pending (next tick)" if pending else f"Reboot {sel.name}  (B)",
                    enabled=not pending,
                    accent=ACCENT_RED,
                )
                btn.draw(surface, self.font_body, btn.rect.collidepoint(mouse))
                if not pending:
                    self._reboot_btn_rect = btn.rect
                y += 38
                warn = "Fixes a crash only sometimes. Rebooting a healthy person knocks them offline."
                y = self._draw_wrapped_text(surface, warn, self.font_small, TEXT_DIM, x, y, w)
        elif edge is not None:
            surface.blit(
                self.font_heading.render(
                    f"AIRWAVE: {edge.node_a.name} <-> {edge.node_b.name}", True, TEXT_PRIMARY
                ),
                (x, y),
            )
            y += 22
            info = [
                f"Load: {len(edge.current_packets)} / {edge.capacity} pigeons per tick",
                f"Cat loss chance: {int(edge.fail_chance * 100)}%",
            ]
            for line in info:
                surface.blit(self.font_small.render(line, True, TEXT_MUTED), (x, y))
                y += 18

        # Controls footer pinned near bottom
        footer_y = rect.bottom - 104
        if footer_y > y + 8:
            pygame.draw.line(surface, PANEL_BORDER, (x, footer_y - 8), (rect.right - 16, footer_y - 8), 2)
            controls = [
                "Click people: draw a route  |  A: its ack path",
                "+/- or wheel: pigeons per send  |  chips: pick",
                "Space: send  |  Enter: step  |  P: play",
                "B: reboot person  |  Right-click: cancel",
            ]
            for i, line in enumerate(controls):
                surface.blit(self.font_small.render(line, True, TEXT_DIM), (x, footer_y + i * 20))

    def _draw_packet_grid(
        self, surface: pygame.Surface, rect: pygame.Rect, x: int, y: int, w: int
    ) -> int:
        """Grid of numbered pigeon chips coloured by status; click to pick specific ones."""
        picked = len(self.selected_packets)
        head = "PIGEONS" + (f"  ·  {picked} picked" if picked else "")
        surface.blit(self.font_heading.render(head, True, TEXT_PRIMARY), (x, y))
        y += 20
        legend = [("new", CHIP_UNSENT), ("sent", CHIP_INFLIGHT), ("delivered", CHIP_DELIVERED), ("acked", CHIP_ACKED)]
        lx = x
        for label, col in legend:
            pygame.draw.circle(surface, col, (lx + 5, y + 7), 5)
            pygame.draw.circle(surface, OUTLINE, (lx + 5, y + 7), 5, 1)
            t = self.font_small.render(label, True, TEXT_DIM)
            surface.blit(t, (lx + 13, y))
            lx += 20 + t.get_width()
        y += 20

        self._packet_grid_y = y
        chips = self._packet_chip_rects(rect)
        for num, chip in chips:
            status = self.sim.packets[num]
            if status.acked:
                col = CHIP_ACKED
            elif status.delivered:
                col = CHIP_DELIVERED
            elif status.times_sent:
                col = CHIP_INFLIGHT
            else:
                col = CHIP_UNSENT
            pygame.draw.rect(surface, col, chip, border_radius=6)
            overdue = (
                status.times_sent and not status.acked
                and self.sim.tick - status.last_sent >= self.sim.ack_timeout
            )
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
        hint = (
            "Space sends the picked pigeons down your routes."
            if picked
            else "Click chips to pick specific pigeons (e.g. to resend)."
        )
        y = self._draw_wrapped_text(surface, hint, self.font_small, TEXT_DIM, x, y, w)
        return y + 6

    def _draw_game_over(
        self,
        surface: pygame.Surface,
        size: tuple[int, int],
        btns: dict[str, Button],
        mouse_pos: tuple[int, int],
    ) -> None:
        w, h = size
        shade = pygame.Surface(size, pygame.SRCALPHA)
        shade.fill((10, 16, 26, 180))
        surface.blit(shade, (0, 0))

        card = pygame.Rect(w // 2 - 220, h // 2 - 130, 440, 275)
        draw_cartoon_panel(surface, card, bg=PANEL_BG, radius=16, shadow_offset=6)
        pygame.draw.rect(surface, ACCENT_CYAN, card.inflate(-6, -6), width=2, border_radius=13)

        lines = [
            (self.font_big, "Network Restored!", TEXT_PRIMARY, card.y + 44),
            (self.font_title, f"Finished in {self.sim.tick} ticks", ACCENT_AMBER, card.y + 100),
            (
                self.font_body,
                f"All {self.sim.num_packets} pigeons acked  ·  "
                f"{sum(s.times_sent for s in self.sim.packets.values())} sends in total",
                TEXT_MUTED,
                card.y + 140,
            ),
        ]
        for font, text, col, cy in lines:
            surf = font.render(text, True, col)
            surface.blit(surf, surf.get_rect(center=(w // 2, cy)))

        if "play_again" in btns:
            btn = btns["play_again"]
            btn.draw(surface, self.font_heading, btn.rect.collidepoint(mouse_pos))

    def _draw_wrapped_text(
        self,
        surface: pygame.Surface,
        text: str,
        font: pygame.font.Font,
        color: tuple[int, int, int],
        x: int,
        y: int,
        max_width: int,
    ) -> int:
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
