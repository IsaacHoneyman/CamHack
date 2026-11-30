from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass

import pygame

OUTLINE = (22, 28, 42)
WHITE = (252, 253, 255)

# Cat coats: every level has its own (Level.cat). fur = head/body/tail, light = paws,
# stripes = forehead marks, ears = outer ears (None = same as fur), eyes = iris colour.
CAT_COATS: dict[str, dict] = {
    "ginger":  {"fur": (246, 154, 68),  "light": (252, 200, 150), "stripes": (194, 102, 34),  "ears": None,         "eyes": (238, 244, 112)},
    "tabby":   {"fur": (156, 120, 84),  "light": (214, 188, 150), "stripes": (88, 62, 40),    "ears": None,         "eyes": (150, 220, 100)},
    "cream":   {"fur": (246, 224, 176), "light": (255, 246, 222), "stripes": (214, 178, 120), "ears": None,         "eyes": (120, 200, 230)},
    "black":   {"fur": (62, 60, 74),    "light": (104, 100, 118), "stripes": (40, 38, 50),    "ears": None,         "eyes": (250, 214, 70)},
    "blue":    {"fur": (124, 146, 178), "light": (180, 196, 218), "stripes": (88, 106, 136),  "ears": None,         "eyes": (170, 236, 120)},
    "siamese": {"fur": (240, 228, 206), "light": (122, 92, 72),   "stripes": (122, 92, 72),   "ears": (98, 72, 56), "eyes": (96, 176, 246)},
    "white":   {"fur": (250, 250, 252), "light": (255, 222, 226), "stripes": (214, 216, 226), "ears": None,         "eyes": (246, 170, 60)},
    "grey":    {"fur": (160, 160, 164), "light": (214, 214, 218), "stripes": (88, 88, 96),    "ears": None,         "eyes": (120, 226, 170)},
    # calico (Midnight Rooftops): white with orange and black patches ("patches": left, right)
    "calico":  {"fur": (250, 244, 234), "light": (255, 232, 222), "stripes": (236, 146, 60),  "ears": None,         "eyes": (240, 196, 70),
                "patches": ((236, 146, 60), (58, 52, 60))},
    # tuxedo (Cloud Kingdom): black with a white muzzle, chest and paws
    "tuxedo":  {"fur": (46, 46, 58),    "light": (248, 248, 252), "stripes": (46, 46, 58),    "ears": None,         "eyes": (140, 226, 110),
                "muzzle": (248, 248, 252)},
    # space cat: purple, in a glass bubble helmet
    "cosmic":  {"fur": (178, 132, 228), "light": (222, 198, 248), "stripes": (118, 78, 178),  "ears": None,         "eyes": (120, 250, 220),
                "helmet": True},
}

# Messenger birds, one per level backdrop. "ack" overrides recolour ack birds green.
BIRD_SPECIES: dict[str, dict] = {
    "pigeon": {
        "body": (196, 208, 224), "chest": (234, 240, 248), "wing": (154, 170, 194),
        "bars": (76, 88, 110), "neck": ((84, 196, 172), (164, 128, 224)),
        "tail": (112, 126, 148), "beak": (248, 168, 48), "legs": (244, 152, 48),
        "ack": {"body": (120, 226, 156), "chest": (196, 248, 214), "wing": (56, 186, 108),
                "neck": ((74, 214, 138), (164, 242, 196))},
    },
    "seagull": {
        "body": (248, 250, 252), "chest": (255, 255, 255), "wing": (178, 190, 204),
        "wing_tip": (36, 40, 52), "tail": (226, 232, 240), "tail_tip": (36, 40, 52),
        "beak": (252, 208, 56), "legs": (240, 168, 132),
        "ack": {"wing": (98, 206, 140), "body": (226, 250, 234)},
    },
    "puffin": {
        "body": (46, 50, 64), "chest": (250, 250, 252), "wing": (56, 60, 76),
        "head": (46, 50, 64), "face": (244, 246, 250), "tail": (40, 44, 56),
        "beak": (246, 104, 52), "legs": (250, 122, 52),
        "ack": {"wing": (52, 168, 100), "body": (40, 96, 70), "head": (40, 96, 70)},
    },
    "robin": {
        "body": (150, 112, 80), "chest": (240, 112, 64), "wing": (118, 86, 60),
        "head": (150, 112, 80), "face": (240, 112, 64), "tail": (104, 76, 54),
        "beak": (70, 56, 46), "legs": (150, 104, 80),
        "ack": {"body": (96, 176, 120), "head": (96, 176, 120), "wing": (56, 150, 96)},
    },
    "pelican": {
        "body": (246, 246, 240), "chest": (255, 255, 252), "wing": (214, 218, 224),
        "wing_tip": (44, 46, 58), "tail": (226, 228, 232), "head": (250, 248, 236),
        "beak": (252, 204, 92), "pouch": (246, 150, 84), "legs": (240, 160, 70),
        "ack": {"wing": (98, 206, 140), "body": (220, 248, 230)},
    },
    "crow": {
        "body": (46, 48, 62), "chest": (62, 64, 82), "wing": (32, 34, 48), "head": (46, 48, 62),
        "neck": ((92, 84, 160), (64, 100, 160)), "tail": (28, 30, 42), "beak": (96, 98, 112),
        "legs": (72, 72, 84),
        "ack": {"body": (70, 150, 110), "head": (70, 150, 110), "wing": (56, 168, 108), "chest": (120, 200, 150)},
    },
    "duck": {
        "body": (196, 196, 204), "chest": (152, 88, 60), "wing": (160, 156, 164),
        "bars": (60, 96, 210), "neck": ((250, 250, 250), (250, 250, 250)),
        "head": (40, 132, 84), "tail": (60, 60, 70), "beak": (248, 206, 60), "legs": (246, 150, 50),
        "ack": {"body": (150, 226, 170), "wing": (64, 182, 112)},
    },
    "astro": {  # a pigeon in a spacesuit and a glass bubble helmet
        "body": (236, 238, 246), "chest": (252, 252, 255), "wing": (196, 204, 222),
        "bars": (250, 130, 70), "head": (196, 208, 224), "neck": ((84, 196, 172), (164, 128, 224)),
        "tail": (170, 180, 200), "beak": (248, 168, 48), "legs": (120, 130, 150), "helmet": True,
        "ack": {"body": (170, 236, 192), "chest": (214, 250, 226), "wing": (80, 196, 128)},
    },
    "owl": {  # a barn-brown owl: round face disc, ear tufts, big amber eyes, little hooked beak
        "body": (150, 108, 70), "chest": (238, 218, 178), "wing": (118, 84, 54), "bars": (238, 218, 178),
        "head": (150, 108, 70), "tail": (110, 78, 50), "beak": (236, 186, 90), "legs": (226, 196, 140),
        "face": (242, 228, 200), "eyes": (252, 176, 40),
        "ack": {"body": (86, 162, 110), "head": (86, 162, 110), "wing": (56, 140, 90), "tail": (50, 124, 80)},
    },
    "swift": {  # a sooty swift: long scythe wings, forked tail, pale throat
        "body": (70, 68, 84), "chest": (214, 208, 204), "wing": (50, 50, 66), "head": (70, 68, 84),
        "tail": (46, 46, 60), "beak": (40, 40, 50), "legs": (90, 88, 100),
        "ack": {"body": (70, 160, 110), "head": (70, 160, 110), "wing": (48, 136, 90), "tail": (40, 120, 80)},
    },
    "kingfisher": {
        "body": (34, 128, 196), "chest": (246, 138, 54), "wing": (26, 100, 172),
        "bars": (126, 222, 246), "head": (34, 128, 196), "tail": (22, 86, 150),
        "beak": (44, 44, 56), "legs": (240, 104, 70),
        "ack": {"body": (70, 176, 116), "head": (70, 176, 116), "wing": (48, 150, 96), "tail": (40, 130, 86)},
    },
}


def _draw_bubble_helmet(surf: pygame.Surface, centre: tuple[int, int], r: int) -> None:
    """A glass space helmet over a head: tinted glass, a rim and a shine (blended, not painted over)."""
    x, y = centre
    glass = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    pygame.draw.circle(glass, (170, 226, 255, 70), (x, y), r)
    pygame.draw.arc(glass, (255, 255, 255, 210), (x - r + 5, y - r + 5, r * 2 - 10, r * 2 - 10), 1.9, 2.9, 3)  # shine
    pygame.draw.circle(glass, (255, 255, 255, 230), (x - r * 0.45, y - r * 0.5), max(2, r // 9))
    pygame.draw.circle(glass, (40, 60, 90, 255), (x, y), r, 3)                # rim
    pygame.draw.circle(glass, (220, 240, 255, 200), (x, y), r - 3, 1)
    surf.blit(glass, (0, 0))


def _draw_heart(surf: pygame.Surface, centre: tuple[float, float], r: float, colour, outline: bool = True) -> None:
    """A love heart of half-width `r` centred on `centre` (two lobes and a point)."""
    x, y = centre
    lobe = r * 0.55
    pts = [(x - r, y - r * 0.15), (x, y + r * 0.95), (x + r, y - r * 0.15)]
    if outline:
        for lx in (x - lobe * 0.85, x + lobe * 0.85):
            pygame.draw.circle(surf, OUTLINE, (lx, y - r * 0.3), lobe + 2)
        pygame.draw.polygon(surf, OUTLINE, [(px, py + (3 if py > y else 0)) for px, py in
                                            [(x - r - 2, y - r * 0.15), (x, y + r * 0.95 + 2), (x + r + 2, y - r * 0.15)]])
    for lx in (x - lobe * 0.85, x + lobe * 0.85):
        pygame.draw.circle(surf, colour, (lx, y - r * 0.3), lobe)
    pygame.draw.polygon(surf, colour, pts)
    pygame.draw.circle(surf, (255, 220, 230), (x - lobe * 0.9, y - r * 0.45), max(1, r * 0.16))  # shine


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
        self._pigeons: dict[tuple, pygame.Surface] = {}
        self._cats: dict[tuple[int, str], pygame.Surface] = {}

    def get_person(self, name: str, role: str = "relay", state: str = "normal") -> pygame.Surface:
        """Return cached standing cartoon person sprite (`state` in {'normal', 'working', 'down'})."""
        key = (f"{name}:{role}", state)
        if key not in self._people:
            style = _style_for_name(name, role)
            self._people[key] = self._render_person(style, state)
        return self._people[key]

    def get_pigeon(self, is_ack: bool, wing_frame: int, facing_right: bool,
                   species: str = "pigeon", reboot: bool = False) -> pygame.Surface:
        """Return a cached cartoon messenger bird for animation frame `wing_frame` (0..2).
        `species` is one of BIRD_SPECIES (each level has its own bird); `reboot` marks a
        reboot pigeon (amber envelope with a power symbol)."""
        frame = wing_frame % 3
        dir_key = 1 if facing_right else -1
        kind = "reboot" if reboot else ("ack" if is_ack else "data")
        key = (species, kind, frame, dir_key)
        if key not in self._pigeons:
            base_key = (species, kind, frame, 1)
            if base_key not in self._pigeons:
                self._pigeons[base_key] = self._render_pigeon(kind, frame, species)
            if dir_key == -1:
                self._pigeons[key] = pygame.transform.flip(self._pigeons[base_key], True, False)
        return self._pigeons[key]

    def get_cat(self, size: int = 30, coat: str = "ginger") -> pygame.Surface:
        """Cached cat head; `coat` is one of CAT_COATS (each level has its own)."""
        key = (size, coat if coat in CAT_COATS else "ginger")
        if key not in self._cats:
            self._cats[key] = self._render_cat(size, key[1])
        return self._cats[key]

    def get_bear(self, who: str, state: str = "normal") -> pygame.Surface:
        """The bear easter egg: You as "isaac" (brown, teal courier cap), HQs as "phoebe"
        (caramel, pink bow), each with a love heart on the tummy. Same size as a person."""
        key = (f"bear:{who}", state)
        if key not in self._people:
            self._people[key] = self._render_bear(who, state)
        return self._people[key]

    def _render_bear(self, who: str, state: str) -> pygame.Surface:
        w, h = 136, 176  # 2x supersampled, like the people
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        cx, head_cy = w // 2, 60
        if who == "isaac":
            fur, light = (150, 100, 64), (232, 200, 160)
        else:
            fur, light = (226, 168, 106), (252, 226, 192)
        dark = _shade(fur, 0.7)

        for fx in (cx - 20, cx + 20):  # feet, with paw pads
            foot = pygame.Rect(fx - 15, 148, 30, 20)
            pygame.draw.ellipse(surf, fur, foot)
            pygame.draw.ellipse(surf, OUTLINE, foot, 4)
            pygame.draw.ellipse(surf, light, (fx - 7, 154, 14, 9))
        body = pygame.Rect(cx - 34, 84, 68, 72)
        pygame.draw.ellipse(surf, fur, body)
        pygame.draw.ellipse(surf, OUTLINE, body, 4)
        pygame.draw.ellipse(surf, light, (cx - 22, 98, 44, 50))  # tummy
        _draw_heart(surf, (cx, 124), 13, (238, 72, 110))          # the love heart
        arm_dy = -14 if state == "working" else 0                # arms up when busy (a hug!)
        for side in (-1, 1):
            arm = pygame.Rect(0, 0, 20, 34)
            arm.center = (cx + side * 34, 110 + arm_dy)
            pygame.draw.ellipse(surf, fur, arm)
            pygame.draw.ellipse(surf, OUTLINE, arm, 4)

        for side in (-1, 1):  # ears
            pygame.draw.circle(surf, fur, (cx + side * 25, head_cy - 24), 13)
            pygame.draw.circle(surf, OUTLINE, (cx + side * 25, head_cy - 24), 13, 4)
            pygame.draw.circle(surf, light, (cx + side * 25, head_cy - 24), 6)
        pygame.draw.circle(surf, fur, (cx, head_cy), 31)
        pygame.draw.circle(surf, OUTLINE, (cx, head_cy), 31, 4)
        pygame.draw.ellipse(surf, light, (cx - 15, head_cy + 2, 30, 22))  # muzzle
        pygame.draw.ellipse(surf, OUTLINE, (cx - 6, head_cy + 4, 12, 8))  # nose
        pygame.draw.arc(surf, OUTLINE, (cx - 9, head_cy + 8, 9, 10), math.pi + 0.3, 2 * math.pi, 3)  # smile
        pygame.draw.arc(surf, OUTLINE, (cx, head_cy + 8, 9, 10), math.pi, 2 * math.pi - 0.3, 3)
        for ex in (cx - 13, cx + 13):
            if state == "working":  # happy squint
                pygame.draw.arc(surf, OUTLINE, (ex - 6, head_cy - 12, 12, 10), 0.3, math.pi - 0.3, 4)
            else:
                pygame.draw.circle(surf, OUTLINE, (ex, head_cy - 6), 5)
                pygame.draw.circle(surf, WHITE, (ex + 2, head_cy - 8), 2)
            pygame.draw.ellipse(surf, (244, 140, 150), (ex - 7 + (-4 if ex < cx else 4), head_cy + 2, 12, 7))  # blush
        if who == "isaac":  # You's teal courier cap
            cap = (34, 152, 142)
            pygame.draw.ellipse(surf, cap, (cx - 26, head_cy - 36, 52, 24))
            pygame.draw.ellipse(surf, OUTLINE, (cx - 26, head_cy - 36, 52, 24), 4)
            pygame.draw.ellipse(surf, _shade(cap, 0.8), (cx - 3, head_cy - 24, 34, 11))
            pygame.draw.ellipse(surf, OUTLINE, (cx - 3, head_cy - 24, 34, 11), 4)
        else:  # a pink bow on one ear
            bx, by = cx + 25, head_cy - 34
            for side in (-1, 1):
                wing = [(bx, by), (bx + side * 16, by - 9), (bx + side * 16, by + 9)]
                pygame.draw.polygon(surf, (246, 120, 170), wing)
                pygame.draw.polygon(surf, OUTLINE, wing, 3)
            pygame.draw.circle(surf, (250, 160, 196), (bx, by), 5)
            pygame.draw.circle(surf, OUTLINE, (bx, by), 5, 3)
        return pygame.transform.smoothscale(surf, self.person_size)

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
        elif state == "asleep":  # crashed: eyes shut, mouth a little open, snoozing
            for ex in (cx - 10, cx + 10):
                pygame.draw.arc(surf, OUTLINE, (ex - 6, head_cy - 8, 12, 9), math.pi + 0.3, -0.3, 4)
            pygame.draw.ellipse(surf, (150, 70, 80), (cx - 4, head_cy + 6, 8, 9))
            pygame.draw.ellipse(surf, OUTLINE, (cx - 4, head_cy + 6, 8, 9), 3)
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

    def _render_pigeon(self, kind: str, wing_frame: int, species: str = "pigeon") -> pygame.Surface:
        w, h = 96, 80
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        pal = dict(BIRD_SPECIES.get(species, BIRD_SPECIES["pigeon"]))
        if kind == "ack":
            pal.update(pal.get("ack", {}))
        body_col, chest_col, wing_col = pal["body"], pal["chest"], pal["wing"]
        head_col = pal.get("head", body_col)

        tail_pts = ([(26, 40), (4, 34), (14, 45), (2, 56), (26, 50)] if species == "swift"  # forked
                    else [(12, 38), (28, 42), (24, 52), (8, 50)])
        pygame.draw.polygon(surf, pal["tail"], tail_pts)
        if pal.get("tail_tip"):
            pygame.draw.polygon(surf, pal["tail_tip"], [(8, 50), (12, 44), (14, 51)])
        pygame.draw.polygon(surf, OUTLINE, tail_pts, 4)

        pygame.draw.line(surf, pal["legs"], (44, 56), (38, 63), 4)
        pygame.draw.line(surf, pal["legs"], (52, 56), (48, 63), 4)

        env = pygame.Rect(38, 54, 24, 16)
        if kind == "ack":
            pygame.draw.rect(surf, (96, 232, 150), env, border_radius=4)
            pygame.draw.rect(surf, OUTLINE, env, 3, border_radius=4)
            pygame.draw.lines(surf, OUTLINE, False, [(44, 62), (48, 66), (56, 58)], 3)
        elif kind == "reboot":
            pygame.draw.rect(surf, (252, 196, 74), env, border_radius=4)
            pygame.draw.rect(surf, OUTLINE, env, 3, border_radius=4)
            pygame.draw.arc(surf, OUTLINE, (44, 57, 12, 12), 2.2, 7.2, 3)  # power symbol
            pygame.draw.line(surf, OUTLINE, (50, 56), (50, 62), 3)
        else:
            pygame.draw.rect(surf, (254, 244, 214), env, border_radius=3)
            pygame.draw.rect(surf, OUTLINE, env, 3, border_radius=3)
            pygame.draw.lines(surf, OUTLINE, False, [(39, 55), (50, 63), (61, 55)], 2)
            pygame.draw.circle(surf, (232, 76, 86), (50, 62), 3)

        pygame.draw.ellipse(surf, body_col, (22, 30, 46, 30))
        pygame.draw.ellipse(surf, chest_col, (40, 32, 26, 24))
        pygame.draw.ellipse(surf, OUTLINE, (22, 30, 46, 30), 4)

        if pal.get("neck"):
            pygame.draw.arc(surf, pal["neck"][0], (48, 22, 22, 24), -1.1, 1.5, 6)
            pygame.draw.arc(surf, pal["neck"][1], (46, 24, 20, 22), -0.9, 1.2, 4)

        if species == "owl":  # ear tufts, behind the head
            for tuft in ([(54, 20), (52, 5), (61, 15)], [(68, 15), (74, 3), (75, 18)]):
                pygame.draw.polygon(surf, head_col, tuft)
                pygame.draw.polygon(surf, OUTLINE, tuft, 3)
        pygame.draw.circle(surf, head_col, (64, 26), 13)
        if species == "owl":  # the round face disc
            pygame.draw.circle(surf, pal["face"], (66, 27), 11)
        elif pal.get("face"):  # puffin's white face patch / robin's red face
            pygame.draw.ellipse(surf, pal["face"], (60, 18, 16, 16))
        if species == "pelican":  # little tuft on the crown
            pygame.draw.lines(surf, OUTLINE, False, [(58, 15), (55, 8), (62, 13)], 3)
        pygame.draw.circle(surf, OUTLINE, (64, 26), 13, 4)

        if species == "puffin":  # big striped triangular bill
            beak = [(74, 17), (90, 28), (74, 35)]
            pygame.draw.polygon(surf, (246, 104, 52), beak)
            pygame.draw.line(surf, (252, 206, 70), (77, 19), (77, 33), 3)
            pygame.draw.line(surf, (70, 80, 96), (74, 18), (74, 34), 3)
            pygame.draw.polygon(surf, OUTLINE, beak, 3)
        elif species == "pelican":  # long bill with a big orange pouch underneath
            pouch = [(74, 28), (94, 30), (86, 41), (77, 38)]
            pygame.draw.polygon(surf, pal["pouch"], pouch)
            pygame.draw.polygon(surf, OUTLINE, pouch, 3)
            bill = [(74, 22), (95, 27), (94, 31), (74, 29)]
            pygame.draw.polygon(surf, pal["beak"], bill)
            pygame.draw.polygon(surf, OUTLINE, bill, 3)
        elif species == "owl":  # short hooked beak between the eyes, pointing down
            beak = [(64, 28), (70, 28), (67, 35)]
            pygame.draw.polygon(surf, pal["beak"], beak)
            pygame.draw.polygon(surf, OUTLINE, beak, 2)
        elif species == "duck":  # flat rounded bill
            bill = pygame.Rect(73, 22, 18, 9)
            pygame.draw.rect(surf, pal["beak"], bill, border_radius=4)
            pygame.draw.rect(surf, OUTLINE, bill, 3, border_radius=4)
            pygame.draw.circle(surf, OUTLINE, (84, 24), 1)
        else:
            beak = ([(75, 24), (86, 27), (75, 30)] if species == "robin"
                    else [(75, 22), (95, 27), (75, 31)] if species == "kingfisher"  # long dagger bill
                    else [(75, 23), (89, 27), (75, 31)])
            pygame.draw.polygon(surf, pal["beak"], beak)
            if species == "seagull":
                pygame.draw.circle(surf, (226, 60, 60), (83, 28), 2)
            pygame.draw.polygon(surf, OUTLINE, beak, 3)
            pygame.draw.circle(surf, WHITE, (74, 24), 3)

        if species == "owl":  # two big round eyes, facing out
            for ex in (61, 72):
                pygame.draw.circle(surf, pal["eyes"], (ex, 23), 5)
                pygame.draw.circle(surf, OUTLINE, (ex, 23), 5, 2)
                pygame.draw.circle(surf, OUTLINE, (ex + 1, 23), 2)
                pygame.draw.circle(surf, WHITE, (ex + 2, 22), 1)
        else:
            pygame.draw.circle(surf, WHITE, (67, 23), 5)
            pygame.draw.circle(surf, OUTLINE, (68, 23), 3)
            pygame.draw.circle(surf, WHITE, (69, 22), 1)
        if species == "seagull":  # stern little brow
            pygame.draw.line(surf, OUTLINE, (62, 17), (71, 19), 3)
        if pal.get("helmet"):  # glass bubble helmet over the head (a separate layer so the glass blends)
            _draw_bubble_helmet(surf, (69, 25), 21)

        if wing_frame == 0:
            wing = [(34, 38), (22, 10), (40, 8), (52, 26), (48, 40)]
            bar1, bar2 = ((30, 22), (44, 18)), ((33, 28), (47, 24))
            tip = [(22, 10), (40, 8), (34, 16), (26, 17)]
        elif wing_frame == 1:
            wing = [(32, 38), (18, 22), (38, 22), (52, 32), (46, 44)]
            bar1, bar2 = ((26, 28), (42, 28)), ((28, 34), (44, 34))
            tip = [(18, 22), (38, 22), (34, 27), (22, 27)]
        else:
            wing = [(32, 38), (20, 52), (38, 54), (50, 44), (46, 36)]
            bar1, bar2 = ((28, 44), (44, 44)), ((30, 49), (42, 49))
            tip = [(20, 52), (38, 54), (35, 49), (24, 48)]

        if species == "swift":  # long scythe wings, swept back past the tail
            wing = [(wing[0][0] + 2, wing[0][1])] + [(x - 12, y + (-4 if wing_frame == 0 else 4 if wing_frame == 2 else 0))
                                                     for x, y in wing[1:3]] + wing[3:]
        pygame.draw.polygon(surf, wing_col, wing)
        if pal.get("wing_tip"):
            pygame.draw.polygon(surf, pal["wing_tip"], tip)
        if pal.get("bars"):
            pygame.draw.line(surf, pal["bars"], bar1[0], bar1[1], 3)
            pygame.draw.line(surf, pal["bars"], bar2[0], bar2[1], 3)
        pygame.draw.polygon(surf, OUTLINE, wing, 4)

        return pygame.transform.smoothscale(surf, self.pigeon_size)

    def _render_cat(self, size: int = 30, coat: str = "ginger") -> pygame.Surface:
        s = 72
        surf = pygame.Surface((s, s), pygame.SRCALPHA)
        cx, cy = s // 2, s // 2 + 4
        c = CAT_COATS[coat]
        fur = c["fur"]
        ear_fur = c["ears"] or fur
        inner_ear = (248, 186, 186)

        left_ear = [(cx - 20, cy - 6), (cx - 22, cy - 28), (cx - 4, cy - 16)]
        right_ear = [(cx + 20, cy - 6), (cx + 22, cy - 28), (cx + 4, cy - 16)]
        patches = c.get("patches")
        for k, ear in enumerate((left_ear, right_ear)):
            pygame.draw.polygon(surf, patches[k] if patches else ear_fur, ear)
            pygame.draw.polygon(surf, OUTLINE, ear, 4)
        pygame.draw.polygon(surf, inner_ear, [(cx - 17, cy - 10), (cx - 18, cy - 22), (cx - 8, cy - 15)])
        pygame.draw.polygon(surf, inner_ear, [(cx + 17, cy - 10), (cx + 18, cy - 22), (cx + 8, cy - 15)])

        pygame.draw.ellipse(surf, fur, (cx - 22, cy - 18, 44, 36))
        if patches:  # calico: an orange patch over one eye, a black one over the other (kept inside the head)
            patch = pygame.Surface((s, s), pygame.SRCALPHA)
            pygame.draw.ellipse(patch, patches[0], (cx - 26, cy - 22, 26, 24))
            pygame.draw.ellipse(patch, patches[1], (cx + 4, cy - 22, 22, 18))
            mask = pygame.Surface((s, s), pygame.SRCALPHA)
            pygame.draw.ellipse(mask, (255, 255, 255, 255), (cx - 22, cy - 18, 44, 36))
            patch.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
            surf.blit(patch, (0, 0))
        if c.get("muzzle"):  # tuxedo: a white muzzle and chin
            pygame.draw.ellipse(surf, c["muzzle"], (cx - 13, cy - 1, 26, 18))
        pygame.draw.ellipse(surf, OUTLINE, (cx - 22, cy - 18, 44, 36), 4)

        if not patches and not c.get("muzzle"):
            for sx in (-6, 0, 6):
                pygame.draw.line(surf, c["stripes"], (cx + sx, cy - 16), (cx + sx, cy - 10), 3)

        for ex in (cx - 9, cx + 9):
            pygame.draw.ellipse(surf, c["eyes"], (ex - 5, cy - 6, 10, 10))
            pygame.draw.ellipse(surf, OUTLINE, (ex - 5, cy - 6, 10, 10), 2)
            pygame.draw.ellipse(surf, OUTLINE, (ex - 1, cy - 4, 3, 7))

        pygame.draw.polygon(surf, (242, 134, 148), [(cx - 3, cy + 4), (cx + 3, cy + 4), (cx, cy + 8)])
        for side in (-1, 1):
            pygame.draw.line(surf, OUTLINE, (cx + 10 * side, cy + 5), (cx + 25 * side, cy + 3), 2)
            pygame.draw.line(surf, OUTLINE, (cx + 10 * side, cy + 8), (cx + 25 * side, cy + 10), 2)
        if c.get("helmet"):  # space cat: a glass bubble over the whole head, ears and all
            _draw_bubble_helmet(surf, (cx, cy - 4), 32)

        return pygame.transform.smoothscale(surf, (size, size))
