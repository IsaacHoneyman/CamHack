from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pygame

from game.ui import NetworkGameUI
from levels import LEVELS

FPS = 60

# The browser build (pygbag, see build_web.sh) runs this same file as WebAssembly.
WEB = sys.platform == "emscripten"
WEB_SIZE = (1600, 900)  # the browser canvas (16:9; the page scales it to fit the window)
FONT_DIR = Path(__file__).resolve().parent / "assets" / "fonts"
ICON = Path(__file__).resolve().parent / "assets" / "icon" / "icon.png"


def _use_bundled_fonts() -> None:
    """Browsers have no system fonts, so in the web build SysFont uses the bundled
    DejaVu Sans Condensed: the font SysFont picks on our dev PCs, so it looks the same."""
    regular = str(FONT_DIR / "DejaVuSansCondensed.ttf")
    heavy = str(FONT_DIR / "DejaVuSansCondensed-Bold.ttf")

    def sysfont(name, size, bold=False, italic=False):
        return pygame.font.Font(heavy if bold else regular, size)

    pygame.font.SysFont = sysfont


async def run_game(max_frames: int | None = None) -> None:
    """Initialize Pygame and run the Pigeon Loss loop."""
    if WEB:  # the browser mixes sound between frames: a big buffer (~85 ms) so it never runs dry
        pygame.mixer.pre_init(48000, -16, 2, 4096)  # (pygame's default, 512 = 11 ms, crackles)
    pygame.init()
    pygame.display.set_caption("Pigeon Loss")
    if not WEB:  # the window / taskbar icon (the web page uses it as its favicon instead)
        try:
            pygame.display.set_icon(pygame.image.load(str(ICON)))
        except (pygame.error, FileNotFoundError):
            pass
    if WEB:
        _use_bundled_fonts()
        screen = pygame.display.set_mode(WEB_SIZE)
        try:  # fit the canvas to the page at 16:9 now (the page only does it when the game "ends")
            import platform
            platform.window.window_resize()
        except Exception:
            pass
    else:
        screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)  # fullscreen at native resolution
    clock = pygame.time.Clock()

    ui = NetworkGameUI(LEVELS)

    running = True
    frame = 0
    while running:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = WEB  # closing the window quits (a web page can't close itself)
            elif (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE and ui.screen == "title"
                  and not ui.settings_open and ui._wipe is None):
                running = WEB  # Esc quits from the title (not in a browser); in a level it backs out
            else:
                ui.handle_event(event, screen.get_size())

        ui.update(dt)
        ui.draw(screen)
        pygame.display.flip()
        await asyncio.sleep(0)  # let the browser draw the frame (no-op on desktop)

        frame += 1
        if max_frames is not None and frame >= max_frames:
            running = False

    pygame.quit()


def main() -> None:
    asyncio.run(run_game())


if __name__ == "__main__":
    main()
