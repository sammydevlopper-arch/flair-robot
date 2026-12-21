"""Contrôle « aucun mot lié aux paris » pour les comptes publics.

Le robot vérifie TOUT le texte d'une vidéo (écrans, sous-titres) et des légendes.
Un seul mot interdit : la vidéo est bloquée et Jos reçoit une alerte avec le mot trouvé.
"""
from __future__ import annotations

import re
import unicodedata

# Mots et expressions interdits (comparés sans accents, en minuscules).
BANNED = [
    r"pari", r"paris sportifs?", r"parier", r"parie", r"parieurs?", r"parions",
    r"cotes?", r"mises?", r"miser", r"misez", r"ticket", r"tickets", r"coupons?",
    r"pronos?", r"pronostics?", r"pronostiquer", r"bookmakers?", r"bookies?",
    r"bet", r"bets", r"betting", r"odds", r"gambling", r"cash ?out",
    r"combines?", r"combi", r"handicap", r"over", r"under", r"btts", r"1n2", r"double chance",
    r"bonus", r"code promo", r"promo", r"depot", r"jackpot", r"casino", r"cagnotte",
    r"jeu responsable", r"joue de facon responsable",
    r"gagner de l'argent", r"argent facile", r"match truque",
    # bookmakers connus en Afrique de l'Ouest et ailleurs
    r"1xbet", r"betwinner", r"melbet", r"premier ?bet", r"betway", r"sportybet", r"parimatch",
    r"22bet", r"linebet", r"megapari", r"bet9ja", r"betpawa", r"msport", r"helabet", r"paripesa",
    r"betclic", r"winamax", r"unibet", r"pmu", r"fdj", r"lonaci", r"lonab", r"lnb",
]
# Marchés de paris écrits en chiffres : « +2,5 buts », « -1.5 »
PATTERNS = [r"[+-]\s?\d+[.,]5\b", r"\b18\s?\+"]
# Noms d'équipe à ne pas confondre avec « paris »
ALLOW = [r"paris saint[- ]germain", r"paris sg", r"paris fc"]

_banned_re = re.compile(r"\b(" + "|".join(BANNED) + r")\b")
_patterns_re = re.compile("|".join(PATTERNS))
_allow_re = re.compile("|".join(ALLOW))


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return s.replace("’", "'")


def find_banned(text: str) -> list[str]:
    raw = text.lower().replace("’", "'")
    # « côte » (Côte d'Ivoire) n'est pas « cote » : on remplace le mot accentué avant d'enlever les accents.
    raw = re.sub(r"c[ôo]te d'ivoire|côtes?", " ", raw)
    t = _allow_re.sub(" ", _norm(raw))
    hits = [m.group(0) for m in _banned_re.finditer(t)]
    hits += [m.group(0) for m in _patterns_re.finditer(t)]
    # « Paris » seul est bloqué (on écrit « PSG » pour le club).
    if re.search(r"\bparis\b", t):
        hits.append("paris")
    return sorted(set(hits))


def all_strings(obj) -> list[str]:
    out: list[str] = []
    if isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("voice", "glow", "c1", "c2", "color", "bigColor", "hero", "strip"):
                continue  # noms de fichiers et couleurs
            out += all_strings(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            out += all_strings(v)
    return out


def check(*objs) -> list[str]:
    """Renvoie la liste des mots interdits trouvés (vide = OK)."""
    text = "\n".join(s for o in objs for s in all_strings(o))
    return find_banned(text)
