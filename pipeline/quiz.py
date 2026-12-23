"""Compte quiz (2e compte, sans lien avec Le Flair Foot) : défis foot fabriqués à partir de Wikidata.

Cinq types de défis, qui tournent :
  carriere     « Devine le joueur grâce à sa carrière »  (clubs successifs, années)
  deux_clubs   « Cite un joueur passé par ces 2 clubs »  (« 99 % vont échouer »)
  qui_suis_je  « Qui suis-je ? 3 indices »               (pays, poste, naissance, clubs)
  trois_clubs  « Quel joueur est passé par ces 3 clubs ? » (plus dur, seuls les experts)
  histoire     « Quiz histoire du foot : 3 questions »   (Coupe du monde, Euro, Ligue des champions,
               Ballon d'Or ; 4 choix, compte à rebours à chaque question, « Combien sur 3 ? »)

Aucune réponse n'est écrite par une IA : tout vient des déclarations Wikidata contrôlées
(pipeline/quiz_data.py). Si les données ne passent pas les contrôles, le défi n'est pas fait.

Nom, @ et couleurs du compte : quiz/marque.json (un seul endroit).
Historique (pas deux fois le même joueur ou la même paire de clubs avant QUIZ_REPOS_JOURS jours) :
etat/quiz/historique.json, enregistré dans le dépôt par le workflow.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import random
import re
import unicodedata
from pathlib import Path

from . import config, quiz_data as qd

QUIZ_DIR = config.ROOT / "quiz"
# Compte qui publie le quiz : « quiz » (2e compte, quiz/marque.json) ou « leflairfoot » (quiz/marque_leflairfoot.json).
# Chaque compte a sa marque et son propre historique (pas de répétition d'un jour à l'autre sur le même compte).
COMPTE = re.sub(r"[^a-z0-9_]", "", (os.environ.get("QUIZ_COMPTE") or "quiz").strip().lower()) or "quiz"
MARQUE = QUIZ_DIR / ("marque.json" if COMPTE == "quiz" else f"marque_{COMPTE}.json")
ETAT = config.ROOT / "etat" / ("quiz" if COMPTE == "quiz" else f"quiz_{COMPTE}")
HISTORIQUE = ETAT / "historique.json"
TYPES = ("carriere", "deux_clubs", "qui_suis_je", "trois_clubs", "histoire")
FPS = 30


def _env(name: str, default: str) -> str:
    return (os.environ.get(name) or default).strip()


def marque() -> dict:
    m = json.loads(MARQUE.read_text())
    handle = _env("QUIZ_HANDLE", m.get("handle") or "")
    if handle and not handle.startswith("@"):
        handle = "@" + handle
    m["handle"] = handle
    return m


# --- Réglages (variables GitHub, toutes facultatives) ---
VOIX = _env("QUIZ_VOIX", "oui").lower()          # oui (voix off complète, voir quiz_voix.py) | non
SITELINKS_MIN = int(_env("QUIZ_SITELINKS_MIN", "40"))  # notoriété minimale (pages Wikipédia du joueur)
NE_APRES = int(_env("QUIZ_NE_APRES", "1965"))       # joueurs nés à partir de cette année
REF_MIN = float(_env("QUIZ_REF_MIN", "0.5"))         # part minimale des passages en club avec une source
REPOS_JOURS = int(_env("QUIZ_REPOS_JOURS", "120"))   # pas deux fois le même joueur / la même paire avant N jours
PHOTOS_ON = _env("QUIZ_PHOTOS", "oui").lower() in ("oui", "yes", "true", "1")  # photo libre du joueur à la réponse
TYPES_ACTIFS = [t.strip() for t in _env("QUIZ_TYPES", ",".join(TYPES)).split(",") if t.strip() in TYPES] or list(TYPES)

# Noms courts affichés pour les clubs connus (identifiant Wikidata -> nom). Les autres : nom Wikidata nettoyé.
CLUBS = {
    "Q8682": "Real Madrid", "Q7156": "FC Barcelone", "Q1543": "AC Milan", "Q9616": "Chelsea",
    "Q18656": "Manchester United", "Q1422": "Juventus", "Q15789": "Bayern Munich", "Q483020": "PSG",
    "Q8701": "Atlético de Madrid", "Q631": "Inter Milan", "Q9617": "Arsenal", "Q1130849": "Liverpool",
    "Q50602": "Manchester City", "Q132885": "Marseille", "Q180305": "Monaco", "Q5794": "Everton",
    "Q2739": "AS Rome", "Q18741": "Tottenham", "Q2052": "Fiorentina", "Q2641": "Naples",
    "Q41420": "Dortmund", "Q10329": "Séville", "Q2693": "Parme", "Q32494": "Schalke 04",
    "Q104761": "Leverkusen", "Q6601875": "Fenerbahçe", "Q495299": "Galatasaray", "Q704": "Lyon",
    "Q128446": "FC Porto", "Q131499": "Benfica", "Q81888": "Ajax", "Q11938": "PSV Eindhoven",
    "Q10333": "Valence", "Q75729": "Sporting Portugal", "Q12297": "Villarreal", "Q19516": "Lille",
    "Q172476": "Bordeaux", "Q2609": "Lazio", "Q204357": "LA Galaxy", "Q73965": "Al-Hilal",
    "Q482764": "Al-Nassr", "Q10308": "Saragosse", "Q51976": "Werder Brême", "Q101859": "Wolfsburg",
    "Q18747": "West Ham", "Q18711": "Aston Villa", "Q17479": "Flamengo", "Q80955": "Santos",
    "Q170703": "Boca Juniors", "Q35933": "Corinthians", "Q221695": "Grêmio", "Q80987": "Fluminense",
    "Q167615": "CF Montréal", "Q10315": "Real Sociedad", "Q8780": "Espanyol", "Q8835": "Majorque",
    "Q1457": "Sampdoria", "Q2074": "Genoa", "Q1893": "Bologne", "Q185163": "Nice", "Q182876": "Auxerre",
    "Q459148": "Guingamp", "Q725367": "Shanghai Shenhua", "Q1128631": "Leeds United", "Q221525": "Metz",
}
# Clubs utilisés pour le défi « 2 clubs » (gros clubs que tout le monde connaît).
GROS_CLUBS = ["Q8682", "Q7156", "Q1543", "Q9616", "Q18656", "Q1422", "Q15789", "Q483020", "Q8701", "Q631",
              "Q9617", "Q1130849", "Q50602", "Q132885", "Q180305", "Q2739", "Q18741", "Q2641", "Q41420",
              "Q704", "Q128446", "Q131499", "Q81888"]
# Mot qui doit apparaître dans le nom Wikidata pour accepter le nom court (contrôle de l'identifiant).
_CLE_NOM = {"Q8682": "real madrid", "Q7156": "barcelon", "Q1543": "milan", "Q9616": "chelsea",
            "Q18656": "manchester united", "Q1422": "juventus", "Q15789": "bayern", "Q483020": "paris",
            "Q8701": "atl", "Q631": "internazionale", "Q9617": "arsenal", "Q1130849": "liverpool",
            "Q50602": "manchester city", "Q132885": "marseille", "Q180305": "monaco", "Q2739": "rom",
            "Q18741": "tottenham", "Q2641": "napoli", "Q41420": "dortmund", "Q704": "lyon", "Q128446": "porto",
            "Q131499": "benfica", "Q81888": "ajax"}

_SUFFIXES = re.compile(r"(\s+(FC|CF|AFC|SC|FK|SK|F\.C\.|Football Club|Fútbol Club|Futebol Clube|Calcio))+$")


def club_name(qid: str, label: str) -> str:
    """Nom affiché. Le nom court n'est utilisé que si le nom Wikidata confirme le club."""
    short = CLUBS.get(qid)
    key = _CLE_NOM.get(qid)
    if short and (not key or key in _plain(label)):
        return short
    name = _SUFFIXES.sub("", label or "").strip()
    return name or label


def _plain(s: str) -> str:
    s = unicodedata.normalize("NFKD", (s or "").lower())
    return "".join(c for c in s if not unicodedata.combining(c))


# ------------------------------------------------------------------ historique
def load_history() -> dict:
    if HISTORIQUE.exists():
        try:
            return json.loads(HISTORIQUE.read_text())
        except ValueError:
            pass
    return {"defis": []}


def save_history(h: dict) -> None:
    ETAT.mkdir(parents=True, exist_ok=True)
    HISTORIQUE.write_text(json.dumps(h, ensure_ascii=False, indent=1))


def recent_keys(h: dict, today: dt.date, days: int = REPOS_JOURS) -> set[str]:
    limit = today - dt.timedelta(days=days)
    out = set()
    for d in h.get("defis", []):
        try:
            if dt.date.fromisoformat(d["date"]) >= limit:
                out.update(d.get("cles", []))
        except (KeyError, ValueError):
            continue
    return out


def next_type(h: dict) -> list[str]:
    """Types dans l'ordre d'essai : le moins récemment utilisé d'abord."""
    last = {t: "" for t in TYPES_ACTIFS}
    for d in h.get("defis", []):
        if d.get("type") in last:
            last[d["type"]] = max(last[d["type"]], d.get("quand", d.get("date", "")))
    return sorted(TYPES_ACTIFS, key=lambda t: (last[t], TYPES_ACTIFS.index(t)))


def record(h: dict, defi: dict, today: dt.date, now: dt.datetime) -> dict:
    h.setdefault("defis", []).append({"id": defi["id"], "date": today.isoformat(), "quand": now.isoformat(timespec="seconds"),
                                      "type": defi["type"], "cles": defi["cles"], "reponse": defi["reponse_courte"],
                                      "accroche": defi.get("voix_accroche", ""),
                                      "video": "faite"})
    cut = today - dt.timedelta(days=max(REPOS_JOURS, 30) + 30)
    h["defis"] = [d for d in h["defis"] if d.get("date", "9999") >= cut.isoformat()]
    return h


# ------------------------------------------------------------------ joueurs vérifiés
class Players:
    """Joueurs connus dont la carrière passe tous les contrôles (quiz_data.career)."""

    def __init__(self, src: qd.Source, year: int, rng: random.Random, exclude: set[str]):
        self.src, self.year, self.rng, self.exclude = src, year, rng, exclude
        self.refused: dict[str, str] = {}

    def candidates(self, need: int = 1, batch: int = 40, max_batches: int = 4) -> list[dict]:
        pool = [p for p in self.src.pool(SITELINKS_MIN, NE_APRES) if p["id"] not in self.exclude]
        seen = set()
        pool = [p for p in pool if not (p["id"] in seen or seen.add(p["id"]))]
        # tirage pondéré par la notoriété : les stars sortent plus souvent, sans toujours les mêmes
        self.rng.shuffle(pool)
        pool.sort(key=lambda p: -p["sitelinks"] * self.rng.uniform(0.4, 1.0))
        out = []
        for i in range(max_batches):
            ids = [p["id"] for p in pool[i * batch:(i + 1) * batch]]
            if not ids:
                break
            careers, infos = self.src.careers(ids), self.src.infos(ids)
            for pid in ids:
                pl = self.check(pid, careers.get(pid, []), infos.get(pid))
                if pl:
                    out.append(pl)
            if len(out) >= need:
                break
        return out

    def check(self, pid: str, spells: list[dict], info: dict | None) -> dict | None:
        if not info or not info.get("name"):
            self.refused[pid] = "nom absent"
            return None
        clubs, why = qd.career(spells, info.get("birth"), self.year, REF_MIN)
        if not clubs:
            self.refused[pid] = why
            return None
        pays = qd.country(info, spells)
        if not pays:
            self.refused[pid] = "pays sportif inconnu ou multiple"
            return None
        for c in clubs:
            c["name"] = club_name(c["club"], c["label"])
        return {"id": pid, "name": info["name"], "birth": info["birth"], "pays": pays,
                "poste": qd.position(info), "clubs": clubs, "sitelinks": info.get("sitelinks", 0)}


# ------------------------------------------------------------------ défis
def _years(c: dict) -> str:
    return str(c["start"]) if c["start"] == c["end"] else f"{c['start']}-{c['end']}"


def _id(kind: str, keys: list[str], today: dt.date) -> str:
    return f"quiz-{kind}-" + hashlib.sha1(f"{kind}|{'|'.join(keys)}|{today}".encode()).hexdigest()[:10]


# Accroches (texte en grand, texte dessous, phrase dite par la voix). Rien d'inventé : aucun faux pourcentage,
# aucune promesse sur le joueur (« légende », « un seul joueur »...) que les données ne garantissent pas.
# Le robot évite les accroches des 8 derniers quiz du compte (voir pick_hook).
HOOKS = {
    "carriere": [
        ("SEUL UN VRAI VÉTÉRAN", "RECONNAÎTRA CETTE CARRIÈRE", "Seul un vrai vétéran du foot reconnaîtra cette carrière."),
        ("INTERDIT AUX NOUVEAUX FANS", "QUI A FAIT CETTE CARRIÈRE ?", "Interdit aux nouveaux fans. Qui a fait cette carrière ?"),
        ("LES ANCIENS LE CONNAISSENT", "ET TOI, TU LE TROUVES ?", "Les anciens le connaissent par cœur. Et toi ?"),
        ("TU L'AS VU JOUER ?", "PROUVE-LE : TROUVE-LE AVANT LA FIN", "Tu l'as vu jouer ? Prouve-le, trouve-le avant la fin."),
        ("NE SCROLLE PAS", "SI TU TROUVES, TU ES UN VRAI", "Ne scrolle pas. Si tu trouves ce joueur, tu es un vrai."),
    ],
    "qui_suis_je": [
        ("SEUL UN VRAI VÉTÉRAN", "ME RECONNAÎTRA EN 3 INDICES", "Seul un vrai vétéran du foot me reconnaîtra en trois indices."),
        ("TROUVÉ AU 1ER INDICE ?", "ALORS TU ES UN VRAI", "Si tu me trouves au premier indice, tu es un vrai."),
        ("INTERDIT AUX NOUVEAUX FANS", "QUI SUIS-JE ? 3 INDICES", "Interdit aux nouveaux fans. Qui suis-je ?"),
        ("LES ANCIENS SAVENT", "QUI SUIS-JE ?", "Les anciens savent déjà. Qui suis-je ?"),
    ],
    "deux_clubs": [
        ("SEUL UN VRAI VÉTÉRAN", "EN CITERA UN EN 10 SECONDES", "Seul un vrai vétéran du foot en citera un en dix secondes."),
        ("LES VRAIS ONT LA RÉPONSE", "UN JOUEUR PASSÉ PAR CES 2 CLUBS ?", "Les vrais ont la réponse. Un joueur passé par ces deux clubs ?"),
        ("TU AS 10 SECONDES", "CITE UN JOUEUR DES DEUX CLUBS", "Tu as dix secondes. Cite un joueur passé par ces deux clubs."),
        ("INTERDIT AUX NOUVEAUX FANS", "UN JOUEUR, CES 2 CLUBS : QUI ?", "Interdit aux nouveaux fans. Qui a joué dans ces deux clubs ?"),
    ],
    "trois_clubs": [
        ("SEUL UN VRAI VÉTÉRAN", "RECONNAÎTRA CE JOUEUR", "Seul un vrai vétéran du foot reconnaîtra ce joueur."),
        ("INTERDIT AUX NOUVEAUX FANS", "3 CLUBS. QUI EST-CE ?", "Interdit aux nouveaux fans. Trois clubs, un joueur. Qui est-ce ?"),
        ("LES ANCIENS LE CONNAISSENT", "3 CLUBS, UN JOUEUR : ET TOI ?", "Les anciens le connaissent. Trois clubs, un joueur. Et toi ?"),
        ("NE SCROLLE PAS", "SI TU TROUVES, TU ES UN VRAI", "Ne scrolle pas. Trois clubs, un joueur. Si tu trouves, tu es un vrai."),
    ],
    "histoire": [
        ("SEUL UN VRAI VÉTÉRAN", "AURA 3 SUR 3", "Seul un vrai vétéran du foot aura trois sur trois."),
        ("3 SUR 3 ?", "ALORS TU ES UN VRAI DE VRAI", "Trois sur trois ? Alors tu es un vrai de vrai."),
        ("TU CONNAIS TON HISTOIRE ?", "3 QUESTIONS, 5 SECONDES CHACUNE", "Tu connais l'histoire du foot ? Trois questions, cinq secondes chacune."),
        ("INTERDIT AUX NOUVEAUX FANS", "QUIZ HISTOIRE DU FOOT", "Interdit aux nouveaux fans. Quiz histoire du foot, trois questions."),
    ],
}

# Titre gardé en haut de l'écran une fois l'accroche passée.
TITRES = {"carriere": "QUI A FAIT CETTE CARRIÈRE ?", "qui_suis_je": "QUI SUIS-JE ?",
          "deux_clubs": "CITE UN JOUEUR PASSÉ PAR CES 2 CLUBS", "trois_clubs": "UN JOUEUR, 3 CLUBS. QUI EST-CE ?",
          "histoire": "QUIZ HISTOIRE DU FOOT"}

_HIST: dict = {}  # historique du compte, posé par build() pour pick_hook


def pick_hook(kind: str, rng: random.Random) -> tuple[str, str, str]:
    """Accroche au hasard, en évitant celles des 8 derniers quiz du compte."""
    recent = {d.get("accroche") for d in _HIST.get("defis", [])[-8:]}
    bank = HOOKS[kind]
    fresh = [h for h in bank if h[2] not in recent]
    return rng.choice(fresh or bank)


def make_carriere(pl: dict, today: dt.date, rng: random.Random) -> dict | None:
    if not 3 <= len(pl["clubs"]) <= 9:
        return None
    big, sub, voice = pick_hook("carriere", rng)
    steps = [{"annees": _years(c), "club": c["name"], "src": c["club"]} for c in pl["clubs"]]
    details = " • ".join(x for x in (pl["pays"], pl["poste"]) if x)
    return {"type": "carriere", "id": _id("carriere", [pl["id"]], today), "cles": [pl["id"]],
            "hook": {"big": big, "sub": sub}, "voix_accroche": voice,
            "steps": steps, "reponse": {"nom": pl["name"].upper(), "details": details},
            "voix_reponse": f"C'était {pl['name']} !", "reponse_courte": pl["name"],
            "photo_id": pl["id"], "photo_nom": pl["name"],
            "sources": [f"wikidata:{pl['id']}"] + [f"wikidata:{c['club']}" for c in pl["clubs"]],
            "question": "Devine le joueur grâce à sa carrière"}


def make_qui_suis_je(pl: dict, today: dt.date, rng: random.Random) -> dict | None:
    clubs = pl["clubs"]
    distinct = list(dict.fromkeys(c["club"] for c in clubs))
    if len(distinct) < 2 or not pl["poste"]:
        return None
    longest = sorted(clubs, key=lambda c: c["end"] - c["start"], reverse=True)
    two = []
    for c in longest:
        if c["name"] not in two:
            two.append(c["name"])
        if len(two) == 2:
            break
    big, sub, voice = pick_hook("qui_suis_je", rng)
    indices = [
        {"titre": "INDICE 1", "lignes": [f"Sélection : {pl['pays']}", f"Poste : {pl['poste']}"]},
        {"titre": "INDICE 2", "lignes": [f"Né en {pl['birth']}", f"{len(distinct)} clubs différents en carrière"]},
        {"titre": "INDICE 3", "lignes": [f"Passé par {two[0]}", f"et par {two[1]}"]},
    ]
    return {"type": "qui_suis_je", "id": _id("qui_suis_je", [pl["id"]], today), "cles": [pl["id"]],
            "hook": {"big": big, "sub": sub}, "voix_accroche": voice, "indices": indices,
            "reponse": {"nom": pl["name"].upper(), "details": f"{pl['pays']} • {pl['poste']} • né en {pl['birth']}"},
            "voix_reponse": f"C'était {pl['name']} !", "reponse_courte": pl["name"],
            "photo_id": pl["id"], "photo_nom": pl["name"],
            "sources": [f"wikidata:{pl['id']}"], "question": "Qui suis-je ? 3 indices"}


def pair_answers(rows: list[dict], year: int) -> list[dict]:
    """Réponses sûres pour 2 ou 3 clubs : chaque passage daté et sourcé, arrivées entre 1990 et l'an dernier."""
    best: dict[str, dict] = {}
    for r in rows:
        spells = r.get("spells") or [r["a"], r["b"]]
        if not r["name"] or re.fullmatch(r"Q\d+", r["name"]):
            continue
        if not all(s and e is not None or (s and e is None) for s, e, _ in spells):
            continue
        if not all(ref and s for s, _, ref in spells):
            continue
        starts = [s for s, _, _ in spells]
        if min(starts) < 1990 or max(starts) > year - 1:
            continue
        if any(e is not None and (e < s or e - s > 25) for s, e, _ in spells):
            continue
        cur = best.get(r["id"])
        if cur is None or starts < [x[0] for x in (cur.get("spells") or [cur["a"], cur["b"]])]:
            best[r["id"]] = r
    return sorted(best.values(), key=lambda r: -r["sitelinks"])


def make_deux_clubs(src: qd.Source, year: int, today: dt.date, rng: random.Random, exclude: set[str],
                    pairs: list[tuple[str, str]] | None = None, tries: int = 8) -> tuple[dict | None, list[str]]:
    notes = []
    if pairs is None:
        pairs = [(a, b) for i, a in enumerate(GROS_CLUBS) for b in GROS_CLUBS[i + 1:]]
        rng.shuffle(pairs)
    for a, b in pairs[:tries]:
        key = f"paire:{a}-{b}"
        if key in exclude:
            continue
        try:
            ans = pair_answers(src.pair(a, b, SITELINKS_MIN), year)
        except qd.SourceError as e:
            notes.append(f"paire {a}-{b} : {e}")
            continue
        ans = [r for r in ans if r["id"] not in exclude]
        if len(ans) < 3:
            notes.append(f"paire {CLUBS.get(a, a)}–{CLUBS.get(b, b)} : {len(ans)} réponse(s) sûre(s), il en faut 3")
            continue
        top = ans[:3]
        na, nb = CLUBS[a], CLUBS[b]
        big, sub, voice = pick_hook("deux_clubs", rng)
        reps = [{"nom": r["name"].upper(),
                 "detail": f"{na} ({r['a'][0]}) • {nb} ({r['b'][0]})"} for r in top]
        names = [r["name"] for r in top]
        return ({"type": "deux_clubs", "id": _id("deux_clubs", [a, b], today),
                 "cles": [key], "hook": {"big": big, "sub": sub}, "voix_accroche": voice,
                 "clubs": [na, nb], "reponses": reps, "nb_autres": len(ans) - 3,
                 "voix_reponse": f"Par exemple : {names[0]}, {names[1]} ou {names[2]} !",
                 "reponse_courte": ", ".join(names),
                 "sources": [f"wikidata:{a}", f"wikidata:{b}"] + [f"wikidata:{r['id']}" for r in top],
                 "question": f"Cite un joueur passé par {na} et {nb}"}, notes)
    return None, notes


def make_trois_clubs(src: qd.Source, year: int, today: dt.date, rng: random.Random, exclude: set[str],
                     cands: list[dict], clubs: list[str] | None = None) -> tuple[dict | None, list[str]]:
    """Un joueur vérifié passé par au moins 3 gros clubs -> on montre 3 de ces clubs, Wikidata donne
    toutes les bonnes réponses (ce joueur et d'éventuels autres)."""
    notes = []
    tries = [clubs] if clubs else []
    for pl in cands:
        big = list(dict.fromkeys(c["club"] for c in pl["clubs"] if c["club"] in GROS_CLUBS))
        if len(big) >= 3:
            rng.shuffle(big)
            tries.append(sorted(big[:3], key=lambda q: GROS_CLUBS.index(q)))
    for trio in tries[:6]:
        key = "trio:" + "-".join(trio)
        if key in exclude:
            continue
        try:
            ans = pair_answers(src.clubs(trio, SITELINKS_MIN), year)
        except qd.SourceError as e:
            notes.append(f"3 clubs {trio} : {e}")
            continue
        ans = [r for r in ans if r["id"] not in exclude]
        if not ans:
            notes.append(f"3 clubs {trio} : aucune réponse sûre")
            continue
        top = ans[:3]
        names_c = [CLUBS[c] for c in trio]
        big, sub, voice = pick_hook("trois_clubs", rng)
        reps = [{"nom": r["name"].upper(), "id": r["id"],
                 "detail": " • ".join(f"{n} ({sp[0]})" for n, sp in zip(names_c, r["spells"]))} for r in top]
        names = [r["name"] for r in top]
        rev = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " ou " + names[-1]
        return ({"type": "trois_clubs", "id": _id("trois_clubs", trio, today), "cles": [key] + [r["id"] for r in top],
                 "hook": {"big": big, "sub": sub}, "voix_accroche": voice, "clubs": names_c, "reponses": reps,
                 "nb_autres": len(ans) - len(top), "voix_reponse": f"C'était {rev} !", "reponse_courte": ", ".join(names),
                 "photo_id": top[0]["id"], "photo_nom": top[0]["name"],
                 "sources": [f"wikidata:{c}" for c in trio] + [f"wikidata:{r['id']}" for r in top],
                 "question": "Quel joueur est passé par " + ", ".join(names_c[:-1]) + " et " + names_c[-1]}, notes)
    return None, notes or ["3 clubs : aucun trio de gros clubs trouvé"]


# ------------------------------------------------------------------ histoire du foot
COMPETITIONS = {"Q19317": "Coupe du monde", "Q260858": "Euro", "Q18756": "Ligue des champions"}
BALLON_OR = "Q166177"


def _country(label: str) -> str | None:
    m = re.match(r"^équipe (?:de la |de l'|du |des |d'|de )(.+?) de football$", label or "")
    return (m.group(1)[:1].upper() + m.group(1)[1:]) if m else None


def _season(label: str, year: int) -> str:
    m = re.search(r"(\d{4})[-–](\d{4})\s*$", label or "")
    if m:
        return f"{m.group(1)}-{m.group(2)}"
    m = re.search(r"(\d{4})\s*$", label or "")
    return m.group(1) if m else str(year)


def facts(src: qd.Source, year: int) -> list[dict]:
    """Faits vérifiés : vainqueur unique par édition, édition terminée, et (source citée ou édition d'il y a
    3 ans ou plus). Une édition avec deux vainqueurs dans Wikidata est écartée (ex. erreur sur l'Euro 2004)."""
    by_ed: dict[str, list[dict]] = {}
    for e in src.editions(list(COMPETITIONS)):
        by_ed.setdefault(e["edition"], []).append(e)
    starts = src.comp_starts(list(COMPETITIONS) + [BALLON_OR])
    out = []
    for ed, rows in by_ed.items():
        wins = {r["winner"] for r in rows}
        r = rows[0]
        if len(wins) != 1 or not r["year"]:
            continue
        end_year = r["year"] + (1 if r["comp"] == "Q18756" else 0)
        if end_year > year - 1 or not (r["refs"] or end_year <= year - 3):
            continue
        if r["comp"] == "Q18756":
            name = club_name(r["winner"], r["winner_label"])
            kind = "club"
        else:
            name = _country(r["winner_label"])
            kind = "pays"
        if not name:
            continue
        out.append({"comp": r["comp"], "edition": ed, "saison": _season(r["label"], r["year"]), "year": r["year"],
                    "winner": r["winner"], "nom": name, "kind": kind,
                    "premier": starts.get(r["comp"]) == r["year"]})
    for c in list(COMPETITIONS):  # « premier » seulement si c'est bien la plus ancienne édition connue
        eds = sorted((f for f in out if f["comp"] == c), key=lambda f: f["year"])
        for f in eds[1:]:
            f["premier"] = False
    bdo: dict[int, list[dict]] = {}
    for b in src.ballon_or():
        bdo.setdefault(b["year"], []).append(b)
    for y, rows in bdo.items():
        if len({r["id"] for r in rows}) != 1 or y > year - 1 or not (rows[0]["refs"] or y <= year - 3):
            continue
        n = rows[0]["name"]
        if not n or re.fullmatch(r"Q\d+", n):
            continue
        out.append({"comp": BALLON_OR, "edition": f"{BALLON_OR}-{y}", "saison": str(y), "year": y, "winner": rows[0]["id"],
                    "nom": n, "kind": "joueur", "premier": starts.get(BALLON_OR) == y and y == min(bdo)})
    return out


def _question_text(f: dict) -> str:
    if f["comp"] == BALLON_OR:
        return f"Qui a gagné le Ballon d'Or {f['saison']} ?"
    nom = COMPETITIONS[f["comp"]]
    if f["comp"] == "Q18756":
        nom = "la Coupe des clubs champions" if f["year"] < 1992 else "la Ligue des champions"
        qui = "Quel club"
    else:
        nom = "la Coupe du monde" if f["comp"] == "Q19317" else "l'Euro"
        qui = "Quel pays"
    if f["premier"]:
        premier = {"Q19317": "la toute première Coupe du monde", "Q260858": "le tout premier Euro",
                   "Q18756": "la toute première Coupe des clubs champions"}[f["comp"]]
        return f"{qui} a gagné {premier} ({f['saison']}) ?"
    return f"{qui} a gagné {nom} {f['saison']} ?"


def make_histoire(src: qd.Source, year: int, today: dt.date, rng: random.Random, exclude: set[str],
                  n: int = 3) -> tuple[dict | None, list[str]]:
    all_f = [f for f in facts(src, year) if f["edition"] not in exclude]
    if len(all_f) < n:
        return None, [f"histoire : {len(all_f)} fait(s) vérifié(s), il en faut {n}"]
    rng.shuffle(all_f)
    firsts = [f for f in all_f if f["premier"]]
    chosen: list[dict] = firsts[:1]
    for f in all_f:  # varier les compétitions
        if len(chosen) >= n:
            break
        if f not in chosen and f["comp"] not in {c["comp"] for c in chosen}:
            chosen.append(f)
    for f in all_f:
        if len(chosen) >= n:
            break
        if f not in chosen:
            chosen.append(f)
    questions = []
    for f in chosen:
        others = list(dict.fromkeys(x["nom"] for x in facts_cache(all_f, f) if x["nom"] != f["nom"]))
        if len(others) < 3:
            return None, [f"histoire : pas assez de mauvaises réponses pour {f['comp']}"]
        opts = rng.sample(others, 3) + [f["nom"]]
        rng.shuffle(opts)
        questions.append({"q": _question_text(f), "options": opts, "bonne": opts.index(f["nom"]),
                          "reponse": f["nom"], "edition": f["edition"]})
    big, sub, voice = pick_hook("histoire", rng)
    return ({"type": "histoire", "id": _id("histoire", [f["edition"] for f in chosen], today),
             "cles": [f["edition"] for f in chosen], "hook": {"big": big, "sub": sub}, "voix_accroche": voice,
             "questions": questions, "voix_reponse": "Alors, combien sur trois ? Dis-le en commentaire !",
             "reponse_courte": " / ".join(q["reponse"] for q in questions),
             "sources": [f"wikidata:{f['edition']}" for f in chosen if not f["edition"].startswith(BALLON_OR)]
             + [f"wikidata:{f['winner']}" for f in chosen],
             "question": "Quiz histoire du foot : 3 questions"}, [])


def facts_cache(all_f: list[dict], f: dict) -> list[dict]:
    """Mauvaises réponses plausibles : d'autres vainqueurs de la même compétition."""
    return [x for x in all_f if x["comp"] == f["comp"]]


def build(kind: str, src: qd.Source, today: dt.date, rng: random.Random, hist: dict,
          pairs: list[tuple[str, str]] | None = None, players: list[str] | None = None) -> tuple[dict | None, list[str]]:
    """Construit un défi du type demandé. players / pairs : forcer un choix (exemples, tests)."""
    global _HIST
    _HIST = hist
    exclude = recent_keys(hist, today)
    year = today.year
    if kind == "deux_clubs":
        return make_deux_clubs(src, year, today, rng, exclude, pairs)
    if kind == "histoire":
        return make_histoire(src, year, today, rng, exclude)
    finder = Players(src, year, rng, exclude)
    if kind == "trois_clubs":
        if pairs:  # trio forcé (exemples, tests)
            return make_trois_clubs(src, year, today, rng, exclude, [], list(pairs[0]))
        return make_trois_clubs(src, year, today, rng, exclude, finder.candidates(need=25, max_batches=5))
    if players:
        careers, infos = src.careers(players), src.infos(players)
        cands = [p for p in (finder.check(i, careers.get(i, []), infos.get(i)) for i in players) if p]
    else:
        cands = finder.candidates(need=6)
    maker = make_carriere if kind == "carriere" else make_qui_suis_je
    for pl in cands:
        d = maker(pl, today, rng)
        if d:
            return d, []
    return None, [f"{kind} : aucun joueur ne passe les contrôles ({len(finder.refused)} écartés)"]


# ------------------------------------------------------------------ vidéo
def _round(x: float) -> float:
    return round(x * FPS) / FPS


def timeline(d: dict, hook_dur: float = 0.0, reveal_dur: float = 0.0, dur: dict | None = None) -> dict:
    """Minutage (secondes) de chaque bloc de la vidéo, calé sur la durée de chaque morceau de voix off (dur :
    mêmes clés que quiz_voix.script, en secondes). Renvoie aussi tl["voix"] : [(clé, indice, début)]."""
    dur = dur or {}
    D = lambda k: float(dur.get(k) or 0.0)                                   # noqa: E731
    L = lambda k, i: float((dur.get(k) or [0.0] * 99)[i] if i < len(dur.get(k) or []) else 0.0)  # noqa: E731
    cues: list[tuple[str, int, float]] = []
    h = D("accroche") or hook_dur
    if D("accroche"):
        cues.append(("accroche", 0, 0.2))
    t = max(2.6, 0.2 + h + 0.25)   # l'accroche reste le temps de la phrase, puis le défi arrive vite
    tl: dict = {"hook": 0.0}

    def pops(first: float, n: int, gap: float, extra: float) -> list[float]:
        out, x = [], first
        for i in range(n):
            out.append(_round(x))
            if L("elements", i):
                cues.append(("elements", i, x + 0.05))
            x += max(gap, L("elements", i) + extra)
        return out

    if d["type"] == "carriere":
        tl["steps"] = pops(t + 0.3, len(d["steps"]), 2.1, 0.5)
        t = tl["steps"][-1] + max(2.4, L("elements", len(d["steps"]) - 1) + 0.6)
        cd = 6
    elif d["type"] in ("deux_clubs", "trois_clubs"):
        n = len(d["clubs"])
        tl["clubs"] = pops(t + 0.2, n, 1.0, 0.25)
        tl["clubA"], tl["clubB"] = tl["clubs"][0], tl["clubs"][1]
        t = tl["clubs"][-1] + max(1.0, L("elements", n - 1) + 0.3) + 0.2
        cd = 10
    elif d["type"] == "histoire":
        qs = []
        for i in range(len(d["questions"])):
            q0 = _round(t + 0.2)
            if L("elements", i):
                cues.append(("elements", i, q0 + 0.1))
            c0 = q0 + max(1.6, L("elements", i) + 0.4)
            rv = c0 + 5
            if L("reponses", i):
                cues.append(("reponses", i, rv + 0.15))
            end = rv + max(2.4, L("reponses", i) + 0.6)
            qs.append({"start": q0, "options": _round(q0 + 0.7), "countdown": _round(c0), "reveal": _round(rv),
                       "end": _round(end)})
            t = end
        tl["questions"] = qs
        tl["countdown"], tl["countdownLen"] = qs[0]["countdown"], 5
        tl["reveal"] = _round(t)
        t += max(2.6, reveal_dur + 0.8) if not dur else 0.4
        tl["outro"] = _round(t)
        if D("fin"):
            cues.append(("fin", 0, t + 0.2))
        tl["total"] = _round(t + max(3.6, D("fin") + 1.0))
        tl["voix"] = [(k, i, _round(x)) for k, i, x in cues]
        return tl
    else:
        tl["indices"] = pops(t + 0.2, 3, 4.0, 0.8)
        t = tl["indices"][-1] + max(4.2, L("elements", 2) + 0.8)
        cd = 5
    tl["countdown"], tl["countdownLen"] = _round(t), cd
    if D("rebours"):
        cues.append(("rebours", 0, t + 0.1))
    for i in range(len(dur.get("compte") or [])):
        cues.append(("compte", i, t + cd - 3 + i + 0.05))
    t += cd
    tl["reveal"] = _round(t)
    rd = D("reponse") or reveal_dur
    if D("reponse"):
        cues.append(("reponse", 0, t + 0.45))
    t += max(5.0 if d["type"] not in ("deux_clubs", "trois_clubs") else 7.5, rd + 3.0)
    tl["outro"] = _round(t)
    if D("fin"):
        cues.append(("fin", 0, t + 0.2))
    tl["total"] = _round(t + max(3.6, D("fin") + 1.0))
    tl["voix"] = [(k, i, _round(x)) for k, i, x in cues]
    return tl


def props(d: dict, hook_audio: str = "", hook_dur: float = 0.0, reveal_audio: str = "", reveal_dur: float = 0.0,
          photo: dict | None = None, intro: dict | None = None, outro: dict | None = None,
          voix: dict | None = None) -> dict:
    """photo : {"src", "credit"} (photo libre du joueur de la réponse) ;
    intro / outro : {"src", "dur"} clips du présentateur avant et après le quiz (facultatifs)."""
    m = marque()
    # voix : {"dur": durées par morceau (clés de quiz_voix.script), "src": fichiers par morceau (mêmes clés)}
    tl = timeline(d, hook_dur, reveal_dur, dur=(voix or {}).get("dur"))
    pistes = []
    for k, i, at in tl.pop("voix", []):
        src = (voix or {}).get("src", {}).get(k)
        src = src[i] if isinstance(src, list) else src
        if src:
            pistes.append({"src": src, "at": at})
    pre = round(intro["dur"], 3) if intro else 0.0
    post = round(outro["dur"], 3) if outro else 0.0
    p = {"type": d["type"], "nom": m["nom"], "handle": m["handle"], "couleurs": m["couleurs"],
         "hook": d["hook"], "tl": tl, "total": _round(pre + tl["total"] + post),
         "photo": photo, "intro": intro, "outroClip": outro,
         "voixAccroche": hook_audio, "voixReponse": reveal_audio, "voixOff": pistes,
         "cta": "ÉCRIS TA RÉPONSE EN COMMENTAIRE", "outro": ["TU L'AVAIS TROUVÉ ?", "DIS-LE EN COMMENTAIRE"],
         "abonne": m.get("abonne") or "ABONNE-TOI : UN DÉFI CHAQUE JOUR", "police": m.get("police") or "",
         "titre": TITRES[d["type"]]}
    if d["type"] == "carriere":
        p.update(steps=d["steps"], reponse=d["reponse"])
    elif d["type"] in ("deux_clubs", "trois_clubs"):
        p.update(clubs=d["clubs"], reponses=[{k: r[k] for k in ("nom", "detail")} for r in d["reponses"]],
                 plus=("ET IL Y EN A D'AUTRES…" if d["nb_autres"] > 0 else ""))
    elif d["type"] == "histoire":
        p.update(questions=[{k: q[k] for k in ("q", "options", "bonne")} for q in d["questions"]],
                 outro=["COMBIEN SUR 3 ?", "DIS-LE EN COMMENTAIRE"])
    else:
        p.update(indices=d["indices"], reponse=d["reponse"])
    return p


def voice_cost(d: dict) -> dict:
    """Caractères ElevenLabs de la vidéo (l'accroche est en cache après sa 1re utilisation)."""
    return {"accroche": len(d["voix_accroche"]), "reponse": len(d["voix_reponse"])}


# ------------------------------------------------------------------ légendes
TAGS = "#football #foot #quizfoot #footquiz #defifoot"
SIGNATURE = "un défi foot chaque jour."


def captions(d: dict, credit: str = "") -> dict:
    """credit : crédit de la photo libre affichée (obligatoire pour CC BY / CC BY-SA), ajouté à chaque légende."""
    m = marque()
    tags = m.get("tags") or TAGS
    q = d["question"].rstrip(" ?") + " ?"
    hook = (d.get("voix_accroche") or "").strip()
    if d["type"] in ("deux_clubs", "trois_clubs"):
        ask = f"{q} Tu as 10 secondes !"
    elif d["type"] == "histoire":
        ask = "3 questions d'histoire du foot, 5 secondes chacune. Combien tu en as ?"
    elif d["type"] == "carriere":
        ask = f"{q} Arrête la vidéo dès que tu sais."
    else:
        ask = f"{q} Arrête-toi dès que tu sais."
    ask = f"{hook} ⚽\n{ask}" if hook else ask
    # Titre YouTube : l'accroche, précédée des clubs quand il y en a (recherche).
    clubs = d.get("clubs") if d["type"] in ("deux_clubs", "trois_clubs") else None
    yt = (", ".join(clubs) + " : " + hook[:1].lower() + hook[1:]) if (clubs and hook) else (hook or q)
    yt = yt.rstrip(".") + " ⚽"
    name = m.get("nom_court") or m["nom"]
    c = f"\n{credit}" if credit else ""
    caps = {
        "tiktok": f"{ask}\nTa réponse en commentaire 👇 (la réponse est à la fin)\n{tags}",
        "youtube_title": f"{yt} #shorts"[:100],
        "youtube_description": (f"{ask}\nÉcris ta réponse en commentaire avant la fin !\n\n{name} : {m.get('signature') or SIGNATURE}"
                                f"\n\n{tags} #shorts"),
        "instagram": f"{ask}\n\nTa réponse en commentaire 👇\n{m.get('ligne_insta') or 'Un nouveau défi chaque jour.'}\n\n{tags}",
        "facebook": f"⚽ {ask}\nÉcris ta réponse en commentaire, la réponse est à la fin !\n{tags}",
    }
    if c:
        for k in ("tiktok", "youtube_description", "instagram", "facebook"):
            caps[k] += c
    return caps
