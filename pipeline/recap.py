"""« Le Récap Foot » : le récap de la nuit (2e compte, sans paris).

Données : flux public de scores d'ESPN (même source que le Bilan de Le Flair Foot), gratuit, sans clé.
Pour chaque match fini des grands championnats : score, buteurs, cartons rouges, penalties ratés.
Le texte est écrit par des modèles fixes (pas d'IA) : il ne dit que ce que les données contiennent.
Aucune image de match, aucun logo, aucun mot de pari : couleurs des clubs, noms et chiffres seulement.
"""
from __future__ import annotations

import datetime as dt
import random
import re

from . import config, data_football, results

# Ligues suivies, dans l'ordre d'importance pour le public (Ligue des champions d'abord).
LIGUES = [
    ("uefa.champions", "Ligue des champions"), ("eng.1", "Premier League"), ("esp.1", "Liga"),
    ("fra.1", "Ligue 1"), ("ita.1", "Serie A"), ("ger.1", "Bundesliga"), ("uefa.europa", "Ligue Europa"),
    ("caf.nations", "CAN"), ("fifa.world", "Coupe du monde"), ("por.1", "Liga Portugal"),
]
# Équipes qui intéressent le plus le public (passent devant à importance égale).
GROS = {"real madrid", "barcelona", "paris saint-germain", "manchester city", "manchester united", "liverpool",
        "arsenal", "chelsea", "bayern munich", "juventus", "inter milan", "ac milan", "atletico madrid",
        "marseille", "tottenham hotspur", "borussia dortmund", "napoli", "lyon"}
NOMS_FR = {
    "Barcelona": "Barça", "Bayern Munich": "Bayern", "Paris Saint-Germain": "PSG", "Inter Milan": "Inter",
    "Internazionale": "Inter", "AC Milan": "Milan", "Atletico Madrid": "Atlético", "Atlético Madrid": "Atlético",
    "Manchester United": "Man United", "Manchester City": "Man City", "Tottenham Hotspur": "Tottenham",
    "Marseille": "OM", "Olympique de Marseille": "OM", "Lyon": "Lyon", "Borussia Dortmund": "Dortmund",
    "Bayer Leverkusen": "Leverkusen", "Deportivo La Coruña": "La Corogne", "Deportivo La Coruna": "La Corogne",
    "Sevilla": "Séville", "Seville": "Séville", "Real Betis": "Betis", "Wolverhampton Wanderers": "Wolves",
    "Newcastle United": "Newcastle", "Brighton & Hove Albion": "Brighton", "West Ham United": "West Ham",
    "Nottingham Forest": "Nottingham", "Sporting CP": "Sporting", "Celta Vigo": "Celta", "Athletic Club": "Bilbao",
}
MAX_BLOCS = 6      # matchs détaillés
MAX_LISTE = 10     # matchs dans la liste du début


def nom_fr(team: dict) -> str:
    full = team.get("displayName") or ""
    short = team.get("shortDisplayName") or full
    return NOMS_FR.get(full) or NOMS_FR.get(short) or short or full


def _couleur(hexa: str | None, defaut: str) -> str:
    h = (hexa or "").strip().lstrip("#")
    return f"#{h}" if re.fullmatch(r"[0-9a-fA-F]{6}", h) else defaut


def _equipe(t: dict) -> dict:
    nom = nom_fr(t)
    c1 = _couleur(t.get("color"), "#1F4FFF")
    c2 = _couleur(t.get("alternateColor"), "#FFFFFF")
    abbr = (t.get("abbreviation") or nom[:3]).upper()[:4]
    return {"nom": nom, "nomLong": t.get("displayName") or nom, "abbr": abbr, "c1": c1, "c2": c2}


def matchs_finis(jour: dt.date) -> list[dict]:
    """Tous les matchs finis du jour (heure UTC d'ESPN) dans les ligues suivies."""
    out: list[dict] = []
    for rang, (code, ligue) in enumerate(LIGUES):
        try:
            data = results._get_json(results.ESPN.format(league=code), {"dates": f"{jour:%Y%m%d}", "limit": 100})
        except Exception as e:
            print(f"  {ligue} : flux illisible ({e})", flush=True)
            continue
        evs = data.get("events") or []
        print(f"  {ligue} {jour} : {len(evs)} match(s) dans le flux", flush=True)
        for ev in evs:
            p = results.parse_espn_event(ev)
            if not (p["completed"] and p["status"] in results.FINI_ESPN):
                print(f"    écarté (statut {p['status']}, fini={p['completed']})", flush=True)
                continue
            comp = (ev.get("competitions") or [{}])[0]
            teams = {c.get("homeAway"): c.get("team") or {} for c in comp.get("competitors") or []}
            if "home" not in teams or "away" not in teams or None in p["score"].values():
                continue
            gros = sum((teams[s].get("displayName") or "").lower() in GROS for s in ("home", "away"))
            out.append({"ligue": ligue, "rang": rang, "gros": gros, "home": _equipe(teams["home"]),
                        "away": _equipe(teams["away"]), "score": p["score"], "faits": p["facts"],
                        "detail": p.get("detail") or "", "date": p.get("date")})
    out.sort(key=lambda m: (m["rang"] - 2 * m["gros"], -(m["score"]["home"] + m["score"]["away"])))
    return out


# Codes football-data.org -> nom de la ligue en français (source de secours, clé gratuite déjà utilisée).
LIGUES_FD = {"CL": ("Ligue des champions", 0), "PL": ("Premier League", 1), "PD": ("Liga", 2), "FL1": ("Ligue 1", 3),
             "SA": ("Serie A", 4), "BL1": ("Bundesliga", 5), "EC": ("Euro", 6), "WC": ("Coupe du monde", 8),
             "PPL": ("Liga Portugal", 9), "DED": ("Eredivisie", 10), "ELC": ("Championship", 11), "BSA": ("Brésil", 12)}
PALETTE = ["#C8102E", "#1D428A", "#00843D", "#F4A300", "#6A1B9A", "#0B7A75", "#D35400", "#2C3E50", "#B71C1C", "#1565C0"]


def _equipe_fd(t: dict) -> dict:
    short = t.get("shortName") or t.get("name") or "?"
    full = t.get("name") or short
    nom = NOMS_FR.get(full) or NOMS_FR.get(short) or short
    connu = config.TEAMS.get(short) or config.TEAMS.get(nom)
    if connu:
        abbr, _, c1, c2 = connu
    else:
        abbr = (t.get("tla") or nom[:3]).upper()[:4]
        c1, c2 = PALETTE[sum(map(ord, full)) % len(PALETTE)], "#FFFFFF"
    return {"nom": nom, "nomLong": full, "abbr": abbr, "c1": c1, "c2": c2}


def matchs_finis_fd(jour: dt.date) -> list[dict]:
    """Même chose via football-data.org (score seulement : l'offre gratuite ne donne pas les buteurs)."""
    data = data_football._get("/matches", {"dateFrom": jour.isoformat(), "dateTo": (jour + dt.timedelta(days=1)).isoformat(),
                                           "competitions": ",".join(LIGUES_FD), "status": "FINISHED"})
    out = []
    for m in data.get("matches", []):
        if m["utcDate"][:10] != jour.isoformat():
            continue
        ft = (m.get("score") or {}).get("fullTime") or {}
        if ft.get("home") is None or ft.get("away") is None:
            continue
        code = m["competition"]["code"]
        ligue, rang = LIGUES_FD.get(code, (m["competition"].get("name") or code, 20))
        noms = {(m[k].get("name") or "").lower() for k in ("homeTeam", "awayTeam")}
        gros = sum(any(g in n for g in GROS) for n in noms)
        out.append({"ligue": ligue, "rang": rang, "gros": gros, "home": _equipe_fd(m["homeTeam"]),
                    "away": _equipe_fd(m["awayTeam"]), "score": {"home": ft["home"], "away": ft["away"]},
                    "faits": [], "detail": "", "date": m["utcDate"]})
    out.sort(key=lambda m: (m["rang"] - 2 * m["gros"], -(m["score"]["home"] + m["score"]["away"])))
    return out


def matchs_du_jour(jour: dt.date) -> tuple[list[dict], str]:
    """ESPN d'abord (avec les buteurs), football-data.org en secours (scores seulement)."""
    ms = matchs_finis(jour)
    if ms:
        return ms, "ESPN"
    try:
        return matchs_finis_fd(jour), "football-data.org"
    except Exception as e:
        print(f"  football-data.org illisible ({e})", flush=True)
        return [], ""


def dernier_jour_avec_matchs(depuis: dt.date, jours: int = 7) -> tuple[dt.date, list[dict]]:
    for k in range(jours):
        j = depuis - dt.timedelta(days=k)
        ms, _ = matchs_du_jour(j)
        if ms:
            return j, ms
    return depuis, []


# ---------------------------------------------------------------- texte
def _min(m: str) -> str:
    base = re.findall(r"\d+", m or "")
    return f"{base[0]}e" if base else ""


def _mn(m: str) -> str:
    m = (m or "").strip().rstrip("'").strip()
    return f"{m}'" if m else ""


def buteurs(m: dict, side: str) -> list[str]:
    """« Mbappé 20' (pen.), 66' » : un nom par buteur, minutes regroupées."""
    par: dict[str, list[str]] = {}
    for f in m["faits"]:
        if f["kind"] in ("but", "penalty") and f["side"] == side:
            par.setdefault(_nom_court(f["player"]) or "?", []).append(_mn(f["minute"]) + (" (pen.)" if f["kind"] == "penalty" else ""))
        if f["kind"] == "csc" and f["side"] != side and f["side"]:
            par.setdefault(f"{_nom_court(f['player']) or '?'} (csc)", []).append(_mn(f["minute"]))
    return [f"{n} {', '.join(v)}" for n, v in par.items()]


def _nom_court(joueur: str) -> str:
    parts = (joueur or "").split()
    return parts[-1] if parts else joueur


def phrase_match(m: dict) -> list[str]:
    h, a = m["home"]["nom"], m["away"]["nom"]
    sh, sa = m["score"]["home"], m["score"]["away"]
    out = [f"{m['ligue']} : {h} {sh}, {a} {sa}."]
    doubles = {}
    for f in m["faits"]:
        if f["kind"] in ("but", "penalty"):
            doubles[f["player"]] = doubles.get(f["player"], 0) + 1
    star = max(doubles.items(), key=lambda kv: kv[1], default=(None, 0))
    rouges = [f for f in m["faits"] if f["kind"] == "rouge"]
    rates = [f for f in m["faits"] if f["kind"] == "penalty_rate"]
    if star[1] >= 3:
        out.append(f"Triplé de {_nom_court(star[0])} !")
    elif star[1] == 2:
        out.append(f"Doublé de {_nom_court(star[0])}.")
    elif rates:
        out.append(f"Penalty raté par {_nom_court(rates[0]['player'])} à la {_min(rates[0]['minute'])} minute.")
    elif rouges:
        out.append(f"Carton rouge pour {_nom_court(rouges[0]['player'])} à la {_min(rouges[0]['minute'])} minute.")
    if sh == sa:
        out.append("Personne ne gagne." if sh else "Aucun but, gros ennui.")
    else:
        perdant = a if sh > sa else h
        ecart = abs(sh - sa)
        out.append(f"{perdant} s'effondre." if ecart >= 3 else f"{perdant} a échoué.")
    return out


def verdict(m: dict) -> str:
    sh, sa = m["score"]["home"], m["score"]["away"]
    if sh == sa:
        return "MATCH NUL"
    return "CORRECTION" if abs(sh - sa) >= 3 else "ÉCHEC"


def top_flop(ms: list[dict]) -> tuple[str, str]:
    """Top : meilleur buteur de la nuit (doublé ou plus), sinon la plus large victoire. Flop : la plus lourde défaite."""
    best = (None, 0, None)
    for m in ms:
        cpt: dict = {}
        for f in m["faits"]:
            if f["kind"] in ("but", "penalty") and f["player"]:
                cpt[f["player"]] = cpt.get(f["player"], 0) + 1
        for j, n in cpt.items():
            if n > best[1]:
                best = (j, n, m)
    gagnants = [m for m in ms if m["score"]["home"] != m["score"]["away"]]
    large = max(gagnants, key=lambda m: abs(m["score"]["home"] - m["score"]["away"]), default=None)
    if best[1] >= 2:
        top = f"{_nom_court(best[0])}, {'triplé' if best[1] >= 3 else 'doublé'} avec {_camp(best[2], best[0])}"
    elif large:
        g = large["home"] if large["score"]["home"] > large["score"]["away"] else large["away"]
        top = f"{g['nom']}, large vainqueur"
    else:
        top = "personne, une nuit sans éclat"
    if large and abs(large["score"]["home"] - large["score"]["away"]) >= 2:
        p = large["away"] if large["score"]["home"] > large["score"]["away"] else large["home"]
        flop = f"{p['nom']}, battu {max(large['score'].values())} à {min(large['score'].values())}"
    elif gagnants:
        m = gagnants[0]
        p = m["away"] if m["score"]["home"] > m["score"]["away"] else m["home"]
        flop = f"{p['nom']}, battu"
    else:
        flop = "les attaquants, trop timides"
    return top, flop


def _camp(m: dict, joueur: str) -> str:
    for f in m["faits"]:
        if f["player"] == joueur and f["kind"] in ("but", "penalty"):
            return m[f["side"]]["nom"] if f["side"] in ("home", "away") else ""
    return ""


def mystere(ms: list[dict], graine: str) -> dict:
    """Équipe mystère : une équipe de la liste, avec un indice tiré de son match (résultat et ligue)."""
    rnd = random.Random(graine)
    m = rnd.choice(ms[: max(3, min(len(ms), MAX_LISTE))])
    side = rnd.choice(["home", "away"])
    if m["score"]["home"] != m["score"]["away"] and len(ms) == 1:
        # un seul match : on cache le vainqueur (le flop montre déjà le perdant)
        side = "home" if m["score"]["home"] > m["score"]["away"] else "away"
    autre = "away" if side == "home" else "home"
    pour, contre = m["score"][side], m["score"][autre]
    if pour > contre:
        res = f"a gagné {pour} à {contre}"
    elif pour < contre:
        res = f"a perdu {contre} à {pour}"
    else:
        res = f"a fait match nul {pour} partout"
    return {"equipe": m[side], "indice": f"Elle {res} en {m['ligue']}.", "ligue": m["ligue"]}


def script(ms: list[dict], blocs: list[dict], mys: dict, top: str, flop: str, jour_txt: str) -> dict:
    return {
        "accroche": f"Le récap de la nuit ! {len(ms)} match{'s' if len(ms) > 1 else ''}, et une équipe mystère à trouver. "
                    f"{mys['indice']} Reste jusqu'au bout pour la réponse.",
        "blocs": [" ".join(phrase_match(m)) for m in blocs],
        "topflop": f"Le top de la nuit : {top}. Le flop : {flop}.",
        "mystere": f"L'équipe mystère, c'était {mys['equipe']['nom']} ! Tu l'avais trouvée ? Dis-le en commentaire.",
        "fin": "Tous les scores et les infos en direct sur notre chaîne WhatsApp. Le lien est en bio.",
    }


def legende(ms: list[dict], jour_txt: str) -> str:
    lignes = [f"Le récap de la nuit ({jour_txt}) ⚽"]
    for m in ms[:MAX_LISTE]:
        lignes.append(f"{m['home']['nom']} {m['score']['home']}-{m['score']['away']} {m['away']['nom']}")
    lignes += ["", "Tu avais trouvé l'équipe mystère ? Dis-le en commentaire 👇",
               "Tous les scores en direct : lien en bio.", "Contenu créé avec l'IA.", "",
               "#foot #football #resultats #recapfoot #ligue1 #premierleague #liga"]
    return "\n".join(lignes)
