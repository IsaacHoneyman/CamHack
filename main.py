from __future__ import annotations

import pygame

from game.ui import NetworkGameUI
from levels import level_one

WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720
FPS = 60


def run_game(max_frames: int | None = None) -> None:
    """Initialize Pygame and run the Pigeon Airwave Network loop."""
    pygame.init()
    pygame.display.set_caption("Pigeon Airwave Network")
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.RESIZABLE)
    clock = pygame.time.Clock()

    ui = NetworkGameUI(level_one)

    running = True
    frame = 0
    while running:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False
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
