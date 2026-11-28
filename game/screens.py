"""Title screen (shown on launch, with the all-time high score) and the credits that roll
after Level 5. The UI calls these while `ui.screen` is "title" or "credits"; the game
itself is untouched underneath.
"""
from __future__ import annotations

import math

import pygame

# Who made it. Edit freely.
CREDITS: list[tuple[str, str]] = [
    ("head", "Made at CamHack by"),
    ("name", "Lucas Alexandre Evans"),
    ("name", "Isaac James Honeyman"),
    ("gap", ""),
    ("head", "Starring"),
    ("name", "Pigeons, robins, seagulls, puffins, pelicans and ducks"),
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
BIRDS = ("pigeon", "robin", "seagull", "puffin", "pelican", "duck")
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


def _backdrop(ui, surface: pygame.Surface, shade: int) -> None:
    """The current level's animated scenery across the whole screen, darkened."""
    rect = surface.get_rect()
    ui._draw_level_backdrop(surface, rect)
    dark = pygame.Surface(rect.size, pygame.SRCALPHA)
    dark.fill((10, 16, 30, shade))
    surface.blit(dark, (0, 0))


def _set_cursor(ui, hand: bool) -> None:
    want = pygame.SYSTEM_CURSOR_HAND if hand else pygame.SYSTEM_CURSOR_ARROW
    if want != ui._cursor or ui.elapsed - ui._cursor_set_at > 1.0:
        try:
            pygame.mouse.set_cursor(want)
        except pygame.error:
            pass
        ui._cursor, ui._cursor_set_at = want, ui.elapsed


# ---------------------------------------------------------------- title screen

def title_buttons(ui, size: tuple[int, int]) -> dict:
    m = _ui_mod()
    w, h = size
    y, bw, gap = int(h * 0.68), 210, 18
    x = w // 2 - (3 * bw + 2 * gap) // 2
    return {
        "play": m.Button(pygame.Rect(x, y, bw, 58), "Play  ▸", True, m.ACCENT_GREEN),
        "tutorial": m.Button(pygame.Rect(x + bw + gap, y, bw, 58), "Tutorial", True, m.ACCENT_BLUE),
        "credits": m.Button(pygame.Rect(x + 2 * (bw + gap), y, bw, 58), "Credits", True, m.ACCENT_AMBER),
    }


def draw_title(ui, surface: pygame.Surface) -> None:
    m = _ui_mod()
    w, h = surface.get_size()
    _backdrop(ui, surface, 150)
    _flying_birds(ui, surface)

    bob = math.sin(ui.elapsed * 1.6) * 6
    title = _outlined(ui._big_font, "Pigeon Loss", m.ACCENT_AMBER, m.OUTLINE, 5)
    title = pygame.transform.rotozoom(title, math.sin(ui.elapsed * 0.9) * 1.5, min(1.0, (w - 80) / title.get_width()))
    surface.blit(title, title.get_rect(center=(w // 2, int(h * 0.27 + bob))))
    tag = _outlined(ui.font_title, "A tsunami wrecked the internet. Keep the messages flying by pigeon.",
                    m.TEXT_PRIMARY, m.OUTLINE, 2)
    surface.blit(tag, tag.get_rect(center=(w // 2, int(h * 0.40))))

    # all-time high score
    best = ui.high_score
    card = pygame.Rect(0, 0, 440, 110)
    card.center = (w // 2, int(h * 0.53))
    m.draw_cartoon_panel(surface, card, bg=m.PANEL_BG, radius=16, shadow_offset=5)
    pygame.draw.rect(surface, m.ACCENT_AMBER, card.inflate(-6, -6), width=3, border_radius=13)
    label = ui.font_heading.render("ALL-TIME HIGH SCORE", True, m.ACCENT_AMBER)
    surface.blit(label, label.get_rect(center=(card.centerx, card.y + 22)))
    if best["score"]:
        pulse = 1 + 0.04 * math.sin(ui.elapsed * 3)
        num = _outlined(ui.font_huge, f"{best['score']:,}", (255, 255, 255), m.OUTLINE, 3)
        num = pygame.transform.rotozoom(num, 0, pulse)
        surface.blit(num, num.get_rect(center=(card.centerx, card.y + 60)))
        if best["date"]:
            d = ui.font_small.render(f"set {best['date']}", True, m.TEXT_DIM)
            surface.blit(d, d.get_rect(center=(card.centerx, card.bottom - 13)))
    else:
        none = ui.font_title.render("No high score yet - be the first!", True, m.TEXT_MUTED)
        surface.blit(none, none.get_rect(center=(card.centerx, card.y + 62)))

    mouse = pygame.mouse.get_pos()
    btns = title_buttons(ui, (w, h))
    for b in btns.values():
        b.draw(surface, ui.font_title, b.rect.collidepoint(mouse))
    hint = ui.font_body.render("Play = Levels 1-5, scored as one run   ·   Enter play   ·   T tutorial   ·   "
                               "C credits   ·   Esc quit",
                               True, m.TEXT_MUTED)
    surface.blit(hint, hint.get_rect(center=(w // 2, int(h * 0.68) + 92)))
    _set_cursor(ui, any(b.rect.collidepoint(mouse) for b in btns.values()))


def title_event(ui, event: pygame.event.Event, size: tuple[int, int]) -> None:
    choice = None
    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
        for key, b in title_buttons(ui, size).items():
            if b.rect.collidepoint(event.pos):
                choice = key
    elif event.type == pygame.KEYDOWN:
        if event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_p):
            choice = "play"
        elif event.key in (pygame.K_t, pygame.K_0):
            choice = "tutorial"
        elif event.key == pygame.K_c:
            choice = "credits"
    if choice:
        ui.sfx.play("click")
        if choice == "credits":
            ui.show_credits(from_title=True)
        else:
            ui.start_from_title(tutorial=choice == "tutorial")


# ---------------------------------------------------------------- credits

def _credits_lines(ui) -> list[tuple[pygame.Surface | None, int]]:
    """(rendered line or None for a gap, height) for the whole roll, run score first."""
    m = _ui_mod()
    lines: list[tuple[pygame.Surface | None, int]] = []

    def add(surf, pad=10):
        lines.append((surf, surf.get_height() + pad))

    add(_outlined(ui._big_font, "Pigeon Loss", m.ACCENT_AMBER, m.OUTLINE, 5), 30)
    if ui.credits_from_title:  # just the credits: no run was played
        add(ui.font_title.render(f"All-time high score: {ui.high_score['score']:,}", True, m.TEXT_MUTED), 60)
    else:
        add(_outlined(ui.font_big, "The coast is connected!", m.TEXT_PRIMARY, m.OUTLINE, 3), 40)
        add(ui.font_heading.render("YOUR RUN", True, m.ACCENT_AMBER), 8)
        add(_outlined(ui.font_huge, f"{ui.run_total:,} points", (255, 255, 255), m.OUTLINE, 3), 8)
        if ui.new_high:
            add(_outlined(ui.font_big, "NEW HIGH SCORE!", m.ACCENT_GREEN, m.OUTLINE, 3), 60)
        else:
            add(ui.font_title.render(f"All-time high score: {ui.high_score['score']:,}", True, m.TEXT_MUTED), 60)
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
    _backdrop(ui, surface, 200)
    _flying_birds(ui, surface, 6, alpha=150)
    lines = _credits_lines(ui)
    total = sum(hgt for _, hgt in lines)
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
            event.type == pygame.KEYDOWN and (event.key in (pygame.K_RETURN, pygame.K_SPACE)
                                              or (event.key == pygame.K_m and event.mod & pygame.KMOD_CTRL))):
        ui.sfx.play("click")
        ui.screen = "title"
