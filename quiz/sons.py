#!/usr/bin/env python3
"""Sons du compte quiz, fabriqués ici (aucun son téléchargé, donc aucun droit d'auteur) :
musique en boucle (16 s), tic du compte à rebours, dernier tic, « ding » de la réponse, souffle.

  python quiz/sons.py            # écrit engine/public/quiz/*.wav
"""
from pathlib import Path
import wave

import numpy as np

SR = 44100
OUT = Path(__file__).resolve().parent.parent / "engine" / "public" / "quiz"
rng = np.random.default_rng(11)


def write(name: str, sig: np.ndarray, gain: float = 0.9) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    peak = np.max(np.abs(sig)) or 1.0
    data = (sig / peak * gain * 32767).astype(np.int16)
    with wave.open(str(OUT / name), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


def t_(sec: float) -> np.ndarray:
    return np.arange(int(sec * SR)) / SR


def hz(m: float) -> float:
    return 440 * 2 ** ((m - 69) / 12)


def pluck(freq: float, length: float, gain: float = 0.3) -> np.ndarray:
    t = t_(length)
    s = np.sign(np.sin(2 * np.pi * freq * t)) * 0.35 + np.sin(2 * np.pi * freq * t)  # carré adouci
    return s * np.exp(-t * 9) * np.minimum(1, t / 0.004) * gain


def kick() -> np.ndarray:
    t = t_(0.35)
    f = 45 + 120 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)


def snap() -> np.ndarray:
    t = t_(0.12)
    s = rng.standard_normal(len(t))
    s = s - np.convolve(s, np.ones(3) / 3, "same")
    return s * np.exp(-t * 40) * 0.5


def music(sec: float = 16.0, bpm: int = 120) -> np.ndarray:
    beat = 60 / bpm
    n = int(sec * SR)
    out = np.zeros(n + SR)

    def add(sig, at, g=1.0):
        i = int(at * SR)
        out[i:i + len(sig)] += sig[: max(0, len(out) - i)] * g

    # Ré majeur, ambiance « jeu télé » : D - Bm - G - A
    prog = [(50, [62, 66, 69]), (47, [59, 62, 66]), (43, [55, 59, 62]), (45, [57, 61, 64])]
    bars = int(sec / (4 * beat))
    for b in range(bars):
        root, chord = prog[b % 4]
        t0 = b * 4 * beat
        for q in range(4):
            add(kick(), t0 + q * beat, 0.8)
            if q in (1, 3):
                add(snap(), t0 + q * beat, 0.7)
            add(pluck(hz(root), beat * 0.9, 0.25), t0 + q * beat)
        for e in range(8):  # arpège en croches
            add(pluck(hz(chord[(e * 2 + b) % 3] + 12), beat * 0.45, 0.16), t0 + e * beat / 2)
    sig = out[:n]
    fade = int(0.02 * SR)
    sig[:fade] *= np.linspace(0, 1, fade)
    sig[-fade:] *= np.linspace(1, 0, fade)
    return sig


def tick(freq: float = 1800, length: float = 0.06) -> np.ndarray:
    t = t_(length)
    return np.sin(2 * np.pi * freq * t) * np.exp(-t * 70)


def ding() -> np.ndarray:
    t = t_(1.2)
    s = sum(np.sin(2 * np.pi * hz(m) * t) * g for m, g in ((84, 1.0), (88, 0.6), (91, 0.5), (96, 0.25)))
    return s * np.exp(-t * 3.2) * np.minimum(1, t / 0.003)


def swoosh() -> np.ndarray:
    t = t_(0.45)
    s = rng.standard_normal(len(t))
    s = np.convolve(s, np.ones(12) / 12, "same")
    return s * np.sin(np.pi * t / t[-1]) ** 2


if __name__ == "__main__":
    write("musique.wav", music(), 0.7)
    write("tic.wav", tick(), 0.8)
    write("tac.wav", tick(900, 0.12), 0.9)
    write("ding.wav", ding(), 0.9)
    write("swoosh.wav", swoosh(), 0.6)
    print("sons écrits dans", OUT)
