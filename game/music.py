"""8-bit background music, synthesized in code (no files), one looping tune per level.

Like an old console: four channels, each on its own reserved mixer channel and all
the same length so they loop in step:
  lead   - a soft 25% pulse wave playing the melody,
  arp    - a quiet 12.5% pulse rippling through the chord in 16th notes,
  bass   - a stepped triangle wave on the chord roots,
  drums  - noise snare / hats and a pitched-down kick.

Tunes are written as a chord per bar plus a melody in 8th notes ("E5", "-" = hold,
"." = rest). Bass, arp and drums are generated from the chords and short pattern
strings. Notes are built by tiling pre-made waveform cycles (fast C-level array ops),
so a tune takes a fraction of a second to build, the first time its level starts. That's
done a slice at a time across frames (`update`, ~5 ms a frame), like the ambience, so a new
backdrop never freezes the game (in the browser, a freeze also starves the audio and it
crackles); the tune fades in once it's ready.
"""
from __future__ import annotations

import math
import random
import time
from array import array

import pygame

from game.ambience import Ambience

NOTE_INDEX = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi(name: str) -> int:
    """'C#5' / 'Bb4' -> MIDI note number."""
    n = NOTE_INDEX[name[0]]
    rest = name[1:]
    while rest and rest[0] in "#b":
        n += 1 if rest[0] == "#" else -1
        rest = rest[1:]
    return n + 12 * (int(rest) + 1)


def freq(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def chord_notes(name: str) -> list[int]:
    """'Am' -> semitones above the root [0, 3, 7] and the root's pitch class."""
    root = name[0]
    rest = name[1:]
    pc = NOTE_INDEX[root]
    while rest and rest[0] in "#b":
        pc += 1 if rest[0] == "#" else -1
        rest = rest[1:]
    third = 3 if rest.startswith("m") else 4
    return [pc % 12, third, 7]


# ---- the tunes: one per backdrop theme (Level.theme)

TUNES = {
    6: {  # tutorial chalkboard: a laid-back study groove, low and mellow under all the reading
        "bpm": 100, "chords": "F Dm Gm C F Dm Bb C", "lead": "pulse50",
        "melody": ["A4 - C5 - F5 - . E5", "D5 - - - A4 - - .", "Bb4 - D5 - G5 - F5 D5", "E5 - - - C5 - . .",
                   "A4 - C5 - F5 - A5 -", "G5 - F5 - D5 - . F5", "F5 - D5 - Bb4 - C5 D5", "C5 - - - - - . ."],
        "bass": "1 - . 5 8 - 5 .", "drums": "k...h.h.s...h..h", "arp": False,
    },
    0: {  # park: bouncy
        "bpm": 126, "chords": "G C G D Em C D G",
        "melody": ["G5 - B5 - A5 G5 D5 -", "E5 - G5 - E5 D5 C5 -", "D5 - G5 - B5 - A5 G5", "A5 - - - F#5 - D5 -",
                   "E5 G5 B5 - G5 E5 B4 -", "C5 E5 G5 - E5 - C5 -", "D5 F#5 A5 - B5 A5 F#5 D5", "G5 - - - . . D5 -"],
        "bass": "1 . 5 . 1 . 5 .", "drums": "k.h.s.h.k.h.s.hh", "arp": True,
    },
    1: {  # beach: calypso lilt
        "bpm": 112, "chords": "F Bb C F Dm Bb C F",
        "melody": ["C5 - F5 . A5 - F5 C5", "D5 - F5 . Bb5 - A5 G5", "G5 - E5 . C5 - E5 G5", "F5 - - - . . C5 D5",
                   "F5 - A5 . D6 - A5 F5", "Bb5 - A5 . G5 - F5 D5", "E5 - G5 . C6 - Bb5 G5", "F5 - - - . . . ."],
        "bass": "1 - . 1 5 - . 5", "drums": "k..hs.h.k.hhs.h.", "arp": False,
    },
    3: {  # container port: steady minor-key chug
        "bpm": 104, "chords": "Dm Dm Bb C Dm Dm Gm A",
        "melody": ["D5 . D5 . F5 - E5 D5", "A5 - - - G5 F5 E5 -", "F5 . F5 . Bb5 - A5 G5", "G5 - - - E5 - C5 -",
                   "D5 . D5 . F5 - A5 -", "D6 - C6 - A5 - F5 -", "G5 - Bb5 - D6 - Bb5 G5", "A5 - - - C#5 - E5 -"],
        "bass": "1 1 . 1 1 1 . 5", "drums": "k.h.s.hkk.h.s.h.", "arp": True,
    },
    4: {  # flooded town at sunset: slower, wistful
        "bpm": 92, "chords": "Am F C G Am F G E",
        "melody": ["E5 - - - A5 - C6 -", "C6 - A5 - - - F5 -", "G5 - - - E5 - G5 -", "D6 - B5 - - - G5 -",
                   "A5 - C6 - E6 - - -", "D6 - C6 - A5 - F5 -", "B5 - - - D6 - B5 -", "G#5 - - - E5 - - -"],
        "bass": "1 - - - 5 - - -", "drums": "k.......s.......", "arp": True,
    },
    5: {  # blizzard: fast and driving
        "bpm": 138, "chords": "Em C D B Em C Am B",
        "melody": ["E5 - G5 - B5 - G5 E5", "E5 - G5 - C6 - B5 A5", "F#5 - A5 - D6 - C6 A5", "B5 - - - D#5 - F#5 -",
                   "E6 - D6 - B5 - G5 -", "C6 - B5 - G5 - E5 -", "A5 - C6 - E6 - C6 A5", "B5 - - - A5 - F#5 D#5"],
        "bass": "1 1 8 1 1 1 8 5", "drums": "k.hhs.hhk.hhs.hs", "arp": True,
    },
}
TUNES[2] = {  # thunder green: a pattering, brooding C-minor tune for the rain
    "bpm": 118, "chords": "Cm Ab Eb Bb Cm Ab Fm G",
    "melody": ["G5 . G5 . Eb5 - C5 -", "Ab5 - G5 - Eb5 - C5 -", "Bb5 . Bb5 . G5 - Eb5 -", "F5 - - - D5 - Bb4 -",
               "C6 - Bb5 - G5 . G5 .", "Ab5 - C6 - Eb6 - C6 -", "F5 - Ab5 - C6 - Ab5 F5", "G5 - - - B4 - D5 -"],
    "bass": "1 . 1 5 . 5 1 .", "drums": "k.hhs.h.k.hhs.hh", "arp": True,
}
TUNES[7] = {  # volcano ridge: the last level - fastest, pounding, minor key
    "bpm": 144, "chords": "Dm Bb Gm A Dm Bb C A",
    "melody": ["D5 - F5 - A5 - D6 -", "C6 - Bb5 - F5 - D5 -", "G5 - Bb5 - D6 - C6 Bb5", "A5 - - - C#6 - E5 -",
               "F5 E5 D5 - A5 - D6 -", "D6 C6 Bb5 - F5 - D5 -", "E5 - G5 - C6 - Bb5 G5", "A5 - - - E5 - C#5 -"],
    "bass": "1 1 8 1 1 1 8 5", "drums": "kkh.s.hhkkh.s.hs", "arp": True,
}

TUNES[8] = {  # comet causeway: the space finale - bright, fast and sparkly, in E major
    "bpm": 150, "chords": "E C#m A B E G#m A B", "lead": "pulse50",
    "melody": ["E5 G#5 B5 - E6 - B5 G#5", "C#6 - B5 - G#5 - E5 -", "A5 - C#6 - E6 - C#6 A5", "B5 - - - D#6 - F#5 -",
               "G#5 - B5 - E6 - G#6 -", "G#6 - F#6 - D#6 - B5 -", "C#6 - A5 - E6 - C#6 -", "B5 - D#6 - F#6 - - -"],
    "bass": "1 8 1 8 5 8 5 8", "drums": "k.hhs.hhk.hks.hh", "arp": True,
}

TUNES[9] = {  # midnight rooftops: a sneaky, sleepy G-minor nocturne, tiptoeing over the roofs
    "bpm": 100, "chords": "Gm Eb Cm D Gm Eb F D", "lead": "pulse50",
    "melody": ["D5 - G5 - Bb5 - A5 G5", "G5 - - - Eb5 - . .", "C5 - Eb5 - G5 - F5 Eb5", "D5 - - - F#5 - A5 -",
               "Bb5 - A5 - G5 - D5 -", "Eb5 - G5 - Bb5 - G5 -", "F5 - A5 - C6 - A5 F5", "F#5 - - - D5 - . ."],
    "bass": "1 . 5 . 1 . 5 .", "drums": "k...h.s.k.h.s...", "arp": True,
}
TUNES[10] = {  # cloud kingdom: bright and airy, floating along in F major
    "bpm": 122, "chords": "F C Dm Bb F Am Bb C", "lead": "pulse50",
    "melody": ["A5 - C6 - F6 - C6 A5", "G5 - - - E5 - G5 -", "F5 - A5 - D6 - C6 A5", "Bb5 - - - D6 - F5 -",
               "C6 - A5 - F5 - A5 C6", "E6 - - - C6 - A5 -", "D6 - Bb5 - F5 - G5 A5", "G5 - - - . . C5 -"],
    "bass": "1 - 5 - 1 - 5 -", "drums": "k...h.h.s...h.h.", "arp": True,
}

# Off the map: the title screen's main theme and the end credits
TUNES["title"] = {  # catchy and upbeat: the game's theme tune
    "bpm": 128, "chords": "D A Bm G D A G A",
    "melody": ["D5 F#5 A5 - B5 A5 F#5 -", "E5 - A5 - C#5 - E5 -", "F#5 - B5 - A5 F#5 D5 -", "G5 - - - B5 - A5 G5",
               "D5 F#5 A5 - B5 A5 F#5 A5", "B5 - A5 - E5 - C#5 E5", "D5 - G5 - B5 - A5 G5", "A5 - - - - - . ."],
    "bass": "1 . 8 . 5 . 8 .", "drums": "k.h.s.h.k.hks.h.", "arp": True,
}
TUNES["credits"] = {  # warm and round: a thank-you
    "bpm": 96, "chords": "C G Am F C G F G", "lead": "pulse50",
    "melody": ["E5 - - - G5 - E5 D5", "D5 - - - G5 - B4 -", "C5 - E5 - A5 - G5 E5", "F5 - - - A5 - G5 F5",
               "E5 - G5 - C5 - E5 G5", "G5 - - - D5 - B4 D5", "C5 - F5 - A5 - G5 F5", "D5 - - - - - . ."],
    "bass": "1 - 5 - 8 - 5 -", "drums": "k...h...s...h...", "arp": True,
}

BUILD_SLICE = 0.005  # seconds of tune-building allowed per frame
LEVELS_DB = {"lead": 0.15, "arp": 0.035, "bass": 0.22, "drums": 0.33}  # channel mix
MUSIC_VOLUME = 0.30  # well under the sound effects


class Music:
    CHANNELS = 4

    def __init__(self, sfx) -> None:
        self.sfx = sfx
        self.enabled = bool(getattr(sfx, "enabled", False))
        self.theme: int | str | None = None  # a Level.theme, or "title" / "credits"
        self.ducked = False
        self._cache: dict[int, list[pygame.mixer.Sound]] = {}
        self._tables: dict[tuple, array] = {}
        self._job: tuple | None = None  # (theme, generator): a tune being built a slice at a time
        self.ambience: Ambience | None = None  # the backdrop's soundscape, on the 5th reserved channel
        if not self.enabled:
            return
        try:
            self.rate, _, self.out_channels = pygame.mixer.get_init()
            pygame.mixer.set_num_channels(max(16, pygame.mixer.get_num_channels()))
            pygame.mixer.set_reserved(self.CHANNELS + 1)  # sound effects never steal these
            self.channels = [pygame.mixer.Channel(i) for i in range(self.CHANNELS)]
            self.ambience = Ambience(self.sfx, self.CHANNELS)
        except (pygame.error, TypeError):
            self.enabled = False

    # ---- playing

    def play(self, theme: int | str) -> None:
        """Loop the tune for `theme` (a Level.theme, "title" or "credits"); keeps going if
        it's already the one playing."""
        if not self.enabled:
            return
        if self.ambience is not None:
            self.ambience.play(theme)
        if theme == self.theme and self.channels[0].get_busy():
            self.duck(False)
            return
        self.theme = theme
        self.ducked = False
        if self.sfx.muted:
            return
        self._start()

    def _start(self) -> None:
        tune = TUNES.get(self.theme)
        if tune is None:
            return
        if self.theme not in self._cache:  # build it over the next frames (see update), then start
            if not self._job or self._job[0] != self.theme:
                self._job = (self.theme, self._build_steps(tune))
            for ch in self.channels:
                ch.fadeout(400)
            return
        for ch, snd in zip(self.channels, self._cache[self.theme]):
            ch.stop()
        for ch, snd in zip(self.channels, self._cache[self.theme]):  # start together: they loop in step
            ch.set_volume(self._volume())
            ch.play(snd, loops=-1, fade_ms=450)

    def _volume(self) -> float:
        """Music level: under the effects, follows the Settings volume, dips when ducked."""
        return MUSIC_VOLUME * getattr(self.sfx, "volume", 1.0) * (0.45 if self.ducked else 1.0)

    def refresh_volume(self) -> None:
        """The Settings volume changed."""
        if self.enabled:
            for ch in self.channels:
                ch.set_volume(self._volume())
            if self.ambience is not None:
                self.ambience.refresh_volume()

    def update(self) -> None:
        """Once a frame: lets the tune and the soundscape build themselves a slice at a time."""
        if self.ambience is not None:
            self.ambience.update()
        if self._job:
            theme, gen = self._job
            deadline = time.perf_counter() + BUILD_SLICE
            try:
                while time.perf_counter() < deadline:
                    next(gen)
            except StopIteration as done:
                self._cache[theme] = done.value
                self._job = None
                if theme == self.theme and not self.sfx.muted:
                    self._start()

    def set_muted(self, muted: bool) -> None:
        """Follow the Sound button (the mixer is stopped when muting)."""
        if not self.enabled:
            return
        if self.ambience is not None:
            self.ambience.set_muted(muted)
        if muted:
            for ch in self.channels:
                ch.stop()
        elif self.theme is not None:
            self._start()

    def duck(self, on: bool = True) -> None:
        """Quieter while something else should be heard (the win fanfare)."""
        if not self.enabled:
            return
        self.ducked = on
        self.refresh_volume()

    # ---- synthesis

    def _table(self, wave: str, f: float, vol: int) -> array:
        """A whole number of cycles of `wave` at frequency `f`, volume step `vol` (0-15),
        sized so tiling it keeps the pitch true. Cached."""
        key = (wave, round(f, 2), vol)
        if key not in self._tables:
            period = self.rate / f
            cycles = min(range(1, 9), key=lambda k: abs(k * period - round(k * period)) / k)
            n = max(1, round(cycles * period))
            amp = 32767 * vol / 15
            out = array("h", bytes(2 * n))
            for i in range(n):
                ph = (i * cycles / n) % 1.0
                if wave == "pulse50":  # hollow and round: the mellow lead
                    s = 1.0 if ph < 0.5 else -1.0
                elif wave == "pulse25":
                    s = 1.0 if ph < 0.25 else -1.0
                elif wave == "pulse12":
                    s = 1.0 if ph < 0.125 else -1.0
                else:  # triangle, stepped to 16 levels like the old consoles
                    tri = 4 * ph - 1 if ph < 0.5 else 3 - 4 * ph
                    s = round(tri * 7.5) / 7.5
                out[i] = int(s * amp)
            self._tables[key] = out
        return self._tables[key]

    def _note(self, wave: str, m: float, length: int, gain: float, env: list[tuple[float, float]],
              gate: float = 0.88) -> array:
        """One note `length` samples long: the wave under a stepped volume envelope
        (fraction of the sounding part, level), then silence for the rest."""
        f = freq(m)
        out = array("h")
        sounding = int(length * gate)
        for frac, level in env:
            vol = max(1, min(15, round(15 * gain * level)))
            table = self._table(wave, f, vol)
            seg = max(len(table), int(sounding * frac) // len(table) * len(table))  # whole tables: no clicks
            seg = min(seg, max(0, length - len(out)))
            out.extend((table * (seg // len(table) + 1))[:seg])
        out.extend(array("h", bytes(2 * (length - len(out)))))
        return out

    def _drum(self, kind: str, length: int, rng: random.Random, gain: float) -> array:
        n = min(length, int(self.rate * {"k": 0.12, "s": 0.10, "h": 0.035}[kind]))
        out = array("h", bytes(2 * length))
        held, phase = 0.0, 0.0
        for i in range(n):
            t = i / n
            if kind == "k":  # pitch-dropping thump
                phase += 2 * math.pi * (150 - 110 * t) / self.rate
                s = math.sin(phase) * (1 - t) ** 2
            else:  # noise, sample-and-hold for that crunchy console hiss
                if i % (3 if kind == "h" else 6) == 0:
                    held = rng.choice((-1.0, 1.0))
                s = held * (1 - t) ** (3 if kind == "h" else 2) * (0.5 if kind == "h" else 0.8)
            out[i] = int(s * 32767 * gain)
        return out

    def _build(self, tune: dict) -> list[pygame.mixer.Sound]:
        """The whole tune at once (see `_build_steps`)."""
        gen = self._build_steps(tune)
        while True:
            try:
                next(gen)
            except StopIteration as done:
                return done.value

    def _build_steps(self, tune: dict):
        """Build a tune's four loops, yielding every few notes so it can be spread across
        frames; returns [lead, arp, bass, drums] Sounds."""
        rng = random.Random(7)
        sixteenth = round(self.rate * 60 / tune["bpm"] / 4)
        eighth = sixteenth * 2
        chords = tune["chords"].split()
        bars = len(chords)

        # Lead: the melody, 8th-note tokens; "-" holds the note before, "." rests
        lead = array("h")
        tokens = [t for bar in tune["melody"] for t in bar.split()]
        i = 0
        while i < len(tokens):
            tok, steps = tokens[i], 1
            while i + steps < len(tokens) and tokens[i + steps] == "-":
                steps += 1
            if tok in (".", "-"):
                lead.extend(array("h", bytes(2 * eighth * steps)))
            else:
                lead.extend(self._note(tune.get("lead", "pulse25"), midi(tok), eighth * steps,
                                       LEVELS_DB["lead"] * (3.2 if tune.get("lead") == "pulse50" else 4),
                                       [(0.2, 1.0), (0.3, 0.8), (0.3, 0.65), (0.2, 0.5)]))
            i += steps
            yield

        # Bass: chord roots on a triangle, following the bar's pattern ("1" root, "5" fifth, "8" octave)
        bass = array("h")
        pattern = tune["bass"].split()
        for name in chords:
            pc, _, fifth = chord_notes(name)
            root = 40 + (pc - 4) % 12  # E2..D#3
            j = 0
            while j < len(pattern):
                tok, steps = pattern[j], 1
                while j + steps < len(pattern) and pattern[j + steps] == "-":
                    steps += 1
                if tok == ".":
                    bass.extend(array("h", bytes(2 * eighth * steps)))
                else:
                    m = root + {"1": 0, "5": fifth, "8": 12}[tok]
                    bass.extend(self._note("triangle", m, eighth * steps, LEVELS_DB["bass"] * 3.5,
                                           [(0.6, 1.0), (0.4, 0.8)], gate=0.92))
                j += steps
            yield

        # Arp: 16th notes rippling up the chord, an octave above middle C
        arp = array("h")
        for name in chords:
            pc, third, fifth = chord_notes(name)
            base = 60 + pc
            for k in range(16):
                if tune.get("arp"):
                    m = base + (0, third, fifth, 12)[k % 4]
                    arp.extend(self._note("pulse12", m, sixteenth, LEVELS_DB["arp"] * 6,
                                          [(0.5, 1.0), (0.5, 0.6)], gate=0.7))
                else:
                    arp.extend(array("h", bytes(2 * sixteenth)))
                if k % 4 == 3:
                    yield

        # Drums: one 16-step pattern per bar, a little fill on the last bar
        drums = array("h")
        hits = {}
        for k in "ksh":
            hits[k] = self._drum(k, sixteenth, rng, LEVELS_DB["drums"] * 3)
            yield
        silence = array("h", bytes(2 * sixteenth))
        for b in range(bars):
            pat = tune["drums"] if b < bars - 1 else tune["drums"][:12] + "ssss"
            for ch in pat:
                drums.extend(hits[ch] if ch in hits else silence)
        mix = {"lead": lead, "arp": arp, "bass": bass, "drums": drums}
        total = bars * 16 * sixteenth
        sounds = []
        for name in ("lead", "arp", "bass", "drums"):
            mono = mix[name][:total]
            mono.extend(array("h", bytes(2 * (total - len(mono)))))
            yield
            sounds.append(self._sound(mono))
            yield
        return sounds

    def _sound(self, mono: array) -> pygame.mixer.Sound:
        if self.out_channels == 1:
            return pygame.mixer.Sound(buffer=mono.tobytes())
        stereo = array("h", bytes(4 * len(mono)))
        stereo[0::2] = mono
        stereo[1::2] = mono
        if self.out_channels > 2:  # unusual setups: repeat for every channel
            stereo = array("h", (v for v in mono for _ in range(self.out_channels)))
        return pygame.mixer.Sound(buffer=stereo.tobytes())
