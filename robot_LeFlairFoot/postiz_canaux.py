#!/usr/bin/env python3
"""Affiche les comptes reliés à Postiz, pour remplir la variable POSTIZ_CANAUX.

  python postiz_canaux.py
"""
from __future__ import annotations

import sys

from pipeline import config, postiz

PREVUS = {"tiktok", "youtube", "instagram", "instagram-standalone", "facebook"}


def main() -> int:
    try:
        rows = postiz.integrations()
    except Exception as e:
        print(f"Impossible de lire les comptes Postiz : {e}")
        return 1
    if not rows:
        print("Aucun compte relié à Postiz pour l'instant.")
        return 0
    print(f"{'IDENTIFIANT':<30} {'PLATEFORME':<22} {'NOM':<30} ÉTAT")
    for r in rows:
        etat = "désactivé" if r.get("disabled") else ("pris en charge" if r.get("identifier") in PREVUS else "non prévu")
        choisi = " (dans POSTIZ_CANAUX)" if r["id"] in config.POSTIZ_CANAUX else ""
        print(f"{r['id']:<30} {r.get('identifier', ''):<22} {(r.get('name') or '')[:30]:<30} {etat}{choisi}")
    ids = [r["id"] for r in rows if r.get("identifier") in PREVUS and not r.get("disabled")]
    print("\nPour publier sur tous les comptes pris en charge, mets dans la variable POSTIZ_CANAUX :")
    print(",".join(ids))
    print("(Retire les identifiants des comptes Le Récap Foot si tu ne veux publier que sur Le Flair Foot.)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
