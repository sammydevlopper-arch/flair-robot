"""Nettoyage EN AMONT des mots liés aux paris.

Le but : que guard.py (le contrôle final) ne bloque jamais une vidéo pour un faux problème.
- Les abréviations d'équipes (ex. « BET » pour le Real Betis) sont remplacées par une version sûre.
- Les mots du script et des légendes liés aux paris sont remplacés par un mot neutre
  AVANT la voix et le rendu, pour que voix, sous-titres et écrans restent identiques.
guard.py reste en dernier filet de sécurité.
"""
from __future__ import annotations

import re

from . import guard

# mot interdit (regex, sans tenir compte de la casse) -> remplacement neutre
SUBS = [
    (r"paris sportifs?", "foot"),
    (r"pronostiquer", "analyser"),
    (r"pronostics", "analyses"), (r"pronostic", "analyse"),
    (r"pronos", "avis"), (r"prono", "avis"),
    (r"parieurs?", "supporters"),
    (r"parions", "voyons"), (r"parier", "compter"), (r"parie", "compte"),
    (r"paris(?! saint[- ]germain| sg| fc)", "choix"), (r"pari", "choix"),
    (r"cotes", "chances"), (r"cote", "chance"),
    (r"miser sur", "compter sur"), (r"misez sur", "comptez sur"), (r"miser", "compter"), (r"misez", "comptez"),
    (r"mises", "enjeux"), (r"mise", "enjeu"),
    (r"tickets", "sélections"), (r"ticket", "sélection"),
    (r"coupons", "sélections"), (r"coupon", "sélection"),
    (r"bookmakers?", "observateurs"), (r"bookies?", "observateurs"),
    (r"combin[ée]s", "sélections"), (r"combin[ée]", "sélection"),
    (r"handicap", "désavantage"),
    (r"jackpot", "gros coup"), (r"cagnotte", "réserve"),
    (r"bonus", "atout"),
    (r"argent facile", "victoire facile"), (r"gagner de l'argent", "gagner"),
    (r"double chance", "deux issues"),
    (r"cash ?out", "sortie"),
]
_SUB_RE = [(re.compile(r"(?<![\w-])" + p + r"(?![\w-])", re.IGNORECASE), r) for p, r in SUBS]


def _match_case(src: str, repl: str) -> str:
    if src.isupper():
        return repl.upper()
    if src[:1].isupper():
        return repl[:1].upper() + repl[1:]
    return repl


def scrub_text(text: str) -> str:
    if not text or not guard.find_banned(text):
        return text
    for rx, repl in _SUB_RE:
        text = rx.sub(lambda m, r=repl: _match_case(m.group(0), r), text)
    return text


SKIP = ("voice", "glow", "c1", "c2", "color", "bigColor", "hero", "strip", "src", "file")


def scrub(obj, skip=SKIP, _key: str = ""):
    """Nettoie récursivement toutes les chaînes d'un dict/list.
    skip = clés à ne pas toucher (fichiers, couleurs). Pour un script, passer skip=() :
    là, « voice » est le texte lu, qu'il faut aussi nettoyer."""
    if isinstance(obj, str):
        return obj if _key in skip else scrub_text(obj)
    if isinstance(obj, dict):
        return {k: (v if k.startswith("_") else scrub(v, skip, k)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [scrub(v, skip, _key) for v in obj]
    return obj


def safe_abbr(abbr: str, name: str = "") -> str:
    """Abréviation d'équipe sans mot interdit (ex. « BET » -> « RBB » ou « BTS »)."""
    abbr = (abbr or "").upper()
    if abbr and not guard.find_banned(abbr):
        return abbr
    letters = re.sub(r"[^A-Z]", "", (name or abbr).upper())
    words = [w for w in re.split(r"[^A-Za-z]+", (name or "").upper()) if w]
    cands = []
    if len(words) >= 2:
        cands.append("".join(w[0] for w in words)[:3])
        cands.append(words[0][0] + words[-1][:2])
    if letters:
        cands.append(letters[0] + letters[-2:])
        cands += [letters[0] + letters[i] + letters[j]
                  for i in range(1, len(letters)) for j in range(i + 1, len(letters))]
    for c in cands:
        if len(c) == 3 and not guard.find_banned(c):
            return c
    return "FC" + (letters[:1] or "X")
