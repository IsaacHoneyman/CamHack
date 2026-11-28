import sys

import pygame

from levels import level_one
from simulation import Simulation

WIDTH, HEIGHT = 1000, 700
NODE_RADIUS = 24
FPS = 60

BG = (18, 22, 30)
EDGE = (70, 80, 100)
EDGE_BUSY = (230, 140, 60)
ROUTE = (80, 160, 255)
NODE = (200, 205, 215)
NODE_SOURCE = (80, 160, 255)
NODE_DEST = (90, 210, 120)
NODE_DOWN_DEBUG = (200, 60, 60)
PACKET = (250, 210, 70)
ACK = (90, 230, 140)
TEXT = (225, 230, 240)
DIM = (130, 140, 160)

HELP = ("Click nodes to build a route from You to HQ  |  SPACE send  |  "
        "click a route node to cut back  |  right-click clear  |  R restart")


def lerp_colour(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Game:
    def __init__(self):
        self.font = pygame.font.SysFont(None, 24)
        self.small = pygame.font.SysFont(None, 18)
        self.big = pygame.font.SysFont(None, 56)
        self.reset()

    def reset(self):
        self.level = level_one()
        self.sim = Simulation(
            self.level.graph, self.level.source, self.level.dest,
            crash_rate=self.level.crash_rate,
            latency_threshold=self.level.latency_threshold,
        )
        self.route = [self.level.source]
        self.debug = False
        self.over = False

    @property
    def time_left(self):
        return max(0.0, self.level.duration - self.sim.time)

    # ---- input ----

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_r:
                self.reset()
            elif event.key == pygame.K_d:
                self.debug = not self.debug
            elif event.key == pygame.K_SPACE and not self.over:
                self.sim.send(self.route)
        elif event.type == pygame.MOUSEBUTTONDOWN and not self.over:
            if event.button == 3:
                self.route = [self.level.source]
            elif event.button == 1:
                self.click_node(self.level.graph.node_at(*event.pos, NODE_RADIUS))

    def click_node(self, node):
        if node is None:
            return
        if node in self.route:
            # Clicking the last node undoes it; clicking earlier cuts back to it.
            idx = self.route.index(node)
            if idx == len(self.route) - 1 and idx > 0:
                self.route.pop()
            else:
                self.route = self.route[:idx + 1]
        elif self.route[-1] is not self.level.dest and self.route[-1].edge_to(node):
            self.route.append(node)

    # ---- update ----

    def update(self, dt):
        if self.over:
            return
        self.sim.tick(dt)
        if self.time_left <= 0:
            self.over = True

    # ---- drawing ----

    def draw(self, screen):
        screen.fill(BG)
        g = self.level.graph
        route_edges = {a.edge_to(b) for a, b in zip(self.route, self.route[1:])}

        for edge in g.edges:
            load = len(edge.current_packets) / edge.capacity
            colour = ROUTE if edge in route_edges else lerp_colour(EDGE, EDGE_BUSY, load)
            width = 6 if edge in route_edges else 4
            pygame.draw.line(screen, colour, edge.node_a.pos, edge.node_b.pos, width)
            mx = (edge.node_a.x + edge.node_b.x) / 2
            my = (edge.node_a.y + edge.node_b.y) / 2
            label = self.small.render(f"{len(edge.current_packets)}/{edge.capacity}", True, DIM)
            screen.blit(label, label.get_rect(center=(mx, my - 10)))

        for edge in g.edges:
            for packet in edge.current_packets:
                colour = ACK if self.sim.is_ack(packet) else PACKET
                pygame.draw.circle(screen, colour, edge.position_of(packet), 6)

        for node in g.nodes.values():
            if node is self.level.source:
                colour = NODE_SOURCE
            elif node is self.level.dest:
                colour = NODE_DEST
            elif self.debug and node.is_down:
                colour = NODE_DOWN_DEBUG
            else:
                colour = NODE
            pygame.draw.circle(screen, colour, node.pos, NODE_RADIUS)
            if node in self.route:
                pygame.draw.circle(screen, ROUTE, node.pos, NODE_RADIUS + 4, 3)
            name = self.font.render(node.name, True, TEXT)
            screen.blit(name, name.get_rect(center=(node.x, node.y + NODE_RADIUS + 14)))
            if node.current_packets:
                q = self.small.render(str(len(node.current_packets)), True, BG)
                screen.blit(q, q.get_rect(center=node.pos))

        self.draw_hud(screen)
        if self.over:
            self.draw_game_over(screen)

    def draw_hud(self, screen):
        s = self.sim
        top = (f"{self.level.name}    Time {self.time_left:5.1f}s    Score {s.score}    "
               f"Sent {s.sent}    Acked {s.acked}    Timed out {s.timed_out}")
        screen.blit(self.font.render(top, True, TEXT), (16, 12))

        if s.last_ack:
            num, latency, pts = s.last_ack
            msg = f"Ack #{num} back in {latency:.1f}s  (+{pts})"
            screen.blit(self.small.render(msg, True, ACK), (16, 40))

        waiting = sorted(s.awaiting_ack.items(), key=lambda kv: kv[1])[:8]
        x = WIDTH - 190
        screen.blit(self.small.render("Awaiting ack:", True, DIM), (x, 40))
        for i, (num, sent_at) in enumerate(waiting):
            age = s.time - sent_at
            colour = TEXT if age <= self.level.latency_threshold else EDGE_BUSY
            line = self.small.render(f"#{num:<4} {age:5.1f}s", True, colour)
            screen.blit(line, (x, 58 + i * 16))

        route_ok = s.valid_route(self.route)
        route_txt = " > ".join(n.name for n in self.route)
        colour = ROUTE if route_ok else DIM
        screen.blit(self.font.render(f"Route: {route_txt}", True, colour), (16, HEIGHT - 52))
        screen.blit(self.small.render(HELP, True, DIM), (16, HEIGHT - 24))

    def draw_game_over(self, screen):
        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 170))
        screen.blit(shade, (0, 0))
        s = self.sim
        lines = [
            (self.big, "Time's up!"),
            (self.font, f"Score {s.score}"),
            (self.font, f"{s.acked} of {s.sent} packets acknowledged"),
            (self.font, "Press R to play again"),
        ]
        y = HEIGHT // 2 - 80
        for font, text in lines:
            surf = font.render(text, True, TEXT)
            screen.blit(surf, surf.get_rect(center=(WIDTH // 2, y)))
            y += 50


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Pigeon Network")
    clock = pygame.time.Clock()
    game = Game()

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT or (
                    event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                pygame.quit()
                sys.exit()
            game.handle(event)

        dt = min(clock.tick(FPS) / 1000, 0.05)
        game.update(dt)
        game.draw(screen)
        pygame.display.flip()


if __name__ == "__main__":
    main()
