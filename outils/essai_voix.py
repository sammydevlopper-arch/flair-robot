#!/usr/bin/env python3
"""Essai comparatif de voix off libres (workflow « Essai des voix off »). Écrit essais_voix/<moteur>/NN.wav.

  python outils/essai_voix.py edge|kokoro|piper|chatterbox
"""
from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path

LIGNES = [
    "Seul un vrai vétéran du foot reconnaîtra ce joueur.",
    "Monaco.", "Juventus.", "Arsenal.",
    "Tu as dix secondes !", "Trois.", "Deux.", "Un !",
    "C'était Thierry Henry !",
    "Tu l'avais trouvé ? Dis-le en commentaire. Et pour les analyses complètes, c'est le lien en bio.",
    "Interdit aux nouveaux fans. Quiz histoire du foot, trois questions. Combien tu en auras ?",
]


def edge(out: Path, voix: str):
    import edge_tts
    for i, t in enumerate(LIGNES):
        async def run():
            await edge_tts.Communicate(t, voix, rate="+8%").save(str(out / f"{i:02d}.mp3"))
        asyncio.run(run())


def kokoro(out: Path):
    import soundfile as sf
    from kokoro import KPipeline
    pipe = KPipeline(lang_code="f")
    for i, t in enumerate(LIGNES):
        import numpy as np
        parts = [a for _, _, a in pipe(t, voice="ff_siwis", speed=1.05)]
        sf.write(out / f"{i:02d}.wav", np.concatenate(parts), 24000)


def piper(out: Path):
    import requests
    base = "https://huggingface.co/rhasspy/piper-voices/resolve/main/fr/fr_FR/siwis/medium/"
    for n in ("fr_FR-siwis-medium.onnx", "fr_FR-siwis-medium.onnx.json"):
        (out.parent / n).write_bytes(requests.get(base + n, timeout=300).content)
    for i, t in enumerate(LIGNES):
        subprocess.run([sys.executable, "-m", "piper", "-m", str(out.parent / "fr_FR-siwis-medium.onnx"),
                        "-f", str(out / f"{i:02d}.wav")], input=t, text=True, check=True)


def chatterbox(out: Path, expr: float):
    import torch
    import torchaudio as ta
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    m = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    for i, t in enumerate(LIGNES):
        torch.manual_seed(42)
        w = m.generate(t, language_id="fr", exaggeration=expr, cfg_weight=0.5)
        ta.save(str(out / f"{i:02d}.wav"), w, m.sr)


if __name__ == "__main__":
    nom = sys.argv[1]
    racine = Path("essais_voix")
    t0 = time.time()
    res = {}
    cibles = {"edge": [("edge_henri", lambda o: edge(o, "fr-FR-HenriNeural")),
                       ("edge_remy", lambda o: edge(o, "fr-FR-RemyMultilingualNeural"))],
              "kokoro": [("kokoro_siwis", kokoro)],
              "piper": [("piper_siwis", piper)],
              "chatterbox": [("chatterbox_05", lambda o: chatterbox(o, 0.5)),
                             ("chatterbox_08", lambda o: chatterbox(o, 0.8))]}[nom]
    for sous, f in cibles:
        out = racine / sous
        out.mkdir(parents=True, exist_ok=True)
        t1 = time.time()
        try:
            f(out)
            res[sous] = {"ok": True, "secondes": round(time.time() - t1, 1)}
        except Exception as e:
            res[sous] = {"ok": False, "erreur": str(e)[:500]}
        print(sous, res[sous], flush=True)
    (racine / f"journal_{nom}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
