"""Choix des gros matchs du jour.

Score = poids de la compétition + bonus par club « vitrine » + bonus si les deux
équipes sont proches au classement (match serré) ou en haut du tableau.
Les matchs trop tôt (avant 11h UTC) sont écartés : la vidéo n'aurait pas le temps de tourner.
"""
from __future__ import annotations

import datetime as dt

from . import config


def score(m: dict) -> float:
    s = config.COMPETITIONS.get(m["competition"], ("", 1))[1]
    for side in ("home", "away"):
        if m[side]["short"] in config.BIG_CLUBS:
            s += 6
    hp, ap = m["home"].get("position"), m["away"].get("position")
    if hp and ap:
        if abs(hp - ap) <= 3:
            s += 2
        if min(hp, ap) <= 4:
            s += 2
    return s


def pick(matches: list[dict], n: int, earliest_utc_hour: int = 11) -> list[dict]:
    ok = [m for m in matches if dt.datetime.fromisoformat(m["utc"]).hour >= earliest_utc_hour]
    return sorted(ok, key=score, reverse=True)[:n]
