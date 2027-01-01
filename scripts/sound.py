"""Background music made from sine waves and noise, so there is nothing to license."""
from __future__ import annotations

import wave

import numpy as np

SR = 48000
MOODS = {  # bass note, chord notes, one bar each
    "bright": [(41, (65, 69, 72, 76)), (48, (64, 67, 72, 76)), (45, (64, 69, 72, 76)), (43, (62, 67, 71, 74))],
    "night": [(45, (57, 60, 64, 67)), (41, (57, 60, 65, 69)), (36, (55, 60, 64, 67)), (43, (55, 59, 62, 67))],
    "calm": [(36, (60, 64, 67, 71)), (41, (60, 65, 69, 72)), (45, (60, 64, 69, 72)), (43, (59, 62, 67, 71))],
}


def note(n, sec, kind):
    f, t = 440 * 2 ** ((n - 69) / 12), np.arange(int(sec * SR)) / SR
    roll, fall = {"pad": (1.9, 0), "bass": (1.5, 2), "pluck": (1.35, 3)}[kind]
    x = sum(np.sin(2 * np.pi * f * k * t) / k ** roll * np.exp(-t * k * fall) for k in range(1, 7))
    up = min(len(t), int({"pad": .22, "bass": .006, "pluck": .003}[kind] * SR))
    down = min(len(t), int((.3 if kind == "pad" else .02) * SR))
    x[:up] *= np.linspace(0, 1, up)
    x[-down:] *= np.linspace(1, 0, down)
    return x if kind == "pad" else x * np.exp(-t / (.3 if kind == "bass" else .2))


def compose(path, seconds, bpm, cuts=(), mood="bright", seed=3):
    rng, total = np.random.default_rng(seed), int(seconds * SR)
    drum, tune = np.zeros((total, 2)), np.zeros((total, 2))
    beat, chords = 60 / bpm, MOODS[mood]

    def put(bus, at, x, v, pan=0.0):
        i = int(at * SR)
        if i < 0 or i >= total:
            return
        x = x[:total - i]
        bus[i:i + len(x), 0] += x * v * (1 - max(0, pan))
        bus[i:i + len(x), 1] += x * v * (1 + min(0, pan))

    t = np.arange(int(.34 * SR)) / SR
    kick = np.sin(2 * np.pi * (48 * t + 3.1 * (1 - np.exp(-t / .03)))) * np.exp(-t / .1)
    n = int(.24 * SR)
    clap = np.convolve(rng.standard_normal(n), [.5, 0, -.5], "same") * np.exp(-np.arange(n) / SR / .06) * .5
    hats = [np.diff(rng.standard_normal(int(.12 * SR)), prepend=0) * np.exp(-np.arange(int(.12 * SR)) / SR / d) * .4 for d in (.018, .045)]
    beats = int(round(seconds / beat))
    for b in range(beats):
        at, (root, chord) = b * beat, chords[b // 4 % 4]
        last = b >= beats - 2
        drums = mood != "calm" and not last and b >= 2
        if drums or b == beats - 2:
            put(drum, at, kick, .85)
        if drums:
            if b % 2:
                put(drum, at, clap, .4)
            put(drum, at, hats[0], .16, .25)
            put(drum, at + beat / 2, hats[1], .2, .25)
        if b % 4 == 0 or b == beats - 2:
            for k in chord:
                put(tune, at, note(k, 4 * beat if not last else 2 * beat, "pad"), .05, (k % 3 - 1) * .4)
        if not last:
            put(tune, at, note(root, beat * .85, "bass"), .3)
            for i in range(2):
                put(tune, at + i * beat / 2, note(chord[(b * 2 + i * 3) % 4] + (12 if mood == "bright" else 0), .6, "pluck"), .11, .5 if i else -.5)
    for c in cuts:  # a breath of air into each picture change
        m = int(.3 * SR)
        x = rng.standard_normal(m)
        x = np.convolve(x, np.ones(12) / 12, "same") * np.linspace(0, 1, m) ** 3
        put(drum, c - .3, x, .3)
    n = int(.9 * SR)
    for ch in range(2):
        room = rng.standard_normal(n) * np.exp(-np.arange(n) / SR / .22)
        room /= np.sqrt((room ** 2).sum())
        size = total + n
        tune[:, ch] += .4 * np.fft.irfft(np.fft.rfft(tune[:, ch], size) * np.fft.rfft(room, size), size)[:total]
    mix = drum + tune
    end = min(total, int(1.0 * SR))
    mix[-end:] *= np.linspace(1, 0, end)[:, None] ** 1.5
    mix = np.tanh(mix * 1.1 / max(1e-6, np.percentile(np.abs(mix), 99.8)))
    mix *= .7 / max(1e-6, np.abs(mix).max())
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((mix * 32767).astype("<i2").tobytes())
