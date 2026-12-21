"""Légendes prêtes à coller pour TikTok, YouTube Shorts, Instagram et Facebook.

Aucun mot lié aux paris (contrôlé ensuite par guard.py). Le lien de la chaîne WhatsApp
reste dans la bio de chaque compte, jamais dans la légende.
"""
from __future__ import annotations

import re
import unicodedata

from . import config

COMP_TAGS = {"PL": "premierleague", "PD": "laliga", "SA": "seriea", "BL1": "bundesliga",
             "FL1": "ligue1", "CL": "ligadeschampions", "EC": "euro", "WC": "coupedumonde"}


def _tag(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _nice(text: str, teams: list[str]) -> str:
    """« ARSENAL GAGNE » -> « Arsenal gagne » en gardant la casse des noms d'équipes."""
    out = text.lower()
    for t in teams:
        out = re.sub(re.escape(t.lower()), t, out)
    return out[:1].upper() + out[1:]


def match_captions(m: dict, s: dict) -> dict:
    h, a = m["home"]["short"], m["away"]["short"]
    tags = ["#football", "#foot", "#analysefoot"]
    if m["competition"] in COMP_TAGS:
        tags.append("#" + COMP_TAGS[m["competition"]])
    tags += ["#" + _tag(h), "#" + _tag(a)]
    tags = " ".join(dict.fromkeys(tags))
    hook = s["caption_hook"].strip()
    verdict = _nice(" ".join(l["t"] for l in s["verdict"]["lines"][:2]), [h, a, h.split()[-1], a.split()[-1]])
    return {
        "tiktok": f"{hook}\nMon verdict : {verdict}. Et toi ? Ton score en commentaire 👇\n{tags}",
        "youtube_title": f"{h} – {a} : 3 raisons et mon verdict ⚽ #shorts"[:100],
        "youtube_description": (f"{hook}\n\nLe Flair Foot analyse les gros matchs en moins d'une minute : "
                                f"forme, absents, points forts, verdict.\nTon score en commentaire !\n\n{tags} #shorts"),
        "instagram": (f"{hook}\n\nMon verdict : {verdict}.\nTon score en commentaire 👇\n"
                      f"Toutes les analyses : lien en bio.\n\n{tags}"),
        "facebook": f"⚽ {h} – {a}\n{hook}\nMon verdict : {verdict}. Et toi, tu vois quel score ?\n{tags}",
    }


def rapid_captions(items: list[tuple[dict, dict]]) -> dict:
    lines = [f"• {m['home']['short']} – {m['away']['short']} : "
             f"{_nice(s['rapid']['verdict'], [m['home']['short'], m['away']['short']])}" for m, s in items]
    body = "\n".join(lines)
    tags = "#football #foot #analysefoot #matchsdujour"
    return {
        "tiktok": f"Les matchs du jour, mon avis en 30 secondes ⏱️\n{body}\nD'accord ou pas ? 👇\n{tags}",
        "youtube_title": "Les gros matchs du jour : mon avis en 30 secondes ⚽ #shorts",
        "youtube_description": f"{body}\n\nTon avis en commentaire !\n\n{tags} #shorts",
        "instagram": f"Les matchs du jour en 30 secondes ⏱️\n{body}\n\nTon avis en commentaire 👇\n\n{tags}",
        "facebook": f"⚽ Les matchs du jour, mon avis :\n{body}\nEt toi ?\n{tags}",
    }


def as_text(title: str, caps: dict) -> str:
    out = [f"===== {title} ====="]
    names = {"tiktok": "TikTok", "youtube_title": "YouTube (titre)", "youtube_description": "YouTube (description)",
             "instagram": "Instagram", "facebook": "Facebook"}
    for k, v in caps.items():
        out += [f"\n--- {names.get(k, k)} ---", v]
    return "\n".join(out) + "\n"
