"""Voix off complète du quiz, gratuite (sans ElevenLabs).

Texte : script(d) découpe la vidéo en morceaux (accroche, chaque club ou indice, compte à rebours, réponse, fin),
chacun dit au moment où il apparaît à l'écran (quiz.timeline cale la vidéo sur la durée de chaque morceau).

Synthèse (variable QUIZ_TTS) :
  - edge (par défaut) : voix neuronale Microsoft du service « Lire à voix haute » d'Edge (paquet edge-tts),
    gratuite, sans clé. Voix réglable par QUIZ_VOIX_EDGE (défaut fr-FR-HenriNeural). Service non officiel :
    s'il ne répond pas, le robot passe tout seul à Piper.
  - piper : voix libre Piper « siwis » (jeu de données SIWIS, licence CC BY 4.0, usage commercial permis avec
    crédit) ; le modèle est téléchargé au premier passage. Le crédit est ajouté aux légendes quand elle sert.
  - chatterbox : Chatterbox Multilingual (Resemble AI, licence MIT), expressif, émotion réglable par
    QUIZ_VOIX_EXPRESSION (0.3 calme à 1.0 très enthousiaste), voix imitée d'un enregistrement QUIZ_VOIX_REFERENCE
    (facultatif). Tourne sur le processeur de GitHub, plus lent (quelques minutes par vidéo).
  - elevenlabs : l'ancienne voix payante (chaque phrase gardée en cache).
"""
from __future__ import annotations

import asyncio
import hashlib
import os
import re
import subprocess
from pathlib import Path

from . import config

TTS = (os.environ.get("QUIZ_TTS") or "edge").strip().lower()
EDGE_VOIX = (os.environ.get("QUIZ_VOIX_EDGE") or "fr-FR-HenriNeural").strip()
EDGE_DEBIT = (os.environ.get("QUIZ_VOIX_DEBIT") or "+8%").strip()
PIPER_DIR = config.ROOT / ".cache" / "piper"   # hors de etat/ : jamais enregistré dans le dépôt
PIPER_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/fr/fr_FR/siwis/medium/"
PIPER_MODELE = "fr_FR-siwis-medium.onnx"
CREDIT_PIPER = "Voix : Piper, jeu de données SIWIS (CC BY 4.0)"
LETTRES = "ABCD"
COMPTE = ["Trois.", "Deux.", "Un !"]


def _club_parle(nom: str) -> str:
    return nom.replace("PSG", "le PSG") if nom == "PSG" else nom


def script(d: dict, fin_marque: str = "") -> dict:
    """Morceaux de la voix off. elements : un par bloc qui apparaît (club, étape, indice, question d'histoire)."""
    s: dict = {"accroche": d["voix_accroche"], "elements": [], "rebours": "", "compte": [], "reponse": "",
               "reponses": [], "fin": ""}
    fin = " " + fin_marque if fin_marque else ""
    if d["type"] in ("deux_clubs", "trois_clubs"):
        s["elements"] = [_club_parle(c) + "." for c in d["clubs"]]
        s["rebours"] = "Tu as dix secondes !"
        s["compte"] = COMPTE
        s["reponse"] = d["voix_reponse"]
        s["fin"] = "Tu l'avais trouvé ? Dis-le en commentaire." + fin
    elif d["type"] == "carriere":
        s["elements"] = [st["club"] + "." for st in d["steps"]]
        s["rebours"] = "Alors, c'est qui ?"
        s["compte"] = COMPTE
        s["reponse"] = d["voix_reponse"]
        s["fin"] = "Tu l'avais trouvé ? Dis-le en commentaire." + fin
    elif d["type"] == "qui_suis_je":
        for i, ind in enumerate(d["indices"], 1):
            lignes = ". ".join(l.replace(" : ", ", ") for l in ind["lignes"])
            s["elements"].append(f"Indice {i}. {lignes}.")
        s["rebours"] = "Alors, qui suis-je ?"
        s["compte"] = COMPTE
        s["reponse"] = d["voix_reponse"]
        s["fin"] = "Tu l'avais trouvé ? Dis-le en commentaire." + fin
    elif d["type"] == "histoire":
        for i, q in enumerate(d["questions"], 1):
            s["elements"].append(f"Question {i}. {q['q']}")
            s["reponses"].append(f"Réponse {LETTRES[q['bonne']]} : {q['options'][q['bonne']]} !")
        s["fin"] = "Alors, combien sur trois ? Dis-le en commentaire." + fin
    return s


def textes(s: dict) -> list[str]:
    out = [s["accroche"], *s["elements"], s["rebours"], *s["compte"], s["reponse"], *s["reponses"], s["fin"]]
    return [t for t in out if t]


def nb_caracteres(s: dict) -> int:
    return sum(len(t) for t in textes(s))


# ------------------------------------------------------------------ synthèse
# Ton d'un morceau : un repère en tête du texte, retiré avant la synthèse.
#   ⟨lent⟩ : transitions et révélations (on ralentit pour le suspense)
#   ⟨vif⟩  : relances courtes (« Pas une seule fois. », « Tu la trouves ? »)
#   ⟨posé⟩ : la conclusion d'un match (« Donc premier avis… »), un ton plus bas et plus calme
TONS = {"lent": (-12, -2, 0.90), "vif": (8, 2, 1.07), "posé": (-4, -3, 0.96)}   # (points de débit Edge, Hz, vitesse ElevenLabs)
_RE_TON = re.compile(r"^⟨(\w+)⟩\s*")


def ton(texte: str) -> tuple[str, str]:
    m = _RE_TON.match(texte)
    if m and m.group(1) in TONS:
        return m.group(1), texte[m.end():]
    return "", texte


def sans_ton(texte: str) -> str:
    return ton(texte)[1]


def _cle(moteur: str, texte: str) -> str:
    return hashlib.sha1(f"{moteur}|{EDGE_VOIX}|{EDGE_DEBIT}|{CB_EXPR}|{CB_REF}|{texte}".encode()).hexdigest()[:16]


def _edge(texte: str, out: Path) -> None:
    import edge_tts
    nom, texte = ton(texte)
    base = int(EDGE_DEBIT.replace("%", "") or 0)
    pts, hz, _ = TONS.get(nom, (0, 0, 1.0))
    debit, hauteur = f"{base + pts:+d}%", f"{hz:+d}Hz"

    async def run():
        await edge_tts.Communicate(texte, EDGE_VOIX, rate=debit, pitch=hauteur).save(str(out))
    asyncio.run(run())
    if not out.exists() or out.stat().st_size < 1000:
        raise RuntimeError("fichier vide")


def _piper_modele() -> Path:
    m = PIPER_DIR / PIPER_MODELE
    if m.exists() and (PIPER_DIR / (PIPER_MODELE + ".json")).exists():
        return m
    import requests
    PIPER_DIR.mkdir(parents=True, exist_ok=True)
    for name in (PIPER_MODELE, PIPER_MODELE + ".json"):
        r = requests.get(PIPER_BASE + name, timeout=300)
        r.raise_for_status()
        (PIPER_DIR / name).write_bytes(r.content)
    return m


def _piper(texte: str, out: Path) -> None:
    texte = sans_ton(texte)
    try:
        import piper  # noqa: F401
    except ImportError:  # installé seulement le jour où il sert (secours)
        subprocess.run(["python", "-m", "pip", "install", "-q", "piper-tts"], check=True, timeout=600)
    wav = out.with_suffix(".wav")
    subprocess.run(["python", "-m", "piper", "-m", str(_piper_modele()), "-f", str(wav)],
                   input=texte, text=True, check=True, capture_output=True, timeout=300)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(wav), "-b:a", "128k", str(out)], check=True)
    wav.unlink(missing_ok=True)


_CB: dict = {}
CB_EXPR = float(os.environ.get("QUIZ_VOIX_EXPRESSION") or 0.6)   # 0.3 calme … 1.0 très enthousiaste
CB_REF = os.environ.get("QUIZ_VOIX_REFERENCE") or ""             # enregistrement de la voix à imiter (facultatif)


def _chatterbox(texte: str, out: Path) -> None:
    texte = sans_ton(texte)
    """Chatterbox Multilingual (Resemble AI, licence MIT) sur processeur : voix expressive, émotion réglable."""
    try:
        import chatterbox  # noqa: F401
    except ImportError:
        subprocess.run(["python", "-m", "pip", "install", "-q", "torch==2.6.0", "torchaudio==2.6.0",
                        "--index-url", "https://download.pytorch.org/whl/cpu"], check=True, timeout=900)
        subprocess.run(["python", "-m", "pip", "install", "-q", "chatterbox-tts"], check=True, timeout=900)
    import torch
    import torchaudio as ta
    if "m" not in _CB:
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        _CB["m"] = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    m = _CB["m"]
    torch.manual_seed(42)
    kw = {"language_id": "fr", "exaggeration": CB_EXPR, "cfg_weight": 0.5}
    if CB_REF and Path(CB_REF).exists():
        kw["audio_prompt_path"] = CB_REF
    wav = out.with_suffix(".wav")
    ta.save(str(wav), m.generate(texte, **kw), m.sr)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(wav), "-b:a", "128k", str(out)], check=True)
    wav.unlink(missing_ok=True)


def _elevenlabs(texte: str, out: Path) -> None:
    from . import voice
    nom, texte = ton(texte)
    voice.elevenlabs(texte, out, vitesse=TONS.get(nom, (0, 0, 1.0))[2])


def couper_silences(f: Path) -> None:
    """Enlève le silence au début et à la fin (la voix Edge en ajoute ~1 s) : la vidéo se cale sur la parole."""
    tmp = f.with_name("c_" + f.name)
    filt = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.04,areverse,"
            "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.08,areverse")
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(f), "-af", filt, "-b:a", "128k", str(tmp)])
    if r.returncode == 0 and tmp.exists() and tmp.stat().st_size > 500:
        tmp.replace(f)
    else:
        tmp.unlink(missing_ok=True)


MOTEURS = {"edge": _edge, "piper": _piper, "chatterbox": _chatterbox, "elevenlabs": _elevenlabs}


class Voix:
    """Dit chaque morceau avec le premier moteur qui marche (edge puis piper), dans un dossier de travail."""

    def __init__(self, dossier: Path, moteur: str = TTS):
        self.dossier = Path(dossier)
        self.dossier.mkdir(parents=True, exist_ok=True)
        ordre = [moteur] + [m for m in ("edge", "piper") if m != moteur]
        self.ordre = [m for m in ordre if m in MOTEURS]
        self.utilise: set[str] = set()
        self.notes: list[str] = []

    def dire(self, texte: str) -> Path:
        texte = re.sub(r"\s+", " ", texte).strip()
        last = None
        for m in list(self.ordre):
            out = self.dossier / f"{m}_{_cle(m, texte)}.mp3"
            if out.exists():
                self.utilise.add(m)
                return out
            try:
                MOTEURS[m](texte, out)
                couper_silences(out)
                self.utilise.add(m)
                return out
            except Exception as e:  # moteur en panne : on passe au suivant pour toute la vidéo
                last = e
                self.notes.append(f"Voix {m} impossible ({str(e)[:120]}), essai avec le moteur suivant.")
                self.ordre.remove(m)
        raise RuntimeError(f"aucune voix disponible ({last})")

    def dire_tout(self, morceaux: list[str]) -> dict[str, Path]:
        """Toute la vidéo avec un seul moteur (jamais deux voix différentes dans une vidéo)."""
        last = None
        for m in list(self.ordre):
            try:
                one = Voix(self.dossier, m)
                one.ordre = [m]
                res = {t: one.dire(t) for t in dict.fromkeys(morceaux)}
                self.utilise = {m}
                return res
            except Exception as e:
                last = e
                self.notes.append(f"Voix {m} impossible ({str(e)[:120]}), essai avec le moteur suivant.")
        raise RuntimeError(f"aucune voix disponible ({last})")

    def credit(self) -> str:
        return CREDIT_PIPER if "piper" in self.utilise else ""
