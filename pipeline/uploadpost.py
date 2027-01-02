"""Publication via l'API d'Upload-Post (docs.upload-post.com), lue le 21 déc. 2026.

  GET  /api/uploadposts/users          profils et comptes reliés (TikTok, YouTube, Instagram, Facebook)
  POST /api/upload                     envoi de la vidéo + légendes, en arrière-plan (async_upload)
  GET  /api/uploadposts/status         résultat réseau par réseau (request_id)
  POST /api/uploadposts/posts/retry    nouvel essai des réseaux en échec, sans renvoyer le fichier

Un « profil » Upload-Post = un concept (Le Flair Foot), avec un compte par réseau.
Appelé par publisher.py une fois que tous les contrôles automatiques sont passés.
"""
from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

import requests

from . import config, guard

RESEAUX = ("tiktok", "youtube", "instagram", "facebook")
# Refus qu'un nouvel essai ne corrige pas (TikTok demande de ne pas renvoyer un post jugé à risque).
SANS_NOUVEL_ESSAI = ("spam_risk", "content_rejected", "account_restricted", "banned", "privacy_unavailable",
                     "reauth", "profile_platform", "not_configured", "invalid_parameter", "free plan",
                     "commercial_disclosure")


# Limite quotidienne d'envois YouTube partagée par tous les clients d'Upload-Post (mail du 22 déc. 2026) :
# réessayer avant sa remise à zéro (minuit heure du Pacifique) ne sert à rien.
LIMITE_JOUR = ("daily upload limit", "uploadlimitexceeded", "quota exceeded", "quotaexceeded")
MARGE_REMISE = dt.timedelta(minutes=10)


def daily_limit(error: str) -> bool:
    e = (error or "").lower()
    return any(k in e for k in LIMITE_JOUR)


def limit_reset(error: str, now: dt.datetime) -> dt.datetime:
    """Heure (UTC) où un nouvel essai a des chances de passer : l'heure donnée dans le message
    d'Upload-Post (« resets at ... (2026-12-23 08:00 UTC) »), sinon le prochain 8h00 UTC, plus une marge."""
    m = re.search(r"(\d{4}-\d{2}-\d{2})[ T](\d{2}):(\d{2}) ?UTC", error or "")
    if m:
        t = dt.datetime.fromisoformat(f"{m[1]}T{m[2]}:{m[3]}:00+00:00")
    else:
        t = now.astimezone(dt.timezone.utc).replace(hour=8, minute=0, second=0, microsecond=0)
        if t <= now:
            t += dt.timedelta(days=1)
    return t + MARGE_REMISE


class UploadPostError(RuntimeError):
    pass


class Refused(UploadPostError):
    """Refus définitif avant envoi (mot interdit) : inutile de réessayer."""


def _headers() -> dict:
    if not config.UPLOADPOST_API_KEY:
        raise UploadPostError("secret UPLOADPOST_API_KEY absent")
    return {"Authorization": f"Apikey {config.UPLOADPOST_API_KEY}"}


def _check(r: requests.Response) -> dict:
    try:
        j = r.json()
    except ValueError:
        j = {}
    if r.status_code >= 300:
        msg = (j.get("message") or j.get("error") or r.text[:300]) if isinstance(j, dict) else r.text[:300]
        code = j.get("error_code") if isinstance(j, dict) else None
        raise UploadPostError(f"Upload-Post a répondu {r.status_code} : {msg}" + (f" ({code})" if code else ""))
    return j if isinstance(j, dict) else {}


def profiles() -> list[dict]:
    r = requests.get(f"{config.UPLOADPOST_API_URL}/uploadposts/users", headers=_headers(), timeout=60)
    return _check(r).get("profiles", [])


def accounts(profile: str) -> tuple[dict, list[str]]:
    """Comptes utilisables du profil {réseau: infos} et les remarques sur les autres."""
    prof = next((p for p in profiles() if p.get("username") == profile), None)
    if prof is None:
        raise UploadPostError(f"profil « {profile} » introuvable chez Upload-Post")
    social = prof.get("social_accounts") or {}
    usable, notes = {}, []
    wanted = config.UPLOADPOST_RESEAUX or list(RESEAUX)
    for net in wanted:
        acc = social.get(net)
        if not acc or not isinstance(acc, dict):
            notes.append(f"{net} : aucun compte relié au profil")
        elif acc.get("reauth_required"):
            notes.append(f"{net} : compte à reconnecter dans Upload-Post")
        else:
            usable[net] = acc
    if config.TEST_PRIVE:
        for net in ("instagram", "facebook"):
            if usable.pop(net, None) is not None:
                notes.append(f"{net} : rien en mode test (pas de vidéo privée possible)")
        tt = usable.get("tiktok")
        if tt is not None and "video_privacy" not in (tt.get("capabilities") or []):
            usable.pop("tiktok")  # sans cette capacité, TikTok publierait en public malgré SELF_ONLY
            notes.append("tiktok : rien en mode test (la connexion ne permet pas une vidéo privée)")
    return usable, notes


def _tags(text: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r"#(\w+)", text)))[:12]


def fields(caps: dict, nets: list[str], profile: str, rid: str) -> list[tuple[str, str]]:
    """Champs du formulaire POST /api/upload (noms exacts de la doc Upload-Post)."""
    ia = "true" if config.LABEL_IA else "false"
    yt_title = (caps.get("youtube_title") or "Le Flair Foot")[:100]
    plain = yt_title.replace("#shorts", "").strip()
    f = [("user", profile), ("title", plain), ("async_upload", "true"), ("request_id", rid),
         ("external_id", rid)]
    f += [("platform[]", n) for n in nets]
    if "tiktok" in nets:
        f += [("tiktok_title", caps["tiktok"][:2200]), ("post_mode", "DIRECT_POST"),
              ("privacy_level", "SELF_ONLY" if config.TEST_PRIVE else "PUBLIC_TO_EVERYONE"),
              ("disable_comment", "false"), ("is_aigc", ia)]
    if "youtube" in nets:
        f += [("youtube_title", yt_title), ("youtube_description", caps["youtube_description"]),
              ("privacyStatus", "private" if config.TEST_PRIVE else "public"), ("categoryId", "17"),
              ("selfDeclaredMadeForKids", "false"), ("containsSyntheticMedia", ia)]
        f += [("tags[]", t) for t in _tags(caps["youtube_description"])]
    if "instagram" in nets:
        f += [("instagram_description", caps["instagram"]), ("media_type", "REELS"), ("is_ai_generated", ia)]
    if "facebook" in nets:
        f += [("facebook_title", plain), ("facebook_description", caps["facebook"]),
              ("facebook_media_type", "REELS"), ("facebook_is_ai_generated", ia)]
        if config.UPLOADPOST_PAGE_FB:
            f.append(("facebook_page_id", config.UPLOADPOST_PAGE_FB))
    return f


def send(video: Path, caps: dict, rid: str, only: list[str] | None = None) -> dict:
    """Envoie la vidéo sur les comptes du profil (seulement les réseaux `only` si donné).
    Renvoie {request_id, posts, notes}."""
    if guard.check(caps):
        raise Refused(f"mots interdits dans les légendes : {guard.check(caps)}")
    profile = config.UPLOADPOST_PROFIL
    if not profile:
        raise UploadPostError("variable UPLOADPOST_PROFIL vide : aucun profil choisi")
    usable, notes = accounts(profile)
    nets = [n for n in RESEAUX if n in usable and (only is None or n in only)]
    if not nets:
        return {"request_id": None, "posts": [], "notes": notes}
    with video.open("rb") as fh:
        r = requests.post(f"{config.UPLOADPOST_API_URL}/upload", headers={**_headers(), "Idempotency-Key": rid},
                          data=fields(caps, nets, profile, rid),
                          files={"video": (video.name, fh, "video/mp4")}, timeout=900)
    j = _check(r)
    posts = [{"platform": n, "name": (usable[n].get("handle") or n),
              "state": "QUEUE", "tries": 1, "error": None, "url": None} for n in nets]
    # Réponse immédiate (envoi rapide) : les résultats y sont déjà.
    for net, res in (j.get("results") or {}).items():
        p = next((x for x in posts if x["platform"] == net), None)
        if p is not None and isinstance(res, dict):
            apply_result(p, {**res, "platform": net}, final=True)
    return {"request_id": j.get("request_id") or rid, "posts": posts, "notes": notes}


def status(request_id: str) -> dict:
    r = requests.get(f"{config.UPLOADPOST_API_URL}/uploadposts/status", headers=_headers(),
                     params={"request_id": request_id}, timeout=60)
    return _check(r)


def media_expired(error: str) -> bool:
    """Upload-Post ne garde plus le fichier : une relance simple est impossible."""
    return "retry_media_expired" in (error or "").lower() or "no longer stored" in (error or "").lower()


def retry(request_id: str) -> str:
    """Relance les réseaux en échec d'un envoi. Renvoie le nouveau request_id."""
    r = requests.post(f"{config.UPLOADPOST_API_URL}/uploadposts/posts/retry",
                      headers={**_headers(), "Content-Type": "application/json"},
                      json={"request_id": request_id}, timeout=60)
    j = _check(r)
    if not j.get("request_id"):
        raise UploadPostError("nouvel essai sans identifiant en retour")
    return j["request_id"]


def retryable(error: str) -> bool:
    e = (error or "").lower()
    return not any(k in e for k in SANS_NOUVEL_ESSAI)


def apply_result(p: dict, res: dict, final: bool) -> None:
    """Met à jour un réseau d'après une ligne de résultat Upload-Post.
    final = le résultat global est terminé (completed / failed / retryable)."""
    st = (res.get("status") or "").lower()
    err = res.get("error") or res.get("error_message")
    code = res.get("error_code") or ""
    if res.get("skipped") or st == "skipped":
        p["state"], p["error"] = "SKIPPED", err or "compte non relié"
    elif st in ("queued", "processing", "pending", "in_progress"):
        return
    elif res.get("success") is True and (st == "completed" or (not st and final)):
        if res.get("fallback_to_inbox"):
            p["state"], p["error"] = "INBOX", "envoyée dans la boîte de réception TikTok, à publier depuis l'appli"
        else:
            p["state"], p["url"] = "PUBLISHED", res.get("post_url") or res.get("url")
    elif res.get("success") is False or st in ("failed", "retryable"):
        p["state"] = "ERROR"
        p["error"] = (f"{err} [{code}]" if code and code not in str(err) else str(err or code or "erreur sans détail"))[:300]
