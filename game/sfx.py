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
        self.volume = 0.8  # master volume 0..1 (the settings menu's - / +)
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
            snd.set_volume(volume * self.volume)
            snd.play()

    def change_volume(self, delta: float) -> float:
        self.volume = round(max(0.0, min(1.0, self.volume + delta)), 2)
        return self.volume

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

    def _gap(self, seconds: float) -> list[float]:
        return [0.0] * int(self.rate * seconds)

    @staticmethod
    def _norm(samples: list[float]) -> list[float]:
        """Scale to a peak of 1, so `volume` alone sets how loud each sound is."""
        peak = max((abs(s) for s in samples), default=0.0) or 1.0
        return [s / peak for s in samples]

    def _tone(self, dur: float, f0: float, f1: float | None = None,
              partials=((1.0, 1.0, 1.0),), tau: float = 0.1, attack: float = 0.004) -> list[float]:
        """A plucked / struck tone: partials (frequency ratio, level, decay scale) under an
        exponential decay `tau` seconds, pitch gliding smoothly from f0 to f1."""
        f1 = f0 if f1 is None else f1
        n = int(self.rate * dur)
        a = max(1, int(self.rate * attack))
        phases = [0.0] * len(partials)
        out = []
        for i in range(n):
            t = i / self.rate
            f = f0 * (f1 / f0) ** (i / n)
            env = min(1.0, i / a) * (1.0 - i / n) ** 0.5  # fade to exactly 0, no click
            s = 0.0
            for k, (ratio, level, dscale) in enumerate(partials):
                phases[k] += 2 * math.pi * f * ratio / self.rate
                s += level * math.sin(phases[k]) * math.exp(-t / (tau * dscale))
            out.append(s * env)
        return out

    def _noise(self, dur: float, smooth: float, tau: float, rnd: random.Random) -> list[float]:
        """Low-passed noise burst (`smooth` 0..1: higher = duller) with an exponential decay."""
        n = int(self.rate * dur)
        out, last = [], 0.0
        for i in range(n):
            last = last * smooth + rnd.uniform(-1, 1) * (1 - smooth)
            out.append(last * math.exp(-i / self.rate / tau) * min(1.0, i / 40) * (1 - i / n))
        return out

    def _marimba(self, freq: float, dur: float = 0.35) -> list[float]:
        return self._tone(dur, freq, partials=((1, 1.0, 1.0), (4.0, 0.35, 0.2), (10.0, 0.08, 0.08)), tau=0.13)

    def _meow(self) -> list[float]:
        """A cartoon meow: a rising-then-falling voice through moving 'ee-ah-oo' formants."""
        dur = 0.55
        n = int(self.rate * dur)
        out, phase = [], 0.0
        weights = [0.0] * 14
        for i in range(n):
            u = i / n
            pitch = 520 + 240 * math.sin(min(1.0, u / 0.35) * math.pi / 2) if u < 0.35 else \
                760 - 330 * ((u - 0.35) / 0.65) ** 1.3
            if u > 0.3:
                pitch += math.sin(i / self.rate * 2 * math.pi * 5.5) * 9
            phase += 2 * math.pi * pitch / self.rate
            if i % 64 == 0:  # formants glide: "ee" -> "ah" -> "oo"
                f1 = 400 + 500 * math.sin(min(1.0, u / 0.5) * math.pi / 2) - (max(0.0, u - 0.5) * 700)
                f2 = 2200 - 1300 * u
                for k in range(14):
                    h = (k + 1) * pitch
                    weights[k] = (math.exp(-((h - f1) / 260) ** 2) + 0.55 * math.exp(-((h - f2) / 380) ** 2)
                                  + 0.12 / (k + 1))
            s = sum(w * math.sin((k + 1) * phase) for k, w in enumerate(weights))
            env = min(1.0, u / 0.08) * (1.0 if u < 0.6 else ((1 - u) / 0.4) ** 1.5)
            out.append(s * env)
        return out

    def _build(self) -> None:
        rnd = random.Random(7)

        # UI click: a soft tick. Step: a woodblock "tok" (heard every tick, so gentle)
        self.sounds["click"] = self._make(self._norm(
            self._tone(0.045, 1500, 950, partials=((1, 1.0, 1.0), (2, 0.15, 0.5)), tau=0.012)), 0.16)
        self.sounds["step"] = self._make(self._norm(
            self._tone(0.12, 540, 520, partials=((1, 1.0, 1.0), (2.72, 0.4, 0.35), (5.1, 0.12, 0.2)),
                       tau=0.035)), 0.17)

        # Pigeons taking off: three wing flaps and a little whistle
        flaps: list[float] = []
        for k in range(3):
            flaps += self._noise(0.05, 0.6, 0.016, rnd) + self._gap(0.012)
        whistle = self._gap(0.05) + [x * 0.35 for x in self._tone(0.18, 900, 1350, tau=0.07, attack=0.02)]
        self.sounds["send"] = self._make(self._norm(self._mix(flaps, whistle)), 0.32)

        # Route saved: marimba up-step. Delivered at HQ: one bright plink. Deleted: down-step
        self.sounds["save"] = self._make(self._norm(self._mix(
            self._marimba(784, 0.3), self._gap(0.09) + self._marimba(1047))), 0.26)
        self.sounds["deliver"] = self._make(self._norm(self._marimba(1319, 0.3)), 0.16)
        self.sounds["delete"] = self._make(self._norm(self._mix(
            self._marimba(660, 0.3), self._gap(0.09) + self._marimba(440))), 0.26)

        # Ack home: kept - bright two-note chime
        r = self.rate
        chime_a = self._sweep(0.45, 1047, 1047, attack=0.005, release=0.9)
        chime_b = [0.0] * int(r * 0.07) + self._sweep(0.4, 1319, 1319, attack=0.005, release=0.9)
        self.sounds["ack"] = self._make([s * 0.5 for s in self._mix(chime_a, chime_b)], 0.35)

        # A cat turns up
        self.sounds["meow"] = self._make(self._norm(self._meow()), 0.3)

        # Chomp: two quick crunchy bites, each with a soft low thump
        def bite(pitch: float) -> list[float]:
            crunch = self._noise(0.07, 0.45, 0.022, rnd)
            thump = self._tone(0.09, pitch, pitch * 0.5, tau=0.035)
            return self._mix(crunch, [x * 0.8 for x in thump])
        self.sounds["chomp"] = self._make(self._norm(bite(150) + self._gap(0.04) + bite(120)), 0.42)

        # Reboot pigeon sent: a soft rising power-up and a sparkle. Back online: kept arpeggio
        rise = self._tone(0.26, 220, 880, partials=((1, 1.0, 1.0), (3, 0.11, 1.0), (5, 0.04, 1.0)),
                          tau=0.5, attack=0.06)
        sparkle = self._gap(0.22) + [x * 0.5 for x in self._marimba(1760, 0.2)]
        self.sounds["reboot"] = self._make(self._norm(self._mix(rise, sparkle)), 0.2)
        self.sounds["online"] = self._make(self._notes([523, 659, 784, 1047], 0.06, tail=0.12), 0.3)

        # Someone fell asleep (crashed): a sleepy falling yawn
        yawn = self._tone(0.5, 520, 300, partials=((1, 1.0, 1.0), (2, 0.25, 0.6)), tau=0.35, attack=0.08)
        self.sounds["sleep"] = self._make(self._norm(yawn), 0.2)

        # Can't do that: a gentle descending "bonk-bonk"
        def bonk(f: float) -> list[float]:
            return self._tone(0.13, f, f * 0.97, partials=((1, 1.0, 1.0), (2, 0.3, 0.5), (3, 0.1, 0.3)), tau=0.06)
        self.sounds["fail"] = self._make(self._norm(bonk(330) + self._gap(0.02) + bonk(247)), 0.22)

        # A level's people landing on their spots one hop at a time: a rising pentatonic
        # run of soft wooden plinks (land0 = next to You ... land5 = furthest)
        for k, f in enumerate((523, 587, 659, 784, 880, 1047)):
            plink = self._tone(0.16, f, f, partials=((1, 1.0, 1.0), (3.0, 0.22, 0.25), (6.2, 0.06, 0.12)),
                               tau=0.05)
            thud = [x * 0.5 for x in self._noise(0.03, 0.75, 0.01, rnd)]
            self.sounds[f"land{k}"] = self._make(self._norm(self._mix(plink, thud)), 0.13)

        # Win card: each earned star rings a bell, a step higher each time; a missed one is a
        # soft wooden knock. A new best time is stamped on with a thump and a paper slap.
        for k, f in enumerate((1319, 1568, 2093)):
            bell = self._tone(0.7, f, f, partials=((1, 1.0, 1.0), (2.76, 0.35, 0.45), (5.4, 0.18, 0.25),
                                                   (8.9, 0.07, 0.15)), tau=0.28, attack=0.002)
            shimmer = self._gap(0.05) + [x * 0.3 for x in self._marimba(f * 2, 0.25)]
            self.sounds[f"star{k}"] = self._make(self._norm(self._mix(bell, shimmer)), 0.22 + 0.03 * k)
        self.sounds["star_miss"] = self._make(self._norm(
            self._tone(0.18, 196, 180, partials=((1, 1.0, 1.0), (2.3, 0.3, 0.4)), tau=0.05)), 0.16)
        thump = self._tone(0.22, 110, 55, partials=((1, 1.0, 1.0), (2, 0.4, 0.5)), tau=0.06)
        slap = self._noise(0.09, 0.3, 0.02, rnd)
        self.sounds["stamp"] = self._make(self._norm(self._mix(thump, slap)), 0.4)
        # Fireworks (3-star wins and the finale): a soft thump, then a crackle of sparks
        boom = self._tone(0.25, 90, 50, partials=((1, 1.0, 1.0),), tau=0.07)
        crack = self._noise(0.12, 0.2, 0.03, rnd)
        sparkles: list[float] = []
        for _ in range(9):
            sparkles += self._gap(rnd.uniform(0.01, 0.05)) + [x * rnd.uniform(0.2, 0.5) for x in
                                                               self._noise(0.012, 0.1, 0.004, rnd)]
        self.sounds["firework"] = self._make(self._norm(self._mix(boom, crack, self._gap(0.1) + sparkles)), 0.2)
        # The finishing time counting up: a tiny dry tick
        self.sounds["count"] = self._make(self._norm(
            self._tone(0.03, 2400, 2200, partials=((1, 1.0, 1.0),), tau=0.006)), 0.06)

        # Screen change (the cloud wipe): a breathy whoosh that swells and fades, with a
        # flutter of wings riding on it
        n = int(self.rate * 0.62)
        air, last, slow = [], 0.0, 0.0
        for i in range(n):
            u = i / n
            smooth = 0.86 - 0.3 * math.sin(u * math.pi)  # brighter in the middle of the sweep
            last = last * smooth + rnd.uniform(-1, 1) * (1 - smooth)
            slow = slow * 0.995 + last * 0.005
            air.append((last - slow) * math.sin(u * math.pi) ** 1.6)
        wings: list[float] = []
        for k in range(5):
            wings += self._gap(0.05) + [x * 0.5 for x in self._noise(0.04, 0.55, 0.012, rnd)]
        self.sounds["whoosh"] = self._make(self._norm(self._mix(air, self._gap(0.1) + wings)), 0.2)

        # Win fanfare: kept
        fan = self._notes([523, 659, 784], 0.11) + self._mix(
            self._sweep(0.6, 1047, 1047, release=0.7),
            self._sweep(0.6, 784, 784, release=0.7),
            self._sweep(0.6, 659, 659, release=0.7),
        )
        self.sounds["win"] = self._make([s * 0.45 for s in fan], 0.45)
