#!/usr/bin/env python3
"""Affiche tes profils Upload-Post et les comptes reliés à chacun. Ne publie rien.

  python uploadpost_comptes.py
"""
from __future__ import annotations

import sys

from pipeline import config, uploadpost


def main() -> int:
    try:
        rows = uploadpost.profiles()
    except Exception as e:
        print(f"Impossible de lire les profils Upload-Post : {e}")
        return 1
    if not rows:
        print("Aucun profil chez Upload-Post pour l'instant : crée-en un (ex. leflairfoot) dans Manage Users.")
        return 0
    for p in rows:
        name = p.get("username")
        choisi = "   <- profil utilisé par le robot (UPLOADPOST_PROFIL)" if name == config.UPLOADPOST_PROFIL else ""
        print(f"\nPROFIL : {name}" + (f" ({p['display_name']})" if p.get("display_name") else "") + choisi)
        social = p.get("social_accounts") or {}
        for net in uploadpost.RESEAUX:
            acc = social.get(net)
            if not acc or not isinstance(acc, dict):
                print(f"  - {net:<10} : pas relié")
                continue
            who = acc.get("handle") or acc.get("display_name") or "?"
            extra = []
            if acc.get("reauth_required"):
                extra.append("À RECONNECTER")
            if net == "tiktok" and "video_privacy" not in (acc.get("capabilities") or []):
                extra.append("pas de vidéo privée possible (le mode test sautera TikTok)")
            print(f"  - {net:<10} : {who}" + (f"  [{'; '.join(extra)}]" if extra else ""))
    print("\nMets le nom du profil Le Flair Foot dans la variable UPLOADPOST_PROFIL.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
