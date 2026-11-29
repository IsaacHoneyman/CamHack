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
    ("name", "Pigeons, robins, seagulls, kingfishers, pelicans, ducks, puffins, crows and space pigeons"),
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
BIRDS = ("pigeon", "robin", "seagull", "kingfisher", "puffin", "pelican", "duck", "crow", "astro")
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


RUN_BOX = 92  # the big best-total number at the top of the best-times card


def _title_layout(ui, w: int, h: int) -> tuple[int, int, pygame.Rect, int]:
    """(title y, tagline y, best-times card, buttons y): stacked so it all fits any screen."""
    title_y = int(h * 0.19)
    tag_y = title_y + int(h * 0.11)
    rows = len(_scored_levels(ui))
    card = pygame.Rect(0, 0, 560, RUN_BOX + 46 + rows * 30 + 10)
    card.midtop = (w // 2, tag_y + 26)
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
    bw, gap = 210, 18  # levels start from their rows in the best-times card
    x = w // 2 - (2 * bw + gap) // 2
    return {
        "tutorial": m.Button(pygame.Rect(x, y, bw, 58), "Tutorial", True, m.ACCENT_BLUE),
        "credits": m.Button(pygame.Rect(x + bw + gap, y, bw, 58), "Credits", True, m.ACCENT_AMBER),
    }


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


def draw_title(ui, surface: pygame.Surface) -> None:
    m = _ui_mod()
    w, h = surface.get_size()
    ui.draw_theme(surface, surface.get_rect(), "title", scenery_only=True)  # the title's own scene
    _shade(surface, 40)
    _flying_birds(ui, surface)
    title_y, tag_y, card, btn_y = _title_layout(ui, w, h)

    bob = math.sin(ui.elapsed * 1.6) * 6
    title = _title_art(ui, math.sin(ui.elapsed * 0.9) * 1.5, w)
    surface.blit(title, title.get_rect(center=(w // 2, int(title_y + bob))))
    tag = _outlined(ui.font_title, "A tsunami wrecked the internet. Keep the messages flying by pigeon.",
                    m.TEXT_PRIMARY, m.OUTLINE, 2)
    surface.blit(tag, tag.get_rect(center=(w // 2, tag_y)))

    # Best times: the fewest ticks each level has been finished in on this PC
    m.draw_cartoon_panel(surface, card, bg=m.PANEL_BG, radius=16, shadow_offset=5)
    pygame.draw.rect(surface, m.ACCENT_AMBER, card.inflate(-6, -6), width=3, border_radius=13)
    # The big one: your best times on every level added up (from any sessions)
    n_levels = len(_scored_levels(ui))
    total = ui.best_total
    head = ui.font_heading.render("BEST TOTAL  (your best time on every level, added up)", True, m.ACCENT_AMBER)
    surface.blit(head, head.get_rect(center=(card.centerx, card.y + 20)))
    if total is not None:
        pulse = 1 + 0.03 * math.sin(ui.elapsed * 3)
        num = _outlined(ui.font_huge, f"{total} ticks", (255, 255, 255), m.OUTLINE, 3)
        num = pygame.transform.rotozoom(num, 0, pulse)
        surface.blit(num, num.get_rect(center=(card.centerx, card.y + 58)))
    else:
        done = sum(key in ui.records.levels for key, _, _ in _scored_levels(ui))
        none = ui.font_title.render(f"Finish all {n_levels} levels for a total  ({done}/{n_levels} done)",
                                    True, m.TEXT_MUTED)
        surface.blit(none, none.get_rect(center=(card.centerx, card.y + 56)))
    pygame.draw.line(surface, m.PANEL_BORDER, (card.x + 20, card.y + RUN_BOX - 4), (card.right - 20, card.y + RUN_BOX - 4), 2)
    label = ui.font_heading.render("EACH LEVEL  (fewest ticks)  ·  click one to play it", True, m.ACCENT_AMBER)
    surface.blit(label, label.get_rect(center=(card.centerx, card.y + RUN_BOX + 18)))
    y = card.y + RUN_BOX + 42
    mouse = pygame.mouse.get_pos()
    rows = _level_rows(ui, w, h)
    for (key, name, par), (_, row) in zip(_scored_levels(ui), rows):
        if row.collidepoint(mouse):  # hovered: light it up, with a play arrow
            pygame.draw.rect(surface, (52, 76, 112), row, border_radius=8)
            pygame.draw.rect(surface, m.ACCENT_GREEN, row, width=2, border_radius=8)
            arrow = ui.font_body.render("▶", True, m.ACCENT_GREEN)
            surface.blit(arrow, arrow.get_rect(midleft=(row.x + 4, row.centery)))
        rec = ui.records.levels.get(key)
        number, _, title_text = name.partition(": ")
        surface.blit(ui.font_body.render(number.replace("Level ", "Level  "), True, m.TEXT_DIM), (card.x + 32, y + 4))
        surface.blit(ui.font_title.render(title_text or name, True, m.TEXT_PRIMARY), (card.x + 110, y))
        # Stars: earned ones lit, the rest empty (a level not finished yet shows 0 of 3)
        stars = 0 if rec is None else 3 if rec["ticks"] <= par else 2 if rec["ticks"] <= par * 1.5 else 1
        for k in range(3):
            m.draw_fancy_star(surface, (card.right - 70 + k * 22, y + 12), 10, k < stars)
        if rec is None:
            t = ui.font_body.render("not finished yet", True, m.TEXT_DIM)
        else:
            t = ui.font_title.render(f"{rec['ticks']} ticks", True, (255, 255, 255))
        surface.blit(t, t.get_rect(midright=(card.right - 96, y + 12)))
        y += 30

    btns = title_buttons(ui, (w, h))
    for b in btns.values():
        b.draw(surface, ui.font_title, b.rect.collidepoint(mouse))
    quit_hint = "" if sys.platform == "emscripten" else "   ·   Esc quit"  # a browser tab can't quit
    hint = ui.font_body.render("Click a level above to play it   ·   T tutorial   ·   C credits" + quit_hint,
                               True, m.TEXT_MUTED)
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
                ui.start_level(index)
                return
    elif event.type == pygame.KEYDOWN:
        if event.key in (pygame.K_t, pygame.K_0):
            choice = "tutorial"
        elif event.key == pygame.K_c:
            choice = "credits"
    if choice:
        ui.sfx.play("click")
        if choice == "credits":
            ui.show_credits(from_title=True)
        else:
            ui.start_from_title(tutorial=True)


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
        ui.screen = "title"
    _set_cursor(ui, False)


def credits_event(ui, event: pygame.event.Event, size: tuple[int, int]) -> None:
    if ui.elapsed - ui.credits_at < 1.0:
        return  # don't let the click that finished the level skip the credits
    if (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1) or (
            event.type == pygame.KEYDOWN and (event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_ESCAPE)
                                              or (event.key == pygame.K_m and event.mod & pygame.KMOD_CTRL))):
        ui.sfx.play("click")
        ui.screen = "title"
