"""Tiny synthesized sound effects: no audio files, no extra dependencies.

Every sound is generated once at startup from sine/square/noise waves. If the
machine has no audio device, everything silently does nothing.
"""
from __future__ import annotations

import math
import random
from array import array

import pygame


def _env(i: int, n: int, attack: float = 0.01, release: float = 0.2) -> float:
    """Simple attack/release envelope over n samples (fractions of the length)."""
    a = max(1, int(n * attack))
    r = max(1, int(n * release))
    if i < a:
        return i / a
    if i > n - r:
        return max(0.0, (n - i) / r)
    return 1.0


class Sfx:
    def __init__(self) -> None:
        self.enabled = False
        self.muted = False
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(44100, -16, 2, 512)
            init = pygame.mixer.get_init()
            if not init or init[1] != -16:
                return
            self.rate, _, self.channels = init
            self._build()
            self.enabled = True
        except (pygame.error, NotImplementedError):
            self.enabled = False

    def play(self, name: str, volume: float = 1.0) -> None:
        if self.enabled and not self.muted and name in self.sounds:
            snd = self.sounds[name]
            snd.set_volume(volume)
            snd.play()

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        if self.muted and self.enabled:
            pygame.mixer.stop()
        return self.muted

    # ---- synthesis ----

    def _make(self, samples: list[float], volume: float) -> pygame.mixer.Sound:
        buf = array("h")
        for s in samples:
            v = int(max(-1.0, min(1.0, s)) * 32767 * volume)
            for _ in range(self.channels):
                buf.append(v)
        return pygame.mixer.Sound(buffer=buf.tobytes())

    def _sweep(self, dur: float, f0: float, f1: float, wave: str = "sine",
               attack: float = 0.02, release: float = 0.3, vibrato: float = 0.0) -> list[float]:
        n = int(self.rate * dur)
        out, phase = [], 0.0
        for i in range(n):
            t = i / n
            f = f0 + (f1 - f0) * t
            if vibrato:
                f += math.sin(i / self.rate * 2 * math.pi * 6) * vibrato
            phase += 2 * math.pi * f / self.rate
            if wave == "square":
                s = 1.0 if math.sin(phase) >= 0 else -1.0
                s *= 0.5
            elif wave == "nasal":  # meow-ish: fundamental + strong harmonics
                s = math.sin(phase) + 0.45 * math.sin(2 * phase) + 0.25 * math.sin(3 * phase)
                s *= 0.6
            else:
                s = math.sin(phase)
            out.append(s * _env(i, n, attack, release))
        return out

    def _notes(self, freqs: list[float], each: float, wave: str = "sine", tail: float = 0.0) -> list[float]:
        out: list[float] = []
        for k, f in enumerate(freqs):
            dur = each + (tail if k == len(freqs) - 1 else 0.0)
            out += self._sweep(dur, f, f, wave, attack=0.02, release=0.5)
        return out

    def _mix(self, *parts: list[float]) -> list[float]:
        n = max(len(p) for p in parts)
        return [sum(p[i] for p in parts if i < len(p)) for i in range(n)]

    def _build(self) -> None:
        rnd = random.Random(7)
        r = self.rate

        # UI blip and the gentle per-tick tick
        self.sounds["click"] = self._make(self._sweep(0.03, 900, 700, attack=0.05, release=0.6), 0.25)
        self.sounds["step"] = self._make(self._sweep(0.035, 1500, 1300, attack=0.05, release=0.7), 0.12)

        # Pigeons taking off: two quick rising chirps
        self.sounds["send"] = self._make(
            self._sweep(0.07, 650, 1000) + [0.0] * int(r * 0.02) + self._sweep(0.08, 800, 1250), 0.3)

        # Route saved: little up-step
        self.sounds["save"] = self._make(self._notes([660, 990], 0.07), 0.3)

        # Delivery at HQ and ack home: soft blip / bright two-note chime
        self.sounds["deliver"] = self._make(self._sweep(0.09, 784, 784, release=0.7), 0.18)
        chime_a = self._sweep(0.45, 1047, 1047, attack=0.005, release=0.9)
        chime_b = [0.0] * int(r * 0.07) + self._sweep(0.4, 1319, 1319, attack=0.005, release=0.9)
        self.sounds["ack"] = self._make([s * 0.5 for s in self._mix(chime_a, chime_b)], 0.35)

        # A cat turns up: meow (rise then fall with vibrato)
        meow = self._sweep(0.14, 560, 900, "nasal", attack=0.2, release=0.0, vibrato=12) + \
            self._sweep(0.26, 900, 480, "nasal", attack=0.0, release=0.5, vibrato=18)
        self.sounds["meow"] = self._make(meow, 0.35)

        # Chomp: crunchy noise burst + low thud
        n = int(r * 0.16)
        noise, last = [], 0.0
        for i in range(n):
            last = last * 0.55 + rnd.uniform(-1, 1) * 0.45  # crude low-pass
            noise.append(last * 2.2 * _env(i, n, 0.01, 0.8))
        self.sounds["chomp"] = self._make(self._mix(noise, self._sweep(0.16, 180, 60, release=0.8)), 0.45)

        # Reboot: power-down sweep; back online: arpeggio; failed: sad buzz
        self.sounds["reboot"] = self._make(self._sweep(0.28, 520, 110, "square", release=0.4), 0.22)
        self.sounds["online"] = self._make(self._notes([523, 659, 784, 1047], 0.06, tail=0.12), 0.3)
        buzz = self._sweep(0.32, 110, 98, "square", release=0.3)
        buzz = [s * (0.6 + 0.4 * math.sin(i / r * 2 * math.pi * 14)) for i, s in enumerate(buzz)]
        self.sounds["fail"] = self._make(buzz, 0.25)

        # Win fanfare
        fan = self._notes([523, 659, 784], 0.11) + self._mix(
            self._sweep(0.6, 1047, 1047, release=0.7),
            self._sweep(0.6, 784, 784, release=0.7),
            self._sweep(0.6, 659, 659, release=0.7),
        )
        self.sounds["win"] = self._make([s * 0.45 for s in fan], 0.45)
