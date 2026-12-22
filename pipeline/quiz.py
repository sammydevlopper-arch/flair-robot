"""Compte quiz (2e compte, sans lien avec Le Flair Foot) : défis foot fabriqués à partir de Wikidata.

Trois types de défis, qui tournent :
  carriere     « Devine le joueur grâce à sa carrière »  (clubs successifs, années)
  deux_clubs   « Cite un joueur passé par ces 2 clubs »  (« 99 % vont échouer »)
  qui_suis_je  « Qui suis-je ? 3 indices »               (pays, poste, naissance, clubs)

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
ETAT = config.ROOT / "etat" / "quiz"
HISTORIQUE = ETAT / "historique.json"
TYPES = ("carriere", "deux_clubs", "qui_suis_je")
FPS = 30


def _env(name: str, default: str) -> str:
    return (os.environ.get(name) or default).strip()


def marque() -> dict:
    m = json.loads((QUIZ_DIR / "marque.json").read_text())
    handle = _env("QUIZ_HANDLE", m.get("handle") or "")
    if handle and not handle.startswith("@"):
        handle = "@" + handle
    m["handle"] = handle
    return m


# --- Réglages (variables GitHub, toutes facultatives) ---
VOIX = _env("QUIZ_VOIX", "oui").lower()          # oui (accroche + réponse) | accroche | non
SITELINKS_MIN = int(_env("QUIZ_SITELINKS_MIN", "40"))  # notoriété minimale (pages Wikipédia du joueur)
NE_APRES = int(_env("QUIZ_NE_APRES", "1965"))       # joueurs nés à partir de cette année
REF_MIN = float(_env("QUIZ_REF_MIN", "0.5"))         # part minimale des passages en club avec une source
REPOS_JOURS = int(_env("QUIZ_REPOS_JOURS", "120"))   # pas deux fois le même joueur / la même paire avant N jours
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


HOOKS = {
    "carriere": [("99 % VONT ÉCHOUER", "DEVINE LE JOUEUR GRÂCE À SA CARRIÈRE",
                  "Devine le joueur grâce à sa carrière. Seuls les vrais fans vont trouver."),
                 ("SEULS LES VRAIS FANS", "QUI A EU CETTE CARRIÈRE ?",
                  "Qui a eu cette carrière ? Seuls les vrais fans vont trouver.")],
    "deux_clubs": [("99 % VONT ÉCHOUER", "CITE UN JOUEUR PASSÉ PAR CES 2 CLUBS",
                    "Cite un joueur passé par ces deux clubs. 99 % vont échouer."),
                   ("TU AS 10 SECONDES", "UN JOUEUR QUI A JOUÉ DANS CES 2 CLUBS ?",
                    "Un joueur qui a joué dans ces deux clubs. Tu as dix secondes.")],
    "qui_suis_je": [("QUI SUIS-JE ?", "3 INDICES. ARRÊTE-TOI DÈS QUE TU SAIS.",
                     "Qui suis-je ? Trois indices. Arrête-toi dès que tu sais."),
                    ("DEVINE LE JOUEUR", "EN 3 INDICES MAXIMUM",
                     "Devine le joueur en trois indices maximum.")],
}


def make_carriere(pl: dict, today: dt.date, rng: random.Random) -> dict | None:
    if not 3 <= len(pl["clubs"]) <= 9:
        return None
    big, sub, voice = rng.choice(HOOKS["carriere"])
    steps = [{"annees": _years(c), "club": c["name"], "src": c["club"]} for c in pl["clubs"]]
    details = " • ".join(x for x in (pl["pays"], pl["poste"]) if x)
    return {"type": "carriere", "id": _id("carriere", [pl["id"]], today), "cles": [pl["id"]],
            "hook": {"big": big, "sub": sub}, "voix_accroche": voice,
            "steps": steps, "reponse": {"nom": pl["name"].upper(), "details": details},
            "voix_reponse": f"C'était {pl['name']} !", "reponse_courte": pl["name"],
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
    big, sub, voice = rng.choice(HOOKS["qui_suis_je"])
    indices = [
        {"titre": "INDICE 1", "lignes": [f"Sélection : {pl['pays']}", f"Poste : {pl['poste']}"]},
        {"titre": "INDICE 2", "lignes": [f"Né en {pl['birth']}", f"{len(distinct)} clubs différents en carrière"]},
        {"titre": "INDICE 3", "lignes": [f"Passé par {two[0]}", f"et par {two[1]}"]},
    ]
    return {"type": "qui_suis_je", "id": _id("qui_suis_je", [pl["id"]], today), "cles": [pl["id"]],
            "hook": {"big": big, "sub": sub}, "voix_accroche": voice, "indices": indices,
            "reponse": {"nom": pl["name"].upper(), "details": f"{pl['pays']} • {pl['poste']} • né en {pl['birth']}"},
            "voix_reponse": f"C'était {pl['name']} !", "reponse_courte": pl["name"],
            "sources": [f"wikidata:{pl['id']}"], "question": "Qui suis-je ? 3 indices"}


def pair_answers(rows: list[dict], year: int) -> list[dict]:
    """Réponses sûres pour une paire de clubs : les deux passages datés et sourcés, joueur moderne."""
    best: dict[str, dict] = {}
    for r in rows:
        (sa, ea, ra), (sb, eb, rb) = r["a"], r["b"]
        if not r["name"] or re.fullmatch(r"Q\d+", r["name"]):
            continue
        if not (ra and rb and sa and sb):
            continue
        if min(sa, sb) < 1990 or max(sa, sb) > year - 1:
            continue
        if (ea and ea < sa) or (eb and eb < sb) or (ea and ea - sa > 25) or (eb and eb - sb > 25):
            continue
        cur = best.get(r["id"])
        if cur is None or (sa, sb) < (cur["a"][0], cur["b"][0]):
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
        big, sub, voice = rng.choice(HOOKS["deux_clubs"])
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


def build(kind: str, src: qd.Source, today: dt.date, rng: random.Random, hist: dict,
          pairs: list[tuple[str, str]] | None = None, players: list[str] | None = None) -> tuple[dict | None, list[str]]:
    """Construit un défi du type demandé. players / pairs : forcer un choix (exemples, tests)."""
    exclude = recent_keys(hist, today)
    year = today.year
    if kind == "deux_clubs":
        return make_deux_clubs(src, year, today, rng, exclude, pairs)
    finder = Players(src, year, rng, exclude)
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


def timeline(d: dict, hook_dur: float, reveal_dur: float) -> dict:
    """Minutage (secondes) de chaque bloc de la vidéo."""
    t = max(3.2, hook_dur + 0.4)
    tl: dict = {"hook": 0.0}
    if d["type"] == "carriere":
        tl["steps"] = [_round(t + 0.3 + i * 2.1) for i in range(len(d["steps"]))]
        t = tl["steps"][-1] + 2.4
        cd = 6
    elif d["type"] == "deux_clubs":
        tl["clubA"], tl["clubB"] = _round(t + 0.2), _round(t + 1.2)
        t += 3.0
        cd = 10
    else:
        tl["indices"] = [_round(t + 0.2 + i * 4.0) for i in range(3)]
        t = tl["indices"][-1] + 4.2
        cd = 5
    tl["countdown"], tl["countdownLen"] = _round(t), cd
    t += cd
    tl["reveal"] = _round(t)
    t += max(5.0 if d["type"] != "deux_clubs" else 7.5, reveal_dur + 3.0)
    tl["outro"] = _round(t)
    tl["total"] = _round(t + 3.6)
    return tl


def props(d: dict, hook_audio: str = "", hook_dur: float = 0.0, reveal_audio: str = "", reveal_dur: float = 0.0) -> dict:
    m = marque()
    tl = timeline(d, hook_dur, reveal_dur)
    p = {"type": d["type"], "nom": m["nom"], "handle": m["handle"], "couleurs": m["couleurs"],
         "hook": d["hook"], "tl": tl, "total": tl["total"],
         "voixAccroche": hook_audio, "voixReponse": reveal_audio,
         "cta": "ÉCRIS TA RÉPONSE EN COMMENTAIRE", "outro": ["TU L'AVAIS TROUVÉ ?", "DIS-LE EN COMMENTAIRE"],
         "abonne": "ABONNE-TOI : UN DÉFI CHAQUE JOUR"}
    if d["type"] == "carriere":
        p.update(steps=d["steps"], reponse=d["reponse"])
    elif d["type"] == "deux_clubs":
        p.update(clubs=d["clubs"], reponses=d["reponses"],
                 plus=("ET IL Y EN A D'AUTRES…" if d["nb_autres"] > 0 else ""))
    else:
        p.update(indices=d["indices"], reponse=d["reponse"])
    return p


def voice_cost(d: dict) -> dict:
    """Caractères ElevenLabs de la vidéo (l'accroche est en cache après sa 1re utilisation)."""
    return {"accroche": len(d["voix_accroche"]), "reponse": len(d["voix_reponse"])}


# ------------------------------------------------------------------ légendes
TAGS = "#football #foot #quizfoot #footquiz #defifoot"


def captions(d: dict) -> dict:
    m = marque()
    q = d["question"]
    if d["type"] == "deux_clubs":
        ask = f"{q} ⚽ Tu as 10 secondes !"
    elif d["type"] == "carriere":
        ask = f"{q} ⚽ Seuls les vrais fans vont trouver."
    else:
        ask = f"{q} ⚽ Arrête-toi dès que tu sais."
    yt = {"carriere": "Devine le joueur grâce à sa carrière ⚽", "deux_clubs": f"{q} ? 99 % vont échouer ⚽",
          "qui_suis_je": "Qui suis-je ? Devine le joueur en 3 indices ⚽"}[d["type"]]
    name = m.get("nom_court") or m["nom"]
    return {
        "tiktok": f"{ask}\nTa réponse en commentaire 👇 (la réponse est à la fin)\n{TAGS}",
        "youtube_title": f"{yt} #shorts"[:100],
        "youtube_description": (f"{ask}\nÉcris ta réponse en commentaire avant la fin !\n\n{name} : un défi foot chaque jour."
                                f"\n\n{TAGS} #shorts"),
        "instagram": f"{ask}\n\nTa réponse en commentaire 👇\nUn nouveau défi chaque jour.\n\n{TAGS}",
        "facebook": f"⚽ {ask}\nÉcris ta réponse en commentaire, la réponse est à la fin !\n{TAGS}",
    }
