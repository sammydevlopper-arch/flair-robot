"""Vidéos « avant-match » du 2e compte : plusieurs matchs, un chiffre caché puis révélé, « notre avis », équipe mystère.

Données gratuites : football-data.org (12 compétitions, score final et score à la mi-temps des 10 derniers matchs
de chaque équipe). Aucun logo, aucune photo : couleurs des clubs. Les avis sont des avis de foot, jamais des mots
de pari (pas de cote, ticket ni mise).

Formats :
  journee : toute la prochaine journée d'une ligue (un chiffre + un avis par match) ;
  soiree  : tous les matchs d'une ligue à une date (ex. la soirée de Ligue des champions) ;
  gros    : les gros matchs du jour, toutes ligues (deux chiffres par match) ;
  pieges  : les matchs où un gros risque de tomber.
"""
from __future__ import annotations

import datetime as dt
import random

from . import data_football
from .recap import GROS, LIGUES_FD, _equipe_fd

HEURE_BENIN = dt.timedelta(hours=1)
NOMS_LIGUE = {"CL": "Ligue des champions", "PL": "Premier League", "PD": "Liga", "SA": "Serie A", "BL1": "Bundesliga",
              "FL1": "Ligue 1", "ELC": "Championship", "DED": "Eredivisie", "PPL": "Liga Portugal", "BSA": "Brasileirão",
              "EC": "Euro", "WC": "Coupe du monde"}
PRIORITE = ["CL", "PL", "PD", "SA", "BL1", "FL1", "PPL", "DED", "BSA", "ELC", "EC", "WC"]


# ------------------------------------------------------------------ données
def _heure(utc: str) -> str:
    t = dt.datetime.fromisoformat(utc.replace("Z", "+00:00")) + HEURE_BENIN
    return f"{t.hour}h{t.minute:02d}" if t.minute else f"{t.hour}h"


def _match(m: dict) -> dict:
    code = m["competition"]["code"]
    return {"id": m["id"], "code": code, "ligue": NOMS_LIGUE.get(code, m["competition"].get("name", code)),
            "utc": m["utcDate"], "heure": _heure(m["utcDate"]), "journee": m.get("matchday"),
            "home": _equipe_fd(m["homeTeam"]) | {"id": m["homeTeam"]["id"]},
            "away": _equipe_fd(m["awayTeam"]) | {"id": m["awayTeam"]["id"]}}


def matchs_journee(code: str, journee: int | None = None) -> list[dict]:
    """Les matchs de la prochaine journée (ou de la journée donnée) d'une ligue."""
    if journee is None:
        prochains = data_football._get(f"/competitions/{code}/matches", {"status": "SCHEDULED,TIMED"}).get("matches", [])
        if not prochains:
            return []
        journee = min(prochains, key=lambda m: m["utcDate"]).get("matchday")
    ms = data_football._get(f"/competitions/{code}/matches", {"matchday": journee}).get("matches", [])
    ms = [m for m in ms if m["status"] in ("SCHEDULED", "TIMED")]
    return [_match(m) for m in sorted(ms, key=lambda m: m["utcDate"])]


def matchs_date(jour: dt.date, codes: list[str] | None = None) -> list[dict]:
    ms = data_football._get("/matches", {"date": jour.isoformat()}).get("matches", [])
    ms = [m for m in ms if m["status"] in ("SCHEDULED", "TIMED") and (not codes or m["competition"]["code"] in codes)]
    return [_match(m) for m in sorted(ms, key=lambda m: m["utcDate"])]


def forme(team_id: int, n: int = 10) -> list[dict]:
    """Les n derniers matchs finis d'une équipe, du plus récent au plus ancien, vus du côté de cette équipe."""
    data = data_football._get(f"/teams/{team_id}/matches", {"status": "FINISHED", "limit": n})
    out = []
    for m in sorted(data.get("matches", []), key=lambda m: m["utcDate"], reverse=True):
        ft, ht = m["score"].get("fullTime") or {}, m["score"].get("halfTime") or {}
        if ft.get("home") is None:
            continue
        dom = m["homeTeam"]["id"] == team_id
        gf, ga = (ft["home"], ft["away"]) if dom else (ft["away"], ft["home"])
        hf, ha = ((ht.get("home"), ht.get("away")) if dom else (ht.get("away"), ht.get("home")))
        adv = m["awayTeam"] if dom else m["homeTeam"]
        out.append({"dom": dom, "gf": gf, "ga": ga, "hf": hf if hf is not None else 0, "ha": ha if ha is not None else 0,
                    "mt": hf is not None, "adv": _equipe_fd(adv) | {"id": adv["id"]}, "date": m["utcDate"][:10],
                    "comp": NOMS_LIGUE.get((m.get("competition") or {}).get("code"), (m.get("competition") or {}).get("name", ""))})
    return out[:n]


# ------------------------------------------------------------------ dernier match (score caché puis révélé)
def dernier_match(eq: dict, f: list[dict]) -> dict | None:
    if not f or "adv" not in f[0]:
        return None
    r = f[0]
    gf, ga, T, adv = r["gf"], r["ga"], eq["nom"], r["adv"]
    if gf + ga >= 5:
        titre, force = f"{T} sort d'un match fou", 3
    elif gf - ga >= 3:
        titre, force = f"{T} sort d'une large victoire", 2
    elif ga - gf >= 3:
        titre, force = f"{T} sort d'une lourde défaite", 2
    elif gf > ga:
        titre, force = f"{T} reste sur une victoire", 1
    elif gf < ga:
        titre, force = f"{T} reste sur une défaite", 1
    else:
        titre, force = f"{T} reste sur un nul", 0
    contre = f"{gf} à {ga} contre {adv['nom']}" if gf != ga else f"{gf} partout contre {adv['nom']}"
    if force >= 2 and gf != ga:
        contre = ("gagné " if gf > ga else "perdu ") + contre
    home, away, sh, sa = (eq, adv, gf, ga) if r["dom"] else (adv, eq, ga, gf)
    return {"titre": titre, "force": force, "voix": f"{titre}, {contre}.", "comp": r.get("comp", ""),
            "home": home, "away": away, "sh": sh, "sa": sa, "equipe": T}


# ------------------------------------------------------------------ chiffres
TESTS = {
    "btts": lambda r: r["gf"] > 0 and r["ga"] > 0,
    "invaincu": lambda r: r["gf"] >= r["ga"],
    "victoire": lambda r: r["gf"] > r["ga"],
    "defaite": lambda r: r["gf"] < r["ga"],
    "marque": lambda r: r["gf"] > 0,
    "encaisse": lambda r: r["ga"] > 0,
    "plus3": lambda r: r["gf"] + r["ga"] >= 3,
    "plus2": lambda r: r["gf"] + r["ga"] >= 2,
    "marque2": lambda r: r["gf"] >= 2,
    "muette": lambda r: r["gf"] == 0 or r["ga"] == 0,
    "mt_gagnee": lambda r: r["hf"] > r["ha"] or (r["gf"] - r["hf"]) > (r["ga"] - r["ha"]),
    "jamais_mene": lambda r: r["hf"] >= r["ha"],
    "moins5": lambda r: r["gf"] + r["ga"] <= 4,
    "moins3": lambda r: r["gf"] + r["ga"] < 3,
    "mene_mt": lambda r: r["hf"] > r["ha"],
    "but_2mt": lambda r: r["gf"] - r["hf"] > 0,
    "max2": lambda r: r["gf"] <= 2,
}
LIBELLE = {"btts": "Les deux équipes marquent", "invaincu": "Sans défaite", "victoire": "Victoires", "defaite": "Défaites",
           "marque": "A marqué", "encaisse": "A encaissé", "plus3": "3 buts ou plus", "moins3": "Moins de 3 buts", "plus2": "2 buts ou plus", "moins5": "4 buts au plus", "marque2": "2 buts ou plus marqués", "muette": "Une équipe muette", "mt_gagnee": "Au moins une mi-temps gagnée", "jamais_mene": "Jamais mené à la pause",
           "mene_mt": "Mène à la pause", "but_2mt": "But en 2e mi-temps", "max2": "Au plus 2 buts marqués"}
TITRE = {"btts": "Les deux équipes", "invaincu": "sans défaite", "victoire": "victoires", "defaite": "défaites",
         "marque": "a marqué", "encaisse": "a encaissé", "plus3": "3 buts ou plus", "moins3": "moins de 3 buts", "plus2": "2 buts ou plus", "moins5": "4 buts au plus", "marque2": "2 buts ou plus marqués", "muette": "Une équipe muette", "mt_gagnee": "Au moins une mi-temps gagnée", "jamais_mene": "Jamais mené à la pause",
         "mene_mt": "mène à la pause", "but_2mt": "but en 2e mi-temps", "max2": "au plus 2 buts"}


def compter(f: list[dict], cle: str, dom: bool | None = None, n: int = 10) -> tuple[int, int]:
    rs = [r for r in f if dom is None or r["dom"] == dom][:n]
    if cle in ("mene_mt", "but_2mt", "mt_gagnee", "jamais_mene"):
        rs = [r for r in rs if r["mt"]]
    return sum(1 for r in rs if TESTS[cle](r)), len(rs)


def phrase(nom: str, cle: str, k: int, n: int, ou: str = "") -> str:
    de = f"{k} de ses {n} derniers matchs{ou}" if k != n else f"ses {n} derniers matchs{ou}"
    tous = k == n
    p = {
        "btts": f"Avec {nom}, les deux équipes ont marqué dans {'chacun de ' if tous else ''}{de}.",
        "invaincu": (f"{nom} n'a perdu aucun de ses {n} derniers matchs{ou}." if tous else f"{nom} n'a pas perdu dans {de}."),
        "victoire": (f"{nom} a gagné ses {n} derniers matchs{ou}." if tous else f"{nom} a gagné {k} de ses {n} derniers matchs{ou}."),
        "defaite": (f"{nom} n'a gagné aucun de ses {n} derniers matchs{ou}." if k == n else f"{nom} a perdu {k} de ses {n} derniers matchs{ou}."),
        "marque": (f"{nom} a marqué dans chacun de {de}." if tous else f"{nom} a marqué dans {de}."),
        "encaisse": (f"{nom} a encaissé dans chacun de {de}." if tous else f"{nom} a encaissé au moins un but dans {de}."),
        "plus3": f"Il y a eu au moins trois buts dans {k} des {n} derniers matchs de {nom}{ou}.",
        "plus2": f"Il y a eu au moins deux buts dans {k} des {n} derniers matchs de {nom}{ou}.",
        "marque2": f"{nom} a marqué au moins deux buts dans {de}.",
        "muette": f"Dans {k} des {n} derniers matchs de {nom}{ou}, une des deux équipes n'a pas marqué.",
        "mt_gagnee": f"{nom} a gagné au moins une mi-temps dans {de}.",
        "jamais_mene": (f"{nom} n'a jamais été mené à la pause sur ses {n} derniers matchs{ou}." if k == n
                        else f"{nom} n'a pas été mené à la pause dans {de}."),
        "moins5": f"Au plus quatre buts dans {k} des {n} derniers matchs de {nom}{ou}.",
        "moins3": f"Moins de trois buts dans {k} des {n} derniers matchs de {nom}{ou}.",
        "mene_mt": f"{nom} menait à la pause dans {k} de ses {n} derniers matchs{ou}.",
        "but_2mt": (f"{nom} a marqué en deuxième mi-temps dans chacun de {de}." if tous else f"{nom} a marqué en deuxième mi-temps dans {de}."),
        "max2": f"{nom} a marqué au plus deux buts dans {de}.",
    }[cle]
    p = p.replace(f"dans {n} des {n} derniers", f"dans chacun des {n} derniers")
    return p.replace("ses 1 derniers matchs", "son dernier match")


def _stat(eq: dict, f: list[dict], cle: str, dom: bool | None = None, n: int = 10) -> dict:
    k, nn = compter(f, cle, dom, n)
    ou = " à domicile" if dom is True else " à l'extérieur" if dom is False else ""
    onglet = f"{eq['nom']} · {nn} derniers matchs" if dom is None else f"{eq['nom']} {'à domicile' if dom else 'à l’extérieur'}"
    return {"cle": cle, "equipe": eq["nom"], "titre": f"{eq['nom']} · {TITRE[cle]}" if cle != "btts" else "Les deux équipes",
            "onglet": onglet, "k": k, "n": nn, "voix": phrase(eq["nom"], cle, k, nn, ou), "taux": k / nn if nn else 0}


# ------------------------------------------------------------------ avis
def _cartes(m: dict, fh: list[dict], fa: list[dict]) -> list[dict]:
    """Lignes de la carte de stats (comme l'appli de la vidéo modèle) : valeur des deux équipes sur 10."""
    lignes = []
    for cle in ("btts", "invaincu", "marque", "encaisse", "plus3"):
        kh, nh = compter(fh, cle)
        ka, na = compter(fa, cle)
        lignes.append({"titre": LIBELLE[cle], "sous": f"Sur les {max(nh, na)} derniers matchs", "vh": kh, "va": ka, "n": max(nh, na, 1)})
    return lignes


def avis(m: dict, fh: list[dict], fa: list[dict], deja: dict[str, int], exclure: str | None = None) -> dict:
    H, A = m["home"], m["away"]
    c = []  # (score, type, texte, [stats], verif)

    def tx(cle, f, dom=None, n=10):
        k, nn = compter(f, cle, dom, n)
        return (k / nn if nn else 0), k, nn

    bh, ba = tx("btts", fh)[0], tx("btts", fa)[0]
    if min(bh, ba) >= 0.6:
        c.append(((bh + ba) / 2, "btts", "Les deux équipes marquent",
                  [_stat(H, fh, "btts"), _stat(A, fa, "encaisse")], "les_deux_marquent"))
    for eq, f, opp, fo, cote, dom in ((H, fh, A, fa, "home", True), (A, fa, H, fh, "away", False)):
        inv = tx("invaincu", f)[0]
        vic_dom, k5, n5 = tx("victoire", f, dom, 5)
        vic_opp = tx("victoire", fo)[0]
        if inv >= 0.7 and vic_opp <= 0.5:
            c.append((inv - 0.3 * vic_opp, f"nonperd_{cote}", f"{eq['nom']} ne perd pas",
                      [_stat(eq, f, "invaincu"), _stat(opp, fo, "victoire")], f"nonperd_{cote}"))
        if n5 >= 4 and vic_dom >= 0.8 and tx("defaite", fo)[0] >= 0.4:
            c.append((vic_dom - 0.05, f"gagne_{cote}", f"{eq['nom']} gagne",
                      [_stat(eq, f, "victoire", dom, 5), _stat(opp, fo, "defaite")], f"gagne_{cote}"))
        vic10 = tx("victoire", f)[0]
        if vic10 >= 0.7 and tx("defaite", fo)[0] >= 0.4:
            c.append((vic10, f"gagne_{cote}", f"{eq['nom']} gagne",
                      [_stat(eq, f, "victoire"), _stat(opp, fo, "defaite")], f"gagne_{cote}"))
        mq, enc = tx("marque", f)[0], tx("encaisse", fo)[0]
        if mq >= 0.9 and enc >= 0.6:
            c.append(((mq + enc) / 2 - 0.04, f"marque_{cote}", f"{eq['nom']} marque au moins un but",
                      [_stat(eq, f, "marque"), _stat(opp, fo, "encaisse")], f"marque_{cote}"))
        mt = tx("mene_mt", f)[0]
        if mt >= 0.6 and tx("victoire", fo)[0] <= 0.4:
            c.append((mt + 0.1, f"mene_{cote}", f"{eq['nom']} mène à la pause",
                      [_stat(eq, f, "mene_mt"), _stat(opp, fo, "victoire")], f"mene_{cote}"))
        b2 = tx("but_2mt", f)[0]
        if b2 >= 0.9:
            c.append((b2 - 0.05, f"but2_{cote}", f"{eq['nom']} marque en 2e mi-temps",
                      [_stat(eq, f, "but_2mt"), _stat(opp, fo, "encaisse")], f"but2_{cote}"))
        mtg = tx("mt_gagnee", f)[0]
        if mtg >= 0.8 and tx("victoire", fo)[0] <= 0.5:
            c.append((mtg - 0.06, f"mtg_{cote}", f"{eq['nom']} gagne au moins une mi-temps",
                      [_stat(eq, f, "mt_gagnee"), _stat(opp, fo, "victoire")], f"mtg_{cote}"))
        mq2 = tx("marque2", f)[0]
        if mq2 >= 0.7 and tx("encaisse", fo)[0] >= 0.7:
            c.append((mq2 - 0.04, f"marque2_{cote}", f"{eq['nom']} marque au moins 2 buts",
                      [_stat(eq, f, "marque2"), _stat(opp, fo, "encaisse")], f"marque2_{cote}"))
        m2, k2, n2 = tx("max2", f, None, 5)
        if eq["nom"] in GROS_NOMS and n2 >= 5 and m2 >= 1.0 and tx("encaisse", fo)[0] <= 0.6:
            c.append((0.66, f"max2_{cote}", f"{eq['nom']} marque au plus 2 buts",
                      [_stat(eq, f, "max2", None, 5), _stat(opp, fo, "encaisse")], f"max2_{cote}"))
    muh, mua = tx("muette", fh)[0], tx("muette", fa)[0]
    if min(muh, mua) >= 0.7:
        c.append(((muh + mua) / 2 - 0.03, "muette", "Une des deux équipes ne marque pas",
                  [_stat(H, fh, "muette"), _stat(A, fa, "muette")], "muette"))
    p3h, p3a = tx("plus3", fh)[0], tx("plus3", fa)[0]
    if min(p3h, p3a) >= 0.6:
        c.append(((p3h + p3a) / 2, "plus3", "Au moins 3 buts dans le match",
                  [_stat(H, fh, "plus3"), _stat(A, fa, "plus3")], "plus3"))
    m3h, m3a = tx("moins3", fh)[0], tx("moins3", fa)[0]
    if min(m3h, m3a) >= 0.7:
        c.append(((m3h + m3a) / 2, "moins3", "Moins de 3 buts dans le match",
                  [_stat(H, fh, "moins3"), _stat(A, fa, "moins3")], "moins3"))

    # secours, calculés à chaque fois : on donne TOUJOURS un avis, le plus solide des chiffres disponibles
    secours = []
    p2h, p2a = tx("plus2", fh)[0], tx("plus2", fa)[0]
    secours.append(((p2h + p2a) / 2 - 0.12, "plus2", "Au moins 2 buts dans le match",
                    [_stat(H, fh, "plus2"), _stat(A, fa, "plus2")], "plus2"))
    m5h, m5a = tx("moins5", fh)[0], tx("moins5", fa)[0]
    secours.append(((m5h + m5a) / 2 - 0.2, "moins5", "Pas plus de 4 buts dans le match",
                    [_stat(H, fh, "moins5"), _stat(A, fa, "moins5")], "moins5"))
    for eq, f, opp, fo, cote in ((H, fh, A, fa, "home"), (A, fa, H, fh, "away")):
        inv, vo = tx("invaincu", f)[0], tx("victoire", fo)[0]
        secours.append((0.85 * inv - 0.25 * vo + 0.1, f"nonperd_{cote}", f"{eq['nom']} ne perd pas",
                        [_stat(eq, f, "invaincu"), _stat(opp, fo, "victoire")], f"nonperd_{cote}"))
        mq, enc = tx("marque", f)[0], tx("encaisse", fo)[0]
        secours.append(((mq + enc) / 2 - 0.08, f"marque_{cote}", f"{eq['nom']} marque au moins un but",
                        [_stat(eq, f, "marque"), _stat(opp, fo, "encaisse")], f"marque_{cote}"))
    secours.append(((bh + ba) / 2 - 0.1, "btts", "Les deux équipes marquent",
                    [_stat(H, fh, "btts"), _stat(A, fa, "encaisse")], "les_deux_marquent"))
    secours.append(((m3h + m3a) / 2 - 0.1, "moins3", "Moins de 3 buts dans le match",
                    [_stat(H, fh, "moins3"), _stat(A, fa, "moins3")], "moins3"))

    def note(x):
        base = x[1].split("_")[0]
        return x[0] - 0.08 * deja.get(base, 0)

    if exclure:
        c = [x for x in c if x[1].split("_")[0] != exclure and x[4] != exclure]
        secours = [x for x in secours if x[1].split("_")[0] != exclure and x[4] != exclure]
    c.sort(key=note, reverse=True)
    if (not c or note(c[0]) < 0.58) and any(s["n"] for x in secours for s in x[3]):
        c = sorted(c + [x for x in secours if all(s["n"] for s in x[3])], key=note, reverse=True)
    if not c:
        # pas d'avis : on montre quand même le chiffre le plus frappant du match
        tous = [_stat(e, f, k) for e, f in ((H, fh), (A, fa)) for k in ("invaincu", "marque", "encaisse", "btts", "victoire")]
        tous = [s for s in tous if s["n"]]
        tous.sort(key=lambda s: abs(s["taux"] - 0.5), reverse=True)
        st = tous[:2] or [_stat(H, fh, "invaincu"), _stat(A, fa, "invaincu")]
        return {"type": "aucun", "texte": "Pas d'avis", "stats": st, "verif": None,
                "voix": "Pas d'avis sur ce match : les chiffres ne tranchent pas."}
    best = c[0]
    base = best[1].split("_")[0]
    deja[base] = deja.get(base, 0) + 1
    txt = best[2]
    dit = txt if txt.startswith((H["nom"], A["nom"])) else txt[0].lower() + txt[1:]
    return {"type": best[1], "texte": txt, "stats": best[3], "verif": best[4],
            "preuve": f"{best[3][0]['k']}/{best[3][0]['n']} · {best[3][0]['titre']}", "voix": f"Notre avis : {dit}."}

GROS_NOMS = {"Arsenal", "Chelsea", "Liverpool", "Man City", "Man United", "Tottenham", "Newcastle", "Aston Villa",
             "Real Madrid", "Barça", "Barcelona", "Atleti", "Atlético", "Bayern", "Dortmund", "Leverkusen", "PSG", "Marseille",
             "Monaco", "Lyon", "Inter", "Milan", "Juventus", "Napoli", "Roma", "Atalanta", "Benfica", "Porto", "Sporting",
             "Ajax", "PSV", "Feyenoord"}


def est_gros(eq: dict) -> bool:
    n = eq["nom"].lower()
    return eq["nom"] in GROS_NOMS or any(g in n or g in eq.get("nomLong", "").lower() for g in GROS)


def piege(m: dict, fh: list[dict], fa: list[dict]) -> str | None:
    """Un gros qui reçoit ou se déplace contre une équipe en forme, ou un gros qui ne gagne plus."""
    for eq, f, opp, fo in ((m["home"], fh, m["away"], fa), (m["away"], fa, m["home"], fh)):
        if not est_gros(eq) or est_gros(opp):
            continue
        vic, _, _ = (compter(f, "victoire")[0] / max(1, compter(f, "victoire")[1]), 0, 0)
        inv_opp = compter(fo, "invaincu")[0] / max(1, compter(fo, "invaincu")[1])
        if vic <= 0.4 or inv_opp >= 0.8:
            return eq["nom"]
    return None


def series(eq: dict, f: list[dict], dom: bool) -> list[dict]:
    """Les séries intactes d'une équipe, de la plus forte à la plus faible (accroche « une des deux séries s'arrête »)."""
    out = []
    T = eq["nom"]
    for cle, n, d, dit, evt in (("victoire", 5, dom, f"{T} gagne toujours {'à domicile' if dom else 'à l’extérieur'}", "perdre des points"),
                                ("invaincu", 10, None, f"{T} ne perd plus", "perdre"),
                                ("jamais_mene", 10, None, f"{T} n'est jamais mené à la pause", "être mené à la pause"),
                                ("marque", 10, None, f"{T} marque à chaque match", "rester muet")):
        k, nn = compter(f, cle, d, n)
        if nn >= min(n, 5) and k == nn:
            out.append({"cle": cle, "n": nn, "dit": dit, "evt": evt, "equipe": T})
    return out


def mystere(ms: list[dict], formes: dict[int, list[dict]], graine: str) -> dict | None:
    """L'équipe cachée : la plus belle série (aucune défaite, ou buts dans chaque match) ; son adversaire est montré."""
    best = None
    for i, m in enumerate(ms):
        for cote, autre in (("home", "away"), ("away", "home")):
            eq, f = m[cote], formes.get(m[cote]["id"], [])
            for cle, poids in (("invaincu", 1.0), ("marque", 0.9), ("victoire", 1.1), ("jamais_mene", 0.95), ("but_2mt", 0.9)):
                k, n = compter(f, cle)
                if n < 8:
                    continue
                s = (k / n) * poids + (0.05 if est_gros(eq) else 0)
                if best is None or s > best[0]:
                    best = (s, i, cote, autre, cle, k, n)
    if not best:
        return None
    _, i, cote, autre, cle, k, n = best
    m = ms[i]
    eq = m[cote]
    lib = {"invaincu": "DÉFAITES SUR 10 MATCHS", "marque": "MATCHS SANS MARQUER SUR 10", "victoire": "VICTOIRES SUR 10 MATCHS",
           "jamais_mene": "FOIS MENÉE À LA PAUSE SUR 10", "but_2mt": "2es MI-TEMPS SANS BUT SUR 10"}[cle]
    val = {"invaincu": n - k, "marque": n - k, "victoire": k, "jamais_mene": n - k, "but_2mt": n - k}[cle]
    serie = [TESTS[cle](r) for r in formes.get(eq["id"], [])][:10]
    vp = {"invaincu": f"elle n'a perdu {'aucun' if k == n else f'que {n - k}'} de ses {n} derniers matchs",
          "marque": f"elle a marqué dans {'chacun' if k == n else k} de ses {n} derniers matchs",
          "victoire": f"elle a gagné {'ses' if k == n else f'{k} de ses'} {n} derniers matchs",
          "jamais_mene": (f"elle n'a jamais été menée à la pause sur ses {n} derniers matchs" if k == n
                          else f"elle n'a été menée à la pause que {n - k} fois sur ses {n} derniers matchs"),
          "but_2mt": f"elle a marqué en deuxième mi-temps dans {'chacun' if k == n else k} de ses {n} derniers matchs"}[cle]
    indice = {"invaincu": f"Cette équipe n'a perdu {'aucun' if k == n else f'que {n - k}'} de ses {n} derniers matchs",
              "marque": f"Cette équipe a marqué dans {'chacun' if k == n else k} de ses {n} derniers matchs",
              "victoire": f"Cette équipe a gagné {'ses' if k == n else f'{k} de ses'} {n} derniers matchs",
              "jamais_mene": (f"Cette équipe n'a jamais été menée à la pause sur ses {n} derniers matchs" if k == n
                              else f"Cette équipe n'a été menée à la pause que {n - k} fois sur ses {n} derniers matchs"),
              "but_2mt": f"Cette équipe a marqué en deuxième mi-temps dans {'chacun' if k == n else k} de ses {n} derniers matchs"}[cle]
    return {"index": i, "cote": cote, "equipe": eq, "adversaire": m[autre], "cle": cle, "libelle": lib, "valeur": val,
            "serie": serie, "indice": indice, "vp": vp, "heure": m["heure"]}


# ------------------------------------------------------------------ texte de la voix
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
ORD = ["Premier match", "Ensuite", "Puis", "On continue avec", "Match suivant", "Ensuite", "Puis", "On enchaîne avec",
       "Match suivant", "Et enfin"]


def titre(fmt: str, ligue: str, n: int, jour: dt.date | None) -> tuple[str, str, str]:
    """(pastille du jour, titre écran avec la partie en bleu entre crochets, phrase d'accroche)"""
    j = JOURS[jour.weekday()] if jour else ""
    jj = j.upper() if j else "CETTE JOURNÉE"
    if fmt == "journee":
        return (f"JOURNÉE {ligue.upper()}", f"ON ANALYSE LES [{n} MATCHS] DE LA JOURNÉE DE [{ligue.upper()}] !!",
                f"On analyse les {n} matchs de la journée de {ligue} !")
    if fmt == "gros":
        return (jj, f"ON ANALYSE LES [{n} GROS MATCHS] DE [CE {jj}] !!", f"Ce {j}, on analyse les {n} gros matchs du jour !")
    if fmt == "pieges":
        return (jj, f"LES [{n} MATCHS PIÈGES] DE [CE {jj}] !!", f"Ce {j}, attention aux {n} matchs pièges !")
    if fmt == "chocs":
        return (jj, f"LES [{n} CHOCS] DE [{jj}] !!", f"Les {n} chocs de ce {j} !")
    if fmt == "match":
        return (jj, "ON ANALYSE", f"Ce {j}, on analyse")
    return (jj, f"ON ANALYSE LES [{n} MATCHS] DE [{ligue.upper()}] !!", f"Ce {j}, on analyse les {n} matchs de {ligue} !")


# Façon de parler (relevée sur les vidéos modèles, transcrites avec Whisper, sans reprendre leurs phrases) :
#  - accroche = un défi au spectateur (l'équipe mystère à trouver), dite vite ;
#  - chaque match s'ouvre sur l'heure et le lieu (« 21 h, direction Londres »), dit plus lentement ;
#  - un fait de contexte (dernier match), puis le chiffre, puis un contrepoint (« Mais en face… ») ;
#  - la conclusion tombe toujours de la même façon (« Donc deuxième avis : … »), d'un ton plus posé ;
#  - de temps en temps une réaction courte qui fait réagir ; la révélation est ralentie ;
#  - environ 3,3 mots par seconde au total, presque sans blanc entre les phrases.
NUM = ["premier", "deuxième", "troisième", "quatrième", "cinquième", "sixième", "septième", "huitième", "neuvième", "dixième",
       "onzième", "douzième"]
REACTIONS = ["Et celle-là, peu de monde l'attend.", "Et ça, beaucoup vont passer à côté.", "Celle-là, on la sent bien.",
             "Retiens bien celle-là."]
CONTRE = ["Et en face, ", "Mais en face, ", "Et de l'autre côté, "]


def _h(heure: str) -> str:
    """15h30 -> « 15 h 30 », 21h00 -> « 21 h » (lu naturellement par la voix)."""
    hh, _, mm = heure.partition("h")
    return f"{int(hh)} h" + (f" {mm}" if mm and mm != "00" else "")


def _ouverture(i: int, n: int, b: dict, prec: dict | None) -> str:
    H, A = b["home"]["nom"], b["away"]["nom"]
    if i == 0:
        return f"⟨lent⟩On commence à {_h(b['heure'])} : {H} reçoit {A}."
    if i == n - 1:
        return f"⟨lent⟩Dernier match, et c'est le plus attendu : {H} reçoit {A}."
    if prec and prec["heure"] == b["heure"]:
        modeles = [f"⟨lent⟩Au même moment, {H} reçoit {A}.", f"⟨lent⟩À la même heure, {H} accueille {A}."]
    else:
        modeles = [f"⟨lent⟩À {_h(b['heure'])}, {H} reçoit {A}.", f"⟨lent⟩On file à {_h(b['heure'])} : {H} contre {A}.",
                   f"⟨lent⟩Place à {H} contre {A}, à {_h(b['heure'])}."]
    return modeles[i % len(modeles)]


def script(fmt: str, ligue: str, jour: dt.date | None, blocs: list[dict], mys: dict | None) -> dict:
    pastille, ecran, accroche = titre(fmt, ligue, len(blocs), jour)
    j = f"de ce {JOURS[jour.weekday()]}" if jour else "du jour"
    question_fin = ""
    if fmt == "match" and blocs:
        b = blocs[0]
        sh, sa = b.get("series") or ([], [])
        quand = JOURS[jour.weekday()] if jour else "ce soir"
        if sh and sa:  # deux séries face à face : l'une des deux va s'arrêter
            accroche = f"{sa[0]['dit']} et {sh[0]['dit']} ! {quand.capitalize()}, une des deux séries s'arrête."
            question_fin = "Alors, laquelle s'arrête ?"
        elif sh or sa:
            s = (sh or sa)[0]
            accroche = (f"Il y a une chose qui n'est pas arrivée à {s['equipe']} depuis {s['n']} matchs : {s['evt']}. "
                        f"{quand.capitalize()}, contre {(b['away'] if sh else b['home'])['nom']}, ça pourrait enfin arriver.")
            question_fin = "Tu crois que ça arrive ?"
        else:
            accroche = (f"{b['home']['nom']} contre {b['away']['nom']} : on a sorti les chiffres, "
                        f"et {'on a deux avis' if b.get('avis2') else 'on a un avis'} pour toi à la fin !")
    if mys:
        vp = mys["vp"].replace("elle ", "", 1)
        ou_ = f"les {2 * len(blocs)} équipes {j}" if JOURS[jour.weekday() if jour else 0] not in accroche.lower() else f"ces {2 * len(blocs)} équipes"
        accroche = (f"{accroche} Et parmi {ou_}, une seule {vp}. "
                    f"⟨vif⟩À toi de la trouver avant la fin !")
    # « ⟨vif⟩ » au milieu ne sert à rien : la voix ne lit qu'un repère en tête ; on l'enlève
    accroche = accroche.replace("⟨vif⟩", "")
    out_blocs, num, reac = [], 0, 0
    for i, b in enumerate(blocs):
        H, A = b["home"]["nom"], b["away"]["nom"]
        if fmt == "match":
            intro = f"⟨lent⟩Coup d'envoi à {_h(b['heure'])}, en {b['ligue']} : {H} reçoit {A}."
        elif b.get("mystere") and mys:
            intro = f"⟨lent⟩Dernier match, et c'est celui qu'on attendait : {mys['adversaire']['nom']} affronte l'équipe mystère."
        else:
            intro = _ouverture(i, len(blocs), b, blocs[i - 1] if i else None)
            if b.get("piege"):
                intro = intro.rstrip(".") + ". Et attention, c'est le match piège."
        derniers = [d["voix"] for d in b.get("derniers", [])]
        st = b["avis"]["stats"][: b["nb_stats"]]
        if b.get("avis2"):
            st += [s for s in b["avis2"]["stats"][:1] if s["voix"] not in [x["voix"] for x in st]]
        stats = []
        for k, s in enumerate(st):
            v = s["voix"]
            if k == 1 and s.get("equipe") and s["equipe"] != st[0].get("equipe"):
                v = CONTRE[i % len(CONTRE)] + (v if v.startswith((H, A)) else v[0].lower() + v[1:])
            elif k >= 2:
                v = "Et surtout, " + (v if v.startswith((H, A)) else v[0].lower() + v[1:])
            stats.append(v)
        revele = []
        if b.get("mystere") and mys:  # le nom reste caché dans les chiffres, puis relance courte et révélation ralentie
            nm = mys["equipe"]["nom"]
            derniers = [x.replace(nm, "L'équipe mystère", 1) for x in derniers]
            stats = [x.replace(nm, "l'équipe mystère" if not x.startswith(nm) else "L'équipe mystère", 1) for x in stats]
            relance = {"invaincu": "⟨vif⟩Pas une seule défaite." if mys["valeur"] == 0 else "⟨vif⟩Presque parfait.",
                       "marque": "⟨vif⟩À chaque match." if mys["valeur"] == 0 else "⟨vif⟩Ou presque.",
                       "jamais_mene": "⟨vif⟩Pas une seule fois." if mys["valeur"] == 0 else "⟨vif⟩Presque jamais.",
                       "but_2mt": "⟨vif⟩À chaque fois." if mys["valeur"] == 0 else "⟨vif⟩Ou presque."}.get(mys["cle"], "⟨vif⟩Rien que ça.")
            deja_dit = any(s.get("cle") == mys["cle"] and s.get("equipe") == nm for s in st)
            revele = ([] if deja_dit else [f"Rappel : {mys['indice'][0].lower()}{mys['indice'][1:]}."]) + [relance,
                      f"⟨lent⟩Cette équipe, c'est {nm} ! Tu l'avais trouvée ?"]
        a = b["avis"]
        if a["type"] == "aucun":
            a1 = "⟨posé⟩Donc sur ce match, pas d'avis : on préfère se méfier."
        elif fmt == "match":
            a1 = f"⟨posé⟩Premier avis : {a['voix'].split(':', 1)[1].strip()}"
        else:
            a1 = f"⟨posé⟩Donc {NUM[min(num, len(NUM) - 1)]} avis : {a['voix'].split(':', 1)[1].strip()}"
            num += 1
            if reac < 2 and i < len(blocs) - 1:
                if a["type"] in ("gagne_away", "nonperd_away"):
                    a1 += f" Peu de monde voit {A} s'en sortir. Nous, si."
                    reac += 1
                elif a["type"] in ("moins3", "max2", "muette"):
                    a1 += " " + REACTIONS[(i + reac) % len(REACTIONS)]
                    reac += 1
        a2 = ""
        if b.get("avis2"):
            a2 = f"⟨posé⟩Et deuxième avis : {b['avis2']['voix'].split(':', 1)[1].strip()}"
        out_blocs.append({"intro": intro, "derniers": derniers, "stats": stats, "revele": revele, "avis": a1, "avis2": a2})
    if fmt == "match":
        fin = (f"{question_fin} " if question_fin else "Tu es d'accord avec nos avis ? ") + \
              "Dis-le en commentaire. Tous nos chiffres sont sur notre site, le lien est dans la bio."
    else:
        fin = "Tous ces avis sortent de nos chiffres, le lien est dans la bio. Et toi, tu suis lequel ? Dis-le en commentaire."
    return {"pastille": pastille, "ecran": ecran, "accroche": accroche, "blocs": out_blocs, "fin": fin}


def legende(fmt: str, ligue: str, blocs: list[dict], jour: dt.date | None) -> str:
    _, _, phrase_titre = titre(fmt, ligue, len(blocs), jour)
    if fmt == "match" and blocs:
        phrase_titre += f" {blocs[0]['home']['nom']} – {blocs[0]['away']['nom']} !"
    lignes = [phrase_titre, ""]
    for b in blocs:
        a = b["avis"]
        lignes.append(f"• {b['home']['nom']} – {b['away']['nom']} ({b['heure']}) : {a['texte']}"
                      + (f" ; {b['avis2']['texte']}" if b.get("avis2") else ""))
    tags = {"Premier League": "#premierleague", "Liga": "#laliga", "Serie A": "#seriea", "Bundesliga": "#bundesliga",
            "Ligue 1": "#ligue1", "Ligue des champions": "#liguedeschampions"}
    lignes += ["", "Analyse basée sur les 10 derniers matchs de chaque équipe. Contenu créé avec l'IA.",
               f"#foot #football {tags.get(ligue, '')} #analysefoot".replace("  ", " ")]
    return "\n".join(lignes)


def preparer(fmt: str, ms: list[dict], max_matchs: int, graine: str) -> tuple[list[dict], dict | None, dict]:
    """Charge la forme des équipes, choisit les matchs, les avis, l'équipe mystère."""
    formes: dict[int, list[dict]] = {}

    def F(eq):
        if eq["id"] not in formes:
            try:
                formes[eq["id"]] = forme(eq["id"])
            except Exception as e:  # une équipe illisible ne bloque pas la vidéo
                print(f"  forme illisible pour {eq['nom']} ({e})", flush=True)
                formes[eq["id"]] = []
        return formes[eq["id"]]

    ordre_gros = lambda m: (-(est_gros(m["home"]) + est_gros(m["away"])), PRIORITE.index(m["code"]) if m["code"] in PRIORITE else 99)  # noqa: E731
    if fmt in ("gros", "pieges"):
        ms = sorted(ms, key=ordre_gros)
        ms = [m for m in ms if est_gros(m["home"]) or est_gros(m["away"])][: max_matchs * (2 if fmt == "pieges" else 1)]
    elif fmt == "chocs":  # les affiches entre deux gros, sinon celles qui ont au moins un gros
        ms = sorted([m for m in ms if est_gros(m["home"]) or est_gros(m["away"])], key=ordre_gros)
        deux = [m for m in ms if est_gros(m["home"]) and est_gros(m["away"])]
        ms = (deux + [m for m in ms if m not in deux])[:max_matchs]
    elif fmt == "match":  # la plus grosse affiche du jour
        ms = sorted(ms, key=ordre_gros)[:1]
    else:
        ms = ms[:max_matchs]
    blocs, deja = [], {}
    for m in ms:
        fh, fa = F(m["home"]), F(m["away"])
        b = dict(m)
        b["piege"] = piege(m, fh, fa)
        b["avis"] = avis(m, fh, fa, deja)
        b["cartes"] = _cartes(m, fh, fa)
        b["nb_stats"] = 3 if fmt == "match" else 2 if fmt in ("gros", "pieges", "chocs") else 1
        if fmt == "match":
            b["series"] = (series(m["home"], fh, True), series(m["away"], fa, False))
        if fmt == "match":  # deux avis sur le même match
            a2 = avis(m, fh, fa, deja, exclure=(b["avis"]["type"].split("_")[0] if b["avis"]["verif"] else None))
            b["avis2"] = a2 if a2["verif"] else None
        dh, da = dernier_match(m["home"], fh), dernier_match(m["away"], fa)
        if fmt == "match":
            b["derniers"] = [d for d in (dh, da) if d]
        elif fmt in ("gros", "pieges", "chocs"):
            b["derniers"] = [d for d in sorted([x for x in (dh, da) if x], key=lambda d: -d["force"])[:1]]
        else:
            b["derniers"] = [d for d in sorted([x for x in (dh, da) if x and x["force"] >= 2], key=lambda d: -d["force"])[:1]]
        blocs.append(b)
    if fmt == "pieges":
        blocs = [b for b in blocs if b["piege"]][:max_matchs]
    elif fmt not in ("gros", "chocs", "match"):
        vus = 0
        for b in blocs:
            if b["piege"]:
                vus += 1
                if vus > 2:
                    b["piege"] = None
    if fmt in ("journee", "soiree"):  # au plus 3 « dernier match » par vidéo, les plus frappants
        tous = sorted([(d["force"], i) for i, b in enumerate(blocs) for d in b["derniers"]], reverse=True)
        garder = {i for _, i in tous[:3]}
        for i, b in enumerate(blocs):
            if i not in garder:
                b["derniers"] = []
    mys = mystere(blocs, formes, graine) if fmt != "match" else None
    if mys:  # comme la vidéo modèle : le match de l'équipe mystère passe en dernier, son nom est révélé à la fin
        blocs.append(blocs.pop(mys["index"]))
        mys["index"] = len(blocs) - 1
        b = blocs[-1]
        b["mystere"] = True
        b["derniers"] = []  # son dernier match donnerait son nom avant la révélation
        eq, opp = b[mys["cote"]], b["away" if mys["cote"] == "home" else "home"]
        f, fo = formes.get(eq["id"], []), formes.get(opp["id"], [])
        texte = {"invaincu": f"{eq['nom']} ne perd pas", "victoire": f"{eq['nom']} gagne", "marque": f"{eq['nom']} marque au moins un but"}[mys["cle"]]
        verif = {"invaincu": "nonperd", "victoire": "gagne", "marque": "marque"}[mys["cle"]] + "_" + mys["cote"]
        st = [_stat(opp, fo, "victoire" if mys["cle"] != "marque" else "encaisse"), _stat(eq, f, mys["cle"])]
        b["avis"] = {"type": verif, "texte": texte, "stats": st, "verif": verif,
                     "preuve": f"{st[1]['k']}/{st[1]['n']} · {st[1]['titre']}", "voix": f"Notre avis : {texte}."}
        b["piege"] = None
    random.seed(graine)
    return blocs, mys, formes


# ------------------------------------------------------------------ bilan des avis (lendemain)
def verifier(verif: str, ft: dict, ht: dict) -> bool | None:
    """Vrai si l'avis s'est réalisé ; None si on ne peut pas trancher (score manquant)."""
    h, a = ft.get("home"), ft.get("away")
    if h is None or a is None:
        return None
    hh, ha = ht.get("home"), ht.get("away")
    cote = verif.rsplit("_", 1)[-1] if verif.endswith(("_home", "_away")) else ""
    mien, autre = ((h, a) if cote == "home" else (a, h)) if cote else (h, a)
    base = verif[: -len(cote) - 1] if cote else verif
    if base in ("mene", "but2", "mtg") and (hh is None or ha is None):
        return None
    mien_mt = (hh if cote == "home" else ha) if hh is not None else None
    autre_mt = (ha if cote == "home" else hh) if hh is not None else None
    return {
        "les_deux_marquent": h > 0 and a > 0,
        "nonperd": mien >= autre,
        "gagne": mien > autre,
        "marque": mien > 0,
        "mene": mien_mt is not None and mien_mt > autre_mt,
        "but2": mien_mt is not None and mien - mien_mt > 0,
        "max2": mien <= 2,
        "plus3": h + a >= 3,
        "moins3": h + a < 3,
        "plus2": h + a >= 2,
        "marque2": mien >= 2,
        "muette": h == 0 or a == 0,
        "mtg": mien_mt is not None and (mien_mt > autre_mt or (mien - mien_mt) > (autre - autre_mt)),
        "moins5": h + a <= 4,
    }.get(base)
