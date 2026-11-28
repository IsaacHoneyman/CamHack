from __future__ import annotations

import math
from dataclasses import dataclass, field

import pygame

from game.models import Edge, NetworkGraph, Node, TestPigeon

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
EDGE_HOVER = (130, 185, 245)
EDGE_ROUTE = (64, 212, 232)
EDGE_FAILED = (176, 66, 76)

NODE_RADIUS = 26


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
    proj_x = x1 + t * dx
    proj_y = y1 + t * dy
    return math.hypot(px - proj_x, py - proj_y)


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
class NetworkUI:
    """Interactive renderer and controller for the network graph UI."""

    graph: NetworkGraph
    route: list[str] = field(default_factory=list)
    hovered_node_id: str | None = None
    hovered_edge_id: str | None = None
    selected_node_id: str | None = None
    selected_edge_id: str | None = None
    pigeons: list[TestPigeon] = field(default_factory=list)
    elapsed: float = 0.0
    status_message: str = "Click a glowing neighbor to build a route from Ada."

    def __post_init__(self) -> None:
        pygame.font.init()
        self.font_title = pygame.font.SysFont("sans", 22, bold=True)
        self.font_heading = pygame.font.SysFont("sans", 16, bold=True)
        self.font_body = pygame.font.SysFont("sans", 14)
        self.font_small = pygame.font.SysFont("sans", 12)
        self.font_badge = pygame.font.SysFont("sans", 11, bold=True)
        self.reset_route()

    def reset_route(self) -> None:
        src = self.graph.source_node()
        self.route = [src.id] if src else []
        self.selected_node_id = src.id if src else None
        self.selected_edge_id = None
        if src:
            self.status_message = f"Route starts at {src.name}. Click a connected node to extend."

    def layout_rects(self, width: int, height: int) -> tuple[pygame.Rect, pygame.Rect, pygame.Rect]:
        top_bar = pygame.Rect(16, 12, width - 32, 56)
        panel_w = min(310, max(250, int(width * 0.25)))
        viewport = pygame.Rect(16, 80, width - panel_w - 44, height - 96)
        inspector = pygame.Rect(viewport.right + 12, 80, panel_w, height - 96)
        return top_bar, viewport, inspector

    def buttons(self, top_bar: pygame.Rect, inspector: pygame.Rect) -> dict[str, Button]:
        send_rect = pygame.Rect(top_bar.right - 252, top_bar.y + 11, 126, 34)
        reset_rect = pygame.Rect(top_bar.right - 116, top_bar.y + 11, 102, 34)
        can_send = len(self.route) >= 2
        btns = {
            "send": Button(send_rect, "Send Pigeon", enabled=can_send, accent=ACCENT_GREEN),
            "reset": Button(reset_rect, "Reset Route", enabled=True, accent=ACCENT_AMBER),
        }
        if self.selected_node_id or self.selected_edge_id:
            fail_rect = pygame.Rect(inspector.x + 16, inspector.bottom - 52, inspector.w - 32, 36)
            can_fail = True
            if self.selected_node_id:
                node = self.graph.nodes[self.selected_node_id]
                if node.role in ("source", "destination"):
                    can_fail = False
            btns["toggle_fail"] = Button(
                fail_rect,
                "Toggle Failure (F)",
                enabled=can_fail,
                accent=ACCENT_RED,
            )
        return btns

    def node_pos(self, node: Node, viewport: pygame.Rect) -> tuple[float, float]:
        pad_x = 46
        pad_y = 46
        usable_w = max(1, viewport.w - pad_x * 2)
        usable_h = max(1, viewport.h - pad_y * 2)
        return (
            viewport.x + pad_x + node.x * usable_w,
            viewport.y + pad_y + node.y * usable_h,
        )

    def hit_test(
        self, pos: tuple[int, int], viewport: pygame.Rect
    ) -> tuple[str | None, str | None]:
        mx, my = pos
        if not viewport.collidepoint(mx, my):
            return None, None

        for node in self.graph.nodes.values():
            nx, ny = self.node_pos(node, viewport)
            if math.hypot(mx - nx, my - ny) <= NODE_RADIUS + 6:
                return node.id, None

        best_edge_id: str | None = None
        best_dist = 11.0
        for edge in self.graph.edges:
            u = self.graph.nodes[edge.u]
            v = self.graph.nodes[edge.v]
            ux, uy = self.node_pos(u, viewport)
            vx, vy = self.node_pos(v, viewport)
            d = dist_point_to_segment(mx, my, ux, uy, vx, vy)
            if d < best_dist:
                best_dist = d
                best_edge_id = edge.id
        return None, best_edge_id

    def valid_next_nodes(self) -> set[str]:
        if not self.route:
            return set()
        tail = self.route[-1]
        tail_node = self.graph.nodes[tail]
        if tail_node.role == "destination":
            return set()
        valid: set[str] = set()
        for edge in self.graph.edges_for(tail):
            if edge.status == "failed":
                continue
            other_id = edge.other(tail)
            if other_id and other_id not in self.route:
                if self.graph.nodes[other_id].status != "failed":
                    valid.add(other_id)
        return valid

    def route_edges(self) -> set[str]:
        ids: set[str] = set()
        for a, b in zip(self.route, self.route[1:]):
            edge = self.graph.get_edge(a, b)
            if edge:
                ids.add(edge.id)
        return ids

    def send_test_pigeon(self) -> None:
        if len(self.route) < 2:
            self.status_message = "Select at least two connected nodes to send a pigeon."
            return
        self.pigeons.append(TestPigeon(route=list(self.route)))
        start_name = self.graph.nodes[self.route[0]].name
        end_name = self.graph.nodes[self.route[-1]].name
        self.status_message = f"Pigeon dispatched from {start_name} toward {end_name}."

    def toggle_selected_failure(self) -> None:
        if self.selected_node_id:
            node = self.graph.nodes[self.selected_node_id]
            if node.role in ("source", "destination"):
                self.status_message = "Source and destination nodes stay online."
                return
            node.status = "failed" if node.status != "failed" else "healthy"
            self.status_message = f"{node.name} is now {node.status}."
        elif self.selected_edge_id:
            for edge in self.graph.edges:
                if edge.id == self.selected_edge_id:
                    edge.status = "failed" if edge.status != "failed" else "healthy"
                    u_name = self.graph.nodes[edge.u].name
                    v_name = self.graph.nodes[edge.v].name
                    self.status_message = f"Airwave {u_name}-{v_name} is now {edge.status}."
                    break

    def handle_event(self, event: pygame.event.Event, size: tuple[int, int]) -> None:
        top_bar, viewport, inspector = self.layout_rects(*size)
        btns = self.buttons(top_bar, inspector)

        if event.type == pygame.MOUSEMOTION:
            self.hovered_node_id, self.hovered_edge_id = self.hit_test(event.pos, viewport)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                for key, btn in btns.items():
                    if btn.enabled and btn.rect.collidepoint(event.pos):
                        if key == "send":
                            self.send_test_pigeon()
                        elif key == "reset":
                            self.reset_route()
                        elif key == "toggle_fail":
                            self.toggle_selected_failure()
                        return

                node_id, edge_id = self.hit_test(event.pos, viewport)
                if node_id:
                    self._handle_node_click(node_id)
                elif edge_id:
                    self.selected_edge_id = edge_id
                    self.selected_node_id = None
            elif event.button == 3:
                if len(self.route) > 1:
                    removed = self.graph.nodes[self.route.pop()].name
                    self.status_message = f"Removed {removed} from route."
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_r:
                self.reset_route()
            elif event.key == pygame.K_SPACE:
                self.send_test_pigeon()
            elif event.key == pygame.K_BACKSPACE and len(self.route) > 1:
                removed = self.graph.nodes[self.route.pop()].name
                self.status_message = f"Removed {removed} from route."
            elif event.key == pygame.K_f:
                self.toggle_selected_failure()

    def _handle_node_click(self, node_id: str) -> None:
        self.selected_node_id = node_id
        self.selected_edge_id = None
        node = self.graph.nodes[node_id]

        if not self.route:
            self.route = [node_id]
            self.status_message = f"Route started at {node.name}."
            return

        if len(self.route) > 1 and node_id == self.route[-1]:
            self.route.pop()
            self.status_message = f"Stepped back from {node.name}."
            return

        if node_id in self.valid_next_nodes():
            self.route.append(node_id)
            if node.role == "destination":
                self.status_message = (
                    f"Route complete ({len(self.route) - 1} hops)! Press Space or Send Pigeon."
                )
            else:
                self.status_message = f"Added {node.name} to route."
        else:
            self.status_message = f"Inspecting {node.name} ({node.process_time:.1f}s proc time)."

    def update(self, dt: float) -> None:
        self.elapsed += dt
        for edge in self.graph.edges:
            edge.active_load = 0
        for node in self.graph.nodes.values():
            node.queue_count = 0

        active_pigeons: list[TestPigeon] = []
        for pigeon in self.pigeons:
            if pigeon.delivered or pigeon.hop_index >= len(pigeon.route) - 1:
                continue

            curr_id = pigeon.route[pigeon.hop_index]
            next_id = pigeon.route[pigeon.hop_index + 1]
            curr_node = self.graph.nodes[curr_id]
            edge = self.graph.get_edge(curr_id, next_id)
            if edge is None or edge.status == "failed" or curr_node.status == "failed":
                self.status_message = "A pigeon was lost due to a failed node or airwave!"
                continue

            if pigeon.processing_remaining > 0.0:
                pigeon.processing_remaining = max(0.0, pigeon.processing_remaining - dt)
                curr_node.queue_count += 1
            else:
                edge.active_load += 1
                pigeon.edge_progress += dt / max(0.2, edge.travel_time)
                if pigeon.edge_progress >= 1.0:
                    pigeon.edge_progress = 0.0
                    pigeon.hop_index += 1
                    if pigeon.hop_index >= len(pigeon.route) - 1:
                        pigeon.delivered = True
                        dest_name = self.graph.nodes[next_id].name
                        self.status_message = f"Pigeon delivered to {dest_name}!"
                        continue
                    arrived = self.graph.nodes[pigeon.route[pigeon.hop_index]]
                    pigeon.processing_remaining = arrived.process_time
            active_pigeons.append(pigeon)

        self.pigeons = active_pigeons

    def draw(self, surface: pygame.Surface) -> None:
        width, height = surface.get_size()
        surface.fill(BG_COLOR)
        top_bar, viewport, inspector = self.layout_rects(width, height)
        btns = self.buttons(top_bar, inspector)
        mouse_pos = pygame.mouse.get_pos()

        self._draw_top_bar(surface, top_bar, btns, mouse_pos)
        self._draw_viewport(surface, viewport)
        self._draw_inspector(surface, inspector, btns, mouse_pos)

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
        surface.blit(title, (rect.x + 16, rect.y + 8))

        sub = self.font_small.render(self.status_message, True, ACCENT_CYAN)
        surface.blit(sub, (rect.x + 16, rect.y + 34))

        for key in ("send", "reset"):
            btn = btns[key]
            btn.draw(surface, self.font_body, btn.rect.collidepoint(mouse_pos))

    def _draw_viewport(self, surface: pygame.Surface, viewport: pygame.Rect) -> None:
        pygame.draw.rect(surface, VIEWPORT_BG, viewport, border_radius=10)
        pygame.draw.rect(surface, PANEL_BORDER, viewport, width=1, border_radius=10)

        old_clip = surface.get_clip()
        surface.set_clip(viewport)

        # Subtle coordinate grid
        step = 48
        for gx in range(viewport.x + step, viewport.right, step):
            pygame.draw.line(surface, GRID_COLOR, (gx, viewport.y), (gx, viewport.bottom), 1)
        for gy in range(viewport.y + step, viewport.bottom, step):
            pygame.draw.line(surface, GRID_COLOR, (viewport.x, gy), (viewport.right, gy), 1)

        # Coastal wave arcs on the left side as subtle theme cue
        for r in (120, 180, 240):
            arc_rect = pygame.Rect(viewport.x - r, viewport.centery - r, r * 2, r * 2)
            pygame.draw.arc(surface, (28, 52, 78), arc_rect, -0.7, 0.7, 2)

        route_edge_ids = self.route_edges()
        valid_next = self.valid_next_nodes()

        for edge in self.graph.edges:
            self._draw_edge(surface, viewport, edge, edge.id in route_edge_ids)

        for node in self.graph.nodes.values():
            self._draw_node(surface, viewport, node, node.id in valid_next)

        for pigeon in self.pigeons:
            self._draw_pigeon(surface, viewport, pigeon)

        surface.set_clip(old_clip)

    def _draw_edge(
        self, surface: pygame.Surface, viewport: pygame.Rect, edge: Edge, in_route: bool
    ) -> None:
        u = self.graph.nodes[edge.u]
        v = self.graph.nodes[edge.v]
        ux, uy = self.node_pos(u, viewport)
        vx, vy = self.node_pos(v, viewport)

        is_hovered = edge.id == self.hovered_edge_id
        is_selected = edge.id == self.selected_edge_id

        if edge.status == "failed":
            color = EDGE_FAILED
        elif in_route:
            color = EDGE_ROUTE
        elif is_selected or is_hovered:
            color = EDGE_HOVER
        else:
            color = EDGE_IDLE

        width = 2 + min(4, edge.capacity)
        if in_route:
            width += 2

        if edge.status == "failed":
            self._draw_dashed_line(surface, color, (ux, uy), (vx, vy), width=2)
        else:
            pygame.draw.line(surface, color, (ux, uy), (vx, vy), width)
            self._draw_airwave_pulses(surface, (ux, uy), (vx, vy), color, in_route)

        # Midpoint capacity badge
        mx = (ux + vx) * 0.5
        my = (uy + vy) * 0.5
        label = f"{edge.active_load}/{edge.capacity}" if edge.active_load else f"cap {edge.capacity}"
        if edge.status == "failed":
            label = "DOWN"
        text = self.font_badge.render(label, True, TEXT_PRIMARY if in_route else TEXT_MUTED)
        pill = text.get_rect(center=(int(mx), int(my)))
        pill_bg = pill.inflate(10, 6)
        pygame.draw.rect(surface, (16, 24, 38), pill_bg, border_radius=6)
        pygame.draw.rect(surface, color, pill_bg, width=1, border_radius=6)
        surface.blit(text, pill)

    def _draw_dashed_line(
        self,
        surface: pygame.Surface,
        color: tuple[int, int, int],
        start: tuple[float, float],
        end: tuple[float, float],
        width: int = 2,
        dash_len: float = 10.0,
    ) -> None:
        dx = end[0] - start[0]
        dy = end[1] - start[1]
        total = math.hypot(dx, dy)
        if total <= 1:
            return
        steps = int(total // (dash_len * 2))
        for i in range(steps + 1):
            t0 = (i * 2 * dash_len) / total
            t1 = min(1.0, ((i * 2 + 1) * dash_len) / total)
            p0 = (start[0] + dx * t0, start[1] + dy * t0)
            p1 = (start[0] + dx * t1, start[1] + dy * t1)
            pygame.draw.line(surface, color, p0, p1, width)

    def _draw_airwave_pulses(
        self,
        surface: pygame.Surface,
        start: tuple[float, float],
        end: tuple[float, float],
        color: tuple[int, int, int],
        in_route: bool,
    ) -> None:
        dx = end[0] - start[0]
        dy = end[1] - start[1]
        length = math.hypot(dx, dy)
        if length < 1:
            return
        ux, uy = dx / length, dy / length
        nx, ny = -uy, ux

        count = 3 if in_route else 2
        speed = 0.45 if in_route else 0.22
        for i in range(count):
            t = (self.elapsed * speed + i / count) % 1.0
            if t < 0.14 or t > 0.86:
                continue
            cx = start[0] + dx * t
            cy = start[1] + dy * t
            span = 6 if in_route else 4
            p1 = (cx + nx * span - ux * 3, cy + ny * span - uy * 3)
            p2 = (cx + ux * 3, cy + uy * 3)
            p3 = (cx - nx * span - ux * 3, cy - ny * span - uy * 3)
            pygame.draw.lines(surface, color, False, [p1, p2, p3], 2)

    def _draw_node(
        self, surface: pygame.Surface, viewport: pygame.Rect, node: Node, is_valid_next: bool
    ) -> None:
        cx, cy = self.node_pos(node, viewport)
        pos = (int(cx), int(cy))

        in_route = node.id in self.route
        is_hovered = node.id == self.hovered_node_id
        is_selected = node.id == self.selected_node_id

        if node.status == "failed":
            ring_color = ACCENT_RED
        elif node.role == "source":
            ring_color = ACCENT_GREEN
        elif node.role == "destination":
            ring_color = ACCENT_AMBER
        elif in_route:
            ring_color = ACCENT_CYAN
        else:
            ring_color = ACCENT_BLUE

        # Pulsing ring for valid next routing hops
        if is_valid_next:
            pulse = 4 + int(3 * math.sin(self.elapsed * 5.0))
            pygame.draw.circle(surface, ACCENT_CYAN, pos, NODE_RADIUS + pulse, width=2)

        if is_selected or is_hovered:
            pygame.draw.circle(surface, TEXT_PRIMARY, pos, NODE_RADIUS + 4, width=2)

        fill_color = (42, 24, 30) if node.status == "failed" else (24, 37, 56)
        pygame.draw.circle(surface, fill_color, pos, NODE_RADIUS)
        pygame.draw.circle(surface, ring_color, pos, NODE_RADIUS, width=3)

        # Person silhouette inside the node
        icon_color = ACCENT_RED if node.status == "failed" else TEXT_PRIMARY
        pygame.draw.circle(surface, icon_color, (pos[0], pos[1] - 7), 6)
        shoulder_rect = pygame.Rect(pos[0] - 11, pos[1] + 1, 22, 16)
        pygame.draw.arc(surface, icon_color, shoulder_rect, 0.15, math.pi - 0.15, 3)

        # Role tag above node
        if node.role in ("source", "destination"):
            tag = "SRC" if node.role == "source" else "DST"
            tag_surf = self.font_badge.render(tag, True, BG_COLOR)
            tag_rect = tag_surf.get_rect(center=(pos[0], pos[1] - NODE_RADIUS - 11))
            pygame.draw.rect(surface, ring_color, tag_rect.inflate(8, 4), border_radius=4)
            surface.blit(tag_surf, tag_rect)

        # Name and processing time below node
        name_surf = self.font_body.render(f"{node.id} · {node.name}", True, TEXT_PRIMARY)
        name_rect = name_surf.get_rect(center=(pos[0], pos[1] + NODE_RADIUS + 14))
        surface.blit(name_surf, name_rect)

        proc_text = "DOWN" if node.status == "failed" else f"{node.process_time:.1f}s"
        proc_color = ACCENT_RED if node.status == "failed" else TEXT_MUTED
        proc_surf = self.font_badge.render(proc_text, True, proc_color)
        proc_rect = proc_surf.get_rect(center=(pos[0], pos[1] + NODE_RADIUS + 30))
        surface.blit(proc_surf, proc_rect)

    def _draw_pigeon(
        self, surface: pygame.Surface, viewport: pygame.Rect, pigeon: TestPigeon
    ) -> None:
        if pigeon.hop_index >= len(pigeon.route) - 1:
            return
        u = self.graph.nodes[pigeon.route[pigeon.hop_index]]
        v = self.graph.nodes[pigeon.route[pigeon.hop_index + 1]]
        ux, uy = self.node_pos(u, viewport)
        vx, vy = self.node_pos(v, viewport)

        t = 0.0 if pigeon.processing_remaining > 0 else pigeon.edge_progress
        px = ux + (vx - ux) * t
        py = uy + (vy - uy) * t

        # Simple stylized pigeon (body, wing, packet)
        flap = math.sin(self.elapsed * 18.0) * 5.0
        pygame.draw.ellipse(surface, (235, 242, 250), (int(px) - 8, int(py) - 5, 16, 10))
        pygame.draw.polygon(
            surface,
            (190, 210, 232),
            [(px - 2, py), (px - 8, py - 8 + flap), (px + 4, py - 2)],
        )
        # Tiny packet envelope carried underneath
        pygame.draw.rect(surface, ACCENT_AMBER, (int(px) - 4, int(py) + 3, 8, 5))

    def _draw_inspector(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        btns: dict[str, Button],
        mouse_pos: tuple[int, int],
    ) -> None:
        pygame.draw.rect(surface, PANEL_BG, rect, border_radius=10)
        pygame.draw.rect(surface, PANEL_BORDER, rect, width=1, border_radius=10)

        x = rect.x + 16
        y = rect.y + 16

        # Route summary card
        header = self.font_heading.render("ACTIVE ROUTE", True, TEXT_PRIMARY)
        surface.blit(header, (x, y))
        y += 26

        route_names = [self.graph.nodes[nid].name for nid in self.route]
        route_str = " -> ".join(route_names) if route_names else "(none)"
        y = self._draw_wrapped_text(surface, route_str, self.font_body, ACCENT_CYAN, x, y, rect.w - 32)
        y += 8

        est_time, min_cap = self._route_metrics()
        metrics_text = (
            f"Hops: {max(0, len(self.route) - 1)}   "
            f"Est. Time: {est_time:.1f}s   "
            f"Min Cap: {min_cap if min_cap is not None else '-'}"
        )
        m_surf = self.font_small.render(metrics_text, True, TEXT_MUTED)
        surface.blit(m_surf, (x, y))
        y += 28

        pygame.draw.line(surface, PANEL_BORDER, (x, y), (rect.right - 16, y), 1)
        y += 16

        # Selection inspector
        insp_id_node = self.hovered_node_id or self.selected_node_id
        insp_id_edge = None if insp_id_node else (self.hovered_edge_id or self.selected_edge_id)

        if insp_id_node and insp_id_node in self.graph.nodes:
            node = self.graph.nodes[insp_id_node]
            title = self.font_heading.render(f"PERSON: {node.name} ({node.id})", True, TEXT_PRIMARY)
            surface.blit(title, (x, y))
            y += 26
            lines = [
                f"Role: {node.role.title()}",
                f"Status: {node.status.upper()}",
                f"Processing time: {node.process_time:.1f}s / packet",
                f"Queued pigeons: {node.queue_count}",
                f"Airwave links: {len(self.graph.edges_for(node.id))}",
            ]
            for line in lines:
                surface.blit(self.font_body.render(line, True, TEXT_MUTED), (x, y))
                y += 22
        elif insp_id_edge:
            edge = next((e for e in self.graph.edges if e.id == insp_id_edge), None)
            if edge:
                u_name = self.graph.nodes[edge.u].name
                v_name = self.graph.nodes[edge.v].name
                title = self.font_heading.render(
                    f"AIRWAVE: {u_name} <-> {v_name}", True, TEXT_PRIMARY
                )
                surface.blit(title, (x, y))
                y += 26
                lines = [
                    f"Status: {edge.status.upper()}",
                    f"Capacity: {edge.active_load} / {edge.capacity} pigeons",
                    f"Flight time: {edge.travel_time:.1f}s",
                ]
                for line in lines:
                    surface.blit(self.font_body.render(line, True, TEXT_MUTED), (x, y))
                    y += 22
        else:
            title = self.font_heading.render("INSPECTOR", True, TEXT_PRIMARY)
            surface.blit(title, (x, y))
            y += 26
            surface.blit(
                self.font_body.render("Hover or click any person or airwave.", True, TEXT_MUTED),
                (x, y),
            )
            y += 24

        y += 14
        pygame.draw.line(surface, PANEL_BORDER, (x, y), (rect.right - 16, y), 1)
        y += 16

        ctrl_title = self.font_heading.render("CONTROLS", True, TEXT_PRIMARY)
        surface.blit(ctrl_title, (x, y))
        y += 24
        controls = [
            "Left-click glowing node: Add hop",
            "Right-click / Backspace: Undo hop",
            "Space: Send test pigeon",
            "R: Reset route",
            "F: Toggle selected failure",
        ]
        for line in controls:
            surface.blit(self.font_small.render(line, True, TEXT_MUTED), (x, y))
            y += 20

        if "toggle_fail" in btns:
            btn = btns["toggle_fail"]
            btn.draw(surface, self.font_body, btn.rect.collidepoint(mouse_pos))

    def _route_metrics(self) -> tuple[float, int | None]:
        if len(self.route) < 2:
            return 0.0, None
        total_time = 0.0
        min_cap: int | None = None
        for idx, (a, b) in enumerate(zip(self.route, self.route[1:])):
            edge = self.graph.get_edge(a, b)
            if edge:
                total_time += edge.travel_time
                min_cap = edge.capacity if min_cap is None else min(min_cap, edge.capacity)
            if idx > 0:
                total_time += self.graph.nodes[a].process_time
        return total_time, min_cap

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
