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

from urllib.parse import unquote

import requests

ENDPOINT = "https://query.wikidata.org/sparql"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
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
        'SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,mul,en". ?club rdfs:label ?clubLabel. }\n'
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
        'SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,mul,en". ?p rdfs:label ?pLabel. }\n'
        "} GROUP BY ?p ?pLabel ?birth ?sl")


def q_clubs(clubs: list[str], min_sitelinks: int) -> str:
    """Joueurs passés par TOUS les clubs donnés (2 ou 3), avec dates et nombre de sources de chaque passage."""
    L = "ABCDE"[: len(clubs)]
    sel = " ".join(f"?s{x} ?e{x}" for x in L) + " " + " ".join(f"(COUNT(DISTINCT ?r{x}) AS ?ref{x})" for x in L)
    body = "".join(f"?p p:P54 ?c{x}. ?c{x} ps:P54 wd:{c}; wikibase:rank ?k{x}. FILTER(?k{x} != wikibase:DeprecatedRank)\n"
                   f"OPTIONAL{{?c{x} pq:P580 ?s{x}}} OPTIONAL{{?c{x} pq:P582 ?e{x}}} OPTIONAL{{?c{x} prov:wasDerivedFrom ?r{x}}}\n"
                   for x, c in zip(L, clubs))
    group = " ".join(f"?s{x} ?e{x}" for x in L)
    return (f"SELECT ?p ?pLabel ?sl {sel} WHERE {{\n"
            f"?p wdt:P106 wd:{FOOTBALLER}; wikibase:sitelinks ?sl. FILTER(?sl >= {min_sitelinks})\n{body}"
            'SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,mul,en". ?p rdfs:label ?pLabel. }\n'
            f"}} GROUP BY ?p ?pLabel ?sl {group} ORDER BY DESC(?sl)")


def q_editions(comps: list[str]) -> str:
    vals = " ".join("wd:" + c for c in comps)
    return (
        "SELECT ?ed ?edLabel ?comp ?date ?win ?winLabel (COUNT(DISTINCT ?ref) AS ?refs) WHERE {\n"
        f"VALUES ?comp {{ {vals} }}\n"
        "?ed wdt:P3450 ?comp. ?ed p:P1346 ?st. ?st ps:P1346 ?win. FILTER NOT EXISTS { ?st pq:P642 ?x }\n"
        "OPTIONAL{?ed wdt:P585 ?d1} OPTIONAL{?ed wdt:P580 ?d2} BIND(COALESCE(?d1,?d2) AS ?date)\n"
        "OPTIONAL{?st prov:wasDerivedFrom ?ref}\n"
        'SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,mul,en". ?ed rdfs:label ?edLabel. '
        "?win rdfs:label ?winLabel. }\n"
        "} GROUP BY ?ed ?edLabel ?comp ?date ?win ?winLabel ORDER BY ?comp ?date")


def q_comp_starts(comps: list[str]) -> str:
    vals = " ".join("wd:" + c for c in comps)
    return f"SELECT ?comp ?start WHERE {{ VALUES ?comp {{ {vals} }} ?comp wdt:P571 ?start }}"


def q_ballon_or() -> str:
    return ("SELECT ?p ?pLabel ?year (COUNT(DISTINCT ?ref) AS ?refs) WHERE {\n"
            "?p p:P166 ?st; wdt:P21 wd:Q6581097. ?st ps:P166 wd:Q166177; pq:P585 ?t. BIND(YEAR(?t) AS ?year)\n"
            "OPTIONAL{?st prov:wasDerivedFrom ?ref}\n"
            'SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,mul,en". ?p rdfs:label ?pLabel. }\n'
            "} GROUP BY ?p ?pLabel ?year ORDER BY ?year")


def q_images(ids: list[str]) -> str:
    vals = " ".join("wd:" + i for i in ids)
    return (f"SELECT ?p ?pLabel ?img WHERE {{ VALUES ?p {{ {vals} }}\nOPTIONAL {{ ?p wdt:P18 ?img }}\n"
            'SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,mul,en". ?p rdfs:label ?pLabel. } }')


def q_pair(a: str, b: str, min_sitelinks: int) -> str:
    return q_clubs([a, b], min_sitelinks)


# ------------------------------------------------------------------ accès
class Source:
    """Wikidata en direct (dossier=None) ou réponses enregistrées (dossier)."""

    def __init__(self, dossier: str | Path | None = None, pause: float = 1.0):
        self.dossier = Path(dossier) if dossier else None
        self.pause = pause
        self.calls = 0
        self.echecs = 0  # requêtes échouées d'affilée : au-delà de 3, Wikidata est considéré hors service

    def _live(self, query: str) -> dict:
        if self.echecs >= 3:
            raise SourceError("Wikidata hors service pour ce passage (3 échecs d'affilée)")
        try:
            data = self._live_once(query)
        except SourceError:
            self.echecs += 1
            raise
        self.echecs = 0
        return data

    def _live_once(self, query: str) -> dict:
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

    def clubs(self, clubs: list[str], min_sitelinks: int) -> list[dict]:
        """Joueurs passés par tous ces clubs. spells = [(début, fin, nb de sources)] dans l'ordre des clubs."""
        saved = (f"pair_{clubs[0]}_{clubs[1]}.json" if len(clubs) == 2 else "clubs_" + "_".join(clubs) + ".json")
        rows = self.rows(q_clubs(clubs, min_sitelinks), saved)
        out = []
        for r in rows:
            spells = [(_year(_v(r, f"s{x}")), _year(_v(r, f"e{x}")), int(_v(r, f"ref{x}") or 0))
                      for x in "ABCDE"[: len(clubs)]]
            out.append({"id": _qid(_v(r, "p")), "name": _v(r, "pLabel"), "sitelinks": int(_v(r, "sl") or 0),
                        "spells": spells, "a": spells[0], "b": spells[1]})
        return out

    def pair(self, a: str, b: str, min_sitelinks: int) -> list[dict]:
        return self.clubs([a, b], min_sitelinks)

    # --- histoire du foot
    def editions(self, comps: list[str]) -> list[dict]:
        out = []
        for b in self.rows(q_editions(comps), "editions.json"):
            out.append({"comp": _qid(_v(b, "comp")), "edition": _qid(_v(b, "ed")), "label": _v(b, "edLabel"),
                        "year": _year(_v(b, "date")), "winner": _qid(_v(b, "win")), "winner_label": _v(b, "winLabel"),
                        "refs": int(_v(b, "refs") or 0)})
        return out

    def comp_starts(self, comps: list[str]) -> dict[str, int]:
        return {_qid(_v(b, "comp")): _year(_v(b, "start")) for b in self.rows(q_comp_starts(comps), "competitions.json")
                if _v(b, "start")}

    def ballon_or(self) -> list[dict]:
        return [{"id": _qid(_v(b, "p")), "name": _v(b, "pLabel"), "year": int(_v(b, "year") or 0),
                 "refs": int(_v(b, "refs") or 0)} for b in self.rows(q_ballon_or(), "ballon_or.json")]

    # --- photos libres
    def images(self, ids: list[str]) -> dict[str, list[str]]:
        """Fichiers Wikimedia Commons (propriété P18) de chaque joueur."""
        out: dict[str, list[str]] = {}
        for b in self.rows(q_images(ids), "images.json"):
            img = _v(b, "img")
            if img:
                out.setdefault(_qid(_v(b, "p")), []).append(unquote(img.split("Special:FilePath/")[-1]))
        return out

    def commons(self, files: list[str]) -> dict[str, dict]:
        """Licence, auteur et vignette de chaque fichier Commons (API imageinfo / extmetadata)."""
        if self.dossier:
            data = self._file("commons.json")
        else:
            r = requests.get(COMMONS_API, params={"action": "query", "format": "json", "prop": "imageinfo",
                                                  "iiprop": "url|extmetadata", "iiurlwidth": 600,
                                                  "titles": "|".join("File:" + f for f in files)},
                             headers={"User-Agent": UA}, timeout=60)
            if r.status_code != 200:
                raise SourceError(f"Commons HTTP {r.status_code}")
            data = r.json()
        out = {}
        for page in ((data.get("query") or {}).get("pages") or {}).values():
            info = (page.get("imageinfo") or [{}])[0]
            meta = {k: (v or {}).get("value", "") for k, v in (info.get("extmetadata") or {}).items()}
            out[page.get("title", "").removeprefix("File:")] = {"thumb": info.get("thumburl", ""), **meta}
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


# ------------------------------------------------------------------ photos libres
# Licences qui permettent l'usage commercial (réseaux monétisés) : domaine public, CC0, CC BY, CC BY-SA.
LICENCE_OK = re.compile(r"^(cc0|pd([-_].*)?|public domain|cc-by-\d(\.\d)?(-[a-z]+)?|cc-by-sa-\d(\.\d)?(-[a-z]+)?)$")


def _plain(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html or "")).replace("©", "").strip()


def photo_ok(meta: dict) -> tuple[bool, str]:
    """Photo utilisable ? Licence libre (usage commercial permis), aucune restriction signalée par Commons
    (droit à l'image, marque…), auteur connu si l'attribution est exigée."""
    lic = (meta.get("License") or "").strip().lower()
    if not LICENCE_OK.match(lic):
        return False, f"licence non retenue ({lic or 'inconnue'})"
    if (meta.get("Restrictions") or "").strip():
        return False, f"restriction signalée ({meta['Restrictions']})"
    if not meta.get("thumb"):
        return False, "pas de vignette"
    if meta.get("AttributionRequired", "").lower() == "true" and not credit_author(meta):
        return False, "auteur inconnu alors que le crédit est obligatoire"
    return True, ""


def credit_author(meta: dict) -> str:
    return _plain(meta.get("Attribution") or meta.get("Artist") or "")[:60]


def credit(meta: dict) -> str:
    """Crédit à afficher (écran et légende) : « Photo : Auteur, CC BY-SA 4.0, Wikimedia Commons »."""
    author = credit_author(meta)
    lic = meta.get("LicenseShortName") or meta.get("License") or ""
    return ", ".join(x for x in (f"Photo : {author}" if author else "Photo", lic, "Wikimedia Commons") if x)
