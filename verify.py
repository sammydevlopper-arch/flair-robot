#!/usr/bin/env python3
"""Contrôle après envoi : chaque vidéo envoyée (Upload-Post ou Postiz) est-elle bien en ligne sur chaque réseau ?

  python verify.py                          # un passage (workflow « Le Flair Foot - vérification »)
  python verify.py --passes 3 --interval 120  # 3 passages espacés de 2 min (juste après l'envoi)

Publiée -> lien enregistré. Refusée -> nouvel essai automatique (FLAIR_ESSAIS fois), puis alerte.
Toujours en attente au bout de 3 h -> alerte. Compte rendu final sur Telegram.
"""
from __future__ import annotations

import argparse
import json
import sys
import time

from pipeline import publisher


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--passes", type=int, default=1)
    ap.add_argument("--interval", type=int, default=120, help="secondes entre deux passages")
    args = ap.parse_args()
    for i in range(args.passes):
        stats = publisher.verify_all()
        print(json.dumps(stats, ensure_ascii=False))
        if stats["a_verifier"] - stats["termines"] <= 0:
            break
        if i + 1 < args.passes:
            time.sleep(args.interval)
    return 0


if __name__ == "__main__":
    sys.exit(main())
