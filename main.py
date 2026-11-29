from __future__ import annotations

import pygame

from game.ui import NetworkGameUI
from levels import LEVELS

FPS = 60


def run_game(max_frames: int | None = None) -> None:
    """Initialize Pygame and run the Pigeon Loss loop."""
    pygame.init()
    pygame.display.set_caption("Pigeon Loss")
    screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)  # fullscreen at native resolution
    clock = pygame.time.Clock()

    ui = NetworkGameUI(LEVELS)

    running = True
    frame = 0
    while running:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE and ui.screen == "title"
                  and not ui.settings_open):
                running = False  # Esc quits from the title (or closes its Settings); in a level it backs out
            else:
                ui.handle_event(event, screen.get_size())

        ui.update(dt)
        ui.draw(screen)
        pygame.display.flip()

        frame += 1
        if max_frames is not None and frame >= max_frames:
            running = False

    pygame.quit()


def main() -> None:
    run_game()


if __name__ == "__main__":
    main()
