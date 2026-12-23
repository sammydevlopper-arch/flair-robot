"""Voix off ElevenLabs avec le minutage de chaque mot (pour les sous-titres).

On appelle l'endpoint « with-timestamps » : ElevenLabs renvoie l'audio ET l'instant de chaque
caractère, donc pas besoin de Whisper pour caler les sous-titres.
Coût : environ 1 crédit par caractère (une vidéo Match ≈ 450 à 600 caractères).

Repli sans voix (pas de clé, ou --no-voice) : on estime la durée de chaque mot à partir de sa
longueur. La vidéo sort avec musique et sous-titres animés, sans voix.
"""
from __future__ import annotations

import base64
import os
import re
from pathlib import Path

import requests

from . import config

API = "https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps"

Word = list  # [début_s, fin_s, "mot"]


def _words_from_chars(chars: list[str], starts: list[float], ends: list[float]) -> list[Word]:
    words: list[Word] = []
    cur, s0, e0 = "", None, 0.0
    for ch, s, e in zip(chars, starts, ends):
        if ch.isspace():
            if cur:
                words.append([round(s0, 3), round(e0, 3), cur])
            cur, s0 = "", None
            continue
        if s0 is None:
            s0 = s
        cur += ch
        e0 = e
    if cur:
        words.append([round(s0, 3), round(e0, 3), cur])
    return words


def elevenlabs(text: str, out_mp3: Path, vitesse: float = 1.0, style: float | None = None) -> list[Word]:
    if not (config.ELEVENLABS_API_KEY and config.ELEVENLABS_VOICE_ID):
        raise RuntimeError("ELEVENLABS_API_KEY ou ELEVENLABS_VOICE_ID manquant.")
    r = requests.post(
        API.format(voice=config.ELEVENLABS_VOICE_ID),
        params={"output_format": "mp3_44100_128"},
        headers={"xi-api-key": config.ELEVENLABS_API_KEY, "Content-Type": "application/json"},
        json={"text": text, "model_id": config.ELEVENLABS_MODEL,
              "voice_settings": {"stability": float(os.environ.get("ELEVENLABS_STABILITE") or 0.45), "similarity_boost": 0.8,
                                 "style": style if style is not None else float(os.environ.get("ELEVENLABS_STYLE") or 0.35),
                                 "speed": max(0.7, min(1.2, config.ELEVENLABS_SPEED * vitesse))}},
        timeout=120,
    )
    if r.status_code >= 400:
        raise RuntimeError(f"ElevenLabs HTTP {r.status_code}: {r.text[:300]}")
    data = r.json()
    out_mp3.write_bytes(base64.b64decode(data["audio_base64"]))
    al = data.get("alignment") or data.get("normalized_alignment")
    return _words_from_chars(al["characters"], al["character_start_times_seconds"],
                             al["character_end_times_seconds"])


def estimate(text: str) -> list[Word]:
    """Minutage estimé (≈ 3 mots/s), utilisé quand il n'y a pas de voix."""
    words: list[Word] = []
    t = 0.0
    for w in text.split():
        d = 0.08 + 0.042 * len(re.sub(r"\W", "", w))
        words.append([round(t, 3), round(t + d, 3), w])
        t += d + 0.02
        if re.search(r"[.!?]$", w):
            t += 0.32
        elif re.search(r"[,:;]$", w):
            t += 0.15
    return words
