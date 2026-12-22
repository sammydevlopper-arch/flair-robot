"""Données joueurs du compte quiz : Wikidata (données libres CC0, gratuites, sans clé).

Source : le service de requêtes public https://query.wikidata.org/sparql.
Chaque réponse d'un défi vient d'une déclaration Wikidata (club, dates, pays, poste).
Règle d'or : une donnée qui ne passe pas les contrôles ci-dessous -> le joueur (ou le défi) est écarté.
Rien n'est jamais complété ni deviné par le robot.

Contrôles d'une carrière (fonction `career`) :
  - clubs seniors seulement (sélections nationales, équipes de jeunes et équipes B / réserves retirées) ;
  - chaque passage a une année d'arrivée et une année de départ plausibles ;
  - carrière terminée depuis au moins 2 ans (pas de « club actuel » qui pourrait être périmé) ;
  - au moins la moitié des passages ont une référence (source citée) dans Wikidata (QUIZ_REF_MIN).

Mode hors ligne (tests, exemples) : `Source(dossier)` relit des réponses enregistrées
(pool.json, career.json, info.json, pair_QA_QB.json) au lieu d'appeler Wikidata.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

import requests

ENDPOINT = "https://query.wikidata.org/sparql"
UA = "flair-robot-quiz/1.0 (robot de quiz foot ; https://github.com)"

FOOTBALLER = "Q937857"
# Types Wikidata (P31) des équipes à retirer d'une carrière en club.
NATIONALE = {"Q135408445"}  # sélection nationale A
JEUNES = {"Q6979740", "Q23901123", "Q23895910", "Q23901137", "Q23904671", "Q23904672", "Q23904673",
          "Q23759293", "Q1203196", "Q2412834"}  # espoirs, moins de 17/19/20 ans, olympique, équipes B
LABEL_JEUNES = re.compile(r"^équipe |moins de|espoirs|\bB$|\bII$|\bC$|Castilla|réserves?\b|Reserves|"
                          r"Under-?\d\d|U-?\d\d\b|Primavera|Juvenil|jeunes|Youth|Academy|Atlètic", re.I)
AGE_MIN = 16  # un passage commencé avant 16 ans = club de jeunes, retiré


class SourceError(RuntimeError):
    pass


def _qid(uri: str) -> str:
    return uri.rsplit("/", 1)[-1]


def _v(b: dict, k: str) -> str:
    return (b.get(k) or {}).get("value", "")


def _year(s: str) -> int | None:
    m = re.match(r"^(-?\d{1,4})-", s or "")
    return int(m.group(1)) if m else None


# ------------------------------------------------------------------ requêtes
def q_pool(min_sitelinks: int, born_after: int, limit: int = 1500) -> str:
    return (f"SELECT ?p ?sl ?birth WHERE {{ ?p wdt:P106 wd:{FOOTBALLER}; wikibase:sitelinks ?sl; wdt:P569 ?birth. "
            f"FILTER(?sl >= {min_sitelinks}) FILTER(YEAR(?birth) >= {born_after}) }} "
            f"ORDER BY DESC(?sl) LIMIT {limit}")


def q_careers(ids: list[str]) -> str:
    vals = " ".join("wd:" + i for i in ids)
    return (
        'SELECT ?p ?club ?clubLabel ?start ?end ?st (GROUP_CONCAT(DISTINCT STRAFTER(STR(?ct),"entity/");separator=" ") '
        'AS ?types) (COUNT(DISTINCT ?ref) AS ?refs) WHERE {\n'
        f"VALUES ?p {{ {vals} }}\n"
        "?p p:P54 ?st. ?st ps:P54 ?club; wikibase:rank ?rank. FILTER(?rank != wikibase:DeprecatedRank)\n"
        "OPTIONAL{?st pq:P580 ?start} OPTIONAL{?st pq:P582 ?end} OPTIONAL{?st prov:wasDerivedFrom ?ref} "
        "OPTIONAL{?club wdt:P31 ?ct}\n"
        'SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". ?club rdfs:label ?clubLabel. }\n'
        "} GROUP BY ?p ?club ?clubLabel ?start ?end ?st")


def q_infos(ids: list[str]) -> str:
    vals = " ".join("wd:" + i for i in ids)
    return (
        'SELECT ?p ?pLabel ?birth ?sl (GROUP_CONCAT(DISTINCT ?sportLabel;separator="|") AS ?sport) '
        '(GROUP_CONCAT(DISTINCT ?citLabel;separator="|") AS ?cit) (GROUP_CONCAT(DISTINCT ?posLabel;separator="|") '
        "AS ?pos) WHERE {\n"
        f"VALUES ?p {{ {vals} }}\n"
        "?p wikibase:sitelinks ?sl. OPTIONAL{?p wdt:P569 ?birth}\n"
        'OPTIONAL{?p wdt:P1532 ?sp. ?sp rdfs:label ?sportLabel. FILTER(LANG(?sportLabel)="fr")}\n'
        'OPTIONAL{?p wdt:P27 ?ci. ?ci rdfs:label ?citLabel. FILTER(LANG(?citLabel)="fr")}\n'
        'OPTIONAL{?p wdt:P413 ?po. ?po rdfs:label ?posLabel. FILTER(LANG(?posLabel)="fr")}\n'
        'SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". ?p rdfs:label ?pLabel. }\n'
        "} GROUP BY ?p ?pLabel ?birth ?sl")


def q_pair(a: str, b: str, min_sitelinks: int) -> str:
    return (
        "SELECT ?p ?pLabel ?sl ?sA ?eA ?sB ?eB (COUNT(DISTINCT ?rA) AS ?refA) (COUNT(DISTINCT ?rB) AS ?refB) WHERE {\n"
        f"?p wdt:P106 wd:{FOOTBALLER}; wikibase:sitelinks ?sl. FILTER(?sl >= {min_sitelinks})\n"
        f"?p p:P54 ?a. ?a ps:P54 wd:{a}; wikibase:rank ?ra. FILTER(?ra != wikibase:DeprecatedRank)\n"
        f"?p p:P54 ?b. ?b ps:P54 wd:{b}; wikibase:rank ?rb. FILTER(?rb != wikibase:DeprecatedRank)\n"
        "OPTIONAL{?a pq:P580 ?sA} OPTIONAL{?a pq:P582 ?eA} OPTIONAL{?b pq:P580 ?sB} OPTIONAL{?b pq:P582 ?eB}\n"
        "OPTIONAL{?a prov:wasDerivedFrom ?rA} OPTIONAL{?b prov:wasDerivedFrom ?rB}\n"
        'SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". ?p rdfs:label ?pLabel. }\n'
        "} GROUP BY ?p ?pLabel ?sl ?sA ?eA ?sB ?eB ORDER BY DESC(?sl)")


# ------------------------------------------------------------------ accès
class Source:
    """Wikidata en direct (dossier=None) ou réponses enregistrées (dossier)."""

    def __init__(self, dossier: str | Path | None = None, pause: float = 1.0):
        self.dossier = Path(dossier) if dossier else None
        self.pause = pause
        self.calls = 0

    def _live(self, query: str) -> dict:
        last = None
        for i in range(3):
            if self.calls:
                time.sleep(self.pause)
            self.calls += 1
            try:
                r = requests.post(ENDPOINT, data={"query": query, "format": "json"},
                                  headers={"User-Agent": UA, "Accept": "application/sparql-results+json"},
                                  timeout=90)
                if r.status_code == 200:
                    return r.json()
                last = f"HTTP {r.status_code} : {r.text[:200]}"
                if r.status_code in (429, 503, 504):
                    time.sleep(10 * (i + 1))
                    continue
                break
            except (requests.RequestException, ValueError) as e:
                last = str(e)
                time.sleep(5 * (i + 1))
        raise SourceError(f"Wikidata ne répond pas ({last})")

    def _file(self, name: str) -> dict:
        f = self.dossier / name
        if not f.exists():
            raise SourceError(f"réponse enregistrée absente : {f.name}")
        return json.loads(f.read_text())

    def rows(self, query: str, saved: str) -> list[dict]:
        data = self._file(saved) if self.dossier else self._live(query)
        return (data.get("results") or {}).get("bindings") or []

    # --- lectures
    def pool(self, min_sitelinks: int, born_after: int) -> list[dict]:
        out = []
        for b in self.rows(q_pool(min_sitelinks, born_after), "pool.json"):
            out.append({"id": _qid(_v(b, "p")), "sitelinks": int(_v(b, "sl") or 0), "birth": _year(_v(b, "birth"))})
        return out

    def careers(self, ids: list[str]) -> dict[str, list[dict]]:
        out: dict[str, list[dict]] = {i: [] for i in ids}
        for b in self.rows(q_careers(ids), "career.json"):
            pid = _qid(_v(b, "p"))
            if pid not in out:
                continue
            out[pid].append({"club": _qid(_v(b, "club")), "label": _v(b, "clubLabel"),
                             "start": _year(_v(b, "start")), "end": _year(_v(b, "end")),
                             "types": set(_v(b, "types").split()), "refs": int(_v(b, "refs") or 0)})
        return out

    def infos(self, ids: list[str]) -> dict[str, dict]:
        out = {}
        for b in self.rows(q_infos(ids), "info.json"):
            pid = _qid(_v(b, "p"))
            if pid not in ids:
                continue
            split = lambda k: [x for x in _v(b, k).split("|") if x]  # noqa: E731
            name = _v(b, "pLabel")
            out[pid] = {"id": pid, "name": "" if re.fullmatch(r"Q\d+", name) else name, "birth": _year(_v(b, "birth")),
                        "sitelinks": int(_v(b, "sl") or 0), "sport": split("sport"), "cit": split("cit"),
                        "pos": split("pos")}
        return out

    def pair(self, a: str, b: str, min_sitelinks: int) -> list[dict]:
        rows = self.rows(q_pair(a, b, min_sitelinks), f"pair_{a}_{b}.json")
        out = []
        for r in rows:
            out.append({"id": _qid(_v(r, "p")), "name": _v(r, "pLabel"), "sitelinks": int(_v(r, "sl") or 0),
                        "a": (_year(_v(r, "sA")), _year(_v(r, "eA")), int(_v(r, "refA") or 0)),
                        "b": (_year(_v(r, "sB")), _year(_v(r, "eB")), int(_v(r, "refB") or 0))})
        return out


# ------------------------------------------------------------------ contrôles
def is_senior_club(sp: dict) -> bool:
    if sp["types"] & (NATIONALE | JEUNES):
        return False
    return not LABEL_JEUNES.search(sp["label"] or "")


def national_team(spells: list[dict]) -> str | None:
    """Pays de la sélection A, lu dans le nom de l'équipe (« équipe de France de football » -> « France »)."""
    names = set()
    for sp in spells:
        if sp["types"] & NATIONALE:
            m = re.match(r"^équipe (?:de la |de l'|du |des |d'|de )(.+?) de football$", sp["label"] or "")
            if m:
                names.add(m.group(1)[:1].upper() + m.group(1)[1:])
    return names.pop() if len(names) == 1 else None


def career(spells: list[dict], birth: int | None, this_year: int, ref_min: float = 0.5) -> tuple[list[dict] | None, str]:
    """Carrière en club vérifiée, ou (None, raison du refus)."""
    if not birth:
        return None, "année de naissance absente"
    clubs = []
    for sp in spells:
        if not is_senior_club(sp):
            continue
        if sp["start"] is not None and birth < sp["start"] < birth + AGE_MIN and sp["end"] is not None \
                and sp["end"] <= birth + AGE_MIN + 3:
            continue  # club de jeunes (arrivé avant 16 ans)
        if sp["start"] is None or sp["end"] is None:
            return None, f"passage sans date ({sp['label']})"
        if not (birth + AGE_MIN <= sp["start"] <= sp["end"] <= this_year) or sp["end"] - sp["start"] > 25:
            return None, f"dates impossibles ({sp['label']} {sp['start']}-{sp['end']})"
        if not sp["label"] or re.fullmatch(r"Q\d+", sp["label"]):
            return None, "club sans nom"
        clubs.append(dict(sp))
    if not clubs:
        return None, "aucun club senior"
    clubs.sort(key=lambda s: (s["start"], s["end"]))
    merged: list[dict] = []
    for sp in clubs:  # deux passages qui se suivent dans le même club = un seul
        if merged and merged[-1]["club"] == sp["club"] and sp["start"] <= merged[-1]["end"] + 1:
            merged[-1]["end"] = max(merged[-1]["end"], sp["end"])
            merged[-1]["refs"] += sp["refs"]
        else:
            merged.append(sp)
    if max(s["end"] for s in merged) > this_year - 2:
        return None, "carrière pas terminée depuis 2 ans (club actuel non vérifiable)"
    ratio = sum(1 for s in merged if s["refs"]) / len(merged)
    if ratio < ref_min:
        return None, f"trop peu de passages sourcés ({ratio:.0%})"
    return merged, ""


def country(info: dict, spells: list[dict]) -> str | None:
    """Pays sportif : P1532 (pays pour le sport) s'il est unique, sinon la sélection A."""
    if len(info.get("sport") or []) == 1:
        return info["sport"][0]
    return national_team(spells)


POSTES = [("gardien", "Gardien"), ("défenseur", "Défenseur"), ("arrière", "Défenseur"), ("libéro", "Défenseur"),
          ("milieu", "Milieu"), ("meneur", "Milieu"), ("ailier", "Attaquant"), ("attaquant", "Attaquant"),
          ("avant-centre", "Attaquant"), ("buteur", "Attaquant")]


def position(info: dict) -> str | None:
    """Poste simplifié, seulement s'il est sans ambiguïté (sinon pas d'indice sur le poste)."""
    found = set()
    for p in info.get("pos") or []:
        for key, gen in POSTES:
            if key in p.lower():
                found.add(gen)
                break
    if found == {"Milieu", "Attaquant"} and any("ailier" in p.lower() or "excentré" in p.lower() for p in info["pos"]):
        return None
    return found.pop() if len(found) == 1 else None
