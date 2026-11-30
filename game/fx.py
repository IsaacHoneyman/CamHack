"""Full-screen polish for Pigeon Loss, drawn with solid shapes only (no see-through
layers, so it stays cheap in the browser build):

  - `Wipe`: the cloud wipe between screens. A scalloped cartoon cloud (a cream rim, then
    deep navy) sweeps in from the left with a flock of messenger birds riding its edge,
    covers the screen while the game switches level or screen underneath (`action`), shows
    a caption if there is one, then sweeps on off the right to reveal the new screen.
"""
from __future__ import annotations

import math

import pygame

OUTLINE = (20, 26, 38)
NAVY = (26, 40, 66)
CREAM = (255, 222, 140)
BIRDS = ("pigeon", "robin", "seagull", "kingfisher", "owl", "pelican", "duck", "puffin", "crow", "swift", "astro")

WIPE_IN = 0.42     # seconds for the cloud to cover the screen
WIPE_HOLD = 0.34   # extra seconds fully covered when there's a caption to read
WIPE_OUT = 0.5     # seconds for it to sweep on and uncover the new screen
RIM = 46           # width of the cream rim ahead of the navy
PUFF_GAP = 92      # spacing of the cloud puffs along its edge


def _ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


class Wipe:
    """One screen change behind a cloud. `action` runs once, the moment the screen is
    fully covered (update() calls `tick`); `caption` is (small line, big line) or None."""

    def __init__(self, start: float, action, caption: tuple[str, str] | None = None) -> None:
        self.start = start
        self.action = action
        self.caption = caption
        self.fired = False
        self.hold = WIPE_HOLD if caption else 0.06
        self.duration = WIPE_IN + self.hold + WIPE_OUT
        self._caption_art: pygame.Surface | None = None

    # ---- timing

    def tick(self, now: float) -> bool:
        """Run the action once the screen is covered. Returns True while still going."""
        age = now - self.start
        if not self.fired and age >= WIPE_IN:
            self.fired = True
            self.action()
        return age < self.duration

    def remaining(self, now: float) -> float:
        """Seconds until the new screen is fully uncovered."""
        return max(0.0, self.start + self.duration - now)

    # ---- drawing

    @staticmethod
    def _edge(y: float, base: float, t: float) -> float:
        return base + math.sin(y * 0.010 + t * 5.0) * 24 + math.sin(y * 0.027 - t * 7.0) * 10

    def opaque(self, now: float, width: int) -> bool:
        """Is the screen wholly hidden right now? (Then there's no need to draw it.)"""
        age = now - self.start
        span = width + 2 * (RIM + 140)
        if age < WIPE_IN + self.hold:
            return -RIM - 140 + span * _ease_in_out(age / WIPE_IN) - RIM - 130 > width
        back = -RIM - 140 + span * _ease_in_out((age - WIPE_IN - self.hold) / WIPE_OUT)
        return back + RIM + 130 < 0

    def _cloud(self, surface: pygame.Surface, base: float, t: float, colour, facing: int,
               band: float | None = None) -> None:
        """Fill everything behind a scalloped edge at x ~ `base`: facing +1 = the cloud is on
        the left with its puffs pointing right, -1 = on the right, puffs pointing left. With
        `band`, only that far behind the edge (the rim: the rest gets covered anyway)."""
        w, h = surface.get_size()
        puffs = []
        y = -PUFF_GAP * 1.5 + (t * 140) % PUFF_GAP  # from above the screen to below it
        k = int(t * 140 // PUFF_GAP)  # each puff keeps its size as they scroll down
        while y < h + PUFF_GAP * 1.5:
            r = 56 + 9 * math.sin(-k * 1.9 + 0.7)
            puffs.append((self._edge(y, base, t) - facing * r * 0.32, y, r))
            y += PUFF_GAP
            k -= 1
        far = -20 if facing > 0 else w + 20
        if band is not None:
            far = base - facing * band
        if all(x < -80 for x, _, _ in puffs) if facing > 0 else all(x > w + 80 for x, _, _ in puffs):
            return  # not on screen yet (or any more)
        for x, y, r in puffs:
            pygame.draw.circle(surface, OUTLINE, (x, y), r + 4)
        pygame.draw.polygon(surface, colour, [(far, puffs[0][1])] + [(x, y) for x, y, _ in puffs]
                            + [(far, puffs[-1][1])])
        for x, y, r in puffs:
            pygame.draw.circle(surface, colour, (x, y), r)

    def draw(self, surface: pygame.Surface, now: float, sprites, title_font, small_font) -> None:
        w, h = surface.get_size()
        age = now - self.start
        span = w + 2 * (RIM + 140)
        if age < WIPE_IN + self.hold:  # covering (then holding): the cloud's front edge sweeps in
            k = _ease_in_out(age / WIPE_IN)
            front = -RIM - 140 + span * k
            self._cloud(surface, front, age, CREAM, +1, band=RIM + 110)
            self._cloud(surface, front - RIM, age, NAVY, +1)
            bird_x = lambda y: self._edge(y, front, age) + 44  # noqa: E731
            covered = pygame.Rect(0, 0, max(0, int(front - RIM - 90)), h)
        else:  # uncovering: the cloud's back edge sweeps off to the right
            k = _ease_in_out((age - WIPE_IN - self.hold) / WIPE_OUT)
            back = -RIM - 140 + span * k
            self._cloud(surface, back, age, CREAM, -1, band=RIM + 110)
            self._cloud(surface, back + RIM, age, NAVY, -1)
            bird_x = lambda y: self._edge(y, back, age) + 10  # noqa: E731
            left = int(back + RIM + 90)
            covered = pygame.Rect(left, 0, max(0, w - left), h)
        if self.caption and covered.w > 0:
            self._draw_caption(surface, covered, title_font, small_font, now)
        self._draw_flock(surface, bird_x, now, sprites)

    def _draw_flock(self, surface, bird_x, now: float, sprites) -> None:
        h = surface.get_height()
        for k in range(7):
            y = h * (0.1 + 0.8 * k / 6) + math.sin(now * 5 + k * 1.3) * 12
            x = bird_x(y) + (k % 2) * 26
            if not -60 < x < surface.get_width() + 60:
                continue
            frame = int(now * 14 + k) % 3
            bird = _big_bird(sprites, BIRDS[k % len(BIRDS)], frame)
            surface.blit(bird, bird.get_rect(center=(int(x), int(y))))

    def _draw_caption(self, surface, covered: pygame.Rect, title_font, small_font, now: float) -> None:
        if self._caption_art is None:
            small, big = self.caption
            top = small_font.render(small, True, CREAM) if small else None
            main = _outlined(title_font, big, (255, 255, 255), OUTLINE, 4)
            art = pygame.Surface((max(main.get_width(), top.get_width() if top else 0),
                                  main.get_height() + (top.get_height() + 6 if top else 0)), pygame.SRCALPHA)
            y = 0
            if top:
                art.blit(top, top.get_rect(midtop=(art.get_width() // 2, 0)))
                y = top.get_height() + 6
            art.blit(main, main.get_rect(midtop=(art.get_width() // 2, y)))
            self._caption_art = art
        art = self._caption_art
        old = surface.get_clip()
        surface.set_clip(covered.clip(old) if old else covered)
        bob = math.sin(now * 3) * 4
        surface.blit(art, art.get_rect(center=(surface.get_width() // 2, int(surface.get_height() // 2 + bob))))
        surface.set_clip(old)


def _outlined(font, text: str, colour, outline, thick: int) -> pygame.Surface:
    top = font.render(text, True, colour)
    edge = font.render(text, True, outline)
    out = pygame.Surface((top.get_width() + thick * 2 + 6, top.get_height() + thick * 2 + 7), pygame.SRCALPHA)
    for dx, dy in ((-thick, 0), (thick, 0), (0, -thick), (0, thick), (thick + 3, thick + 4)):
        out.blit(edge, (thick + dx, thick + dy))
    out.blit(top, (thick, thick))
    return out


_BIRD_CACHE: dict = {}


def _big_bird(sprites, species: str, frame: int) -> pygame.Surface:
    """A messenger bird at 1.5x, scaled once and kept."""
    key = (id(sprites), species, frame)
    if key not in _BIRD_CACHE:
        bird = sprites.get_pigeon(False, frame, True, species)
        _BIRD_CACHE[key] = pygame.transform.smoothscale(bird, (bird.get_width() * 3 // 2, bird.get_height() * 3 // 2))
    return _BIRD_CACHE[key]
