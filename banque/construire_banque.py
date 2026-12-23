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
UA = {"User-Agent": "flair-robot-banque/1.0 (outil de montage video ; github actions)"}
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


def wiki(url: str, params: dict) -> dict:
    for k in range(3):
        r = requests.get(url, params=params | {"format": "json"}, headers=UA, timeout=30)
        if r.status_code in (429, 503):
            time.sleep(5 * (k + 1))
            continue
        r.raise_for_status()
        time.sleep(0.3)
        return r.json()
    return {}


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
    im.thumbnail((512, 512))
    LOGOS.mkdir(parents=True, exist_ok=True)
    im.save(out, optimize=True)
    return out.name


def fiche_wikidata(nom: str) -> dict | None:
    """Le footballeur le plus connu portant ce nom, avec son image Commons (P18)."""
    s = wiki("https://www.wikidata.org/w/api.php", {"action": "wbsearchentities", "search": nom, "language": "en", "type": "item", "limit": 7})
    ids = [x["id"] for x in s.get("search", []) if re.search(r"football|soccer|futbol|calcia|fußball", (x.get("description") or ""), re.I)]
    if not ids:
        return None
    e = wiki("https://www.wikidata.org/w/api.php", {"action": "wbgetentities", "ids": "|".join(ids[:5]), "props": "claims|sitelinks"})
    best = None
    for q, ent in (e.get("entities") or {}).items():
        p18 = ent.get("claims", {}).get("P18")
        if not p18:
            continue
        fichier = p18[0]["mainsnak"].get("datavalue", {}).get("value")
        n = len(ent.get("sitelinks", {}))
        if fichier and (best is None or n > best["notoriete"]):
            best = {"qid": q, "fichier": fichier, "notoriete": n}
    return best


def image_libre(fichier: str) -> dict | None:
    d = wiki("https://commons.wikimedia.org/w/api.php", {"action": "query", "titles": f"File:{fichier}", "prop": "imageinfo",
                                                         "iiprop": "url|extmetadata", "iiurlwidth": 900})
    for page in (d.get("query", {}).get("pages") or {}).values():
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        lic = (meta.get("LicenseShortName", {}).get("value") or "").strip()
        if not LICENCES_OK.search(lic):
            return None
        auteur = re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value") or "inconnu").strip()
        return {"url": info.get("thumburl") or info.get("url"), "licence": lic, "auteur": auteur[:120],
                "page": info.get("descriptionurl"), "fichier": fichier}
    return None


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
    # garde le haut du corps (tête et épaules), comme sur la vidéo modèle
    w, h = im.size
    if h > w * 1.25:
        im = im.crop((0, 0, w, int(w * 1.25)))
    im.thumbnail((640, 800))
    return im


def club(team: dict, credits: dict) -> None:
    tid = str(team["id"])
    dossier = JOUEURS / tid
    if dossier.exists() and len(list(dossier.glob("*.png"))) >= PAR_CLUB:
        return
    squad = team.get("squad") or fd(f"/teams/{tid}").get("squad", [])
    ordre = {"Offence": 0, "Midfield": 1, "Defence": 2, "Goalkeeper": 3}
    cands = []
    for p in squad:
        poste = p.get("position") or ""
        groupe = next((v for k, v in ordre.items() if k.lower() in poste.lower()), 2 if "Back" in poste else 1)
        if groupe == 3:
            continue
        f = fiche_wikidata(p["name"])
        if f:
            cands.append((f["notoriete"] + (8 if groupe == 0 else 4 if groupe == 1 else 0), p["name"], f))
    cands.sort(reverse=True)
    dossier.mkdir(parents=True, exist_ok=True)
    gardes = []
    for _, nom, f in cands:
        if len(gardes) >= PAR_CLUB:
            break
        img = image_libre(f["fichier"])
        if not img:
            continue
        try:
            r = requests.get(img["url"], headers=UA, timeout=60)
            r.raise_for_status()
            im = detourer(r.content)
        except Exception as e:
            print(f"    {nom} : image ignorée ({e})", flush=True)
            continue
        fichier = f"{len(gardes) + 1}.png"
        im.save(dossier / fichier, optimize=True)
        gardes.append({"joueur": nom, "fichier": fichier, **{k: img[k] for k in ("licence", "auteur", "page")}})
        print(f"    {nom} ({img['licence']})", flush=True)
    credits[tid] = {"club": team.get("shortName") or team.get("name"), "joueurs": gardes}


def main() -> None:
    codes = sys.argv[1:] or ["PL"]
    credits_f = RACINE / "credits.json"
    credits = json.loads(credits_f.read_text()) if credits_f.exists() else {}
    index_f = RACINE / "clubs.json"
    index = json.loads(index_f.read_text()) if index_f.exists() else {}
    for code in codes:
        teams = fd(f"/competitions/{code}/teams").get("teams", [])
        print(f"{code} : {len(teams)} clubs", flush=True)
        for t in teams:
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
            except Exception as e:
                print(f"    joueurs ignorés ({e})", flush=True)
            credits_f.write_text(json.dumps(credits, ensure_ascii=False, indent=1))
            index_f.write_text(json.dumps(index, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
