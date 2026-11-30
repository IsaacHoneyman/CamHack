"""Title screen (shown on launch, with your best times) and the credits that roll
after the last level. The UI calls these while `ui.screen` is "title" or "credits"; the game
itself is untouched underneath.
"""
from __future__ import annotations

import math
import sys

import pygame

# Who made it. Edit freely.
CREDITS: list[tuple[str, str]] = [
    ("head", "Made at CamHack by"),
    ("name", "Lucas Alexandre Evans"),
    ("name", "Isaac James Honeyman"),
    ("gap", ""),
    ("head", "Starring"),
    ("name", "Pigeons, robins, seagulls, kingfishers, owls, pelicans, ducks, puffins, crows, swifts"),
    ("name", "...and space pigeons"),
    ("small", "...and the cats (boo)"),
    ("gap", ""),
    ("head", "Built with"),
    ("name", "Python + pygame-ce"),
    ("small", "Every sound and every 8-bit tune synthesized from scratch, every sprite drawn in code"),
    ("gap", ""),
    ("head", "With a little help from every LLM we could find"),
    ("name", "Claude"),
    ("name", "Gemini"),
    ("name", "Codex"),
    ("name", "ChatGPT"),
    ("name", "GitHub Copilot"),
    ("name", "Llama"),
    ("name", "Mistral"),
    ("name", "DeepSeek"),
    ("name", "Qwen"),
    ("name", "Grok"),
    ("name", "Perplexity"),
    ("name", "Microsoft Copilot"),
    ("name", "Kimi"),
    ("name", "GLM"),
    ("name", "Command R"),
    ("name", "Phi"),
    ("name", "Gemma"),
    ("name", "Falcon"),
    ("name", "Yi"),
    ("name", "Ernie"),
    ("name", "Nova"),
    ("name", "Jamba"),
    ("name", "Granite"),
    ("name", "OLMo"),
    ("name", "Nemotron"),
    ("name", "Pi"),
    ("name", "Character.AI"),
    ("name", "BLOOM"),
    ("name", "GPT-2 (for old times' sake)"),
    ("name", "ELIZA (emotional support)"),
    ("small", "...none of whom could find a single pigeon"),
    ("gap", ""),
    ("gap", ""),
    ("head", "Thanks for playing!"),
]
BIRDS = ("pigeon", "robin", "seagull", "kingfisher", "owl", "puffin", "pelican", "duck", "crow", "swift", "astro")
CREDITS_SPEED = 55.0  # pixels per second the credits scroll


def _ui_mod():
    from game import ui as ui_mod  # imported here: game.ui imports this module
    return ui_mod


def _outlined(font, text: str, colour, outline, thick: int = 4) -> pygame.Surface:
    """Big cartoon text with a chunky outline and drop shadow."""
    top = font.render(text, True, colour)
    edge = font.render(text, True, outline)
    out = pygame.Surface((top.get_width() + thick * 2 + 6, top.get_height() + thick * 2 + 7), pygame.SRCALPHA)
    for dx, dy in ((-thick, 0), (thick, 0), (0, -thick), (0, thick), (thick + 3, thick + 4)):
        out.blit(edge, (thick + dx, thick + dy))
    out.blit(top, (thick, thick))
    return out


def _flying_birds(ui, surface: pygame.Surface, count: int = 9, alpha: int = 255) -> None:
    """A flock of every level's messenger birds drifting across the screen."""
    w, h = surface.get_size()
    for k in range(count):
        speed = 70 + (k * 37) % 90
        x = (ui.elapsed * speed + k * 263) % (w + 240) - 120
        y = h * (0.12 + 0.76 * ((k * 0.381) % 1.0)) + math.sin(ui.elapsed * 1.7 + k) * 14
        frame = int((ui.elapsed * 11 + k * 2) % 3)
        bird = ui.sprites.get_pigeon(False, frame, True, BIRDS[k % len(BIRDS)])
        if alpha < 255:
            bird = bird.copy()
            bird.set_alpha(alpha)
        surface.blit(bird, bird.get_rect(center=(int(x), int(y))))


def _shade(surface: pygame.Surface, shade: int) -> None:
    surface.blit(_ui_mod().flat_overlay(surface.get_size(), (10, 16, 30), shade), (0, 0))


def _journey(ui) -> list[tuple]:
    """The credits' backdrops: every level's scenery in play order, then home (the title scene).
    Built once (it's asked every frame)."""
    if getattr(ui, "_journey_cache", None) is None:
        stops = []
        for make in ui.levels:
            lvl = make()
            stops.append((lvl.theme, lvl.name.replace(": ", "  ·  ")))
        ui._journey_cache = stops + [("title", "Home")]
    return ui._journey_cache


JOURNEY_FADE = 2.5  # seconds to crossfade from one level's scenery to the next


def _journey_backdrop(ui, surface: pygame.Surface) -> None:
    """Crossfade through the journey while the credits roll, captioning each place."""
    w, h = surface.get_size()
    stops = _journey(ui)
    per = max(6.0, ui.credits_length / len(stops))
    age = max(0.0, ui.elapsed - ui.credits_at)
    i = min(len(stops) - 1, int(age // per))
    into = age - i * per
    ui.draw_theme(surface, surface.get_rect(), stops[i][0], scenery_only=True)
    if i + 1 < len(stops) and into > per - JOURNEY_FADE:  # the next place fading in
        nxt = pygame.Surface((w, h))
        ui.draw_theme(nxt, nxt.get_rect(), stops[i + 1][0], scenery_only=True)
        nxt.set_alpha(int(255 * (into - (per - JOURNEY_FADE)) / JOURNEY_FADE))
        surface.blit(nxt, (0, 0))
    _shade(surface, 120)
    cap = stops[i + 1][1] if i + 1 < len(stops) and into > per - JOURNEY_FADE / 2 else stops[i][1]
    if getattr(ui, "_journey_label", (None,))[0] != cap:  # the caption, rendered once per place
        label = _outlined(ui.font_title, cap, (255, 255, 255), _ui_mod().OUTLINE, 2)
        label.set_alpha(200)
        ui._journey_label = (cap, label)
    label = ui._journey_label[1]
    surface.blit(label, label.get_rect(bottomleft=(28, h - 22)))


def _set_cursor(ui, hand: bool) -> None:
    want = pygame.SYSTEM_CURSOR_HAND if hand else pygame.SYSTEM_CURSOR_ARROW
    if want != ui._cursor or ui.elapsed - ui._cursor_set_at > 1.0:
        try:
            pygame.mouse.set_cursor(want)
        except pygame.error:
            pass
        ui._cursor, ui._cursor_set_at = want, ui.elapsed


# ---------------------------------------------------------------- title screen

def _scored_levels(ui) -> list:
    """(key, name, par) of every scored level (all but the tutorial), built once."""
    if getattr(ui, "_scored_levels_cache", None) is None:  # (asked every frame: build once)
        ui._scored_levels_cache = [(lvl.key, lvl.name, lvl.par_ticks) for lvl in
                                   (make() for make in ui.levels[ui._first_real_level():])]
    return ui._scored_levels_cache


def _level_birds(ui) -> list[str]:
    """Each scored level's messenger bird (shown on its row), built once."""
    if getattr(ui, "_level_birds_cache", None) is None:
        ui._level_birds_cache = [make().bird for make in ui.levels[ui._first_real_level():]]
    return ui._level_birds_cache


RUN_BOX = 92  # the big best-total number at the top of the best-times card
LOGO_TEXT = "Pigeon Loss"
LOGO_DONE = 1.35  # seconds into the title's entrance when the last letter has landed


def _title_layout(ui, w: int, h: int) -> tuple[int, int, pygame.Rect, int]:
    """(title y, tagline y, best-times card, buttons y): stacked so it all fits any screen
    (on short ones, e.g. 1366x768 laptops, it all moves up so the hint line stays on screen)."""
    title_y = int(h * 0.19)
    tag_y = title_y + int(h * 0.11)
    rows = len(_scored_levels(ui))
    card = pygame.Rect(0, 0, 560, RUN_BOX + 46 + rows * 30 + 10)
    card.midtop = (w // 2, tag_y + 26)
    over = card.bottom + 28 + 58 + 44 - h  # buttons and the hint line under the card
    if over > 0:
        lift = min(over, title_y - 92)
        title_y -= lift
        tag_y -= lift
        card.y -= lift
        if over > lift:  # still too tall: tuck the tagline closer under the logo
            squeeze = min(over - lift, int(h * 0.11) - 62)
            tag_y -= squeeze
            card.y -= squeeze
    return title_y, tag_y, card, card.bottom + 28


def _level_rows(ui, w: int, h: int) -> list[tuple[int, pygame.Rect]]:
    """(level index, clickable row) for each level in the best-times card."""
    card = _title_layout(ui, w, h)[2]
    first = ui._first_real_level()
    return [(first + k, pygame.Rect(card.x + 10, card.y + RUN_BOX + 39 + k * 30, card.w - 20, 28))
            for k in range(len(_scored_levels(ui)))]


def title_buttons(ui, size: tuple[int, int]) -> dict:
    m = _ui_mod()
    w, h = size
    y = _title_layout(ui, w, h)[3]
    bw, gap = 196, 16  # levels start from their rows in the best-times card
    x = w // 2 - (4 * bw + 3 * gap) // 2
    return {
        "tutorial": m.Button(pygame.Rect(x, y, bw, 58), "Tutorial", True, m.ACCENT_BLUE),
        "daily": m.Button(pygame.Rect(x + bw + gap, y, bw, 58), "Daily Flight", True, m.ACCENT_GREEN),
        "random": m.Button(pygame.Rect(x + 2 * (bw + gap), y, bw, 58), "Random Flight", True, (178, 108, 255)),
        "credits": m.Button(pygame.Rect(x + 3 * (bw + gap), y, bw, 58), "Credits", True, m.ACCENT_AMBER),
    }


def _small_badge(ui, surface: pygame.Surface, button: pygame.Rect, text: str, fill) -> None:
    """A little bobbing pill over a title button."""
    m = _ui_mod()
    t = ui.font_badge.render(text, True, m.OUTLINE)
    pill = t.get_rect(center=(button.centerx, button.y - 12)).inflate(14, 6)
    pill.move_ip(0, int(math.sin(ui.elapsed * 3 + 1.5) * 2))
    pygame.draw.rect(surface, m.PANEL_SHADOW, pill.move(0, 2), border_radius=8)
    pygame.draw.rect(surface, fill, pill, border_radius=8)
    pygame.draw.rect(surface, m.OUTLINE, pill, width=2, border_radius=8)
    surface.blit(t, t.get_rect(center=pill.center))


def _daily_badge(ui, surface: pygame.Surface, button: pygame.Rect, ta: float) -> None:
    """Over the Daily Flight button: today's date and your best on today's map (or NEW!)."""
    m = _ui_mod()
    builder = ui.daily_builder()
    day = builder.day
    rec = ui.records.levels.get(f"daily-{day.isoformat()}")
    if rec is not None and builder.done:
        stars = 3 if rec["ticks"] <= builder.par else 2 if rec["ticks"] <= builder.par * 1.5 else 1
        text = f"{day.strftime('%b').upper()} {day.day}  ·  BEST {rec['ticks']}  " + "\u2605" * stars
        fill = m.ACCENT_CYAN
    else:
        text = f"{day.strftime('%b').upper()} {day.day}  ·  NEW MAP TODAY!"
        fill = m.ACCENT_AMBER
    t = ui.font_badge.render(text, True, m.OUTLINE)
    pill = t.get_rect(center=(button.centerx, button.y - 12)).inflate(14, 6)
    bob = int(math.sin(ui.elapsed * 3) * 2)
    pill.move_ip(0, bob)
    pygame.draw.rect(surface, m.PANEL_SHADOW, pill.move(0, 2), border_radius=8)
    pygame.draw.rect(surface, fill, pill, border_radius=8)
    pygame.draw.rect(surface, m.OUTLINE, pill, width=2, border_radius=8)
    surface.blit(t, t.get_rect(center=pill.center))


def title_settings_button(ui, size: tuple[int, int]):
    m = _ui_mod()
    return m.Button(pygame.Rect(size[0] - 20 - 124, 20, 124, 42),
                    "Close" if ui.settings_open else "Settings", True,
                    m.ACCENT_CYAN if ui.settings_open else m.ACCENT_BLUE)


def _title_settings(ui, size: tuple[int, int]) -> dict:
    """The title's Settings button and, when open, its menu (sound, volume, Debug mode)."""
    btns = {"settings": title_settings_button(ui, size)}
    if ui.settings_open:
        btns.update(ui._settings_buttons(btns["settings"].rect, on_title=True))
    return btns


def _title_art(ui, angle: float, w: int) -> pygame.Surface:
    """The big wobbling "Pigeon Loss": outlined once, and each tilt (to 0.1 degree) rotated
    once and kept, instead of re-rendering and rotating it every frame."""
    cache = ui.__dict__.setdefault("_title_art_cache", {})
    if "base" not in cache:
        cache["base"] = _outlined(ui._big_font, "Pigeon Loss", _ui_mod().ACCENT_AMBER, _ui_mod().OUTLINE, 5)
    base = cache["base"]
    key = (round(angle, 1), w)
    if key not in cache:
        cache[key] = pygame.transform.rotozoom(base, key[0], min(1.0, (w - 80) / base.get_width()))
    return cache[key]


def _logo_letters(ui, w: int) -> tuple[list[tuple[pygame.Surface, int]], int, int]:
    """The logo as separate letters for its entrance: ([(letter art, x offset)], whole width,
    height), at the same size as `_title_art`. Built once per screen width."""
    cache = ui.__dict__.setdefault("_title_art_cache", {})
    key = ("letters", w)
    if key not in cache:
        m = _ui_mod()
        whole = _title_art(ui, 0.0, w)
        base_w = _outlined(ui._big_font, LOGO_TEXT, m.ACCENT_AMBER, m.OUTLINE, 5).get_width()
        scale = whole.get_width() / base_w
        letters = []
        for i, ch in enumerate(LOGO_TEXT):
            if ch == " ":
                continue
            art = _outlined(ui._big_font, ch, m.ACCENT_AMBER, m.OUTLINE, 5)
            if scale != 1.0:
                art = pygame.transform.rotozoom(art, 0, scale)
            letters.append((art, int(ui._big_font.size(LOGO_TEXT[:i])[0] * scale)))
        cache[key] = (letters, whole.get_width(), whole.get_height())
    return cache[key]


_ROW_BIRDS: dict = {}


def _row_bird(ui, species: str, frame: int) -> pygame.Surface:
    """A level's messenger bird at row size (scaled once and kept)."""
    key = (species, frame)
    if key not in _ROW_BIRDS:
        bird = ui.sprites.get_pigeon(False, frame, True, species)
        _ROW_BIRDS[key] = pygame.transform.smoothscale(bird, (bird.get_width() * 3 // 5, bird.get_height() * 3 // 5))
    return _ROW_BIRDS[key]


# The level preview's map colours, per backdrop (Level.theme): (ground, accent)
PREVIEW_COLOURS = {
    0: ((104, 178, 92), (78, 146, 74)), 1: ((236, 210, 152), (64, 156, 206)), 2: ((60, 90, 76), (44, 68, 60)),
    3: ((96, 116, 138), (70, 88, 108)), 4: ((84, 126, 164), (238, 150, 96)), 5: ((222, 232, 246), (180, 200, 228)),
    6: ((44, 82, 64), (34, 66, 52)), 7: ((60, 42, 46), (232, 98, 44)), 8: ((38, 24, 66), (120, 86, 200)),
    9: ((30, 32, 60), (74, 78, 112)), 10: ((150, 196, 240), (110, 182, 100)),
}
PREVIEW_W = 340


def _level_preview(ui, index: int, width: int = PREVIEW_W) -> pygame.Surface:
    """A card for the hovered level on the title: a little map of its network on its
    backdrop's colours, its tagline, size and par, and your best. Built once per level."""
    cache = ui.__dict__.setdefault("_preview_cache", {})
    rec = ui.records.levels.get(_scored_levels(ui)[index - ui._first_real_level()][0])  # (no level built per frame)
    key = (index, rec["ticks"] if rec else None, width)
    if key in cache:
        return cache[key]
    m = _ui_mod()
    lvl = ui.levels[index]()
    pad = 14
    map_r = pygame.Rect(pad, pad, width - 2 * pad, int(176 * width / PREVIEW_W))
    body_w = width - 2 * pad
    # text first, to know the card's height
    small, _, big = lvl.name.partition(": ")
    title = ui.font_tut_title.render(big or lvl.name, True, m.TEXT_PRIMARY)
    words, lines, line = lvl.tagline.split(), [], ""
    for word in words:
        cand = f"{line} {word}".strip()
        if ui.font_body.size(cand)[0] <= body_w:
            line = cand
        else:
            lines.append(line)
            line = word
    lines.append(line)
    hqs = len(lvl.dests)
    facts = (f"{lvl.num_packets} messages  ·  {len(lvl.graph.nodes)} people  ·  "
             f"{hqs} HQ{'s' if hqs != 1 else ''}  ·  {lvl.route_limit} routes")
    h = map_r.bottom + 10 + 12 + title.get_height() + 4 + len(lines) * (ui.font_body.get_linesize() + 1) + 6 + 20 + 36
    card = pygame.Surface((width, h + 6), pygame.SRCALPHA)
    box = pygame.Rect(0, 0, width, h)
    m.draw_cartoon_panel(card, box, bg=m.PANEL_BG, radius=16, shadow_offset=5)
    pygame.draw.rect(card, m.ACCENT_GREEN, box.inflate(-6, -6), width=3, border_radius=13)

    # the little map
    ground, accent = PREVIEW_COLOURS.get(lvl.theme, PREVIEW_COLOURS[0])
    pygame.draw.rect(card, ground, map_r, border_radius=10)
    rng = __import__("random").Random(lvl.key)
    if lvl.theme in (1,):  # the sea along the top
        pygame.draw.rect(card, accent, (map_r.x, map_r.y, map_r.w, 22), border_top_left_radius=10,
                         border_top_right_radius=10)
    elif lvl.theme == 4:  # sunset sky over the flood
        pygame.draw.rect(card, accent, (map_r.x, map_r.y, map_r.w, 26), border_top_left_radius=10,
                         border_top_right_radius=10)
    if lvl.theme == 9:  # rooftops: flat roofs dotted about, with a lit skylight each
        for _ in range(12):
            x, y = rng.uniform(map_r.x + 8, map_r.right - 24), rng.uniform(map_r.y + 8, map_r.bottom - 20)
            pygame.draw.rect(card, accent, (x, y, 16, 12), border_radius=2)
            pygame.draw.rect(card, (255, 214, 120), (x + 4, y + 3, 5, 4))
    elif lvl.theme == 10:  # sky: little floating islands
        for _ in range(9):
            x, y = rng.uniform(map_r.x + 10, map_r.right - 20), rng.uniform(map_r.y + 10, map_r.bottom - 14)
            pygame.draw.polygon(card, (126, 98, 84), [(x - 9, y), (x, y + 9), (x + 9, y)])
            pygame.draw.ellipse(card, accent, (x - 10, y - 3, 20, 7))
    for _ in range(36 if lvl.theme in (5, 8) else 0 if lvl.theme in (9, 10) else 14):  # snow / stars / tufts
        x, y = rng.uniform(map_r.x + 6, map_r.right - 6), rng.uniform(map_r.y + 30, map_r.bottom - 6)
        if lvl.theme in (5, 8):
            pygame.draw.circle(card, (255, 255, 255), (int(x), int(y)), 1)
        elif lvl.theme not in (1, 4, 7):
            pygame.draw.circle(card, accent, (int(x), int(y)), rng.randint(3, 6))
    if lvl.theme == 7:  # glowing cracks in the rock
        for _ in range(7):
            x, y = rng.uniform(map_r.x + 10, map_r.right - 40), rng.uniform(map_r.y + 10, map_r.bottom - 10)
            pygame.draw.line(card, (150, 60, 40), (x, y), (x + rng.uniform(14, 30), y + rng.uniform(-8, 8)), 2)
    xs = [n.x for n in lvl.graph.nodes.values()]
    ys = [n.y for n in lvl.graph.nodes.values()]
    inner = map_r.inflate(-36, -34)

    def at(node):
        return (inner.x + (node.x - min(xs)) / max(1, max(xs) - min(xs)) * inner.w,
                inner.y + (node.y - min(ys)) / max(1, max(ys) - min(ys)) * inner.h)
    for e in lvl.graph.edges:
        a, b = at(e.node_a), at(e.node_b)
        pygame.draw.line(card, m.OUTLINE, a, b, 2 + e.capacity + 2)
        pygame.draw.line(card, (226, 238, 252), a, b, 1 + e.capacity)
    for n in lvl.graph.nodes.values():
        x, y = at(n)
        col, r = ((m.ACCENT_GREEN, 8) if n is lvl.source else (m.ACCENT_AMBER, 8) if n in lvl.dests
                  else ((255, 255, 255), 5))
        pygame.draw.circle(card, m.OUTLINE, (int(x), int(y)), r + 2)
        pygame.draw.circle(card, col, (int(x), int(y)), r)
    for n, tag in [(lvl.source, "You")] + [(d, "HQ") for d in lvl.dests]:
        x, y = at(n)
        t = ui.font_badge.render(tag, True, m.OUTLINE)
        pill = t.get_rect(midtop=(int(x), int(y) + 11)).inflate(8, 2)
        pygame.draw.rect(card, (255, 252, 236), pill, border_radius=5)
        pygame.draw.rect(card, m.OUTLINE, pill, width=1, border_radius=5)
        card.blit(t, t.get_rect(center=pill.center))
    pygame.draw.rect(card, m.OUTLINE, map_r, width=2, border_radius=10)
    bird = _row_bird(ui, lvl.bird, 0)
    card.blit(bird, bird.get_rect(topleft=(map_r.x + 6, map_r.y + 5)))

    # the words
    y = map_r.bottom + 10
    card.blit(ui.font_badge.render(small.upper(), True, m.ACCENT_AMBER), (pad, y))
    y += 12
    card.blit(title, (pad, y))
    y += title.get_height() + 4
    for line in lines:
        card.blit(ui.font_body.render(line, True, m.TEXT_MUTED), (pad, y))
        y += ui.font_body.get_linesize() + 1
    y += 6
    card.blit(ui.font_small.render(facts, True, m.TEXT_DIM), (pad, y))
    y += 20
    par = lvl.par_ticks
    best = (f"Best {rec['ticks']} ticks  ·  par {par}" if rec else f"Not finished yet  ·  par {par} ticks")
    card.blit(ui.font_heading.render(best, True, m.ACCENT_CYAN if rec else m.TEXT_PRIMARY), (pad, y + 4))
    play = ui.font_heading.render("Click to play  ▶", True, m.ACCENT_GREEN)
    if ui.font_heading.size(best)[0] + play.get_width() + 14 <= body_w:  # (if there's room)
        card.blit(play, play.get_rect(topright=(width - pad, y + 4)))
    cache[key] = card
    return card


def _draw_preview(ui, surface: pygame.Surface, card_rect: pygame.Rect, hovered: int | None) -> None:
    """The hovered level's preview card, to the right of the best-times card (narrower on
    small screens, left out if there's no room); it slides in when a new row is hovered."""
    w, h = surface.get_size()
    if hovered is None:
        ui._preview_at = None
        return
    index = ui._first_real_level() + hovered
    if getattr(ui, "_preview_at", None) is None or ui._preview_at[0] != index:
        ui._preview_at = (index, ui.elapsed)
    room = min(w - 16 - card_rect.right - 24, card_rect.x - 24 - 16)
    if room < 250:
        return  # no room on this screen
    width = min(PREVIEW_W, room)
    art = _level_preview(ui, index, width)
    x, side = card_rect.right + 24, 1
    k = _ui_mod().ease_out_back((ui.elapsed - ui._preview_at[1]) / 0.25)
    y = max(12, min(h - art.get_height() - 12, card_rect.y + 40))
    surface.blit(art, (int(x + side * (1 - k) * 40), y))


def draw_title(ui, surface: pygame.Surface) -> None:
    m = _ui_mod()
    w, h = surface.get_size()
    ui.draw_theme(surface, surface.get_rect(), "title", scenery_only=True, shade=40)  # the title's own scene
    _flying_birds(ui, surface)
    title_y, tag_y, card, btn_y = _title_layout(ui, w, h)
    ta = ui.elapsed - getattr(ui, "title_since", -99.0)  # how far into the title's entrance

    settle = max(0.0, min(1.0, (ta - LOGO_DONE) / 1.0))  # the logo's sway eases in once it's built
    bob = math.sin(ui.elapsed * 1.6) * 6 * settle
    if ta < LOGO_DONE:  # entrance: the letters drop in one by one, bouncing
        letters, lw, lh = _logo_letters(ui, w)
        left, top = w // 2 - lw // 2, int(title_y - lh / 2)
        for i, (art, x) in enumerate(letters):
            k = (ta - 0.08 - i * 0.07) / 0.5
            if k <= 0:
                continue
            drop = (1 - m.ease_out_bounce(k)) * (top + lh + 40)
            surface.blit(art, (left + x, int(top - drop)))
    else:
        title = _title_art(ui, math.sin(ui.elapsed * 0.9) * 1.5 * settle, w)
        surface.blit(title, title.get_rect(center=(w // 2, int(title_y + bob))))
    if getattr(ui, "_title_tag", None) is None:  # (made once: outlined text is slow to render)
        ui._title_tag = _outlined(ui.font_title, "A tsunami wrecked the internet. Keep the messages flying by pigeon.",
                                  m.TEXT_PRIMARY, m.OUTLINE, 2)
    tag = ui._title_tag
    if ta > 0.75:
        tag.set_alpha(int(255 * (ta - 0.75) / 0.35) if ta < 1.1 else 255)  # (a shared surface: reset it)
        surface.blit(tag, tag.get_rect(center=(w // 2, tag_y)))

    # Best times: the fewest ticks each level has been finished in on this PC
    card_off = int((1 - m.ease_out_back((ta - 0.3) / 0.55)) * (h - card.y + 40))  # springs up from below
    card = card.move(0, card_off)
    m.draw_cartoon_panel(surface, card, bg=m.PANEL_BG, radius=16, shadow_offset=5)
    pygame.draw.rect(surface, m.ACCENT_AMBER, card.inflate(-6, -6), width=3, border_radius=13)
    # The big one: your best times on every level added up (from any sessions)
    n_levels = len(_scored_levels(ui))
    total = ui.best_total
    head = ui.text(ui.font_heading, "BEST TOTAL  (your best time on every level, added up)", m.ACCENT_AMBER)
    surface.blit(head, head.get_rect(center=(card.centerx, card.y + 20)))
    if total is not None:
        pulse = 1 + 0.03 * math.sin(ui.elapsed * 3)
        if getattr(ui, "_title_total", (None,))[0] != total:
            ui._title_total = (total, _outlined(ui.font_huge, f"{total} ticks", (255, 255, 255), m.OUTLINE, 3))
        num = ui._title_total[1]
        num = pygame.transform.rotozoom(num, 0, pulse)
        surface.blit(num, num.get_rect(center=(card.centerx, card.y + 58)))
    else:
        done = sum(key in ui.records.levels for key, _, _ in _scored_levels(ui))
        none = ui.text(ui.font_title, f"Finish all {n_levels} levels for a total  ({done}/{n_levels} done)",
                       m.TEXT_MUTED)
        surface.blit(none, none.get_rect(center=(card.centerx, card.y + 56)))
    pygame.draw.line(surface, m.PANEL_BORDER, (card.x + 20, card.y + RUN_BOX - 4), (card.right - 20, card.y + RUN_BOX - 4), 2)
    label = ui.text(ui.font_heading, "EACH LEVEL  (fewest ticks)  ·  click one to play it", m.ACCENT_AMBER)
    surface.blit(label, label.get_rect(center=(card.centerx, card.y + RUN_BOX + 18)))
    y = card.y + RUN_BOX + 42
    mouse = pygame.mouse.get_pos()
    rows = _level_rows(ui, w, h)
    hovered = None
    next_up = next((k for k, (key, _, _) in enumerate(_scored_levels(ui)) if key not in ui.records.levels), None)
    old_clip = surface.get_clip()
    surface.set_clip(card.inflate(-6, -6).clip(old_clip) if old_clip else card.inflate(-6, -6))
    for k, ((key, name, par), (_, row), bird) in enumerate(zip(_scored_levels(ui), rows, _level_birds(ui))):
        slide = int((1 - m.ease_out_back((ta - 0.62 - k * 0.05) / 0.4)) * -(card.w + 40))  # rows slide in
        row = row.move(slide, card_off)
        x0 = card.x + slide
        if row.collidepoint(mouse) and card_off == 0 and not ui.settings_open:  # hovered: light it up
            hovered = k
            pygame.draw.rect(surface, (52, 76, 112), row, border_radius=8)
            pygame.draw.rect(surface, m.ACCENT_GREEN, row, width=2, border_radius=8)
        # the level's messenger bird, flapping when its row is hovered (a play arrow beside it)
        frame = int(ui.elapsed * 12) % 3 if hovered == k else 1
        icon = _row_bird(ui, bird, frame)
        surface.blit(icon, icon.get_rect(center=(x0 + 26, y + 12 + (math.sin(ui.elapsed * 8) * 2 if hovered == k else 0))))
        rec = ui.records.levels.get(key)
        number, _, title_text = name.partition(": ")
        surface.blit(ui.text(ui.font_body, number.replace("Level ", "Level  "),
                             m.ACCENT_GREEN if hovered == k else m.TEXT_DIM), (x0 + 46, y + 4))
        surface.blit(ui.text(ui.font_title, title_text or name, m.TEXT_PRIMARY), (x0 + 116, y))
        # Stars: earned ones lit, the rest empty (a level not finished yet shows 0 of 3)
        stars = 0 if rec is None else 3 if rec["ticks"] <= par else 2 if rec["ticks"] <= par * 1.5 else 1
        for j in range(3):
            m.draw_fancy_star(surface, (card.right + slide - 70 + j * 22, y + 12), 10, j < stars)
        if rec is None and k == next_up:  # the first level not finished yet: where to go next
            t = ui.text(ui.font_badge, "PLAY NEXT  \u25b6", m.OUTLINE)
            pill = t.get_rect(midright=(card.right + slide - 98, y + 12)).inflate(12, 6)
            pill.inflate_ip(int(4 * (0.5 + 0.5 * math.sin(ui.elapsed * 5))), 0)
            pygame.draw.rect(surface, m.ACCENT_GREEN, pill, border_radius=8)
            pygame.draw.rect(surface, m.OUTLINE, pill, width=2, border_radius=8)
            surface.blit(t, t.get_rect(center=pill.center))
            t = None
        elif rec is None:
            t = ui.text(ui.font_body, "not finished yet", m.TEXT_DIM)
        else:
            t = ui.text(ui.font_title, f"{rec['ticks']} ticks", (255, 255, 255))
        if t is not None:
            surface.blit(t, t.get_rect(midright=(card.right + slide - 96, y + 12)))
        y += 30
    surface.set_clip(old_clip)
    if hovered is not None and hovered != getattr(ui, "_title_hover", None):
        ui.sfx.play("count", 2.5)  # a soft tick as the pointer moves onto a row
    ui._title_hover = hovered
    _draw_preview(ui, surface, card, hovered)

    btns = title_buttons(ui, (w, h))
    for k, b in enumerate(btns.values()):
        pop = m.ease_out_back((ta - 0.95 - k * 0.08) / 0.35)
        if pop <= 0.01:
            continue
        if pop < 1:  # popping in
            b = m.Button(b.rect.move(0, int((1 - pop) * 60)), b.label, b.enabled, b.accent)
        b.draw(surface, ui.font_title, b.rect.collidepoint(mouse))
        if k == 1 and pop >= 1:
            _daily_badge(ui, surface, b.rect, ta)
        if k == 2 and pop >= 1:
            _small_badge(ui, surface, b.rect, "A NEW MAP EVERY TIME", (204, 170, 255))
    if ta < 1.2:
        return  # the hint and Settings arrive with the buttons
    quit_hint = "" if sys.platform == "emscripten" else "   ·   Esc quit"  # a browser tab can't quit
    hint = ui.text(ui.font_body, "Click a level above to play it   ·   T tutorial   ·   D daily flight   ·   "
                   "R random map   ·   C credits" + quit_hint, m.TEXT_MUTED)
    surface.blit(hint, hint.get_rect(center=(w // 2, btn_y + 88)))

    # Settings, top-right (with Debug mode); drawn last so its menu sits on top
    sbtns = _title_settings(ui, (w, h))
    sbtns["settings"].draw(surface, ui.font_title, sbtns["settings"].rect.collidepoint(mouse))
    if ui.debug_mode:
        ui.draw_debug_badge(surface, (20, 22))
    ui._draw_settings(surface, sbtns, mouse)
    ui._draw_button_tip(surface, {k: b for k, b in sbtns.items() if k != "settings"}, mouse)
    _set_cursor(ui, any(b.rect.collidepoint(mouse) for b in btns.values())
                or any(b.rect.collidepoint(mouse) and b.enabled for b in sbtns.values())
                or (not ui.settings_open and any(r.collidepoint(mouse) for _, r in rows)))


def title_event(ui, event: pygame.event.Event, size: tuple[int, int]) -> None:
    # Settings first: its button, and while it's open its menu takes every click / Esc
    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
        sbtns = _title_settings(ui, size)
        hit = next((k for k, b in sbtns.items() if b.enabled and b.rect.collidepoint(event.pos)), None)
        if hit:
            ui.sfx.play("click")
            ui._press(hit)
            return
        if ui.settings_open:  # clicked away: just close the menu
            if not ui._settings_panel(sbtns["settings"].rect).collidepoint(event.pos):
                ui.settings_open = False
            return
    if event.type == pygame.KEYDOWN and ui.settings_open:
        if event.key == pygame.K_ESCAPE:
            ui.settings_open = False
        elif event.key == pygame.K_m:
            ui._press("sound")
        return
    if event.type == pygame.KEYDOWN and event.key == pygame.K_m:
        ui._press("sound")
        return
    choice = None
    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
        for key, b in title_buttons(ui, size).items():
            if b.rect.collidepoint(event.pos):
                choice = key
        for index, row in _level_rows(ui, *size):  # a level row: play that level
            if row.collidepoint(event.pos):
                ui.sfx.play("click")
                ui.play_level(index)
                return
    elif event.type == pygame.KEYDOWN:
        if event.key in (pygame.K_t, pygame.K_0):
            choice = "tutorial"
        elif event.key == pygame.K_c:
            choice = "credits"
        elif event.key == pygame.K_d:
            choice = "daily"
        elif event.key == pygame.K_r:
            choice = "random"
    if choice:
        ui.sfx.play("click")
        if choice == "credits":
            ui.transition(lambda: ui.show_credits(from_title=True))
        elif choice == "daily":
            ui.play_daily()
        elif choice == "random":
            ui.play_random()
        else:
            ui.play_level(0)


# ---------------------------------------------------------------- credits

def _credits_lines(ui) -> list[tuple[pygame.Surface | None, int]]:
    """(rendered line or None for a gap, height) for the whole roll, your best total first."""
    m = _ui_mod()
    lines: list[tuple[pygame.Surface | None, int]] = []

    def add(surf, pad=10):
        lines.append((surf, surf.get_height() + pad))

    add(_outlined(ui._big_font, "Pigeon Loss", m.ACCENT_AMBER, m.OUTLINE, 5), 30)
    if ui.credits_from_title:  # just the credits: no level was just beaten
        lines.append((None, 40))
    else:
        add(_outlined(ui.font_big, "The coast is connected!", m.TEXT_PRIMARY, m.OUTLINE, 3), 40)
        total = ui.best_total
        if total is not None:
            add(ui.font_heading.render("YOUR BEST TOTAL", True, m.ACCENT_AMBER), 8)
            add(_outlined(ui.font_huge, f"{total} ticks", (255, 255, 255), m.OUTLINE, 3), 8)
            if ui.new_best_total:
                add(_outlined(ui.font_big, "NEW BEST TOTAL!", m.ACCENT_GREEN, m.OUTLINE, 3), 60)
            else:
                lines.append((None, 50))
        else:
            n = len(_scored_levels(ui))
            done = sum(key in ui.records.levels for key, _, _ in _scored_levels(ui))
            add(ui.font_title.render(f"{done}/{n} levels done: finish them all for a best total!",
                                     True, m.TEXT_MUTED), 60)
    for kind, text in CREDITS:
        if kind == "gap":
            lines.append((None, 34))
        elif kind == "head":
            add(ui.font_heading.render(text.upper(), True, m.ACCENT_AMBER), 10)
        elif kind == "name":
            add(_outlined(ui.font_big, text, m.TEXT_PRIMARY, m.OUTLINE, 2), 8)
        else:
            add(ui.font_title.render(text, True, m.TEXT_MUTED), 8)
    return lines


def draw_credits(ui, surface: pygame.Surface) -> None:
    m = _ui_mod()
    w, h = surface.get_size()
    key = (ui.credits_at, ui.credits_from_title)  # the roll's lines, rendered once per showing
    if getattr(ui, "_credits_cache", (None,))[0] != key:
        ui._credits_cache = (key, _credits_lines(ui))
    lines = ui._credits_cache[1]
    total = sum(hgt for _, hgt in lines)
    ui.credits_length = (h + 20 + total) / CREDITS_SPEED  # how long the roll takes to go by
    _journey_backdrop(ui, surface)
    _flying_birds(ui, surface, 6, alpha=170)
    age = ui.elapsed - ui.credits_at
    y = h + 20 - age * CREDITS_SPEED
    for surf, hgt in lines:
        if surf is not None and -hgt < y < h:
            surface.blit(surf, surf.get_rect(midtop=(w // 2, int(y))))
        y += hgt
    if y < h * 0.55:  # the roll has gone by: invite them back
        msg = ui.font_title.render("Click to return to the title", True, m.ACCENT_AMBER)
        msg.set_alpha(int(170 + 85 * math.sin(ui.elapsed * 4)))
        surface.blit(msg, msg.get_rect(center=(w // 2, h // 2)))
    if y < -h * 0.4:  # long after the end: go back on its own
        ui.transition(ui.go_title)
    _set_cursor(ui, False)


def credits_event(ui, event: pygame.event.Event, size: tuple[int, int]) -> None:
    if ui.elapsed - ui.credits_at < 1.0:
        return  # don't let the click that finished the level skip the credits
    if (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1) or (
            event.type == pygame.KEYDOWN and (event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_ESCAPE)
                                              or (event.key == pygame.K_m and event.mod & pygame.KMOD_CTRL))):
        ui.sfx.play("click")
        ui.transition(ui.go_title)
