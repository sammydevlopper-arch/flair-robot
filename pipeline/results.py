"""Résultat final et faits d'un match terminé (pour la vidéo Bilan).

Toutes les sources sont gratuites, sans compte et sans clé payante. Ordre d'utilisation :

  SCORE FINAL (au moins une source ; si deux sources donnent des scores différents, pas de verdict ce
  jour-là, nouvel essai le lendemain et Jos est prévenu) :
    1. ESPN, flux public de scores (site.api.espn.com)
    2. football-data.org (la clé gratuite déjà utilisée par le robot)
    3. TheSportsDB, clé publique « 123 » (thesportsdb.com)
    4. OpenLigaDB, pour la Bundesliga seulement (api.openligadb.de, données ouvertes)

  FAITS DU MATCH (buteurs, penalties, cartons rouges) :
    1. ESPN : buts, penalties marqués ou ratés, buts contre son camp, cartons, avec minute et joueur
    2. OpenLigaDB (Bundesliga) : buts avec minute, buteur, penalty, contre son camp (pas de cartons)
    3. TheSportsDB : seulement les 5 premiers faits du match avec la clé gratuite (donc incomplet) ;
       le robot n'en garde que les cartons rouges et les penalties ratés
    4. aucun : le bilan se fait avec le score seul.

Le flux d'ESPN n'est pas officiellement documenté : sa forme peut changer sans prévenir.
"""
from __future__ import annotations

import datetime as dt
import re
import unicodedata

import requests

from . import config

ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer/{league}/scoreboard"
TSDB = "https://www.thesportsdb.com/api/v1/json/123"
OPENLIGA = "https://api.openligadb.de"
# Codes football-data.org -> codes des ligues ESPN
ESPN_LEAGUES = {
    "CL": "uefa.champions", "PL": "eng.1", "PD": "esp.1", "SA": "ita.1", "BL1": "ger.1", "FL1": "fra.1",
    "EC": "uefa.euro", "WC": "fifa.world", "PPL": "por.1", "DED": "ned.1", "ELC": "eng.2", "BSA": "bra.1",
}
FINI_ESPN = ("STATUS_FULL_TIME", "STATUS_FINAL", "STATUS_FINAL_AET", "STATUS_FINAL_PEN", "STATUS_FINAL_ET")
_STOP = {"fc", "cf", "sc", "ac", "as", "ssc", "afc", "club", "de", "cp", "sad", "fk", "sv", "vfl", "vfb",
         "rc", "ud", "cd", "sd", "rcd", "ca", "us", "ogc", "stade", "the", "and", "1", "04", "05", "1899", "1909"}


class ResultError(RuntimeError):
    pass


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", (s or "").lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def _tokens(*names: str) -> set[str]:
    out: set[str] = set()
    for n in names:
        for w in re.split(r"[^a-z0-9]+", _norm(n)):
            if len(w) >= 3 and w not in _STOP:
                out.add(w)
    return out


def _alias(team: dict) -> set[str]:
    t = config.TEAMS.get(team.get("short") or "") or config.TEAMS.get(team.get("name") or "")
    extra = [t[1]] if t else []
    return _tokens(team.get("short") or "", team.get("name") or "", team.get("tla") or "", *extra) | {
        _norm(team.get("tla") or "")} - {""}


def _same_team(team: dict, espn_team: dict) -> float:
    """Ressemblance 0..1 entre une équipe football-data et une équipe ESPN."""
    a = _alias(team)
    b = _tokens(espn_team.get("displayName") or "", espn_team.get("shortDisplayName") or "",
                espn_team.get("name") or "", espn_team.get("location") or "") | {
        _norm(espn_team.get("abbreviation") or "")} - {""}
    if not a or not b:
        return 0.0
    common = a & b
    if common:
        return min(1.0, 0.5 + 0.25 * len(common))
    # mots proches (« barcelona » / « barca », « munchen » / « munich »)
    for x in a:
        for y in b:
            if len(x) >= 4 and len(y) >= 4 and (x.startswith(y[:4]) or y.startswith(x[:4])):
                return 0.45
    return 0.0


def _get_json(url: str, params: dict) -> dict:
    r = requests.get(url, params=params, timeout=30, headers={"User-Agent": "flair-robot/1.0"})
    if r.status_code >= 400:
        raise ResultError(f"ESPN -> HTTP {r.status_code}")
    try:
        return r.json()
    except ValueError as e:
        raise ResultError("ESPN : réponse illisible") from e


def _minute(d: dict) -> str:
    v = ((d.get("clock") or {}).get("displayValue") or "").replace("'", "").strip()
    return v  # « 45+2 », « 90+5 », « 12 »


def _minute_num(m: str) -> int:
    parts = [int(x) for x in re.findall(r"\d+", m or "")]
    return sum(parts) if parts else 0


def parse_espn_event(ev: dict) -> dict:
    """Score, statut et faits d'un match ESPN (forme du flux « scoreboard »)."""
    comp = (ev.get("competitions") or [{}])[0]
    st = ((comp.get("status") or ev.get("status") or {}).get("type") or {})
    teams, score = {}, {}
    for c in comp.get("competitors") or []:
        side = c.get("homeAway")
        if side in ("home", "away"):
            teams[side] = c.get("team") or {}
            try:
                score[side] = int(c.get("score"))
            except (TypeError, ValueError):
                score[side] = None
    side_of = {str(teams[s].get("id")): s for s in teams}
    facts = []
    for d in comp.get("details") or []:
        typ = ((d.get("type") or {}).get("text") or "").strip()
        low = typ.lower()
        who = [a.get("displayName") or a.get("shortName") or "" for a in d.get("athletesInvolved") or []]
        side = side_of.get(str((d.get("team") or {}).get("id")))
        if d.get("shootout"):
            continue  # séance de tirs au but : hors du score du match
        if d.get("redCard") or "red card" in low:
            kind = "rouge"
        elif d.get("yellowCard") or "yellow card" in low:
            kind = "jaune"
        elif d.get("ownGoal") or "own goal" in low:
            kind = "csc"
        elif d.get("penaltyKick") and not d.get("scoringPlay") or ("penalty" in low and ("miss" in low or "saved" in low)):
            kind = "penalty_rate"
        elif d.get("scoringPlay"):
            kind = "penalty" if (d.get("penaltyKick") or "penalty" in low) else "but"
        else:
            continue
        facts.append({"kind": kind, "side": side, "minute": _minute(d), "player": who[0] if who else ""})
    facts.sort(key=lambda f: _minute_num(f["minute"]))
    return {"espn_id": ev.get("id"), "status": st.get("name"), "completed": bool(st.get("completed")),
            "detail": st.get("detail") or st.get("shortDetail"), "score": score,
            "espn_teams": {s: (teams[s].get("displayName") or "") for s in teams}, "facts": facts,
            "date": ev.get("date")}


def espn_result(m: dict) -> dict | None:
    """Cherche le match chez ESPN (même ligue, dates proches, mêmes équipes). None si introuvable."""
    league = ESPN_LEAGUES.get(m.get("competition"))
    if not league:
        return None
    ko = dt.datetime.fromisoformat(m["utc"].replace("Z", "+00:00"))
    rng = f"{(ko - dt.timedelta(days=1)):%Y%m%d}-{(ko + dt.timedelta(days=1)):%Y%m%d}"
    data = _get_json(ESPN.format(league=league), {"dates": rng, "limit": 200})
    best, best_s = None, 0.0
    for ev in data.get("events") or []:
        comp = (ev.get("competitions") or [{}])[0]
        cs = {c.get("homeAway"): c.get("team") or {} for c in comp.get("competitors") or []}
        if "home" not in cs or "away" not in cs:
            continue
        s = min(_same_team(m["home"], cs["home"]), _same_team(m["away"], cs["away"]))
        try:  # même jour à ± 3 h
            t = dt.datetime.fromisoformat(ev["date"].replace("Z", "+00:00"))
            if abs((t - ko).total_seconds()) > 3 * 3600:
                s *= 0.5
        except (KeyError, ValueError):
            pass
        if s > best_s:
            best, best_s = ev, s
    if best is None or best_s < 0.45:
        return None
    return parse_espn_event(best)


def fd_result(match_id: int) -> dict | None:
    """Statut, équipes et score du match chez football-data.org (offre gratuite : score seulement)."""
    if not config.FOOTBALL_DATA_TOKEN:
        return None
    from . import data_football as fd
    j = fd._get(f"/matches/{match_id}")
    ft = (j.get("score") or {}).get("fullTime") or {}
    return {"status": j.get("status"), "utc": j.get("utcDate"), "competition": (j.get("competition") or {}).get("code"),
            "home": fd._team(j["homeTeam"]) if j.get("homeTeam") else None,
            "away": fd._team(j["awayTeam"]) if j.get("awayTeam") else None,
            "score": {"home": ft.get("home"), "away": ft.get("away")},
            "duration": (j.get("score") or {}).get("duration")}


def _done(score: dict | None) -> bool:
    return bool(score) and None not in (score.get("home"), score.get("away"))


# ---------------------------------------------------------------- TheSportsDB (clé publique 123)
def _tsdb_names(team: dict) -> list[str]:
    """Noms à essayer chez TheSportsDB (« Arsenal », « Manchester United »...), 3 au plus."""
    t = config.TEAMS.get(team.get("short") or "") or config.TEAMS.get(team.get("name") or "")
    raw = [team.get("short") or "", re.sub(r"\b(FC|CF|AFC|SC|SAD|CP|AC|SSC)\b\.?", "", team.get("name") or "").strip(),
           t[1].title() if t else ""]
    out: list[str] = []
    for n in raw:
        n = re.sub(r"\s+", " ", n).strip()
        if n and n not in out:
            out.append(n)
    return out[:3]


def tsdb_result(m: dict) -> dict | None:
    """Score (et 5 premiers faits) chez TheSportsDB, avec la clé publique gratuite."""
    ko = dt.datetime.fromisoformat(m["utc"].replace("Z", "+00:00"))
    ev = None
    for h in _tsdb_names(m["home"]):
        for a in _tsdb_names(m["away"]):
            j = _get_json(f"{TSDB}/searchevents.php", {"e": f"{h} vs {a}".replace(" ", "_"), "d": f"{ko:%Y-%m-%d}"})
            hits = [e for e in (j.get("event") or []) if (e.get("strSport") or "Soccer") == "Soccer"]
            if hits:
                ev = hits[0]
                break
        if ev:
            break
    if not ev:
        return None
    try:
        score = {"home": int(ev["intHomeScore"]), "away": int(ev["intAwayScore"])}
    except (KeyError, TypeError, ValueError):
        score = {"home": None, "away": None}
    status = (ev.get("strStatus") or "").lower()
    finished = status in ("match finished", "ft", "aet", "pen", "finished") or (
        _done(score) and dt.datetime.now(dt.timezone.utc) - ko > dt.timedelta(hours=3) and not status)
    facts = []
    try:
        tl = _get_json(f"{TSDB}/lookuptimeline.php", {"id": ev["idEvent"]}).get("timeline") or []
    except ResultError:
        tl = []
    for x in tl:
        kind_t, det = (x.get("strTimeline") or "").lower(), (x.get("strTimelineDetail") or "").lower()
        side = "home" if (x.get("strHome") or "").lower() == "yes" else "away"
        if "card" in kind_t and "red" in det:
            kind = "rouge"
        elif "goal" in kind_t and "miss" in det:
            kind = "penalty_rate"
        else:
            continue  # buts et jaunes : liste incomplète avec la clé gratuite, pas utilisés
        facts.append({"kind": kind, "side": side, "minute": str(x.get("intTime") or ""), "player": x.get("strPlayer") or ""})
    return {"score": score, "finished": finished, "facts": facts, "event_id": ev.get("idEvent")}


# ---------------------------------------------------------------- OpenLigaDB (Bundesliga)
def openliga_result(m: dict) -> dict | None:
    """Score et buts (buteur, penalty, contre son camp) d'un match de Bundesliga chez OpenLigaDB."""
    if m.get("competition") != "BL1":
        return None
    ko = dt.datetime.fromisoformat(m["utc"].replace("Z", "+00:00"))
    season = ko.year if ko.month >= 7 else ko.year - 1
    data = _get_json(f"{OPENLIGA}/getmatchdata/bl1/{season}", {})
    rows = data if isinstance(data, list) else []
    best, best_s = None, 0.0
    for r in rows:
        t1 = {"displayName": (r.get("team1") or {}).get("teamName"), "shortDisplayName": (r.get("team1") or {}).get("shortName")}
        t2 = {"displayName": (r.get("team2") or {}).get("teamName"), "shortDisplayName": (r.get("team2") or {}).get("shortName")}
        try:
            t = dt.datetime.fromisoformat((r.get("matchDateTimeUTC") or "").replace("Z", "+00:00"))
        except ValueError:
            continue
        if abs((t - ko).total_seconds()) > 6 * 3600:
            continue
        sc = min(_same_team(m["home"], t1), _same_team(m["away"], t2))
        if sc > best_s:
            best, best_s = r, sc
    if best is None or best_s < 0.45:
        return None
    final = next((x for x in best.get("matchResults") or [] if x.get("resultName") == "Endergebnis"
                  or x.get("resultTypeID") == 2), None)
    score = {"home": final.get("pointsTeam1"), "away": final.get("pointsTeam2")} if final else {"home": None, "away": None}
    facts, prev = [], (0, 0)
    for g in sorted(best.get("goals") or [], key=lambda g: (g.get("matchMinute") or 0, g.get("goalID") or 0)):
        cur = (g.get("scoreTeam1") or 0, g.get("scoreTeam2") or 0)
        side_scoring = "home" if cur[0] > prev[0] else "away" if cur[1] > prev[1] else None
        prev = cur
        if side_scoring is None:
            continue
        if g.get("isOwnGoal"):  # le joueur fautif est dans l'autre équipe
            facts.append({"kind": "csc", "side": "away" if side_scoring == "home" else "home",
                          "minute": str(g.get("matchMinute") or ""), "player": g.get("goalGetterName") or ""})
        else:
            facts.append({"kind": "penalty" if g.get("isPenalty") else "but", "side": side_scoring,
                          "minute": str(g.get("matchMinute") or ""), "player": g.get("goalGetterName") or ""})
    return {"score": score, "finished": bool(best.get("matchIsFinished")), "facts": facts}


def _goals_in(facts: list[dict]) -> int:
    return sum(f["kind"] in ("but", "penalty", "csc") for f in facts)


# ---------------------------------------------------------------- assemblage
def final_result(m: dict) -> dict:
    """Résultat contrôlé d'un match. Renvoie un dict avec state :
    « fini » (score sûr), « pas_fini », « annule » (reporté / annulé), « attente » (aucune source ou
    sources en désaccord : on réessaiera)."""
    notes: list[str] = []

    def safe(name, fn, *a):
        try:
            return fn(*a)
        except Exception as e:  # une source muette ne doit jamais bloquer les autres
            notes.append(f"{name} muet ({str(e)[:80]})")
            return None

    fd = safe("football-data.org", fd_result, m["id"]) if isinstance(m.get("id"), int) else None
    if fd and fd.get("home"):
        m = {**m, "home": fd["home"], "away": fd["away"], "competition": fd.get("competition") or m.get("competition"),
             "utc": (fd.get("utc") or m["utc"]).replace("Z", "+00:00")}
    if fd and fd["status"] in ("POSTPONED", "CANCELLED", "SUSPENDED", "AWARDED"):
        return {"state": "annule", "match": m, "why": f"match {fd['status']}", "notes": notes}
    if not (m.get("home") and m.get("away")):
        return {"state": "attente", "match": m, "notes": notes, "why": "équipes du match inconnues"}

    es = safe("ESPN", espn_result, m)
    if es and not es["completed"] and es.get("status") in ("STATUS_POSTPONED", "STATUS_CANCELED", "STATUS_ABANDONED"):
        return {"state": "annule", "match": m, "why": f"match {es['status']}", "notes": notes}
    ts = safe("TheSportsDB", tsdb_result, m)
    ol = safe("OpenLigaDB", openliga_result, m)

    scores = []  # (source, score) des sources qui disent le match terminé
    if es and es["completed"] and es["status"] in FINI_ESPN and _done(es["score"]):
        scores.append(("ESPN", es["score"]))
    if fd and fd["status"] == "FINISHED" and _done(fd["score"]):
        scores.append(("football-data.org", fd["score"]))
    if ts and ts["finished"] and _done(ts["score"]):
        scores.append(("TheSportsDB", ts["score"]))
    if ol and ol["finished"] and _done(ol["score"]):
        scores.append(("OpenLigaDB", ol["score"]))

    if not scores:
        ko = dt.datetime.fromisoformat(m["utc"])
        if ko.tzinfo is None:
            ko = ko.replace(tzinfo=dt.timezone.utc)
        if dt.datetime.now(dt.timezone.utc) - ko < dt.timedelta(hours=2, minutes=30):
            return {"state": "pas_fini", "match": m, "notes": notes}
        return {"state": "attente", "match": m, "notes": notes, "why": "aucune source ne donne encore le score final"}
    if len({(s["home"], s["away"]) for _, s in scores}) > 1:
        return {"state": "attente", "match": m, "notes": notes,
                "why": "scores différents selon les sources : " + ", ".join(f"{n} {s['home']}-{s['away']}" for n, s in scores)}
    score = scores[0][1]
    total = score["home"] + score["away"]

    # faits du match, par ordre de préférence ; une liste de buts n'est « complète » que si elle
    # compte autant de buts que le score
    facts, fsrc, complete = [], "", False
    for name, cand in (("ESPN", (es or {}).get("facts") if scores and es and ("ESPN", score) in scores else None),
                       ("OpenLigaDB", (ol or {}).get("facts") if ol and ol["finished"] else None)):
        if cand and _goals_in(cand) == total:
            facts, fsrc, complete = list(cand), name, True
            break
    if not facts:
        cand = (es or {}).get("facts") if es and es["completed"] else None
        if cand:  # buts incomplets : on garde quand même ce qui est sûr (rouges, penalties ratés, doublés)
            facts, fsrc = list(cand), "ESPN (incomplet)"
            notes.append("liste des buts d'ESPN incomplète")
    if not any(f["kind"] == "rouge" for f in facts) and ts and ts["facts"]:
        facts += ts["facts"]  # cartons rouges / penalties ratés vus par TheSportsDB
        fsrc = (fsrc + " + " if fsrc else "") + "TheSportsDB"
        facts.sort(key=lambda f: sum(int(x) for x in re.findall(r"\d+", f["minute"] or "0")) or 0)
    if total == 0:
        complete = True  # 0-0 : aucun but à oublier
    if not facts and total:
        notes.append("faits du match indisponibles : bilan avec le score seul")
    src = " + ".join(n for n, _ in scores)
    return {"state": "fini", "match": m, "score": score, "facts": facts, "facts_complets": complete,
            "source": src, "source_faits": fsrc or None, "notes": notes}
