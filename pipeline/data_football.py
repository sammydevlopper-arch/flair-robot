"""Récupération des matchs du jour et des chiffres via football-data.org (offre gratuite).

Offre gratuite : 12 compétitions (grands championnats, Ligue des champions...),
10 requêtes par minute, clé gratuite par e-mail sur football-data.org.
Le robot attend 6,5 s entre deux requêtes pour rester sous la limite.

Le résultat est un « dossier » par match : équipes, heure, et une liste de faits
chiffrés avec leur source. Ce dossier est la seule base de faits du rédacteur
(avec la recherche web sur sites fiables pour les absents).
"""
from __future__ import annotations

import datetime as dt
import time

import requests

from . import config

BASE = "https://api.football-data.org/v4"
_last_call = 0.0


class DataError(RuntimeError):
    pass


def _get(path: str, params: dict | None = None) -> dict:
    global _last_call
    if not config.FOOTBALL_DATA_TOKEN:
        raise DataError("FOOTBALL_DATA_TOKEN manquant (clé gratuite football-data.org).")
    wait = 6.5 - (time.time() - _last_call)
    if wait > 0:
        time.sleep(wait)
    for attempt in range(3):
        r = requests.get(BASE + path, params=params, timeout=30,
                         headers={"X-Auth-Token": config.FOOTBALL_DATA_TOKEN})
        _last_call = time.time()
        if r.status_code == 429:  # limite atteinte : on patiente et on réessaie
            time.sleep(61)
            continue
        if r.status_code >= 400:
            raise DataError(f"football-data.org {path} -> HTTP {r.status_code}: {r.text[:200]}")
        return r.json()
    raise DataError(f"football-data.org {path} : limite de requêtes dépassée.")


def matches_of_day(day: dt.date) -> list[dict]:
    """Matchs programmés le jour donné (date UTC = heure d'Abidjan)."""
    data = _get("/matches", {
        "dateFrom": day.isoformat(),
        "dateTo": (day + dt.timedelta(days=1)).isoformat(),
        "competitions": ",".join(config.COMPETITIONS),
    })
    out = []
    for m in data.get("matches", []):
        when = dt.datetime.fromisoformat(m["utcDate"].replace("Z", "+00:00"))
        if when.date() != day or m.get("status") not in ("SCHEDULED", "TIMED"):
            continue
        out.append({
            "id": m["id"],
            "utc": when.isoformat(),
            "competition": m["competition"]["code"],
            "matchday": m.get("matchday"),
            "stage": m.get("stage"),
            "home": _team(m["homeTeam"]),
            "away": _team(m["awayTeam"]),
        })
    return out


def _team(t: dict) -> dict:
    return {"id": t["id"], "name": t.get("name"), "short": t.get("shortName") or t.get("name"),
            "tla": t.get("tla")}


_standings_cache: dict[str, list] = {}


def standings(comp: str) -> list[dict]:
    if comp not in _standings_cache:
        try:
            data = _get(f"/competitions/{comp}/standings")
            tables = [s for s in data.get("standings", []) if s.get("type") == "TOTAL"]
            _standings_cache[comp] = tables[0]["table"] if tables else []
        except (DataError, KeyError, IndexError):
            _standings_cache[comp] = []
    return _standings_cache[comp]


def last_results(team_id: int, n: int = 5) -> list[dict]:
    data = _get(f"/teams/{team_id}/matches", {"status": "FINISHED", "limit": 12})
    ms = sorted(data.get("matches", []), key=lambda m: m["utcDate"], reverse=True)[:n]
    res = []
    for m in ms:
        home = m["homeTeam"]["id"] == team_id
        ft = m["score"]["fullTime"]
        gf, ga = (ft["home"], ft["away"]) if home else (ft["away"], ft["home"])
        if gf is None or ga is None:
            continue
        opp = m["awayTeam"] if home else m["homeTeam"]
        res.append({"date": m["utcDate"][:10], "home": home, "opp": opp.get("shortName") or opp.get("name"),
                    "gf": gf, "ga": ga, "res": "V" if gf > ga else "N" if gf == ga else "D",
                    "comp": m["competition"]["code"]})
    return res


def head2head(match_id: int) -> dict:
    try:
        return _get(f"/matches/{match_id}/head2head", {"limit": 10})
    except DataError:
        return {}


def build_dossier(m: dict) -> dict:
    """Ajoute au match les faits chiffrés : classement, forme, buts, face-à-face."""
    facts: list[dict] = []
    src = "football-data.org"
    table = standings(m["competition"])
    row = {r["team"]["id"]: r for r in table}
    for side in ("home", "away"):
        t = m[side]
        r = row.get(t["id"])
        if r:
            t["position"] = r["position"]
            t["points"] = r["points"]
            t["played"] = r["playedGames"]
            facts.append({"team": t["short"], "fact": (
                f"{t['short']} est {'1er' if r['position'] == 1 else str(r['position']) + 'e'} avec {r['points']} points en {r['playedGames']} matchs "
                f"({r['won']} V, {r['draw']} N, {r['lost']} D), {r['goalsFor']} buts marqués, "
                f"{r['goalsAgainst']} encaissés."), "source": src})
        res = last_results(t["id"])
        t["form"] = "".join(x["res"] for x in res)
        if res:
            gf = sum(x["gf"] for x in res)
            ga = sum(x["ga"] for x in res)
            cs = sum(1 for x in res if x["ga"] == 0)
            detail = ", ".join(f"{'dom.' if x['home'] else 'ext.'} {x['opp']} {x['gf']}-{x['ga']}" for x in res)
            facts.append({"team": t["short"], "fact": (
                f"{t['short']} sur ses {len(res)} derniers matchs (du plus récent) : {t['form']} ; "
                f"{gf} buts marqués, {ga} encaissés, {cs} match(s) sans encaisser. Détail : {detail}."),
                "source": src})
    if len(table) >= 2 and "position" in m["home"] and "position" in m["away"]:
        gap = abs(m["home"]["points"] - m["away"]["points"])
        facts.append({"team": "", "fact": f"Écart au classement : {gap} points.", "source": src})
    h2h = head2head(m["id"])
    agg = h2h.get("aggregates") or {}
    if agg.get("numberOfMatches"):
        hs, as_ = agg.get("homeTeam", {}), agg.get("awayTeam", {})
        facts.append({"team": "", "fact": (
            f"Face-à-face ({agg['numberOfMatches']} derniers matchs) : {m['home']['short']} "
            f"{hs.get('wins', 0)} victoires, {as_.get('wins', 0)} pour {m['away']['short']}, "
            f"{hs.get('draws', 0)} nuls."), "source": src})
    m["facts"] = facts
    return m
