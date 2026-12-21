"""Transforme un script (texte) + le minutage de la voix en « props » JSON pour Remotion.

Les props suivent exactement le format des vidéos déjà faites (props/demo.json pour Match,
props/rapid_26nov.json pour Rapid), donc les modèles du kit n'ont pas changé.
"""
from __future__ import annotations

import datetime as dt

from . import clean, config

C_OR, C_ROUGE, C_VERT, C_ROSE = "#FFC83A", "#FF4757", "#22E39A", "#FF8A95"
NUMBERS = ["Un :", "Deux :", "Trois :"]
END = 1.4          # durée de la carte de fin (Match.tsx)
OFFSET = 0.3       # la voix démarre 0,3 s après le début de la vidéo
JOURS = ["Lun.", "Mar.", "Mer.", "Jeu.", "Ven.", "Sam.", "Dim."]
MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]


# ---------------------------------------------------------------- équipes, dates
def badge(team: dict) -> dict:
    t = config.TEAMS.get(team["short"]) or config.TEAMS.get(team.get("name", ""))
    if t:
        return {"abbr": clean.safe_abbr(t[0], team.get("name") or team["short"]), "name": t[1], "c1": t[2], "c2": t[3]}
    name = (team["short"] or team.get("name") or "?").upper()
    return {"abbr": clean.safe_abbr(team.get("tla") or name[:3], name), "name": name[:14], "c1": "#1F3A8C", "c2": "#FFFFFF"}


def _dark(hexcol: str, k: float = 0.55) -> str:
    h = hexcol.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "#{:02X}{:02X}{:02X}".format(int(r * k), int(g * k), int(b * k))


def _is_light(hexcol: str) -> bool:
    h = hexcol.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return (r + g + b) / 3 > 200


def _dist(a: str, b: str) -> int:
    ha, hb = a.lstrip("#"), b.lstrip("#")
    return sum(abs(int(ha[i:i + 2], 16) - int(hb[i:i + 2], 16)) for i in (0, 2, 4))


def glow(b1: dict, b2: dict) -> list[str]:
    pick = lambda b: b["c2"] if _is_light(b["c1"]) else b["c1"]
    g1, g2 = pick(b1), pick(b2)
    if _dist(g1, g2) < 120 and not _is_light(b2["c2"]):   # deux équipes de même couleur
        g2 = b2["c2"]
    elif _dist(g1, g2) < 120:
        g2 = "#1F3A8C"
    return [_dark(g1), _dark(g2)]


def when_label(utc_iso: str) -> str:
    t = dt.datetime.fromisoformat(utc_iso)
    parts = []
    for city, off in config.TIMEZONES:
        lt = t + dt.timedelta(hours=off)
        parts.append(f"{lt.hour}h{lt.minute:02d} {city}" if lt.minute else f"{lt.hour}h {city}")
    d = t + dt.timedelta(hours=config.TIMEZONES[0][1])
    return f"{JOURS[d.weekday()]} {d.day} {MOIS[d.month - 1]} • " + " • ".join(parts)


def league_label(m: dict) -> str:
    name = config.COMPETITIONS.get(m["competition"], (m["competition"],))[0]
    return f"{name} • J{m['matchday']}" if m.get("matchday") else name


# ---------------------------------------------------------------- voix
def voice_segments(s: dict) -> list[tuple[str, str]]:
    segs = [("hook", s["hook"]["voice"]), ("pill", s["hook"]["pill_voice"])]
    for i, r in enumerate(s["reasons"][:3]):
        segs.append((f"r{i}", f"{NUMBERS[i]} {r['voice']}"))
    segs += [("danger", s["danger"]["voice"]), ("verdict", s["verdict"]["voice"]), ("cta", s["cta_voice"])]
    return segs


def voice_text(s: dict) -> str:
    return " ".join(t.strip() for _, t in voice_segments(s))


def _segment_word_index(s: dict) -> dict[str, int]:
    idx, n = {}, 0
    for key, text in voice_segments(s):
        idx[key] = n
        n += len(text.split())
    idx["_end"] = n
    return idx


# ---------------------------------------------------------------- format Match
def match_props(m: dict, s: dict, words: list, voice_file: str) -> dict:
    """Construit les props du format Match. `words` = [[début, fin, mot], ...] de la voix."""
    idx = _segment_word_index(s)
    if len(words) != idx["_end"]:  # sécurité : on recale proportionnellement
        ratio = len(words) / max(1, idx["_end"])
        idx = {k: min(len(words) - 1, int(v * ratio)) for k, v in idx.items()}
    T = lambda key, plus=0: words[min(len(words) - 1, idx[key] + plus)][0] + OFFSET

    b1, b2 = badge(m["home"]), badge(m["away"])
    hook = {"kind": "hook", "start": 0, "badges": [b1, b2], "big": s["hook"]["big"],
            "sub": s["hook"]["sub"], "pill": s["hook"]["pill"], "pillAt": round(T("pill"), 2)}

    r_start = round(T("r0") - 0.15, 2)
    reasons = {"kind": "reasons", "start": r_start, "title": "3 RAISONS", "items": [
        {"l1": r["l1"], "l2": r["l2"], "at": round(T(f"r{i}") - r_start, 2)}
        for i, r in enumerate(s["reasons"][:3])]}

    d_start = round(T("danger") - 0.1, 2)
    d_len = T("verdict") - T("danger")
    cards = []
    for i, c in enumerate(s["danger"]["cards"][:2]):
        card = {"big": c["big"], "l1": c["l1"], "l2": c["l2"],
                "at": round(0.9 if i == 0 else max(1.9, d_len * 0.5), 2)}
        if c.get("animate"):
            card.update({"count": c["count"], "prefix": c.get("prefix", ""), "suffix": c.get("suffix", "")})
        if c.get("color") == "or":
            card["color"] = C_OR
        cards.append(card)
    danger = {"kind": "danger", "start": d_start, "title": "LE DANGER", "cards": cards}

    v_start = round(T("verdict") - 0.15, 2)
    first = 2 if s["verdict"]["voice"].lower().startswith("mon verdict") else 0  # mot après « Mon verdict ? »
    l_at = T("verdict", first + 1) - v_start
    c_at = T("cta") - v_start
    lines = []
    for i, l in enumerate(s["verdict"]["lines"][:3]):
        line = {"t": l["t"], "at": round(l_at + 0.4 * i if i < 2 else max(l_at + 0.9, c_at - 0.7), 2)}
        if l["style"] == "or":
            line["color"] = C_OR
        elif l["style"] == "nuance":
            line.update({"size": 76, "color": C_ROSE})
        lines.append(line)
    ctas = [{"t": "TON SCORE EN COMMENTAIRE", "at": round(c_at, 2)},
            {"t": "ANALYSES COMPLÈTES : LIEN EN BIO", "at": round(c_at + 1.6, 2), "light": True}]
    verdict = {"kind": "verdict", "start": v_start, "lines": lines, "ctas": ctas}

    total = round(max(words[-1][1] + OFFSET + 0.6, v_start + c_at + 2.6) + END, 2)
    return {"league": league_label(m), "when": when_label(m["utc"]), "handle": config.HANDLE,
            "voice": voice_file, "voiceOffset": OFFSET, "total": total, "glow": glow(b1, b2),
            "words": words, "scenes": [hook, reasons, danger, verdict]}


# ---------------------------------------------------------------- format Rapid
def rapid_props(items: list[tuple[dict, dict]], day_label: str = "CE SOIR • HEURE D'ABIDJAN") -> dict:
    """items = [(match, script), ...] (3 à 5 matchs). Sans voix : musique seule."""
    matches = []
    for m, s in items[:5]:
        t = dt.datetime.fromisoformat(m["utc"])
        st = s["rapid"]["stat"]
        matches.append({
            "home": badge(m["home"]), "away": badge(m["away"]),
            "time": f"{t.hour:02d}H{t.minute:02d}",
            "comp": config.COMPETITIONS.get(m["competition"], (m["competition"],))[0],
            "verdict": s["rapid"]["verdict"], "stars": s["rapid"]["stars"],
            "stat": {"n": st["n"], "prefix": st["prefix"], "suffix": st["suffix"], "label": st["label"],
                     "color": C_VERT if st["stat_color"] == "vert" else C_ROUGE},
        })
    return {"handle": config.HANDLE, "day": day_label, "hookBig": f"{len(matches)} MATCHS",
            "hookSub": "MON AVIS EN 30 SECONDES", "cta": "TON AVIS EN COMMENTAIRE • LIEN EN BIO",
            "glow": config.DEFAULT_GLOW, "matches": matches, "publicMode": True}
