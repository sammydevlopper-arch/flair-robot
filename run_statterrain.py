"""Stat Terrain (2e compte) : les vidéos du jour, une par créneau.

Le workflow statterrain-quotidien.yml lance ce script à chaque créneau de la journée.
Le script dresse le programme du jour (toujours le même pour une date donnée), fabrique la vidéo
du créneau en cours, puis l'envoie au profil Upload-Post de Stat Terrain.

Rien ne part tant que la variable STAT_PUBLICATION ne vaut pas « oui ».
Avec STAT_TEST_PRIVE = oui, l'envoi est privé (TikTok : moi seul ; YouTube : privé ; Instagram et
Facebook ne reçoivent rien), pour vérifier avant la vraie mise en ligne.

Le lundi matin, le créneau 1 fait le bilan de la semaine (avis publiés seulement).
Traces : etat/statterrain/publications (jamais mêlées à celles de Le Flair Foot)
et etat/statterrain/avis (les avis réellement envoyés, relus par le bilan).
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent

# Réglages propres au 2e compte, posés AVANT de charger le robot (config lit l'environnement au chargement).
os.environ["FLAIR_ETAT"] = "etat/statterrain/publications"
os.environ["FLAIR_HANDLE"] = os.environ.get("HANDLE_2E") or "@statterrain"
# Les comptes Stat Terrain sont reliés au profil Upload-Post « default » (vérifié le 26 déc. : TikTok, YouTube et
# la page Facebook Stat Terrain, aucune autre page visible). Les variables GitHub peuvent changer ces valeurs.
os.environ["UPLOADPOST_PROFIL"] = os.environ.get("STAT_UPLOADPOST_PROFIL") or "default"
os.environ["UPLOADPOST_PAGE_FB"] = os.environ.get("STAT_UPLOADPOST_PAGE_FB") or "1585626201296776"
# Choix de Jos (26 déc.) : TikTok, YouTube et Facebook d'abord. Pour ajouter Instagram plus tard, régler la variable
# GitHub STAT_UPLOADPOST_RESEAUX à « tiktok,youtube,facebook,instagram ».
os.environ["UPLOADPOST_RESEAUX"] = os.environ.get("STAT_UPLOADPOST_RESEAUX") or "tiktok,youtube,facebook"
# --essai-prive : envoi d'essai PRIVÉ seulement (TikTok visible par Jos seul, YouTube en privé, rien sur Facebook).
ESSAI_PRIVE = "--essai-prive" in sys.argv
if ESSAI_PRIVE:
    sys.argv.remove("--essai-prive")
    os.environ["STAT_PUBLICATION"] = "oui"
os.environ["FLAIR_TEST_PRIVE"] = "oui" if ESSAI_PRIVE else (os.environ.get("STAT_TEST_PRIVE") or "non")
os.environ["FLAIR_PUBLIEUR"] = "uploadpost"

sys.path.insert(0, str(RACINE))
from pipeline import avantmatch as am  # noqa: E402
from pipeline import checks, config, notify, publisher  # noqa: E402

AVIS = RACINE / "etat" / "statterrain" / "avis"
PUBLICATION = (os.environ.get("STAT_PUBLICATION") or "non").strip().lower() in ("oui", "yes", "true", "1")
# Créneaux (heure UTC ; Cotonou = UTC+1). Le workflow tourne à ces heures-là.
CRENEAUX = ["07:30", "09:30", "11:30", "13:30", "15:30"]
FORMATS = {f"Stat_{f}" for f in ("journee", "soiree", "chocs", "pieges", "gros", "match", "bilan")}
config.FORMATS_PUBLICS |= FORMATS
for f in FORMATS:
    checks.DUREES[f] = (10, 180)  # Shorts / Reels : 3 minutes au plus


def programme(jour: dt.date) -> list[tuple[str, str | None]]:
    """Le programme du jour : (format, ligue). Au plus 5 vidéos, rien les jours sans match."""
    prog: list[tuple[str, str | None]] = []
    if jour.weekday() == 0:  # lundi : bilan de la semaine en premier
        prog.append(("bilan", None))
    ms = am.matchs_date(jour)
    if ms:
        n = collections.Counter(m["code"] for m in ms)
        grandes = [c for c in ("CL", "PL", "PD", "SA", "BL1", "FL1") if n.get(c, 0) >= 3]  # ligues de la banque de photos
        if grandes:
            prog.append(("soiree", grandes[0]))
        if len(ms) >= 3:
            prog.append(("chocs", None))
        if len(grandes) > 1:
            prog.append(("soiree", grandes[1]))
        if len(ms) >= 4:
            prog.append(("pieges", None))
        prog.append(("match", None))
    return prog[: len(CRENEAUX)]


def creneau_actuel() -> int:
    """Le créneau dont l'heure est passée depuis moins de 2 h (le planificateur de GitHub prend parfois du retard)."""
    now = dt.datetime.now(dt.timezone.utc)
    for i, h in reversed(list(enumerate(CRENEAUX))):
        hh, mm = map(int, h.split(":"))
        t = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if dt.timedelta(0) <= now - t < dt.timedelta(hours=2):
            return i
    return -1


def fabriquer(fmt: str, ligue: str | None, jour: dt.date) -> Path:
    if fmt == "bilan":
        cmd = [sys.executable, "run_bilan_avis.py", "--jours", "7", "--date", f"{jour - dt.timedelta(days=1)}",
               "--avis-dossier", "etat/statterrain/avis"]
    else:
        cmd = [sys.executable, "run_avantmatch.py", "--format", fmt, "--date", f"{jour}", "--apres-minutes", "60"]
        if ligue:
            cmd += ["--ligue", ligue]
    print("===", " ".join(cmd[1:]), flush=True)
    r = subprocess.run(cmd, cwd=RACINE, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    print(r.stdout[-4000:], r.stderr[-4000:], sep="\n", flush=True)
    m = re.search(r"Vidéo prête : (\S+\.mp4)", r.stdout)
    if r.returncode or not m:
        raise RuntimeError((r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr).strip() else "échec")
    return Path(m.group(1))


def legendes(texte: str, titre_yt: str) -> dict:
    corps, _, credits = texte.partition("\n\nPhotos (Wikimedia Commons)")
    credits = ("\n\nPhotos (Wikimedia Commons)" + credits) if credits else ""
    appel = "\n\nTon avis en commentaire 👇 Le lien est dans la bio."
    return {"tiktok": corps + appel, "instagram": corps + appel + credits, "facebook": corps + appel + credits,
            "youtube_title": titre_yt[:90] + " #shorts", "youtube_description": corps + appel + credits + "\n#shorts"}


def matchs_de(avis: list[dict]) -> list[dict]:
    vus, out = set(), []
    for x in avis:
        if x["match_id"] not in vus:
            vus.add(x["match_id"])
            out.append({"id": x["match_id"], "utc": x["date"], "home": {"short": x["home"]}, "away": {"short": x["away"]}})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--creneau", default="auto", help="numéro de créneau (1 à 5), « auto » ou « programme » (affiche le programme)")
    ap.add_argument("--date", help="AAAA-MM-JJ (défaut : aujourd'hui)")
    a = ap.parse_args()
    jour = dt.date.fromisoformat(a.date) if a.date else dt.datetime.now(dt.timezone.utc).date()

    if PUBLICATION:  # d'abord, contrôler ce qui est déjà parti (vidéos bien en ligne ?)
        try:
            print("Vérification des envois précédents :", publisher.verify_all(), flush=True)
        except Exception as e:
            print(f"Vérification impossible : {e}", flush=True)

    prog = programme(jour)
    print(f"Programme du {jour} :", " | ".join(f"{i + 1}. {CRENEAUX[i]} UTC {f}{' ' + l if l else ''}" for i, (f, l) in enumerate(prog)) or "rien (aucun match)", flush=True)
    if a.creneau == "programme":
        return
    if a.creneau == "auto":
        i = creneau_actuel()
    elif a.creneau.isdigit():
        i = int(a.creneau) - 1
    else:  # un format (ex. « match ») : le créneau de ce format dans le programme du jour
        i = next((k for k, (f, _) in enumerate(prog) if f == a.creneau), -1)
    if not 0 <= i < len(prog):
        print("Pas de vidéo à ce créneau.")
        return
    fmt, ligue = prog[i]
    try:
        video = fabriquer(fmt, ligue, jour)
    except Exception as e:
        print(f"Vidéo {fmt} non faite : {e}")
        if PUBLICATION:
            notify.send_text(f"⚠️ Stat Terrain : la vidéo « {fmt} » du créneau {CRENEAUX[i]} UTC n'a pas pu être faite ({e}).")
        return
    dossier = video.parent
    texte = (dossier / "legende.txt").read_text(encoding="utf-8")
    avis = json.loads((dossier / "avis.json").read_text(encoding="utf-8")) if (dossier / "avis.json").exists() else []
    titre = texte.splitlines()[0] if texte else "Stat Terrain"
    sortie = RACINE / "out" / "statterrain"
    sortie.mkdir(parents=True, exist_ok=True)
    shutil.copy(video, sortie / video.name)
    (sortie / (video.stem + "_legende.txt")).write_text(texte, encoding="utf-8")
    if not PUBLICATION:
        caps, corr, reste = checks.fix_captions(legendes(texte, titre), [])
        pb = checks.blocking(checks.check_video(video, f"Stat_{fmt}")) + reste
        print("Contrôles avant envoi :", checks.summary(pb) if pb else "tous passés", "| corrections :", corr or "aucune")
        print("STAT_PUBLICATION n'est pas « oui » : vidéo faite, rien n'est envoyé.")
        return
    label = f"Stat Terrain – {fmt}{' ' + ligue if ligue else ''} ({jour})"
    res = publisher.publish(video, f"Stat_{fmt}", label, legendes(texte, titre), [] if fmt == "bilan" else matchs_de(avis))
    print(label, ":", res.get("message"))
    if res.get("ok") and avis and not config.TEST_PRIVE:  # seuls les avis vraiment publiés comptent dans le bilan
        AVIS.mkdir(parents=True, exist_ok=True)
        (AVIS / f"{dossier.name}.json").write_text(json.dumps(avis, ensure_ascii=False, indent=2), encoding="utf-8")
    if not res.get("ok") and "déjà publiée" not in (res.get("message") or ""):
        notify.send_text(f"⚠️ {label} : pas envoyée ({res.get('message')}).")


if __name__ == "__main__":
    main()
