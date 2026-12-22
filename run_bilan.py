#!/usr/bin/env python3
"""Vidéos « Bilan » Le Flair Foot, le soir même, peu après la fin de chaque match analysé.

Lancé toutes les 30 minutes l'après-midi et le soir par le workflow « Le Flair Foot - soir »,
et une fois le matin (7 h 20 UTC) pour rattraper un bilan manqué, à part de l'analyse du jour (8 h UTC).

Pour chaque analyse Match publiée dont le match a commencé depuis au moins 2 h 25 (fin estimée + 30 min) :
score final contrôlé (pipeline/results.py), VALIDÉ ou RATÉ, raison vraie si raté, compteur cumulé,
vidéo, contrôles, publication (si FLAIR_PUBLICATION = oui). Une seule vidéo par match.

  python run_bilan.py --pret          # rien à faire ? (ne lit que le dépôt, aucune requête : très rapide)
  python run_bilan.py                 # passage du soir : les matchs pas encore finis sont réessayés en silence
  python run_bilan.py --rattrapage    # passage du matin : toute attente est signalée sur Telegram
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import traceback
from pathlib import Path


def pret() -> dict:
    """Y a-t-il un bilan à tenter ou une publication à vérifier ? Bibliothèque standard seulement."""
    from pipeline import bilan, config  # n'importent pas « requests » : marche sans rien installer
    recs = []
    for f in sorted(config.ETAT.glob("*.json")) if config.ETAT.exists() else []:
        try:
            recs.append(json.loads(f.read_text()))
        except ValueError:
            pass
    now = dt.datetime.now(dt.timezone.utc)
    return {"bilan": len(bilan.pending(recs, bilan.load_history(), now)),
            "verif": sum(r.get("status") == "envoye" for r in recs)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pret", action="store_true", help="écrit bilan=N et verif=N (pour le workflow), sans requête")
    ap.add_argument("--rattrapage", action="store_true", help="passage du matin : signaler toute attente")
    ap.add_argument("--no-voice", action="store_true")
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--no-publish", action="store_true")
    ap.add_argument("--out", default="out")
    args = ap.parse_args()

    if args.pret:
        r = pret()
        lines = [f"bilan={r['bilan'] or ''}", f"verif={r['verif'] or ''}"]
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
                fh.write("\n".join(lines) + "\n")
        print(json.dumps(r))
        return 0

    import run_daily
    from pipeline import config

    now = dt.datetime.now(dt.timezone.utc)
    day = now.date()
    out = Path(args.out) / f"bilan-{now:%Y-%m-%d-%H%M}"
    out.mkdir(parents=True, exist_ok=True)
    alerts: list[str] = []
    report: dict = {"date": day.isoformat(), "videos": [], "alerts": alerts, "scripts": {}}
    publish_on = config.PUBLICATION and not args.no_publish and not args.no_render and run_daily._publieur_pret(alerts)
    if not config.BILAN:
        print("FLAIR_BILAN = non : rien n'est fait.")
        return 0
    run_daily.run_bilan(day, out, args, alerts, report, publish_on, quiet_hours=0 if args.rattrapage else 5)
    if not report["videos"] and not alerts:
        print(json.dumps({"videos": [], "bilans": report.get("bilans")}, ensure_ascii=False))
        return 0  # rien de prêt (match pas encore fini) : pas de message, nouvel essai dans 30 min
    run_daily.finish(day, out, report, alerts, [], publish_on, [], args)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        sys.exit(1)
