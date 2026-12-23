#!/usr/bin/env python3
"""Banque de sons du 2e compte, fabriquée ici (aucun son téléchargé : aucun droit d'auteur, rien que TikTok
ou YouTube puisse couper). Les vidéos alternent les musiques d'un jour à l'autre.

  python sons/sons_2e.py      # écrit engine/public/sons2/*.wav et sons/sons_2e.json

Musiques (boucles de 32 s, en stéréo) : 6 ambiances (suspense, énergique, épique, calme, nuit, tambours).
Bruitages : passage de scène, impact, montée avant une révélation, tic du compteur, révélation, avis.
"""
from __future__ import annotations

import json
import wave
from pathlib import Path

import numpy as np

SR = 44100
RACINE = Path(__file__).resolve().parent.parent
OUT = RACINE / "engine" / "public" / "sons2"
rng = np.random.default_rng(23)


def ecrire(nom: str, sig: np.ndarray, gain: float = 0.9) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    if sig.ndim == 1:
        sig = np.stack([sig, sig], axis=1)
    pic = np.max(np.abs(sig)) or 1.0
    data = (sig / pic * gain * 32767).astype(np.int16)
    with wave.open(str(OUT / nom), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


def t_(sec: float) -> np.ndarray:
    return np.arange(int(sec * SR)) / SR


def hz(m: float) -> float:
    return 440 * 2 ** ((m - 69) / 12)


def passe_bas(s: np.ndarray, k: int) -> np.ndarray:
    return np.convolve(s, np.ones(k) / k, "same")


# ------------------------------------------------------------------ instruments
def kick(dur=0.4, grave=45.0):
    t = t_(dur)
    f = grave + 130 * np.exp(-t * 32)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 8)


def clap():
    t = t_(0.18)
    s = rng.standard_normal(len(t))
    s = s - passe_bas(s, 6)
    env = np.exp(-t * 28) * (1 + 0.6 * (np.sin(2 * np.pi * 90 * t) > 0))
    return s * env * 0.45


def charley(ouvert=False):
    t = t_(0.25 if ouvert else 0.06)
    s = rng.standard_normal(len(t))
    s = s - passe_bas(s, 3)
    return s * np.exp(-t * (12 if ouvert else 70)) * 0.22


def tom(freq):
    t = t_(0.35)
    f = freq * (1 + 0.6 * np.exp(-t * 20))
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9) * 0.7


def basse(freq, dur, sale=0.3):
    t = t_(dur)
    s = np.sin(2 * np.pi * freq * t) + sale * np.sign(np.sin(2 * np.pi * freq * t))
    return passe_bas(s, 30) * np.minimum(1, t / 0.01) * np.minimum(1, (dur - t) / 0.03) * 0.5


def nappe(notes, dur):
    t = t_(dur)
    s = sum(np.sin(2 * np.pi * hz(m) * t + np.sin(2 * np.pi * 0.3 * t)) + 0.3 * np.sin(2 * np.pi * hz(m) * 2.003 * t)
            for m in notes)
    env = np.minimum(1, t / 0.6) * np.minimum(1, (dur - t) / 0.6)
    return s * env * 0.07


def pluck(freq, dur, g=0.2):
    t = t_(dur)
    s = np.sign(np.sin(2 * np.pi * freq * t)) * 0.3 + np.sin(2 * np.pi * freq * t)
    return s * np.exp(-t * 8) * np.minimum(1, t / 0.004) * g


def stereo(m: np.ndarray, largeur=0.004):
    d = int(largeur * SR)
    g = m.copy()
    r = np.concatenate([np.zeros(d), m[:-d]]) if d else m
    return np.stack([g, r], axis=1)


# ------------------------------------------------------------------ musiques
def piste(sec, bpm, prog, motif, style):
    beat = 60 / bpm
    n = int(sec * SR)
    out = np.zeros(n + 2 * SR)

    def add(sig, at, g=1.0):
        i = int(at * SR)
        out[i:i + len(sig)] += sig[: max(0, len(out) - i)] * g

    mesures = int(sec / (4 * beat))
    for b in range(mesures):
        racine, accord = prog[b % len(prog)]
        t0 = b * 4 * beat
        add(nappe(accord, 4 * beat + 0.4), t0)
        for q in range(4):
            tq = t0 + q * beat
            if style in ("energique", "epique", "tambours", "suspense"):
                if style != "suspense" or q in (0, 2):
                    add(kick(), tq, 0.9)
            if style == "calme" and q == 0:
                add(kick(0.5, 40), tq, 0.6)
            if q in (1, 3) and style in ("energique", "epique", "nuit"):
                add(clap(), tq, 0.8)
            if style == "tambours":
                add(tom(110 if q % 2 else 80), tq + beat / 2, 0.8)
            for e in range(2):
                add(charley(ouvert=(e == 1 and style == "energique")), tq + e * beat / 2, 0.9 if style != "calme" else 0.4)
            add(basse(hz(racine - 12), beat * (0.9 if style != "suspense" else 0.45)), tq, 0.9)
        for k, m in enumerate(motif):  # mélodie en croches
            if m is not None:
                add(pluck(hz(accord[m % len(accord)] + 12), beat * 0.5, 0.16), t0 + k * beat / 2)
    sig = out[:n]
    f = int(0.03 * SR)
    sig[:f] *= np.linspace(0, 1, f)
    sig[-f:] *= np.linspace(1, 0, f)
    return stereo(sig)


MUSIQUES = {
    # nom : (bpm, accords [(basse, notes)], motif sur 8 croches, style)
    "musique_suspense": (96, [(45, [57, 60, 64]), (41, [53, 57, 60]), (43, [55, 59, 62]), (40, [52, 56, 59])],
                         [0, None, 1, None, 2, None, 1, None], "suspense"),
    "musique_energique": (124, [(50, [62, 66, 69]), (47, [59, 62, 66]), (43, [55, 59, 62]), (45, [57, 61, 64])],
                          [0, 1, 2, 1, 0, 1, 2, 3], "energique"),
    "musique_epique": (110, [(43, [55, 58, 62]), (39, [51, 55, 58]), (46, [58, 62, 65]), (41, [53, 57, 60])],
                       [2, None, 0, 1, 2, None, 1, 0], "epique"),
    "musique_calme": (88, [(48, [60, 64, 67, 71]), (45, [57, 60, 64, 67]), (41, [53, 57, 60, 64]), (43, [55, 59, 62, 65])],
                      [0, None, 2, None, 3, None, 1, None], "calme"),
    "musique_nuit": (102, [(44, [56, 59, 63]), (40, [52, 56, 59]), (47, [59, 63, 66]), (42, [54, 58, 61])],
                     [None, 0, None, 1, None, 2, 1, None], "nuit"),
    "musique_tambours": (118, [(41, [53, 56, 60]), (44, [56, 60, 63]), (39, [51, 55, 58]), (41, [53, 56, 60])],
                         [0, None, None, 2, None, 1, None, None], "tambours"),
}


# ------------------------------------------------------------------ bruitages
def passage():
    t = t_(0.5)
    s = rng.standard_normal(len(t))
    k = (4 + 30 * (1 - t / t[-1])).astype(int)
    s = np.array([s[max(0, i - kk):i + 1].mean() for i, kk in zip(range(len(s)), k)])
    return stereo(s * np.sin(np.pi * t / t[-1]) ** 2, 0.006)


def impact():
    t = t_(1.2)
    boum = np.sin(2 * np.pi * np.cumsum(38 + 90 * np.exp(-t * 18)) / SR) * np.exp(-t * 3.5)
    bruit = passe_bas(rng.standard_normal(len(t)), 8) * np.exp(-t * 14) * 0.6
    return stereo(boum + bruit)


def montee(dur=1.6):
    t = t_(dur)
    f = 200 * (8 ** (t / dur))
    ton = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.25
    bruit = rng.standard_normal(len(t))
    bruit = bruit - passe_bas(bruit, 4)
    env = (t / dur) ** 2.2
    return stereo((ton + 0.5 * bruit) * env, 0.003)


def tic():
    t = t_(0.05)
    return stereo(np.sin(2 * np.pi * 2200 * t) * np.exp(-t * 90))


def revelation():
    t = t_(1.6)
    s = sum(np.sin(2 * np.pi * hz(m) * t) * g for m, g in ((72, 1.0), (79, 0.7), (84, 0.6), (88, 0.4), (91, 0.3)))
    brillance = rng.standard_normal(len(t)) * np.exp(-t * 6) * 0.15
    return stereo((s * 0.25 + brillance) * np.exp(-t * 2.2) * np.minimum(1, t / 0.005), 0.008)


def avis_son():
    t = t_(0.9)
    s = sum(np.sin(2 * np.pi * hz(m) * t) for m in (76, 83, 88))
    return stereo(s * np.exp(-t * 4.5) * np.minimum(1, t / 0.003) * 0.3)


if __name__ == "__main__":
    liste = []
    for nom, (bpm, prog, motif, style) in MUSIQUES.items():
        ecrire(f"{nom}.wav", piste(32.0, bpm, prog, motif, style), 0.75)
        import subprocess  # en mp3 pour garder le dépôt léger
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(OUT / f"{nom}.wav"), "-b:a", "192k", str(OUT / f"{nom}.mp3")], check=True)
        (OUT / f"{nom}.wav").unlink()
        liste.append(f"sons2/{nom}.mp3")
    for nom, f, g in (("passage", passage, 0.55), ("impact", impact, 0.9), ("montee", montee, 0.7), ("tic", tic, 0.5),
                      ("revelation", revelation, 0.85), ("avis", avis_son, 0.8)):
        ecrire(f"{nom}.wav", f(), g)
    (RACINE / "sons" / "sons_2e.json").write_text(json.dumps({"musiques": liste}, indent=1))
    print("sons écrits dans", OUT)
