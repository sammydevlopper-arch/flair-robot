"""Publication via l'API publique de Postiz (docs.postiz.com/public-api).

Appelé par publisher.py une fois que tous les contrôles automatiques sont passés.
  GET  /integrations   comptes reliés à Postiz
  POST /upload         envoi de la vidéo (la vidéo n'est visible nulle part tant qu'aucun post ne l'utilise)
  POST /posts          création du post, type « now » = publié tout de suite sur chaque compte choisi
  GET  /posts          état de chaque post (QUEUE, PUBLISHED, ERROR) pour les contrôles après envoi
Limite Postiz : 30 requêtes par heure ; le robot en fait 3 ou 4 par vidéo.
"""
from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

import requests

from . import config, guard


class PostizError(RuntimeError):
    pass


class Refused(PostizError):
    """Refus définitif (format de paris, mot interdit) : inutile de réessayer."""


def _headers() -> dict:
    if not config.POSTIZ_API_KEY:
        raise PostizError("secret POSTIZ_API_KEY absent")
    return {"Authorization": config.POSTIZ_API_KEY}


def _check(r: requests.Response) -> object:
    if r.status_code >= 300:
        raise PostizError(f"Postiz a répondu {r.status_code} : {r.text[:300]}")
    try:
        return r.json()
    except ValueError:
        return {}


def integrations() -> list[dict]:
    r = requests.get(f"{config.POSTIZ_API_URL}/integrations", headers=_headers(), timeout=60)
    return _check(r)


def upload(path: Path) -> dict:
    """Envoie la vidéo dans la médiathèque Postiz et renvoie {id, path}."""
    with path.open("rb") as f:
        r = requests.post(f"{config.POSTIZ_API_URL}/upload", headers=_headers(),
                          files={"file": (path.name, f, "video/mp4")}, timeout=600)
    j = _check(r)
    if not isinstance(j, dict) or not j.get("path"):
        raise PostizError(f"envoi de la vidéo sans adresse en retour : {str(j)[:200]}")
    return {"id": j.get("id", ""), "path": j["path"]}


def _yt_title(caps: dict) -> str:
    t = caps.get("youtube_title") or "Le Flair Foot"
    return t[:100] if len(t) >= 2 else "Le Flair Foot"


def _hashtags(text: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r"#(\w+)", text)))


def entry(integ: dict, media: dict, caps: dict) -> dict | None:
    """Un post pour un compte : texte + vidéo + réglages propres à la plateforme.
    Renvoie None si la plateforme n'est pas prévue (ou pas publiable en mode test)."""
    kind = integ.get("identifier", "")
    image = [{"id": media.get("id", ""), "path": media["path"]}]
    title_plain = _yt_title(caps).replace("#shorts", "").strip()
    if kind == "tiktok":
        text = caps["tiktok"]
        settings = {
            "__type": "tiktok",
            "title": title_plain[:90],
            "privacy_level": "SELF_ONLY" if config.TEST_PRIVE else "PUBLIC_TO_EVERYONE",
            "duet": False, "stitch": False, "comment": True, "autoAddMusic": "no",
            "brand_content_toggle": False, "brand_organic_toggle": False,
            "video_made_with_ai": config.LABEL_IA,
            "content_posting_method": "DIRECT_POST",   # UPLOAD ne publierait pas (brouillon dans l'appli)
        }
    elif kind == "youtube":
        text = caps["youtube_description"]
        settings = {
            "__type": "youtube", "title": _yt_title(caps),
            "type": "private" if config.TEST_PRIVE else "public",
            "selfDeclaredMadeForKids": "no", "made_with_ai": config.LABEL_IA,
            "tags": [{"value": t, "label": t} for t in _hashtags(caps["youtube_description"])[:12]],
        }
    elif kind in ("instagram", "instagram-standalone"):
        if config.TEST_PRIVE:
            return None
        text = caps["instagram"]
        settings = {"__type": kind, "post_type": "post", "is_trial_reel": False,
                    "collaborators": [], "made_with_ai": config.LABEL_IA}
    elif kind == "facebook":
        if config.TEST_PRIVE:
            return None
        text = caps["facebook"]
        settings = {"__type": "facebook", "post_type": "post", "title": title_plain}
    else:
        return None
    return {"integration": {"id": integ["id"]}, "value": [{"content": text, "image": image}],
            "settings": settings}


def build_request(media: dict, caps: dict, integs: list[dict]) -> tuple[dict, list[str]]:
    """Corps de POST /posts pour les comptes donnés, et la liste des comptes laissés de côté."""
    posts, skipped = [], []
    for i in integs:
        e = entry(i, media, caps)
        if e is None:
            skipped.append(f"{i.get('identifier')} ({i.get('name')})")
        else:
            posts.append(e)
    body = {"type": "now", "date": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            "shortLink": False, "tags": [], "posts": posts}
    return body, skipped


def chosen_integrations() -> tuple[list[dict], list[str]]:
    """Comptes de POSTIZ_CANAUX actifs dans Postiz, et les remarques sur les autres."""
    if not config.POSTIZ_CANAUX:
        raise PostizError("variable POSTIZ_CANAUX vide : aucun compte choisi")
    known = {i["id"]: i for i in integrations()}
    notes = [f"compte {c} inconnu de Postiz" for c in config.POSTIZ_CANAUX if c not in known]
    notes += [f"compte {known[c].get('name')} ({known[c].get('identifier')}) désactivé dans Postiz"
              for c in config.POSTIZ_CANAUX if c in known and known[c].get("disabled")]
    chosen = [known[c] for c in config.POSTIZ_CANAUX if c in known and not known[c].get("disabled")]
    if not chosen:
        raise PostizError("aucun des comptes de POSTIZ_CANAUX n'est actif dans Postiz")
    return chosen, notes


def create_posts(media: dict, caps: dict, integs: list[dict]) -> tuple[list[dict], list[str]]:
    """Publie tout de suite sur les comptes donnés. Renvoie ([{integration, platform, name, postId}], ignorés)."""
    if guard.check(caps):
        raise Refused(f"mots interdits dans les légendes : {guard.check(caps)}")
    body, skipped = build_request(media, caps, integs)
    if not body["posts"]:
        return [], skipped
    r = requests.post(f"{config.POSTIZ_API_URL}/posts", headers={**_headers(), "Content-Type": "application/json"},
                      json=body, timeout=120)
    res = _check(r)
    by_id = {i["id"]: i for i in integs}
    ids = {}
    for x in res if isinstance(res, list) else []:
        integ = x.get("integration")
        integ = integ.get("id") if isinstance(integ, dict) else integ
        ids[integ] = x.get("postId") or x.get("id")
    out = []
    for p in body["posts"]:
        iid = p["integration"]["id"]
        out.append({"integration": iid, "platform": p["settings"]["__type"], "name": by_id[iid].get("name"),
                    "postId": ids.get(iid), "state": "QUEUE", "tries": 1, "error": None, "url": None})
    return out, skipped


def list_posts(start: dt.datetime, end: dt.datetime) -> list[dict]:
    fmt = "%Y-%m-%dT%H:%M:%S.000Z"
    r = requests.get(f"{config.POSTIZ_API_URL}/posts", headers=_headers(), timeout=60,
                     params={"startDate": start.astimezone(dt.timezone.utc).strftime(fmt),
                             "endDate": end.astimezone(dt.timezone.utc).strftime(fmt)})
    j = _check(r)
    return j.get("posts", []) if isinstance(j, dict) else (j or [])
