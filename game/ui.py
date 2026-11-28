from __future__ import annotations

import math
from dataclasses import dataclass, field

import pygame

from edge import Edge
from levels import Level
from node import Node
from packet import Packet
from simulation import Simulation

# Color palette — coastal radar / airwave theme
BG_COLOR = (14, 21, 33)
PANEL_BG = (20, 30, 46)
PANEL_BORDER = (43, 62, 90)
VIEWPORT_BG = (17, 26, 40)
GRID_COLOR = (28, 42, 64)

TEXT_PRIMARY = (232, 240, 250)
TEXT_MUTED = (148, 168, 194)
TEXT_DIM = (98, 118, 144)

ACCENT_CYAN = (64, 212, 232)
ACCENT_BLUE = (88, 156, 255)
ACCENT_GREEN = (74, 214, 138)
ACCENT_AMBER = (248, 190, 72)
ACCENT_RED = (238, 92, 102)

EDGE_IDLE = (72, 102, 138)
EDGE_BUSY = (240, 142, 64)
EDGE_HOVER = (130, 185, 245)
EDGE_ROUTE = (64, 212, 232)

NODE_RADIUS = 25

PIGEON_FLIGHT_SECONDS = 0.45   # how long the flight animation takes after a step
AUTO_STEP_SECONDS = 0.6        # time between ticks while auto-play is on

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


@dataclass
class Button:
    rect: pygame.Rect
    label: str
    enabled: bool = True
    accent: tuple[int, int, int] = ACCENT_BLUE

    def draw(self, surface: pygame.Surface, font: pygame.font.Font, hovered: bool) -> None:
        if not self.enabled:
            bg = (30, 42, 60)
            border = (48, 64, 88)
            fg = TEXT_DIM
        elif hovered:
            bg = tuple(min(255, c // 3 + 35) for c in self.accent)
            border = self.accent
            fg = TEXT_PRIMARY
        else:
            bg = tuple(c // 4 + 18 for c in self.accent)
            border = tuple(max(40, c - 30) for c in self.accent)
            fg = TEXT_PRIMARY

        pygame.draw.rect(surface, bg, self.rect, border_radius=8)
        pygame.draw.rect(surface, border, self.rect, width=1, border_radius=8)
        text_surf = font.render(self.label, True, fg)
        surface.blit(text_surf, text_surf.get_rect(center=self.rect.center))


@dataclass
class RoutePlan:
    """A saved route and how many pigeons to send down it each time you Send All."""

    nodes: list[Node]
    count: int
    colour: tuple[int, int, int]
    sent: int = 0

    @property
    def label(self) -> str:
        return " > ".join(n.name for n in self.nodes)


@dataclass
class NetworkGameUI:
    """Polished coastal-airwave UI wrapped around Isaac's Level and Simulation."""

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

    def __post_init__(self) -> None:
        pygame.font.init()
        self.font_big = pygame.font.SysFont("sans", 38, bold=True)
        self.font_title = pygame.font.SysFont("sans", 21, bold=True)
        self.font_heading = pygame.font.SysFont("sans", 15, bold=True)
        self.font_body = pygame.font.SysFont("sans", 14)
        self.font_small = pygame.font.SysFont("sans", 12)
        self.font_badge = pygame.font.SysFont("sans", 11, bold=True)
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
        self.status_message = (
            f"Click people from {self.level.source.name} to {self.level.dest.name} to draw a "
            "route. Draw as many as you like, set counts, then Send All."
        )
        self._compute_bounds()

    def clear_route(self) -> None:
        """Abandon the route currently being drawn."""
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
                "minus": pygame.Rect(row.right - 112, by, 24, 24),
                "count": pygame.Rect(row.right - 88, by, 34, 24),
                "plus": pygame.Rect(row.right - 54, by, 24, 24),
                "remove": pygame.Rect(row.right - 28, by, 24, 24),
            }))
        return rows

    def plan_colour_for(self, packet: Packet) -> tuple[int, int, int] | None:
        trip = self.sim.trips.get(packet)
        if trip is None:
            return None
        route = trip.route[::-1] if trip.is_ack else trip.route
        for plan in self.plans:
            if plan.nodes == route:
                return plan.colour
        return None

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
        top_bar = pygame.Rect(16, 12, width - 32, 62)
        panel_w = min(320, max(260, int(width * 0.25)))
        viewport = pygame.Rect(16, 86, width - panel_w - 44, height - 102)
        inspector = pygame.Rect(viewport.right + 12, 86, panel_w, height - 102)
        return top_bar, viewport, inspector

    def buttons(self, top_bar: pygame.Rect, size: tuple[int, int]) -> dict[str, Button]:
        planned = min(sum(p.count for p in self.plans), len(self.sim.unsent))
        can_send = planned > 0 and not self.over
        y = top_bar.y + 14
        r = top_bar.right
        btns = {
            "send": Button(pygame.Rect(r - 516, y, 134, 34), f"Send All ({planned})", enabled=can_send, accent=ACCENT_GREEN),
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
        pad_x = 58
        pad_y = 58
        usable_w = max(1, viewport.w - pad_x * 2)
        usable_h = max(1, viewport.h - pad_y * 2)
        nx = (node.x - min_x) / span_x
        ny = (node.y - min_y) / span_y
        return (viewport.x + pad_x + nx * usable_w, viewport.y + pad_y + ny * usable_h)

    def hit_test(
        self, pos: tuple[int, int], viewport: pygame.Rect
    ) -> tuple[Node | None, Edge | None]:
        mx, my = pos
        if not viewport.collidepoint(mx, my):
            return None, None

        for node in self.level.graph.nodes.values():
            nx, ny = self.node_pos(node, viewport)
            if math.hypot(mx - nx, my - ny) <= NODE_RADIUS + 6:
                return node, None

        best_edge: Edge | None = None
        best_dist = 11.0
        for edge in self.level.graph.edges:
            ux, uy = self.node_pos(edge.node_a, viewport)
            vx, vy = self.node_pos(edge.node_b, viewport)
            d = dist_point_to_segment(mx, my, ux, uy, vx, vy)
            if d < best_dist:
                best_dist = d
                best_edge = edge
        return None, best_edge

    def valid_next_nodes(self) -> set[Node]:
        if not self.route or self.route[-1] is self.level.dest or self.over:
            return set()
        tail = self.route[-1]
        return {n for n in tail.neighbours() if n not in self.route}

    def route_edges(self) -> set[Edge]:
        edges: set[Edge] = set()
        for a, b in zip(self.route, self.route[1:]):
            edge = a.edge_to(b)
            if edge is not None:
                edges.add(edge)
        return edges

    def send_all(self) -> None:
        """Send every saved route its count of pigeons (earlier routes get first pick)."""
        if self.over:
            return
        if not self.plans:
            self.status_message = (
                f"Draw a route first: click people from {self.level.source.name} "
                f"to {self.level.dest.name}."
            )
            return
        if not self.sim.unsent:
            self.status_message = "No pigeons left to send. Step until acks return or time out."
            return
        total = used = 0
        for plan in self.plans:
            n = self.sim.send(plan.nodes, plan.count)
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
                    if rects["remove"].collidepoint(event.pos):
                        self.remove_plan(plan)
                        return

                node, edge = self.hit_test(event.pos, viewport)
                if node is not None:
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
                    "Debug view ON (showing crashed nodes)." if self.debug else "Debug view OFF."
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

        # Branch from the earliest route node next to the clicked one. This extends
        # the route normally, and also lets you start a new route straight after
        # sending one (e.g. click a neighbour of the source) without clearing first.
        branch_idx = next(
            (
                i
                for i, r in enumerate(self.route)
                if r is not self.level.dest and r.edge_to(node) is not None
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
        pygame.draw.rect(surface, PANEL_BG, rect, border_radius=10)
        pygame.draw.rect(surface, PANEL_BORDER, rect, width=1, border_radius=10)

        title = self.font_title.render("PIGEON AIRWAVE NETWORK", True, TEXT_PRIMARY)
        surface.blit(title, (rect.x + 16, rect.y + 9))
        title_right = rect.x + 16 + title.get_width()

        # Compact live stats pills left of the action buttons
        stats = [
            ("TICK", str(self.sim.tick), ACCENT_CYAN),
            ("UNSENT", str(len(self.sim.unsent)), ACCENT_AMBER),
            ("ACKED", f"{len(self.sim.acked)}/{self.sim.num_packets}", ACCENT_GREEN),
        ]
        sx = btns["send"].rect.x - 14
        pills_left = sx
        for label, val, accent in reversed(stats):
            pill_w = 76
            sx -= pill_w
            if sx < title_right + 12:
                break
            pills_left = sx
            pill_rect = pygame.Rect(sx, rect.y + 11, pill_w, 40)
            pygame.draw.rect(surface, (15, 23, 36), pill_rect, border_radius=7)
            pygame.draw.rect(surface, PANEL_BORDER, pill_rect, width=1, border_radius=7)
            lbl_s = self.font_badge.render(label, True, TEXT_DIM)
            val_s = self.font_heading.render(val, True, accent)
            surface.blit(lbl_s, lbl_s.get_rect(centerx=pill_rect.centerx, top=pill_rect.y + 4))
            surface.blit(val_s, val_s.get_rect(centerx=pill_rect.centerx, top=pill_rect.y + 18))
            sx -= 8

        # Status line, clipped so long messages never run under the stat pills
        old_clip = surface.get_clip()
        surface.set_clip(pygame.Rect(rect.x + 16, rect.y + 32, pills_left - rect.x - 24, 20))
        sub = self.font_small.render(self.status_message, True, ACCENT_CYAN)
        surface.blit(sub, (rect.x + 16, rect.y + 36))
        surface.set_clip(old_clip)

        for key in ("send", "step", "play", "clear", "restart"):
            btn = btns[key]
            btn.draw(surface, self.font_body, btn.rect.collidepoint(mouse_pos))

    def _draw_viewport(self, surface: pygame.Surface, viewport: pygame.Rect) -> None:
        pygame.draw.rect(surface, VIEWPORT_BG, viewport, border_radius=10)
        pygame.draw.rect(surface, PANEL_BORDER, viewport, width=1, border_radius=10)

        old_clip = surface.get_clip()
        surface.set_clip(viewport)

        step = 48
        for gx in range(viewport.x + step, viewport.right, step):
            pygame.draw.line(surface, GRID_COLOR, (gx, viewport.y), (gx, viewport.bottom), 1)
        for gy in range(viewport.y + step, viewport.bottom, step):
            pygame.draw.line(surface, GRID_COLOR, (viewport.x, gy), (viewport.right, gy), 1)

        # Coastal tsunami wave arcs on the left side
        for r in (120, 185, 250):
            arc_rect = pygame.Rect(viewport.x - r, viewport.centery - r, r * 2, r * 2)
            pygame.draw.arc(surface, (28, 52, 78), arc_rect, -0.7, 0.7, 2)

        route_edges = self.route_edges()
        valid_next = self.valid_next_nodes()

        for edge in self.level.graph.edges:
            self._draw_edge(surface, viewport, edge, edge in route_edges)

        self._draw_plan_lanes(surface, viewport)

        for edge in self.level.graph.edges:
            self._draw_edge_label(surface, viewport, edge, edge in route_edges)

        for node in self.level.graph.nodes.values():
            self._draw_node(surface, viewport, node, node in valid_next)

        for edge in self.level.graph.edges:
            for i, (packet, dest) in enumerate(edge.in_transit):
                self._draw_packet_pigeon(surface, viewport, edge, packet, dest, i)

        surface.set_clip(old_clip)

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

        width = 2 + min(4, edge.capacity) + (2 if in_route else 0)
        pygame.draw.line(surface, color, (ux, uy), (vx, vy), width)

        # Direction-aware pulses along active route edges
        if in_route:
            for a, b in zip(self.route, self.route[1:]):
                if a.edge_to(b) is edge:
                    ax, ay = self.node_pos(a, viewport)
                    bx, by = self.node_pos(b, viewport)
                    self._draw_airwave_pulses(surface, (ax, ay), (bx, by), color, fast=True)
                    break
        else:
            self._draw_airwave_pulses(surface, (ux, uy), (vx, vy), color, fast=False)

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
        pill_bg = pill.inflate(10, 6)
        pygame.draw.rect(surface, (16, 24, 38), pill_bg, border_radius=6)
        pygame.draw.rect(surface, color, pill_bg, width=1, border_radius=6)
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
        speed = 0.45 if fast else 0.18
        for i in range(count):
            t = (self.elapsed * speed + i / count) % 1.0
            if t < 0.15 or t > 0.85:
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

        in_route = node in self.route
        is_hovered = node is self.hovered_node
        is_selected = node is self.selected_node

        if self.debug and node.is_down:
            ring_color = ACCENT_RED
        elif node is self.level.source:
            ring_color = ACCENT_GREEN
        elif node is self.level.dest:
            ring_color = ACCENT_AMBER
        elif in_route:
            ring_color = ACCENT_CYAN
        else:
            ring_color = ACCENT_BLUE

        if is_valid_next:
            pulse = 4 + int(3 * math.sin(self.elapsed * 5.0))
            pygame.draw.circle(surface, ACCENT_CYAN, pos, NODE_RADIUS + pulse, width=2)

        if is_selected or is_hovered:
            pygame.draw.circle(surface, TEXT_PRIMARY, pos, NODE_RADIUS + 4, width=2)

        fill_color = (48, 22, 28) if (self.debug and node.is_down) else (24, 37, 56)
        pygame.draw.circle(surface, fill_color, pos, NODE_RADIUS)
        pygame.draw.circle(surface, ring_color, pos, NODE_RADIUS, width=3)

        # Person silhouette inside node
        icon_color = ACCENT_RED if (self.debug and node.is_down) else TEXT_PRIMARY
        pygame.draw.circle(surface, icon_color, (pos[0], pos[1] - 6), 5)
        shoulder_rect = pygame.Rect(pos[0] - 10, pos[1] + 1, 20, 15)
        pygame.draw.arc(surface, icon_color, shoulder_rect, 0.15, math.pi - 0.15, 3)

        # Role tag above source / destination
        if node is self.level.source or node is self.level.dest:
            tag = "SRC" if node is self.level.source else "DST"
            tag_surf = self.font_badge.render(tag, True, BG_COLOR)
            tag_rect = tag_surf.get_rect(center=(pos[0], pos[1] - NODE_RADIUS - 11))
            pygame.draw.rect(surface, ring_color, tag_rect.inflate(8, 4), border_radius=4)
            surface.blit(tag_surf, tag_rect)

        # Processing progress arc around the node while working through a batch
        if node.processing:
            frac = min(1.0, node.progress / len(node.processing))
            arc_rect = pygame.Rect(0, 0, (NODE_RADIUS + 7) * 2, (NODE_RADIUS + 7) * 2)
            arc_rect.center = pos
            start = math.pi / 2
            pygame.draw.arc(surface, (40, 56, 80), arc_rect, 0, 2 * math.pi, 3)
            if frac > 0:
                pygame.draw.arc(surface, ACCENT_AMBER, arc_rect, start - 2 * math.pi * frac, start, 3)

        # Queue count badge on top-right of node if packets are waiting
        if node.current_packets:
            q_txt = self.font_badge.render(str(len(node.current_packets)), True, BG_COLOR)
            q_pos = (pos[0] + NODE_RADIUS - 3, pos[1] - NODE_RADIUS + 3)
            pygame.draw.circle(surface, ACCENT_AMBER, q_pos, 9)
            surface.blit(q_txt, q_txt.get_rect(center=q_pos))

        name_surf = self.font_body.render(node.name, True, TEXT_PRIMARY)
        surface.blit(name_surf, name_surf.get_rect(center=(pos[0], pos[1] + NODE_RADIUS + 14)))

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
        # Pigeons sent this tick fly out after each step and hover short of the
        # receiver until the next step lands them. Stagger so they don't stack.
        flight = min(1.0, self.since_step / PIGEON_FLIGHT_SECONDS)
        t = max(0.12, flight * 0.82 - index * 0.09)
        px = sx + (dx - sx) * t
        py = sy + (dy - sy) * t

        is_ack = self.sim.is_ack(packet)
        body_color = ACCENT_GREEN if is_ack else (236, 244, 255)
        wing_color = (140, 240, 180) if is_ack else (180, 206, 234)
        flap = math.sin(self.elapsed * 20.0 + packet.number) * 5.0

        facing = 1 if dx >= sx else -1
        pygame.draw.ellipse(surface, body_color, (int(px) - 8, int(py) - 5, 16, 10))
        pygame.draw.polygon(
            surface,
            wing_color,
            [
                (px - 2 * facing, py),
                (px - 8 * facing, py - 9 + flap),
                (px + 4 * facing, py - 2),
            ],
        )
        # Beak + carried packet envelope
        pygame.draw.polygon(
            surface,
            ACCENT_AMBER,
            [(px + 7 * facing, py - 2), (px + 11 * facing, py), (px + 7 * facing, py + 1)],
        )
        if not is_ack:
            envelope = self.plan_colour_for(packet) or ACCENT_AMBER
            pygame.draw.rect(surface, envelope, (int(px) - 5, int(py) + 3, 10, 6))

    def _draw_inspector(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        pygame.draw.rect(surface, PANEL_BG, rect, border_radius=10)
        pygame.draw.rect(surface, PANEL_BORDER, rect, width=1, border_radius=10)

        x = rect.x + 16
        y = rect.y + 14
        w = rect.w - 32

        surface.blit(self.font_badge.render(self.level.name.upper(), True, TEXT_DIM), (x, y))
        y += 18

        # Saved routes, each with its own count (layout must match plan_rows())
        surface.blit(self.font_heading.render("ROUTES", True, TEXT_PRIMARY), (x, y))
        y += 22
        planned = sum(p.count for p in self.plans)
        summary = f"{planned} planned per send  ·  {len(self.sim.unsent)} unsent"
        surface.blit(self.font_small.render(summary, True, TEXT_DIM), (x, y))
        y += 18

        rows = self.plan_rows(rect)
        mouse = pygame.mouse.get_pos()
        for i, (plan, r) in enumerate(rows):
            row = r["row"]
            pygame.draw.rect(surface, (15, 23, 36), row, border_radius=8)
            pygame.draw.rect(surface, plan.colour, row, width=1, border_radius=8)
            pygame.draw.rect(surface, plan.colour, (row.x, row.y, 5, row.h), border_radius=3)
            title = self.font_heading.render(f"Route {i + 1}", True, plan.colour)
            surface.blit(title, (row.x + 12, row.y + 5))
            sent = self.font_small.render(f"{plan.sent} sent", True, TEXT_DIM)
            surface.blit(sent, (row.x + 18 + title.get_width(), row.y + 8))

            old_clip = surface.get_clip()
            surface.set_clip(pygame.Rect(row.x + 12, row.y, r["minus"].x - row.x - 16, row.h))
            surface.blit(self.font_small.render(plan.label, True, TEXT_MUTED), (row.x + 12, row.y + 24))
            surface.set_clip(old_clip)

            for key, text in (("minus", "-"), ("plus", "+"), ("remove", "x")):
                b = r[key]
                hover = b.collidepoint(mouse)
                accent = ACCENT_RED if key == "remove" else plan.colour
                pygame.draw.rect(surface, (30, 44, 64) if hover else (22, 33, 50), b, border_radius=5)
                pygame.draw.rect(surface, accent, b, width=1, border_radius=5)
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
        heading = f"DRAWING ROUTE {len(self.plans) + 1}" if drawing else "NEW ROUTE"
        surface.blit(self.font_heading.render(heading, True, TEXT_PRIMARY), (x, y))
        y += 20
        if drawing:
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

        pygame.draw.line(surface, PANEL_BORDER, (x, y), (rect.right - 16, y), 1)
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

        summary = f"Timed out: {self.sim.timed_out}   In flight: {len(self.sim.awaiting_ack)}"
        surface.blit(self.font_small.render(summary, True, TEXT_MUTED), (x, y))
        y += 22

        surface.blit(self.font_small.render("Awaiting ACK:", True, TEXT_DIM), (x, y))
        y += 18
        waiting = sorted(self.sim.awaiting_ack.items(), key=lambda kv: kv[1])[:6]
        if not waiting:
            surface.blit(self.font_small.render("None", True, TEXT_DIM), (x, y))
            y += 18
        else:
            for num, sent_at in waiting:
                age = self.sim.tick - sent_at
                col = TEXT_PRIMARY if age <= self.sim.ack_timeout * 0.66 else EDGE_BUSY
                bar_w = min(1.0, age / self.sim.ack_timeout)
                surface.blit(self.font_small.render(f"#{num:<3} {age:3d}t", True, col), (x, y))
                bar_bg = pygame.Rect(x + 86, y + 4, w - 86, 7)
                pygame.draw.rect(surface, (15, 23, 36), bar_bg, border_radius=3)
                fill_w = max(2, int(bar_bg.w * bar_w))
                pygame.draw.rect(
                    surface, col, pygame.Rect(bar_bg.x, bar_bg.y, fill_w, bar_bg.h), border_radius=3
                )
                y += 18

        y += 8
        pygame.draw.line(surface, PANEL_BORDER, (x, y), (rect.right - 16, y), 1)
        y += 12

        # Node / Edge inspector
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
                f"Inbox {len(node.inbox)}  ·  Working {len(node.processing)}  ·  Out {len(node.outbox)}",
                f"Airwave links: {len(node.edges)}",
            ]
            if self.debug:
                info.append(f"Debug status: {'DOWN' if node.is_down else 'ONLINE'}")
            for line in info:
                surface.blit(self.font_small.render(line, True, TEXT_MUTED), (x, y))
                y += 18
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
            pygame.draw.line(surface, PANEL_BORDER, (x, footer_y - 8), (rect.right - 16, footer_y - 8), 1)
            controls = [
                "Click people: draw a route (saves at the end)",
                "+/- or wheel on a route: pigeons per send",
                "Space: Send All  |  Enter: step  |  P: play",
                "Backspace: undo  |  Right-click: stop drawing",
            ]
            for i, line in enumerate(controls):
                surface.blit(self.font_small.render(line, True, TEXT_DIM), (x, footer_y + i * 20))

    def _draw_game_over(
        self,
        surface: pygame.Surface,
        size: tuple[int, int],
        btns: dict[str, Button],
        mouse_pos: tuple[int, int],
    ) -> None:
        w, h = size
        shade = pygame.Surface(size, pygame.SRCALPHA)
        shade.fill((8, 12, 20, 185))
        surface.blit(shade, (0, 0))

        card = pygame.Rect(w // 2 - 210, h // 2 - 125, 420, 270)
        pygame.draw.rect(surface, PANEL_BG, card, border_radius=14)
        pygame.draw.rect(surface, ACCENT_CYAN, card, width=2, border_radius=14)

        lines = [
            (self.font_big, "Network Restored!", TEXT_PRIMARY, card.y + 42),
            (self.font_title, f"Finished in {self.sim.tick} ticks", ACCENT_AMBER, card.y + 98),
            (
                self.font_body,
                f"All {self.sim.num_packets} pigeons acked  ·  {self.sim.timed_out} timed out and resent",
                TEXT_MUTED,
                card.y + 138,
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
