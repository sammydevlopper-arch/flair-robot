"""Banque d'images du 2e compte : logo de chaque club + photos libres de ses joueurs clés, détourées.

- Logos : ceux que football-data.org fournit pour chaque équipe (servent à identifier le club).
- Joueurs : uniquement des photos de Wikimedia Commons sous licence libre (CC0, domaine public, CC BY, CC BY-SA),
  trouvées par l'image principale (P18) de la fiche Wikidata du joueur. Jamais de photo de presse.
  Le crédit (auteur, licence, lien) est gardé dans credits.json pour la légende des vidéos.
- Joueurs clés : effectif actuel (football-data.org), classés par notoriété (nombre de Wikipédias qui ont une page
  sur le joueur), attaquants et milieux d'abord.
- Détourage : rembg (licence MIT), modèle u2net_human_seg.

Usage : python banque/construire_banque.py PL PD SA ...   (écrit banque/logos/<id>.png et banque/joueurs/<id>/)
"""
from __future__ import annotations

import io
import json
import os
import re
import sys
import time
from pathlib import Path

import requests
from PIL import Image

RACINE = Path(__file__).resolve().parent
LOGOS, JOUEURS = RACINE / "logos", RACINE / "joueurs"
FD = "https://api.football-data.org/v4"
UA = {"User-Agent": "flair-robot-banque/1.1 (outil prive de montage video ; requetes lentes, 1 toutes les 3 s) python-requests"}
PAUSE_WIKI = float(os.environ.get("BANQUE_PAUSE", "3"))  # Wikimedia limite fortement les adresses de GitHub : on va doucement
LICENCES_OK = re.compile(r"^(cc0|public domain|pd|cc[ -]by(-sa)?[ -]?\d|cc by(-sa)? \d)", re.I)
PAR_CLUB = int(os.environ.get("BANQUE_PAR_CLUB", "3"))
TOKEN = os.environ.get("FOOTBALL_DATA_TOKEN", "")
_dernier = 0.0


def fd(path: str, params: dict | None = None) -> dict:
    global _dernier
    attente = 6.5 - (time.time() - _dernier)
    if attente > 0:
        time.sleep(attente)
    for _ in range(3):
        r = requests.get(FD + path, params=params, headers={"X-Auth-Token": TOKEN}, timeout=30)
        _dernier = time.time()
        if r.status_code == 429:
            time.sleep(61)
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError(f"football-data.org refuse {path}")


JOURNAL = RACINE / "journal.txt"


def noter(msg: str) -> None:
    print(msg, flush=True)
    with JOURNAL.open("a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + msg + "\n")


class Freine(RuntimeError):
    """Wikimedia refuse encore après de longues attentes : on n'enregistre pas un club à 0 photo pour autant."""


def wiki(url: str, params: dict) -> dict:
    for k in range(9):
        time.sleep(PAUSE_WIKI)
        r = SESSION.get(url, params=params | {"format": "json", "maxlag": 5}, timeout=30)
        if r.status_code in (429, 503):
            att = max(int(r.headers.get("Retry-After", "0") or 0), min(240, 15 * 2 ** k))
            noter(f"      Wikimedia {r.status_code}, attente {att} s")
            time.sleep(att)
            continue
        r.raise_for_status()
        return r.json()
    raise Freine("Wikimedia refuse toujours")


def logo(team: dict) -> str | None:
    url = team.get("crest")
    if not url:
        return None
    out = LOGOS / f"{team['id']}.png"
    if out.exists():
        return out.name
    r = requests.get(url, headers=UA, timeout=30)
    if not r.ok:
        return None
    data = r.content
    if url.lower().endswith(".svg") or b"<svg" in data[:400]:
        import cairosvg
        data = cairosvg.svg2png(bytestring=data, output_width=512)
    im = Image.open(io.BytesIO(data)).convert("RGBA")
    im.thumbnail((400, 400))
    LOGOS.mkdir(parents=True, exist_ok=True)
    im.save(out, optimize=True)
    return out.name


def ids_wikidata(nom: str) -> list[str]:
    s = wiki("https://www.wikidata.org/w/api.php", {"action": "wbsearchentities", "search": nom, "language": "en", "type": "item", "limit": 5})
    return [x["id"] for x in s.get("search", []) if re.search(r"football|soccer|futbol|calcia|fußball", (x.get("description") or ""), re.I)][:3]


def fiches_wikidata(noms: list[str]) -> dict[str, dict]:
    """Pour chaque nom, le footballeur le plus connu (notoriété = nombre de Wikipédias) et son image P18."""
    par_nom = {n: ids_wikidata(n) for n in noms}
    tous = sorted({i for v in par_nom.values() for i in v})
    ents: dict = {}
    for k in range(0, len(tous), 40):
        e = wiki("https://www.wikidata.org/w/api.php", {"action": "wbgetentities", "ids": "|".join(tous[k:k + 40]), "props": "claims|sitelinks",
                                                        "sitefilter": "enwiki|frwiki|eswiki|itwiki|dewiki|ptwiki|arwiki"})
        ents.update(e.get("entities") or {})
    out = {}
    for n, ids in par_nom.items():
        best = None
        for q in ids:
            ent = ents.get(q) or {}
            p18 = ent.get("claims", {}).get("P18") or []
            fichier = p18[0]["mainsnak"].get("datavalue", {}).get("value") if p18 else None
            sl = len(ent.get("sitelinks", {}))
            titre = (ent.get("sitelinks", {}).get("enwiki") or {}).get("title")
            if best is None or sl > best["sl"]:
                best = {"qid": q, "fichier": fichier, "sl": sl, "titre_en": titre}
        if best:
            best["notoriete"] = vues_recentes(best["titre_en"]) if best["titre_en"] else 0
            out[n] = best
    return out


def vues_recentes(titre: str) -> int:
    """Popularité actuelle : vues de la page Wikipédia anglaise sur les 30 derniers jours."""
    import datetime as dt
    from urllib.parse import quote
    fin = dt.date.today() - dt.timedelta(days=1)
    debut = fin - dt.timedelta(days=30)
    url = (f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/"
           f"{quote(titre.replace(' ', '_'), safe='')}/daily/{debut:%Y%m%d}/{fin:%Y%m%d}")
    try:
        r = SESSION.get(url, timeout=20)
        for k in range(3):
            if r.status_code != 429:
                break
            time.sleep(4 * (k + 1))
            r = SESSION.get(url, timeout=20)
        time.sleep(0.3)
        return sum(x.get("views", 0) for x in r.json().get("items", [])) if r.ok else 0
    except Exception:
        return 0


SESSION = requests.Session()
SESSION.headers.update(UA)


def qid_club(nom: str) -> str | None:
    s = wiki("https://www.wikidata.org/w/api.php", {"action": "wbsearchentities", "search": nom, "language": "en", "type": "item", "limit": 6})
    for x in s.get("search", []):
        if re.search(r"football club|association football|soccer|futbol|calcio|fußball", (x.get("description") or ""), re.I) and \
                not re.search(r"women|féminin|youth|reserve|under-", (x.get("description") or "") + x.get("label", ""), re.I):
            return x["id"]
    return None


def joueurs_club_sparql(qid: str) -> list[dict]:
    """Les joueurs actuellement liés au club sur Wikidata (une seule requête), avec image et page anglaise."""
    q = f"""SELECT ?p ?pLabel ?img ?sl ?en WHERE {{
      ?p p:P54 ?st. ?st ps:P54 wd:{qid}. FILTER NOT EXISTS {{ ?st pq:P582 ?fin }}
      ?p wdt:P106 wd:Q937857. ?p wikibase:sitelinks ?sl.
      OPTIONAL {{ ?p wdt:P18 ?img }}
      OPTIONAL {{ ?en schema:about ?p; schema:isPartOf <https://en.wikipedia.org/> }}
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
    }} ORDER BY DESC(?sl) LIMIT 40"""
    for k in range(5):
        r = SESSION.get("https://query.wikidata.org/sparql", params={"query": q, "format": "json"}, timeout=60)
        if r.status_code in (429, 503):
            att = int(r.headers.get("Retry-After", "0") or 0) or min(90, 8 * 2 ** k)
            noter(f"      SPARQL {r.status_code}, attente {att} s : {r.text[:160]!r}")
            time.sleep(att)
            continue
        r.raise_for_status()
        out, vus = [], set()
        for b in r.json()["results"]["bindings"]:
            img = b.get("img", {}).get("value", "")
            qp = b["p"]["value"].rsplit("/", 1)[-1]
            if qp in vus:  # une ligne par image ou par page : un joueur peut revenir plusieurs fois
                continue
            vus.add(qp)
            out.append({"qid": b["p"]["value"].rsplit("/", 1)[-1], "nom": b.get("pLabel", {}).get("value", ""),
                        "fichier": requests.utils.unquote(img.rsplit("/", 1)[-1]).replace("_", " ") if img else None,
                        "sl": int(b["sl"]["value"]),
                        "titre_en": requests.utils.unquote(b["en"]["value"].rsplit("/", 1)[-1]).replace("_", " ") if b.get("en") else None})
        time.sleep(1)
        return out
    return []


def _norm(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z ]", "", s)


def fiche_wikidata(nom: str) -> dict | None:
    """Le footballeur le plus connu portant ce nom, avec son image Commons (P18)."""
    s = wiki("https://www.wikidata.org/w/api.php", {"action": "wbsearchentities", "search": nom, "language": "en", "type": "item", "limit": 7})
    ids = [x["id"] for x in s.get("search", []) if re.search(r"football|soccer|futbol|calcia|fußball", (x.get("description") or ""), re.I)]
    if not ids:
        return None
    e = wiki("https://www.wikidata.org/w/api.php", {"action": "wbgetentities", "ids": "|".join(ids[:5]), "props": "claims|sitelinks"})
    best = None
    for q, ent in (e.get("entities") or {}).items():
        p18 = ent.get("claims", {}).get("P18") or []
        fichier = p18[0]["mainsnak"].get("datavalue", {}).get("value") if p18 else None
        n = len(ent.get("sitelinks", {}))
        if best is None or n > best["notoriete"]:
            best = {"qid": q, "fichier": fichier, "notoriete": n}
    return best


def photos_recentes(qid: str, n: int = 12) -> list[str]:
    """Fichiers Commons qui montrent ce joueur (déclaration « dépeint »), les plus récents d'abord."""
    d = wiki("https://commons.wikimedia.org/w/api.php", {"action": "query", "list": "search", "srnamespace": 6, "srlimit": n,
                                                         "srsearch": f"haswbstatement:P180={qid} filetype:bitmap", "srsort": "create_timestamp_desc"})
    fs = [x["title"].removeprefix("File:") for x in d.get("query", {}).get("search", [])]
    return [f for f in fs if "crop" in f.lower()] + [f for f in fs if "crop" not in f.lower()]


def image_libre(fichier: str) -> dict | None:
    r = images_libres([fichier])
    return r[0] if r else None


def images_libres(fichiers: list[str]) -> list[dict]:
    """Les fichiers sous licence libre et en hauteur, dans l'ordre donné (un seul appel pour toute la liste)."""
    if not fichiers:
        return []
    d = wiki("https://commons.wikimedia.org/w/api.php", {"action": "query", "titles": "|".join(f"File:{f}" for f in fichiers[:15]),
                                                         "prop": "imageinfo", "iiprop": "size|extmetadata",
                                                         "iiextmetadatafilter": "LicenseShortName|Artist|DateTimeOriginal|DateTime"})
    trouves = {}
    for page in (d.get("query", {}).get("pages") or {}).values():
        x = _info_libre(page)
        if x:
            trouves[page.get("title", "").removeprefix("File:").replace("_", " ")] = x
    ordre = [trouves[f.replace("_", " ")] for f in fichiers if f.replace("_", " ") in trouves]
    if ordre:  # adresse de la vignette seulement pour la photo retenue (une vignette coûte cher au serveur)
        u = wiki("https://commons.wikimedia.org/w/api.php", {"action": "query", "titles": f"File:{ordre[0]['fichier']}",
                                                             "prop": "imageinfo", "iiprop": "url", "iiurlwidth": 900})
        for page in (u.get("query", {}).get("pages") or {}).values():
            info = (page.get("imageinfo") or [{}])[0]
            ordre[0]["url"] = info.get("thumburl") or info.get("url")
            ordre[0]["page"] = info.get("descriptionurl")
    return [x for x in ordre[:1] if x.get("url")] + ordre[1:3]


def infos_groupees(fichiers: list[str]) -> dict[str, dict]:
    """Licence, taille et adresse de vignette de toutes ces images en un seul appel."""
    if not fichiers:
        return {}
    d = wiki("https://commons.wikimedia.org/w/api.php", {"action": "query", "titles": "|".join(f"File:{f}" for f in fichiers[:20]),
                                                         "prop": "imageinfo", "iiprop": "size|url|extmetadata", "iiurlwidth": 900,
                                                         "iiextmetadatafilter": "LicenseShortName|Artist|DateTimeOriginal|DateTime"})
    out = {}
    for page in (d.get("query", {}).get("pages") or {}).values():
        x = _info_libre(page)
        if x:
            info = (page.get("imageinfo") or [{}])[0]
            x["url"] = info.get("thumburl") or info.get("url")
            x["page"] = info.get("descriptionurl")
            out[x["fichier"].replace("_", " ")] = x
    return out


def _info_libre(page: dict) -> dict | None:
    fichier = page.get("title", "").removeprefix("File:")
    if True:
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        lic = (meta.get("LicenseShortName", {}).get("value") or "").strip()
        if not LICENCES_OK.search(lic):
            return None
        auteur = re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value") or "inconnu").strip()
        if info.get("width") and info.get("height") and info["height"] < info["width"] * 0.9:
            return None  # photo en largeur : souvent un groupe ou une action lointaine
        date = re.sub(r"<[^>]+>", "", meta.get("DateTimeOriginal", {}).get("value") or meta.get("DateTime", {}).get("value") or "")[:10]
        return {"url": None, "licence": lic, "auteur": auteur[:120], "page": None, "fichier": fichier, "date": date}


_rembg = None


def detourer(data: bytes) -> Image.Image:
    global _rembg
    from rembg import new_session, remove
    if _rembg is None:
        _rembg = new_session("u2net_human_seg")
    im = remove(Image.open(io.BytesIO(data)).convert("RGB"), session=_rembg)
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    if im.size[0] > im.size[1] * 1.05:
        raise ValueError("plusieurs personnes ou photo trop large")
    # garde le haut du corps (tête et épaules), comme sur la vidéo modèle
    w, h = im.size
    if h > w * 1.25:
        im = im.crop((0, 0, w, int(w * 1.25)))
    im.thumbnail((520, 650))
    return im


def club(team: dict, credits: dict) -> None:
    tid = str(team["id"])
    dossier = JOUEURS / tid
    if dossier.exists() and len(list(dossier.glob("*.webp"))) >= PAR_CLUB:
        return
    squad = team.get("squad") or fd(f"/teams/{tid}").get("squad", [])
    def groupe(poste: str) -> int:
        q = (poste or "").lower()
        if "goal" in q:
            return 3
        if any(w in q for w in ("offence", "forward", "wing", "striker", "attack")):
            return 0
        if "midfield" in q:
            return 1
        return 2
    choisis = [p for p in sorted(squad, key=lambda p: groupe(p.get("position"))) if groupe(p.get("position")) < 3]
    postes = {_norm(p["name"]): groupe(p.get("position")) for p in choisis}
    noms_effectif = set(postes)
    # nom de famille + initiale du prénom (évite de confondre deux joueurs qui ont le même nom)
    nom_famille = {(n.split()[-1], n.split()[0][0]): n for n in noms_effectif if len(n.split()) >= 2}
    cands = []
    qc = qid_club(team.get("name") or team.get("shortName"))
    sp = joueurs_club_sparql(qc) if qc else []
    sans_effectif = not noms_effectif  # football-data n'a pas l'effectif de certains clubs : on se fie à Wikidata
    for j in sp:
        n = _norm(j["nom"])
        cle = n if n in noms_effectif else (nom_famille.get((n.split()[-1], n.split()[0][0])) if len(n.split()) >= 2 else None)
        if not cle and not sans_effectif:  # pas dans l'effectif actuel de football-data : prêté, parti ou jeune
            continue
        g = postes[cle] if cle else 1
        if g == 3:
            continue
        j["notoriete"] = j["sl"] * 900  # nombre de Wikipédia qui ont une page sur lui (sans appel de plus)
        cands.append((j["notoriete"] * (1.5 if g == 0 else 1.2 if g == 1 else 1.0), j["nom"], j))
    if len(cands) < PAR_CLUB:  # secours : recherche nom par nom
        choisis = choisis[:12]
        fiches = fiches_wikidata([p["name"] for p in choisis])
        for p in choisis:
            f = fiches.get(p["name"])
            if f and all(f["qid"] != c[2]["qid"] for c in cands):
                g = groupe(p.get("position"))
                cands.append((f["notoriete"] * (1.5 if g == 0 else 1.2 if g == 1 else 1.0), p["name"], f))
    uniques, vus_q = [], set()
    for c in sorted(cands, key=lambda x: x[0], reverse=True):
        if c[2]["qid"] not in vus_q:
            vus_q.add(c[2]["qid"])
            uniques.append(c)
    cands = uniques
    dossier.mkdir(parents=True, exist_ok=True)
    gardes, manques = [], []
    tete = cands[: PAR_CLUB + 6]
    fiches_p18 = infos_groupees([c[2]["fichier"] for c in tete if c[2].get("fichier")])
    for _, nom, f in tete:
        if len(gardes) >= PAR_CLUB:
            break
        libres = [fiches_p18[f["fichier"].replace("_", " ")]] if f.get("fichier") and f["fichier"].replace("_", " ") in fiches_p18 else []
        if not libres and os.environ.get("BANQUE_RECHERCHE") == "1":  # recherche « dépeint » : coûteuse, désactivée par défaut
            libres = images_libres(photos_recentes(f["qid"]))
        img, im = None, None
        for k, cand in enumerate(libres):
            if not cand.get("url"):
                u = images_libres([cand["fichier"]])
                cand = u[0] if u else cand
            if not cand.get("url"):
                continue
            try:
                time.sleep(2)
                r = requests.get(cand["url"], headers=UA, timeout=60)
                r.raise_for_status()
                im, img = detourer(r.content), cand
                break
            except Exception as e:
                print(f"    {nom} : photo {k + 1} ignorée ({e})", flush=True)
        if im is None:
            manques.append(nom)
            continue
        fichier = f"{len(gardes) + 1}.webp"
        im.save(dossier / fichier, "WEBP", quality=82, method=6)
        gardes.append({"joueur": nom, "fichier": fichier, **{k: img[k] for k in ("licence", "auteur", "page", "date")}})
        print(f"    {nom} ({img['licence']}, {img['date']})", flush=True)
    # Ne jamais perdre de photos : si Wikimedia freine (429) et qu'on en trouve moins qu'avant, on garde les anciennes
    # dont le fichier n'a pas été remplacé (seuls 1.webp … N.webp sont réécrits).
    avant = (credits.get(tid) or {}).get("joueurs") or []
    noms = {g["joueur"] for g in gardes}
    gardes += [j for j in avant[len(gardes):] if j["joueur"] not in noms and (dossier / j["fichier"]).exists()]
    credits[tid] = {"club": team.get("shortName") or team.get("name"), "joueurs": gardes, "sans_photo_libre": manques}


def pousser(message: str) -> None:
    """Enregistre ce qui est fait sur la branche (si on tourne dans GitHub Actions), pour ne rien perdre."""
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    import subprocess
    br = os.environ.get("GITHUB_REF_NAME", "")
    subprocess.run("git add banque/logos banque/joueurs banque/credits.json banque/clubs.json banque/journal.txt", shell=True)
    if subprocess.run("git diff --cached --quiet", shell=True).returncode == 0:
        return
    subprocess.run(["git", "commit", "-qm", message])
    for _ in range(3):
        if subprocess.run(f"git pull --rebase -q origin {br} && git push -q origin HEAD:{br}", shell=True).returncode == 0:
            return
        time.sleep(5)


def main() -> None:
    codes = []
    for x in sys.argv[1:]:  # « # » commence un commentaire dans banque/lancer.txt
        if x.startswith("#"):
            break
        codes.append(x)
    codes = codes or ["PL"]
    credits_f = RACINE / "credits.json"
    credits = json.loads(credits_f.read_text()) if credits_f.exists() else {}
    index_f = RACINE / "clubs.json"
    index = json.loads(index_f.read_text()) if index_f.exists() else {}
    for code in codes:
        teams = fd(f"/competitions/{code}/teams").get("teams", [])
        print(f"{code} : {len(teams)} clubs (effectif fourni : {bool(teams and teams[0].get('squad'))})", flush=True)
        for n, t in enumerate(teams, 1):
            debut = time.time()
            print(f"  {t.get('shortName')}", flush=True)
            try:
                lg = logo(t)
            except Exception as e:
                lg = None
                print(f"    logo ignoré ({e})", flush=True)
            index[str(t["id"])] = {"nom": t.get("shortName") or t.get("name"), "tla": t.get("tla"), "logo": lg,
                                   "couleurs": t.get("clubColors")}
            try:
                club(t, credits)
            except Freine:
                noter(f"  {t.get('shortName')} : Wikimedia refuse encore, club laissé pour le prochain passage")
                time.sleep(300)
            except Exception as e:
                print(f"    joueurs ignorés ({e})", flush=True)
            credits_f.write_text(json.dumps(credits, ensure_ascii=False, indent=1))
            index_f.write_text(json.dumps(index, ensure_ascii=False, indent=1))
            noter(f"  {t.get('shortName')} : {len((credits.get(str(t['id'])) or {}).get('joueurs', []))} photos ({time.time() - debut:.0f} s)")
            if n % 4 == 0 or n == len(teams):
                pousser(f"Banque d'images : {code} ({n}/{len(teams)} clubs)")


if __name__ == "__main__":
    main()
