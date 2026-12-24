#!/usr/bin/env python3
"""Robot « Le Récap Foot » (2e compte) : la vidéo du récap de la nuit, sans paris, rien publié ici.

Exemples :
  python run_recap.py                                 # derniers matchs finis (hier, ou jusqu'à 7 jours avant)
  python run_recap.py --date 2026-12-20               # un jour précis
  python run_recap.py --exemple samples/recap/matchs_exemple.json --sans-voix   # essai hors ligne
Sortie : recap/sorties/<date>/recap_<date>.mp4 + legende.txt + resume.json
La place du présentateur IA est prévue : --intro et --fin (vidéos dans engine/public/presentateur/).
"""
from __future__ import annotations

import argparse
import os
import datetime as dt
import json
import subprocess
from pathlib import Path

from pipeline import config, quiz_voix, recap, render

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
SORTIES = config.ROOT / "recap" / "sorties"


def jour_txt(j: dt.date) -> str:
    return f"{JOURS[j.weekday()]} {j.day} {MOIS[j.month - 1]}"


def duree(f: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def estimer(txt: str) -> float:
    return len(txt) / 15.5  # ~15 caractères par seconde pour une voix rapide


def clip(nom: str | None) -> dict | None:
    if not nom:
        return None
    f = config.ENGINE / "public" / "presentateur" / nom
    return {"src": f"presentateur/{nom}", "dur": round(duree(f), 2)} if f.exists() else None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date")
    ap.add_argument("--exemple", help="fichier JSON de matchs (essai sans internet)")
    ap.add_argument("--sans-voix", action="store_true")
    ap.add_argument("--intro")
    ap.add_argument("--fin")
    ap.add_argument("--marque", default=os.environ.get("MARQUE_2E") or "Stat Terrain")
    ap.add_argument("--handle", default=os.environ.get("HANDLE_2E") or "@statterrain")
    a = ap.parse_args()

    if a.exemple:
        d = json.loads(Path(a.exemple).read_text(encoding="utf-8"))
        jour, ms = dt.date.fromisoformat(d["date"]), d["matchs"]
    else:
        depuis = dt.date.fromisoformat(a.date) if a.date else dt.date.today() - dt.timedelta(days=1)
        jour, ms = (depuis, recap.matchs_du_jour(depuis)[0]) if a.date else recap.dernier_jour_avec_matchs(depuis)
    if not ms:
        raise SystemExit("Aucun match fini trouvé : pas de récap aujourd'hui.")

    liste = ms[: recap.MAX_LISTE]
    blocs = ms[: recap.MAX_BLOCS]
    jt = jour_txt(jour)
    mys = recap.mystere(liste, f"{jour}")
    top, flop = recap.top_flop(liste)
    sc = recap.script(liste, blocs, mys, top, flop, jt)
    morceaux = [sc["accroche"], *sc["blocs"], sc["topflop"], sc["mystere"], sc["fin"]]

    pistes, durs = {}, {}
    notes: list[str] = []
    if not a.sans_voix:
        v = quiz_voix.Voix(config.ROOT / ".cache" / "voix_recap")
        try:
            fichiers = v.dire_tout(morceaux)
            for t, f in fichiers.items():
                pistes[t], durs[t] = render.stage_voice(f), duree(f)
        except Exception as e:
            notes.append(f"Voix impossible ({e}) : vidéo sans voix.")
        notes += v.notes
    D = lambda txt: durs.get(txt) or estimer(txt)  # noqa: E731

    t = 0.0
    hook = max(D(sc["accroche"]) + 0.8, 2.2 + 0.12 * len(liste) + 1.6)
    voix_off = [(sc["accroche"], 0.25)]
    t = hook
    starts = []
    for txt in sc["blocs"]:
        starts.append(round(t, 2))
        voix_off.append((txt, t + 0.35))
        t += max(5.0, D(txt) + 0.9)
    topflop = round(t, 2)
    voix_off.append((sc["topflop"], t + 0.3))
    t += max(4.2, D(sc["topflop"]) + 0.8)
    mys_t = round(t, 2)
    voix_off.append((sc["mystere"], t + 0.3))
    t += max(3.8, D(sc["mystere"]) + 0.8)
    fin = round(t, 2)
    voix_off.append((sc["fin"], t + 0.2))
    t += max(3.2, D(sc["fin"]) + 0.7)
    total = round(t, 2)

    eq = lambda e: {k: e[k] for k in ("nom", "abbr", "c1", "c2")}  # noqa: E731
    props = {
        "titre": "LE RÉCAP DE LA NUIT", "date": jt, "handle": a.handle, "marque": a.marque,
        "liste": [{"ligue": m["ligue"], "home": eq(m["home"]), "away": eq(m["away"]), "sh": m["score"]["home"], "sa": m["score"]["away"]} for m in liste],
        "mystere": {"indice": mys["indice"], "equipe": eq(mys["equipe"])},
        "blocs": [{"ligue": m["ligue"], "home": eq(m["home"]), "away": eq(m["away"]), "sh": m["score"]["home"], "sa": m["score"]["away"],
                   "butsH": recap.buteurs(m, "home"), "butsA": recap.buteurs(m, "away"), "verdict": recap.verdict(m)} for m in blocs],
        "top": top, "flop": flop,
        "tl": {"hook": 0, "blocs": starts, "topflop": topflop, "mystere": mys_t, "fin": fin, "total": total},
        "total": total,
        "voixOff": [{"src": pistes[x], "at": round(at, 2)} for x, at in voix_off if x in pistes],
        "musique": "quiz/musique.wav",
        "intro": clip(a.intro), "outroClip": clip(a.fin),
    }
    dossier = SORTIES / f"{jour}"
    dossier.mkdir(parents=True, exist_ok=True)
    out = render.render("Recap", props, dossier / f"recap_{jour}.mp4")
    (dossier / "legende.txt").write_text(recap.legende(liste, jt), encoding="utf-8")
    (dossier / "resume.json").write_text(json.dumps({"jour": f"{jour}", "matchs": len(ms), "texte": sc, "notes": notes,
                                                     "voix": sorted(v.utilise) if not a.sans_voix else []},
                                                    ensure_ascii=False, indent=2), encoding="utf-8")
    (dossier / f"recap_{jour}.props.json").unlink(missing_ok=True)
    print(f"Vidéo prête : {out} ({total:.1f} s)")
    for n in notes:
        print("Note :", n)


if __name__ == "__main__":
    main()
