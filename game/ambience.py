"""Ambient soundscapes under the music, one per backdrop (Level.theme), synthesized in
code like everything else: waves on the beach, rain on the town green, wind howling over
the blizzard, the volcano's rumble and crackle, the hum of deep space, crickets and an owl
over the midnight rooftops, a high breeze and wind chimes among the sky islands...

Each is a seamless loop a few seconds long, made at a low sample rate (they're all soft,
dull textures) and stretched to the mixer's rate. Making one takes a moment of pure
Python, so it's built a slice at a time across frames (`update`, ~3 ms a frame) instead of
all at once, then fades in. It plays on its own reserved mixer channel (Music reserves it).
"""
from __future__ import annotations

import math
import random
import time
from array import array

import pygame

LOW_RATE = 11025      # the textures are made at this rate, then stretched to the mixer's
LOOP_SECONDS = 6.0
FADE = 0.6            # seconds crossfaded from the loop's end into its start (seamless)
SLICE_SECONDS = 0.003  # build time allowed per frame
AMBIENCE_VOLUME = 0.3   # relative to the master volume: a bed under the music, not over it
# Each loop is normalised to the same peak, so steady ones (rain, the space drone) would be
# much louder than ones that come and go (surf, birdsong): these even them out.
GAINS = {"rain": 0.6, "space": 0.38, "volcano": 1.0, "wind": 0.9, "park": 0.85, "night": 0.8, "sky": 0.75}

# theme -> recipe name. The chalkboard classroom and the credits stay quiet.
RECIPES = {0: "park", 1: "beach", 2: "rain", 3: "harbour", 4: "flood", 5: "wind", 7: "volcano",
           8: "space", 9: "night", 10: "sky", "title": "dusk"}


class Ambience:
    def __init__(self, sfx, channel_index: int) -> None:
        self.sfx = sfx
        self.enabled = False
        self.theme = None
        self._cache: dict[str, pygame.mixer.Sound] = {}
        self._job = None          # (recipe, generator) being built
        self._want: str | None = None
        try:
            self.rate, _, self.out_channels = pygame.mixer.get_init()
            self.channel = pygame.mixer.Channel(channel_index)
            self.enabled = True
        except (pygame.error, TypeError):
            self.enabled = False

    # ---- control (Music calls these alongside its own)

    def play(self, theme) -> None:
        if not self.enabled:
            return
        recipe = RECIPES.get(theme)
        if recipe == self._want and (self.channel.get_busy() or self._job):
            return
        self._want = recipe
        self.channel.fadeout(500)
        self._job = None
        if recipe is None or self.sfx.muted:
            return
        if recipe in self._cache:
            self._start(recipe)
        else:
            self._job = (recipe, self._build(recipe))

    def update(self) -> None:
        """Build a slice of the wanted soundscape; start it once it's ready."""
        if not self._job:
            return
        recipe, gen = self._job
        deadline = time.perf_counter() + SLICE_SECONDS
        try:
            while time.perf_counter() < deadline:
                next(gen)
        except StopIteration as done:
            self._cache[recipe] = done.value
            self._job = None
            if recipe == self._want and not self.sfx.muted:
                self._start(recipe)

    def _start(self, recipe: str) -> None:
        self.channel.set_volume(self._volume())
        self.channel.play(self._cache[recipe], loops=-1, fade_ms=1400)

    def _volume(self) -> float:
        return AMBIENCE_VOLUME * GAINS.get(self._want, 1.0) * getattr(self.sfx, "volume", 1.0)

    def refresh_volume(self) -> None:
        if self.enabled:
            self.channel.set_volume(self._volume())

    def set_muted(self, muted: bool) -> None:
        if not self.enabled:
            return
        if muted:
            self.channel.stop()
            self._job = None
        else:
            want, self._want = self._want, None
            self.play(next((t for t, r in RECIPES.items() if r == want), None))

    # ---- synthesis (generators: they yield every few hundred samples so `update` can
    #      stop when its time's up; the finished Sound is their return value)

    def _build(self, recipe: str):
        n_loop = int(LOW_RATE * LOOP_SECONDS)
        n_fade = int(LOW_RATE * FADE)
        n = n_loop + n_fade
        rng = random.Random(recipe)
        out = [0.0] * n
        yield from getattr(self, "_" + recipe)(out, n, rng)
        # seamless loop: the tail fades into the head (equal power, for noise)
        for i in range(n_fade):
            u = i / n_fade
            out[i] = out[i] * math.sin(u * math.pi / 2) + out[n_loop + i] * math.cos(u * math.pi / 2)
            if i % 2000 == 0:
                yield
        out = out[:n_loop]
        tones = getattr(self, "_" + recipe + "_tones", None)
        if tones is not None:  # anything exactly periodic in the loop goes on after the crossfade
            yield from tones(out, n_loop)
        peak = max(1e-6, max(abs(v) for v in out))
        yield
        low = array("h")
        for start in range(0, n_loop, 4000):
            low.extend(int(v / peak * 26000) for v in out[start:start + 4000])
            yield
        return self._stretch(low)

    def _stretch(self, low: array) -> pygame.mixer.Sound:
        """LOW_RATE mono -> the mixer's rate and channel count, each sample repeated (C-level
        slice copies, so it's quick)."""
        k = max(1, round(self.rate / LOW_RATE))
        frames = array("h", bytes(2 * len(low) * k))
        for j in range(k):
            frames[j::k] = low
        if self.out_channels == 1:
            return pygame.mixer.Sound(buffer=frames.tobytes())
        stereo = array("h", bytes(2 * len(frames) * self.out_channels))
        for c in range(self.out_channels):
            stereo[c::self.out_channels] = frames
        return pygame.mixer.Sound(buffer=stereo.tobytes())

    # ---- building blocks

    @staticmethod
    def _swell(t: float, period: float, phase: float = 0.0) -> float:
        """0..1 surge, rising quickly and draining slowly (a wave breaking)."""
        u = ((t / period) + phase) % 1.0
        return (u / 0.3) ** 2 if u < 0.3 else math.exp(-(u - 0.3) * 4.2)

    def _noise_layer(self, out, n, rng, gain, smooth: float, env=None, highpass: bool = False):
        """Add filtered noise: `smooth` 0..1 low-passes it (higher = duller); `highpass`
        keeps only the fizz; `env(t)` shapes its loudness over time."""
        lp = slow = 0.0
        for i in range(n):
            lp = lp * smooth + rng.uniform(-1, 1) * (1 - smooth)
            v = lp
            if highpass:
                slow = slow * 0.96 + lp * 0.04
                v = lp - slow
            out[i] += v * gain * (env(i / LOW_RATE) if env else 1.0)
            if i % 600 == 0:
                yield

    def _chirps(self, out, n, rng, count: int, gain: float):
        """Little bird calls: quick sweeping whistles, in twos and threes."""
        for _ in range(count):
            at = rng.uniform(0.2, LOOP_SECONDS - 0.6)
            f0 = rng.uniform(2300, 3600)
            for j in range(rng.randint(2, 3)):
                start = int((at + j * 0.13) * LOW_RATE)
                length = int(0.09 * LOW_RATE)
                ph = 0.0
                for i in range(length):
                    u = i / length
                    f = f0 * (1 + 0.35 * math.sin(u * math.pi)) * (0.9 + 0.2 * u)
                    ph += 2 * math.pi * f / LOW_RATE
                    if start + i < n:
                        out[start + i] += math.sin(ph) * math.sin(u * math.pi) ** 2 * gain
            yield

    def _drops(self, out, n, rng, count: int, gain: float, pitch=(900, 2600)):
        """Rain drops / crackles: tiny decaying blips at random times."""
        for k in range(count):
            start = rng.randrange(0, n)
            f = rng.uniform(*pitch)
            length = int(LOW_RATE * 0.025)
            amp = gain * rng.uniform(0.3, 1.0)
            for i in range(length):
                if start + i < n:
                    out[start + i] += math.sin(2 * math.pi * f * i / LOW_RATE) * amp * math.exp(-i / (length * 0.25))
            if k % 15 == 0:
                yield

    # ---- recipes

    def _beach(self, out, n, rng):
        yield from self._noise_layer(out, n, rng, 1.0, 0.94, lambda t: 0.25 + 0.75 * self._swell(t, 3.0))
        yield from self._noise_layer(out, n, rng, 0.5, 0.4, lambda t: 0.1 + 0.9 * self._swell(t, 3.0, -0.08),
                                     highpass=True)
        yield from self._chirps(out, n, rng, 1, 0.05)

    def _dusk(self, out, n, rng):  # the title: a stormy coast at dusk - surf and a cold wind
        yield from self._noise_layer(out, n, rng, 1.0, 0.95, lambda t: 0.3 + 0.7 * self._swell(t, 3.0))
        yield from self._noise_layer(out, n, rng, 0.35, 0.5, lambda t: 0.1 + 0.9 * self._swell(t, 3.0, -0.1),
                                     highpass=True)
        yield from self._noise_layer(out, n, rng, 0.3, 0.985, lambda t: 0.5 + 0.5 * math.sin(t * 2 * math.pi / 6))

    def _flood(self, out, n, rng):  # water lapping round the drowned town
        yield from self._noise_layer(out, n, rng, 0.8, 0.95,
                                     lambda t: 0.3 + 0.7 * self._swell(t, 1.5) * (0.6 + 0.4 * math.sin(t * 1.047)))
        yield from self._drops(out, n, rng, 50, 0.08, (300, 700))

    def _harbour(self, out, n, rng):  # water slapping the quay, a soft clank now and then
        yield from self._noise_layer(out, n, rng, 0.7, 0.95, lambda t: 0.35 + 0.65 * self._swell(t, 2.0))
        for at in (1.3, 4.4):
            start = int(at * LOW_RATE)
            for i in range(int(0.5 * LOW_RATE)):
                env = math.exp(-i / (0.12 * LOW_RATE))
                v = sum(math.sin(2 * math.pi * f * i / LOW_RATE) * a for f, a in ((420, 1.0), (1130, 0.4), (2240, 0.15)))
                out[start + i] += v * env * 0.08
                if i % 600 == 0:
                    yield

    def _rain(self, out, n, rng):
        yield from self._noise_layer(out, n, rng, 0.55, 0.55, highpass=True)
        yield from self._noise_layer(out, n, rng, 0.35, 0.97, lambda t: 0.6 + 0.4 * math.sin(t * 2 * math.pi / 3))
        yield from self._drops(out, n, rng, 700, 0.12)

    def _wind(self, out, n, rng):  # a gale over the pass: a moaning, whistling howl
        bp_lo = bp_band = 0.0
        for i in range(n):
            t = i / LOW_RATE
            centre = 380 + 260 * math.sin(t * 2 * math.pi / 6) + 120 * math.sin(t * 2 * math.pi / 2 + 1)
            f = 2 * math.sin(math.pi * centre / LOW_RATE)
            x = rng.uniform(-1, 1)
            bp_lo += f * bp_band
            high = x - bp_lo - 0.12 * bp_band
            bp_band += f * high
            gust = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(t * 2 * math.pi / 3 + 0.5)) ** 2
            out[i] += bp_band * 0.25 * gust
            if i % 600 == 0:
                yield
        yield from self._noise_layer(out, n, rng, 0.4, 0.9, lambda t: 0.4 + 0.6 * math.sin(t * math.pi / 3) ** 2)

    def _volcano(self, out, n, rng):  # a deep rumble and lava crackling
        yield from self._noise_layer(out, n, rng, 1.0, 0.993, lambda t: 0.6 + 0.4 * math.sin(t * 2 * math.pi / 6))
        yield from self._drops(out, n, rng, 260, 0.2, (180, 900))

    def _space(self, out, n, rng):  # the hum of deep space: a slow shimmering drone...
        yield from self._noise_layer(out, n, rng, 0.15, 0.99)

    def _space_tones(self, out, n):  # ...on notes that fit the loop exactly (whole cycles)
        for i in range(n):
            t = i / LOW_RATE
            v = (math.sin(2 * math.pi * 55 * t) * 0.5 + math.sin(2 * math.pi * 82.5 * t) * 0.3
                 + math.sin(2 * math.pi * 110 * t) * 0.2 * (0.5 + 0.5 * math.sin(t * 2 * math.pi / 3)))
            shimmer = math.sin(2 * math.pi * 1320 * t) * 0.05 * (0.5 + 0.5 * math.sin(t * 2 * math.pi / 2))
            out[i] += v * 0.6 + shimmer
            if i % 600 == 0:
                yield

    def _park(self, out, n, rng):  # a breeze through the trees and birdsong
        yield from self._noise_layer(out, n, rng, 0.5, 0.97, lambda t: 0.4 + 0.6 * math.sin(t * math.pi / 6) ** 2)
        yield from self._chirps(out, n, rng, 5, 0.09)

    def _night(self, out, n, rng):  # midnight rooftops: the town's distant hum, crickets, an owl
        yield from self._noise_layer(out, n, rng, 0.22, 0.988, lambda t: 0.7 + 0.3 * math.sin(t * 2 * math.pi / 6))
        at = 0.1
        while at < LOOP_SECONDS:  # crickets: little trills of three quick pulses
            f = rng.uniform(3300, 3700)
            for j in range(3):
                start = int((at + j * 0.05) * LOW_RATE)
                length = int(0.03 * LOW_RATE)
                for i in range(length):
                    if start + i < n:
                        out[start + i] += math.sin(2 * math.pi * f * i / LOW_RATE) * math.sin(math.pi * i / length) * 0.05
            at += rng.uniform(0.35, 0.6)
            yield
        for at, length in ((2.2, 0.32), (2.75, 0.55)):  # "hoo... hoooo"
            start = int(at * LOW_RATE)
            m = int(length * LOW_RATE)
            ph = 0.0
            for i in range(m):
                u = i / m
                f = 380 * (1 + 0.06 * math.sin(u * math.pi)) * (1 - 0.05 * u)
                ph += 2 * math.pi * f / LOW_RATE
                env = min(1.0, u / 0.15) * (1 - u) ** 0.6
                out[start + i] += (math.sin(ph) + 0.25 * math.sin(2 * ph)) * env * 0.16
                if i % 600 == 0:
                    yield

    def _sky(self, out, n, rng):  # cloud kingdom: a high, airy breeze and the odd wind chime
        yield from self._noise_layer(out, n, rng, 0.7, 0.975,
                                     lambda t: 0.35 + 0.65 * (0.5 + 0.5 * math.sin(t * 2 * math.pi / 3 + 0.4)) ** 2)
        yield from self._noise_layer(out, n, rng, 0.18, 0.55, lambda t: 0.3 + 0.7 * math.sin(t * math.pi / 6) ** 2,
                                     highpass=True)
        notes = (1047, 1175, 1319, 1568, 1760)  # a pentatonic chime
        for _ in range(7):
            start = int(rng.uniform(0.2, LOOP_SECONDS - 1.2) * LOW_RATE)
            f = rng.choice(notes)
            m = int(1.0 * LOW_RATE)
            for i in range(m):
                env = math.exp(-i / (0.25 * LOW_RATE))
                if start + i < n:
                    out[start + i] += (math.sin(2 * math.pi * f * i / LOW_RATE)
                                       + 0.3 * math.sin(2 * math.pi * f * 2.76 * i / LOW_RATE)) * env * 0.07
                if i % 600 == 0:
                    yield
