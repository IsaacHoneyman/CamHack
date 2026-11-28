from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass

import pygame

OUTLINE = (22, 28, 42)
WHITE = (252, 253, 255)


@dataclass(frozen=True)
class PersonStyle:
    skin: tuple[int, int, int]
    shirt: tuple[int, int, int]
    pants: tuple[int, int, int]
    shoes: tuple[int, int, int]
    hair: tuple[int, int, int]
    hair_style: str  # short, bob, curly, ponytail, spiky, cap, beanie, bun
    glasses: bool = False
    role_gear: str | None = None  # "courier", "hq"


PERSON_PRESETS: dict[str, PersonStyle] = {
    "You": PersonStyle(
        skin=(246, 204, 168),
        shirt=(46, 196, 160),
        pants=(54, 78, 114),
        shoes=(242, 102, 86),
        hair=(68, 48, 36),
        hair_style="cap",
        role_gear="courier",
    ),
    "Ana": PersonStyle(
        skin=(234, 184, 146),
        shirt=(244, 108, 124),
        pants=(56, 72, 108),
        shoes=(246, 224, 180),
        hair=(52, 36, 32),
        hair_style="ponytail",
    ),
    "Ben": PersonStyle(
        skin=(164, 108, 76),
        shirt=(84, 164, 246),
        pants=(152, 126, 94),
        shoes=(76, 60, 54),
        hair=(36, 30, 32),
        hair_style="short",
        glasses=True,
    ),
    "Cleo": PersonStyle(
        skin=(250, 214, 182),
        shirt=(176, 122, 242),
        pants=(62, 68, 92),
        shoes=(246, 184, 72),
        hair=(218, 126, 52),
        hair_style="curly",
    ),
    "Dev": PersonStyle(
        skin=(198, 142, 102),
        shirt=(246, 182, 62),
        pants=(60, 92, 122),
        shoes=(228, 76, 86),
        hair=(34, 34, 42),
        hair_style="spiky",
    ),
    "Eli": PersonStyle(
        skin=(242, 198, 162),
        shirt=(96, 204, 130),
        pants=(78, 86, 104),
        shoes=(234, 146, 72),
        hair=(124, 78, 46),
        hair_style="beanie",
    ),
    "Fay": PersonStyle(
        skin=(252, 218, 190),
        shirt=(242, 134, 76),
        pants=(64, 96, 134),
        shoes=(242, 244, 248),
        hair=(48, 38, 46),
        hair_style="bob",
        glasses=True,
    ),
    "Gus": PersonStyle(
        skin=(142, 92, 66),
        shirt=(76, 188, 218),
        pants=(136, 114, 84),
        shoes=(64, 54, 52),
        hair=(32, 28, 32),
        hair_style="short",
    ),
    "Hana": PersonStyle(
        skin=(246, 206, 174),
        shirt=(236, 118, 182),
        pants=(58, 66, 98),
        shoes=(118, 214, 196),
        hair=(40, 34, 50),
        hair_style="bun",
    ),
    "HQ": PersonStyle(
        skin=(238, 194, 158),
        shirt=(246, 184, 58),
        pants=(48, 64, 92),
        shoes=(70, 56, 52),
        hair=(188, 196, 210),
        hair_style="short",
        glasses=True,
        role_gear="hq",
    ),
}

_SKIN_POOL = [
    (250, 214, 182),
    (234, 184, 146),
    (198, 142, 102),
    (156, 102, 72),
]
_SHIRT_POOL = [
    (244, 108, 124),
    (84, 164, 246),
    (176, 122, 242),
    (96, 204, 130),
    (242, 134, 76),
]
_PANTS_POOL = [
    (54, 78, 114),
    (148, 124, 92),
    (62, 68, 92),
    (74, 96, 118),
]
_HAIR_POOL = [
    (48, 36, 34),
    (124, 78, 46),
    (218, 126, 52),
    (232, 196, 98),
]
_STYLE_POOL = ["short", "bob", "curly", "ponytail", "spiky", "beanie", "bun"]


def _style_for_name(name: str, role: str | None = None) -> PersonStyle:
    if name in PERSON_PRESETS:
        return PERSON_PRESETS[name]
    if role == "source":
        return PERSON_PRESETS["You"]
    if role == "destination":
        return PERSON_PRESETS["HQ"]
    digest = hashlib.md5(name.encode("utf-8")).digest()
    return PersonStyle(
        skin=_SKIN_POOL[digest[0] % len(_SKIN_POOL)],
        shirt=_SHIRT_POOL[digest[1] % len(_SHIRT_POOL)],
        pants=_PANTS_POOL[digest[2] % len(_PANTS_POOL)],
        shoes=(238, 112, 92),
        hair=_HAIR_POOL[digest[3] % len(_HAIR_POOL)],
        hair_style=_STYLE_POOL[digest[4] % len(_STYLE_POOL)],
        glasses=(digest[5] % 4 == 0),
    )


def _shade(color: tuple[int, int, int], factor: float) -> tuple[int, int, int]:
    return (
        max(0, min(255, int(color[0] * factor))),
        max(0, min(255, int(color[1] * factor))),
        max(0, min(255, int(color[2] * factor))),
    )


class CartoonSpriteBank:
    """Generates and caches supersampled anti-aliased cartoon sprites."""

    def __init__(
        self,
        person_size: tuple[int, int] = (68, 88),
        pigeon_size: tuple[int, int] = (48, 40),
    ) -> None:
        self.person_size = person_size
        self.pigeon_size = pigeon_size
        self._people: dict[tuple[str, str], pygame.Surface] = {}
        self._pigeons: dict[tuple[bool, int, int], pygame.Surface] = {}
        self._cats: dict[int, pygame.Surface] = {}

    def get_person(self, name: str, role: str = "relay", state: str = "normal") -> pygame.Surface:
        """Return cached standing cartoon person sprite (`state` in {'normal', 'working', 'down'})."""
        key = (f"{name}:{role}", state)
        if key not in self._people:
            style = _style_for_name(name, role)
            self._people[key] = self._render_person(style, state)
        return self._people[key]

    def get_pigeon(self, is_ack: bool, wing_frame: int, facing_right: bool) -> pygame.Surface:
        """Return cached cartoon pigeon sprite for animation frame `wing_frame` (0..2)."""
        frame = wing_frame % 3
        dir_key = 1 if facing_right else -1
        key = (is_ack, frame, dir_key)
        if key not in self._pigeons:
            base_key = (is_ack, frame, 1)
            if base_key not in self._pigeons:
                self._pigeons[base_key] = self._render_pigeon(is_ack, frame)
            if dir_key == -1:
                self._pigeons[key] = pygame.transform.flip(self._pigeons[base_key], True, False)
        return self._pigeons[key]

    def get_cat(self, size: int = 30) -> pygame.Surface:
        if size not in self._cats:
            self._cats[size] = self._render_cat(size)
        return self._cats[size]

    def _render_person(self, style: PersonStyle, state: str) -> pygame.Surface:
        # 2x supersampled canvas for a full standing cartoon character
        w, h = 136, 176
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        cx = w // 2
        head_cy = 56
        torso_top = 82

        # Hair back layer (behind head/shoulders)
        if style.hair_style == "ponytail":
            pygame.draw.ellipse(surf, style.hair, (cx + 16, head_cy - 12, 22, 36))
            pygame.draw.ellipse(surf, OUTLINE, (cx + 16, head_cy - 12, 22, 36), 4)
        elif style.hair_style == "bob":
            pygame.draw.ellipse(surf, style.hair, (cx - 32, head_cy - 28, 64, 54))
            pygame.draw.ellipse(surf, OUTLINE, (cx - 32, head_cy - 28, 64, 54), 4)
        elif style.hair_style == "curly":
            for ox, oy, r in [
                (-26, -10, 14),
                (26, -10, 14),
                (-20, -26, 15),
                (20, -26, 15),
                (0, -32, 16),
            ]:
                pygame.draw.circle(surf, style.hair, (cx + ox, head_cy + oy), r)
                pygame.draw.circle(surf, OUTLINE, (cx + ox, head_cy + oy), r, 4)
        elif style.hair_style == "bun":
            pygame.draw.circle(surf, style.hair, (cx, head_cy - 36), 13)
            pygame.draw.circle(surf, OUTLINE, (cx, head_cy - 36), 13, 4)

        # Courier backpack & radio antenna behind body
        if style.role_gear == "courier":
            pygame.draw.line(surf, OUTLINE, (cx - 20, torso_top + 10), (cx - 34, head_cy - 22), 6)
            pygame.draw.line(surf, (170, 185, 205), (cx - 20, torso_top + 10), (cx - 34, head_cy - 22), 3)
            pygame.draw.circle(surf, (74, 240, 220), (cx - 34, head_cy - 24), 6)
            pygame.draw.circle(surf, OUTLINE, (cx - 34, head_cy - 24), 6, 3)
            pack = pygame.Rect(cx - 28, torso_top + 2, 56, 36)
            pygame.draw.rect(surf, _shade(style.shirt, 0.72), pack, border_radius=12)
            pygame.draw.rect(surf, OUTLINE, pack, 4, border_radius=12)

        # Shoes planted on ground
        for sx in (cx - 14, cx + 14):
            shoe = pygame.Rect(sx - 12, 152, 24, 14)
            pygame.draw.ellipse(surf, style.shoes, shoe)
            pygame.draw.line(surf, WHITE, (sx - 7, 162), (sx + 7, 162), 3)
            pygame.draw.ellipse(surf, OUTLINE, shoe, 4)

        # Legs / pants
        for lx in (cx - 12, cx + 12):
            leg = pygame.Rect(lx - 8, 120, 16, 36)
            pygame.draw.rect(surf, style.pants, leg, border_radius=7)
            pygame.draw.rect(surf, OUTLINE, leg, 4, border_radius=7)

        # Arms & hands (raised slightly when working, relaxed otherwise)
        arm_dy = -8 if state == "working" else 0
        for side in (-1, 1):
            ax = cx + side * 26
            ay = torso_top + 12
            hand_x = cx + side * (32 if state != "working" else 29)
            hand_y = torso_top + 36 + arm_dy
            pygame.draw.line(surf, OUTLINE, (ax, ay), (hand_x, hand_y), 16)
            pygame.draw.line(surf, style.shirt, (ax, ay), (hand_x, hand_y), 9)
            pygame.draw.circle(surf, style.skin, (hand_x, hand_y), 7)
            pygame.draw.circle(surf, OUTLINE, (hand_x, hand_y), 7, 3)

        # Torso / shirt
        torso = pygame.Rect(cx - 24, torso_top, 48, 46)
        pygame.draw.rect(surf, style.shirt, torso, border_radius=14)
        pygame.draw.rect(surf, _shade(style.shirt, 0.82), (cx - 21, torso_top + 32, 42, 10), border_radius=5)
        pygame.draw.rect(surf, OUTLINE, torso, 4, border_radius=14)

        # Collar & role details
        collar = [(cx - 10, torso_top + 2), (cx, torso_top + 13), (cx + 10, torso_top + 2)]
        pygame.draw.polygon(surf, WHITE, collar)
        pygame.draw.lines(surf, OUTLINE, False, collar, 3)

        if style.role_gear == "courier":
            pygame.draw.line(surf, _shade(style.shirt, 0.6), (cx - 13, torso_top + 6), (cx - 13, torso_top + 40), 4)
            pygame.draw.line(surf, _shade(style.shirt, 0.6), (cx + 13, torso_top + 6), (cx + 13, torso_top + 40), 4)
        elif style.role_gear == "hq":
            pygame.draw.circle(surf, (255, 226, 98), (cx + 12, torso_top + 22), 6)
            pygame.draw.circle(surf, OUTLINE, (cx + 12, torso_top + 22), 6, 3)

        # Neck
        pygame.draw.rect(surf, _shade(style.skin, 0.9), (cx - 8, head_cy + 18, 16, 12), border_radius=5)

        # Head
        head_rect = pygame.Rect(cx - 26, head_cy - 26, 52, 50)
        pygame.draw.ellipse(surf, style.skin, head_rect)
        pygame.draw.ellipse(surf, OUTLINE, head_rect, 4)

        # Rosy cheeks
        cheek_col = (242, 148, 148)
        pygame.draw.ellipse(surf, cheek_col, (cx - 19, head_cy + 4, 9, 5))
        pygame.draw.ellipse(surf, cheek_col, (cx + 10, head_cy + 4, 9, 5))

        # Eyes & mouth
        if state == "down":
            for ex in (cx - 10, cx + 10):
                pygame.draw.line(surf, OUTLINE, (ex - 4, head_cy - 6), (ex + 4, head_cy + 2), 4)
                pygame.draw.line(surf, OUTLINE, (ex + 4, head_cy - 6), (ex - 4, head_cy + 2), 4)
            pygame.draw.arc(surf, OUTLINE, (cx - 8, head_cy + 7, 16, 10), 0.2, math.pi - 0.2, 4)
        else:
            for ex in (cx - 10, cx + 10):
                pygame.draw.ellipse(surf, WHITE, (ex - 5, head_cy - 9, 10, 12))
                pygame.draw.ellipse(surf, OUTLINE, (ex - 5, head_cy - 9, 10, 12), 3)
                pygame.draw.circle(surf, OUTLINE, (ex + 1, head_cy - 3), 3)
                pygame.draw.circle(surf, WHITE, (ex + 2, head_cy - 5), 1)
            if state == "working":
                pygame.draw.circle(surf, (206, 98, 98), (cx, head_cy + 11), 4)
                pygame.draw.circle(surf, OUTLINE, (cx, head_cy + 11), 4, 3)
            else:
                pygame.draw.arc(surf, OUTLINE, (cx - 9, head_cy + 4, 18, 11), math.pi + 0.2, -0.2, 4)

        # Glasses
        if style.glasses and state != "down":
            pygame.draw.circle(surf, OUTLINE, (cx - 10, head_cy - 3), 9, 3)
            pygame.draw.circle(surf, OUTLINE, (cx + 10, head_cy - 3), 9, 3)
            pygame.draw.line(surf, OUTLINE, (cx - 1, head_cy - 3), (cx + 1, head_cy - 3), 3)

        # Hair front / hats
        if style.hair_style == "cap":
            cap_col = (34, 152, 142) if style.role_gear == "courier" else (228, 92, 86)
            pygame.draw.ellipse(surf, cap_col, (cx - 26, head_cy - 32, 52, 24))
            pygame.draw.ellipse(surf, OUTLINE, (cx - 26, head_cy - 32, 52, 24), 4)
            pygame.draw.ellipse(surf, _shade(cap_col, 0.8), (cx - 3, head_cy - 20, 34, 11))
            pygame.draw.ellipse(surf, OUTLINE, (cx - 3, head_cy - 20, 34, 11), 4)
        elif style.hair_style == "beanie":
            beanie_col = (242, 134, 72)
            pygame.draw.ellipse(surf, beanie_col, (cx - 26, head_cy - 35, 52, 28))
            pygame.draw.ellipse(surf, OUTLINE, (cx - 26, head_cy - 35, 52, 28), 4)
            pygame.draw.rect(surf, _shade(beanie_col, 0.85), (cx - 27, head_cy - 20, 54, 11), border_radius=5)
            pygame.draw.rect(surf, OUTLINE, (cx - 27, head_cy - 20, 54, 11), 4, border_radius=5)
            pygame.draw.circle(surf, WHITE, (cx, head_cy - 37), 6)
            pygame.draw.circle(surf, OUTLINE, (cx, head_cy - 37), 6, 3)
        elif style.hair_style == "spiky":
            pts = [
                (cx - 25, head_cy - 14),
                (cx - 22, head_cy - 33),
                (cx - 9, head_cy - 27),
                (cx, head_cy - 40),
                (cx + 11, head_cy - 27),
                (cx + 23, head_cy - 33),
                (cx + 25, head_cy - 14),
                (cx + 9, head_cy - 18),
                (cx, head_cy - 15),
                (cx - 11, head_cy - 19),
            ]
            pygame.draw.polygon(surf, style.hair, pts)
            pygame.draw.polygon(surf, OUTLINE, pts, 4)
        else:
            pygame.draw.ellipse(surf, style.hair, (cx - 26, head_cy - 30, 52, 22))
            pygame.draw.ellipse(surf, OUTLINE, (cx - 26, head_cy - 30, 52, 22), 4)
            pygame.draw.arc(surf, style.hair, (cx - 24, head_cy - 26, 48, 22), 0.1, math.pi - 0.1, 7)

        # HQ Operator Headset
        if style.role_gear == "hq":
            pygame.draw.arc(surf, (70, 82, 104), (cx - 30, head_cy - 31, 60, 48), 0.15, math.pi - 0.15, 5)
            pygame.draw.ellipse(surf, (248, 190, 72), (cx - 31, head_cy - 11, 10, 16))
            pygame.draw.ellipse(surf, OUTLINE, (cx - 31, head_cy - 11, 10, 16), 3)
            pygame.draw.ellipse(surf, (248, 190, 72), (cx + 21, head_cy - 11, 10, 16))
            pygame.draw.ellipse(surf, OUTLINE, (cx + 21, head_cy - 11, 10, 16), 3)
            pygame.draw.line(surf, OUTLINE, (cx + 24, head_cy + 2), (cx + 7, head_cy + 11), 4)
            pygame.draw.circle(surf, (64, 212, 232), (cx + 6, head_cy + 11), 4)

        return pygame.transform.smoothscale(surf, self.person_size)

    def _render_pigeon(self, is_ack: bool, wing_frame: int) -> pygame.Surface:
        w, h = 96, 80
        surf = pygame.Surface((w, h), pygame.SRCALPHA)

        body_col = (198, 244, 218) if is_ack else (196, 208, 224)
        chest_col = (232, 252, 240) if is_ack else (234, 240, 248)
        wing_col = (122, 222, 168) if is_ack else (154, 170, 194)
        neck_col = (74, 214, 138) if is_ack else (84, 196, 172)
        neck_col2 = (164, 242, 196) if is_ack else (164, 128, 224)

        tail_pts = [(12, 38), (28, 42), (24, 52), (8, 50)]
        pygame.draw.polygon(surf, (112, 126, 148), tail_pts)
        pygame.draw.polygon(surf, OUTLINE, tail_pts, 4)

        pygame.draw.line(surf, (244, 152, 48), (44, 56), (38, 63), 4)
        pygame.draw.line(surf, (244, 152, 48), (52, 56), (48, 63), 4)

        if is_ack:
            env = pygame.Rect(38, 54, 24, 16)
            pygame.draw.rect(surf, (96, 232, 150), env, border_radius=4)
            pygame.draw.rect(surf, OUTLINE, env, 3, border_radius=4)
            pygame.draw.lines(surf, OUTLINE, False, [(44, 62), (48, 66), (56, 58)], 3)
        else:
            env = pygame.Rect(38, 54, 24, 16)
            pygame.draw.rect(surf, (254, 244, 214), env, border_radius=3)
            pygame.draw.rect(surf, OUTLINE, env, 3, border_radius=3)
            pygame.draw.lines(surf, OUTLINE, False, [(39, 55), (50, 63), (61, 55)], 2)
            pygame.draw.circle(surf, (232, 76, 86), (50, 62), 3)

        pygame.draw.ellipse(surf, body_col, (22, 30, 46, 30))
        pygame.draw.ellipse(surf, chest_col, (40, 32, 26, 24))
        pygame.draw.ellipse(surf, OUTLINE, (22, 30, 46, 30), 4)

        pygame.draw.arc(surf, neck_col, (48, 22, 22, 24), -1.1, 1.5, 6)
        pygame.draw.arc(surf, neck_col2, (46, 24, 20, 22), -0.9, 1.2, 4)

        pygame.draw.circle(surf, body_col, (64, 26), 13)
        pygame.draw.circle(surf, OUTLINE, (64, 26), 13, 4)

        beak = [(75, 23), (89, 27), (75, 31)]
        pygame.draw.polygon(surf, (248, 168, 48), beak)
        pygame.draw.polygon(surf, OUTLINE, beak, 3)
        pygame.draw.circle(surf, WHITE, (74, 24), 3)

        pygame.draw.circle(surf, WHITE, (67, 23), 5)
        pygame.draw.circle(surf, OUTLINE, (68, 23), 3)
        pygame.draw.circle(surf, WHITE, (69, 22), 1)

        if wing_frame == 0:
            wing = [(34, 38), (22, 10), (40, 8), (52, 26), (48, 40)]
            bar1 = ((30, 22), (44, 18))
            bar2 = ((33, 28), (47, 24))
        elif wing_frame == 1:
            wing = [(32, 38), (18, 22), (38, 22), (52, 32), (46, 44)]
            bar1 = ((26, 28), (42, 28))
            bar2 = ((28, 34), (44, 34))
        else:
            wing = [(32, 38), (20, 52), (38, 54), (50, 44), (46, 36)]
            bar1 = ((28, 44), (44, 44))
            bar2 = ((30, 49), (42, 49))

        pygame.draw.polygon(surf, wing_col, wing)
        pygame.draw.line(surf, (76, 88, 110), bar1[0], bar1[1], 3)
        pygame.draw.line(surf, (76, 88, 110), bar2[0], bar2[1], 3)
        pygame.draw.polygon(surf, OUTLINE, wing, 4)

        return pygame.transform.smoothscale(surf, self.pigeon_size)

    def _render_cat(self, size: int = 30) -> pygame.Surface:
        s = 72
        surf = pygame.Surface((s, s), pygame.SRCALPHA)
        cx, cy = s // 2, s // 2 + 4
        fur = (246, 154, 68)
        inner_ear = (248, 186, 186)

        left_ear = [(cx - 20, cy - 6), (cx - 22, cy - 28), (cx - 4, cy - 16)]
        right_ear = [(cx + 20, cy - 6), (cx + 22, cy - 28), (cx + 4, cy - 16)]
        for ear in (left_ear, right_ear):
            pygame.draw.polygon(surf, fur, ear)
            pygame.draw.polygon(surf, OUTLINE, ear, 4)
        pygame.draw.polygon(surf, inner_ear, [(cx - 17, cy - 10), (cx - 18, cy - 22), (cx - 8, cy - 15)])
        pygame.draw.polygon(surf, inner_ear, [(cx + 17, cy - 10), (cx + 18, cy - 22), (cx + 8, cy - 15)])

        pygame.draw.ellipse(surf, fur, (cx - 22, cy - 18, 44, 36))
        pygame.draw.ellipse(surf, OUTLINE, (cx - 22, cy - 18, 44, 36), 4)

        for sx in (-6, 0, 6):
            pygame.draw.line(surf, (194, 102, 34), (cx + sx, cy - 16), (cx + sx, cy - 10), 3)

        for ex in (cx - 9, cx + 9):
            pygame.draw.ellipse(surf, (238, 244, 112), (ex - 5, cy - 6, 10, 10))
            pygame.draw.ellipse(surf, OUTLINE, (ex - 5, cy - 6, 10, 10), 2)
            pygame.draw.ellipse(surf, OUTLINE, (ex - 1, cy - 4, 3, 7))

        pygame.draw.polygon(surf, (242, 134, 148), [(cx - 3, cy + 4), (cx + 3, cy + 4), (cx, cy + 8)])
        for side in (-1, 1):
            pygame.draw.line(surf, OUTLINE, (cx + 10 * side, cy + 5), (cx + 25 * side, cy + 3), 2)
            pygame.draw.line(surf, OUTLINE, (cx + 10 * side, cy + 8), (cx + 25 * side, cy + 10), 2)

        return pygame.transform.smoothscale(surf, (size, size))
