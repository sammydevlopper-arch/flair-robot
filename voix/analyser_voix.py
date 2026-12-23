"""Comprendre la voix des vidéos modèles : transcription (faster-whisper, gratuit) avec l'heure de chaque mot,
débit, pauses, énergie de la voix. Sert à régler le rédacteur de scripts et les voix du 2e compte.
Les sons téléchargés restent sur la machine de GitHub et ne sont jamais enregistrés dans le dépôt :
seuls la transcription et les mesures le sont (pour analyse interne, rien n'est republié).
Usage : python voix/analyser_voix.py  (lit voix/lancer.txt : une adresse TikTok par ligne, et voix/entrees/*.mp3)
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parent
SORTIES = RACINE / "sorties"
TMP = Path("/tmp/voix")


def telecharger(url: str, nom: str) -> Path | None:
    TMP.mkdir(parents=True, exist_ok=True)
    out = TMP / f"{nom}.%(ext)s"
    r = subprocess.run(["yt-dlp", "-q", "-f", "b[height<=720]/b", "--merge-output-format", "mp4", "-o", str(out), url],
                       capture_output=True, text=True)
    vids = [v for v in TMP.glob(f"{nom}.*") if v.suffix in (".mp4", ".webm", ".mkv")]
    if r.returncode or not vids:
        print(f"  {nom} : téléchargement impossible ({r.stderr[-300:]})", flush=True)
        return None
    v = vids[0]
    # planche d'images (une image toutes les 3 s) pour voir le montage, puis le son seul pour la transcription
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(v), "-vf", "fps=1/3,scale=180:-1,tile=12x5", "-frames:v", "1",
                    str(SORTIES / f"{nom}_planche.jpg")])
    f = TMP / f"{nom}.mp3"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(v), "-vn", "-b:a", "128k", str(f)])
    return f if f.exists() else None


def energie(wav: Path) -> tuple[np.ndarray, int]:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(wav), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True).stdout
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768
    return x, 16000


def analyser(f: Path, nom: str, modele) -> dict:
    x, sr = energie(f)  # son décodé par ffmpeg (évite le décodeur interne, incompatible avec la dernière version de PyAV)
    segs, info = modele.transcribe(x, language="fr", word_timestamps=True, vad_filter=False, beam_size=5)
    mots, phrases = [], []
    for s in segs:
        phrases.append({"debut": round(s.start, 2), "fin": round(s.end, 2), "texte": s.text.strip(), "sans_parole": round(s.no_speech_prob, 2)})
        for w in s.words or []:
            mots.append({"m": w.word.strip(), "d": round(w.start, 2), "f": round(w.end, 2)})
    duree = len(x) / sr
    # pauses entre mots
    pauses = [round(mots[i + 1]["d"] - mots[i]["f"], 2) for i in range(len(mots) - 1)]
    parole = sum(w["f"] - w["d"] for w in mots)
    # énergie de la voix par phrase (dB) : montée ou baisse du ton
    def db(a, b):
        seg = x[int(a * sr):int(b * sr)]
        return round(float(20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-9)), 1) if len(seg) else None
    for p in phrases:
        p["db"] = db(p["debut"], p["fin"])
        n = len(p["texte"].split())
        p["mots_par_s"] = round(n / max(0.3, p["fin"] - p["debut"]), 2)
    res = {
        "nom": nom, "duree_s": round(duree, 1), "langue": info.language, "nb_mots": len(mots),
        "mots_par_s_global": round(len(mots) / max(1, duree), 2),
        "mots_par_s_parole": round(len(mots) / max(1, parole), 2) if parole else None,
        "pauses_longues_0_4s": sum(1 for p in pauses if p >= 0.4), "pause_max_s": max(pauses) if pauses else None,
        "pause_moyenne_s": round(float(np.mean(pauses)), 2) if pauses else None,
        "part_sans_parole": round(float(np.mean([p["sans_parole"] for p in phrases])), 2) if phrases else 1.0,
        "phrases": phrases, "mots": mots,
    }
    return res


def main() -> None:
    from faster_whisper import WhisperModel
    taille = (sys.argv[1] if len(sys.argv) > 1 else "small")
    modele = WhisperModel(taille, device="cpu", compute_type="int8")
    SORTIES.mkdir(parents=True, exist_ok=True)
    sources = [(f.stem, f) for f in sorted((RACINE / "entrees").glob("*.mp3"))]
    for ligne in (RACINE / "lancer.txt").read_text().splitlines():
        ligne = ligne.strip()
        if ligne.startswith("http"):
            nom = ligne.rstrip("/").rsplit("/", 1)[-1]
            f = telecharger(ligne, nom)
            if f:
                sources.append((nom, f))
    resume = []
    for nom, f in sources:
        print(f"Analyse de {nom}…", flush=True)
        try:
            r = analyser(f, nom, modele)
        except Exception as e:
            print(f"  échec ({e})", flush=True)
            continue
        (SORTIES / f"{nom}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1))
        r["phrases"] = [p for p in r["phrases"] if "amara.org" not in p["texte"].lower()]  # phrase inventée par Whisper sur la musique
        (SORTIES / f"{nom}.txt").write_text("\n".join(f"[{p['debut']:6.1f}-{p['fin']:6.1f}] ({p['mots_par_s']} m/s, {p['db']} dB) {p['texte']}" for p in r["phrases"]))
        resume.append({k: r[k] for k in r if k not in ("phrases", "mots")})
        print(f"  {r['nb_mots']} mots, {r['mots_par_s_global']} mots/s, sans parole {r['part_sans_parole']}", flush=True)
    ancien = json.loads((SORTIES / "resume.json").read_text()) if (SORTIES / "resume.json").exists() else []
    noms = {x["nom"] for x in resume}
    (SORTIES / "resume.json").write_text(json.dumps([x for x in ancien if x["nom"] not in noms] + resume, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
