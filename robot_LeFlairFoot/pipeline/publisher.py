"""Publication autonome : contrôles -> corrections -> envoi à Postiz -> vérifications après envoi.

Aucune validation manuelle. Une vidéo part seule si TOUS les contrôles bloquants passent ;
sinon elle reste sur le côté et Jos reçoit l'explication sur Telegram.

Traces dans etat/publications/<id>.json (enregistrées dans le dépôt par le workflow) :
elles empêchent de publier deux fois la même vidéo et servent aux contrôles après envoi (verify.py).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

from . import checks, config, notify, postiz

FINAL = ("PUBLISHED", "ERROR_FINAL", "INTROUVABLE")


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _iso(t: dt.datetime) -> str:
    return t.astimezone(dt.timezone.utc).isoformat(timespec="seconds")


def _path(rid: str) -> Path:
    return config.ETAT / f"{rid}.json"


def save(rec: dict) -> None:
    config.ETAT.mkdir(parents=True, exist_ok=True)
    _path(rec["id"]).write_text(json.dumps(rec, ensure_ascii=False, indent=1))


def load_all() -> list[dict]:
    if not config.ETAT.exists():
        return []
    out = []
    for f in sorted(config.ETAT.glob("*.json")):
        try:
            out.append(json.loads(f.read_text()))
        except ValueError:
            print(f"[publication] trace illisible ignorée : {f.name}")
    return out


def _key(fmt: str, matches: list[dict]) -> str:
    return fmt + ":" + ",".join(sorted(str(m["id"]) for m in matches))


def already_done(key: str) -> dict | None:
    return next((r for r in load_all() if r.get("key") == key and r.get("status") in ("envoye", "termine")), None)


def publish(video: Path, fmt: str, label: str, captions: dict, matches: list[dict]) -> dict:
    """Contrôle et publie une vidéo. Renvoie {ok, label, message, record?}."""
    res = {"ok": False, "label": label}
    if fmt not in config.FORMATS_PUBLICS:
        res["message"] = f"format {fmt} réservé à WhatsApp / Telegram, jamais publié"
        return res
    key = _key(fmt, matches)
    if already_done(key):
        res["message"] = "déjà publiée (pas de doublon)"
        return res
    teams = [m["home"]["short"] for m in matches[:1]] + [m["away"]["short"] for m in matches[:1]]
    caps, fixes, left = checks.fix_captions(captions, teams if fmt != "Rapid" else [])
    match_pb, fresh = checks.check_matches(matches, config.MIN_AVANT_MATCH)
    left += match_pb
    vid_pb = checks.blocking(checks.check_video(video, fmt))
    left += vid_pb
    if left:
        res["message"] = "bloquée : " + checks.summary(left)
        res["fixes"] = fixes
        return res
    try:
        integs, notes = postiz.chosen_integrations()
        media = postiz.upload(video)
        posts, skipped = postiz.create_posts(media, caps, integs)
    except Exception as e:
        res["message"] = f"envoi à Postiz impossible : {e}"
        res["fixes"] = fixes
        return res
    if not posts:
        res["message"] = "aucun compte publiable (" + ", ".join(skipped + notes) + ")"
        return res
    now = _now()
    rec = {"id": hashlib.sha1(f"{key}|{now.isoformat()}".encode()).hexdigest()[:10], "key": key,
           "label": label, "format": fmt, "created": _iso(now), "media": media, "captions": caps,
           "matches": [{"id": m["id"], "utc": m["utc"]} for m in fresh], "corrections": fixes,
           "ignored": skipped + notes, "posts": posts, "status": "envoye", "passes": 0}
    save(rec)  # tout de suite : une relance du robot ne pourra pas publier une 2e fois
    res.update(ok=True, record=rec, fixes=fixes,
               message="envoyée sur " + ", ".join(sorted({p["platform"] for p in posts})))
    return res


# ---------------------------------------------------------------- après l'envoi
def _find(post: dict, rec: dict, remote: list[dict]) -> dict | None:
    if post.get("postId"):
        hit = next((r for r in remote if r.get("id") == post["postId"]), None)
        if hit:
            return hit
    since = dt.datetime.fromisoformat(post.get("sent") or rec["created"]) - dt.timedelta(minutes=5)
    cands = [r for r in remote if (r.get("integration") or {}).get("id") == post["integration"]
             and r.get("publishDate") and dt.datetime.fromisoformat(r["publishDate"].replace("Z", "+00:00")) >= since]
    return max(cands, key=lambda r: r["publishDate"]) if cands else None


def verify_record(rec: dict, remote: list[dict]) -> list[str]:
    """Un passage de contrôle d'une publication. Renvoie les messages à envoyer à Jos."""
    msgs, now = [], _now()
    rec["passes"] = rec.get("passes", 0) + 1
    age = now - dt.datetime.fromisoformat(rec["created"])
    for p in rec["posts"]:
        if p["state"] in FINAL:
            continue
        hit = _find(p, rec, remote)
        if hit is None:
            if age > dt.timedelta(hours=3):
                p["state"] = "INTROUVABLE"
                msgs.append(f"{p['platform']} : publication introuvable dans Postiz après 3 h.")
            continue
        p["postId"] = hit.get("id") or p.get("postId")
        state = hit.get("state")
        if state == "PUBLISHED":
            p["state"], p["url"] = "PUBLISHED", hit.get("releaseURL")
        elif state == "ERROR":
            p["error"] = (hit.get("error") or "erreur sans détail")[:300]
            if p["tries"] <= config.ESSAIS_EN_PLUS:
                try:
                    integ = {"id": p["integration"], "identifier": p["platform"], "name": p.get("name")}
                    again, _ = postiz.create_posts(rec["media"], rec["captions"], [integ])
                    if again:
                        p.update(postId=again[0]["postId"], state="QUEUE", tries=p["tries"] + 1, sent=_iso(now))
                        msgs.append(f"{p['platform']} a refusé ({p['error']}). Nouvel essai lancé.")
                except Exception as e:
                    msgs.append(f"{p['platform']} a refusé ({p['error']}) et le nouvel essai a échoué : {e}")
            else:
                p["state"] = "ERROR_FINAL"
                msgs.append(f"{p['platform']} : échec après {p['tries']} essais ({p['error']}).")
        elif state == "QUEUE" and age > dt.timedelta(hours=3):
            p["state"] = "INTROUVABLE"
            msgs.append(f"{p['platform']} : toujours en file d'attente chez Postiz après 3 h.")
    if all(p["state"] in FINAL for p in rec["posts"]):
        rec["status"] = "termine"
        ok = [p for p in rec["posts"] if p["state"] == "PUBLISHED"]
        lines = [f"{'✅' if len(ok) == len(rec['posts']) else '⚠️'} « {rec['label']} » : "
                 f"publiée sur {len(ok)}/{len(rec['posts'])} comptes."]
        lines += [f"- {p['platform']} : {p.get('url') or 'en ligne'}" for p in ok]
        lines += [f"- {p['platform']} : non publiée ({p.get('error') or p['state']})" for p in rec["posts"]
                  if p["state"] != "PUBLISHED"]
        msgs.append("\n".join(lines))
    save(rec)
    return msgs


def verify_all() -> dict:
    pending = [r for r in load_all() if r.get("status") == "envoye"]
    stats = {"a_verifier": len(pending), "termines": 0}
    if not pending:
        return stats
    start = min(dt.datetime.fromisoformat(r["created"]) for r in pending) - dt.timedelta(hours=1)
    try:
        remote = postiz.list_posts(start, _now() + dt.timedelta(days=1))
    except Exception as e:
        print(f"[vérification] Postiz illisible : {e} (nouvel essai au prochain passage)")
        for r in pending:
            r["passes"] = r.get("passes", 0) + 1
            if r["passes"] == 6:
                notify.send_text(f"⚠️ « {r['label']} » : impossible de lire l'état chez Postiz depuis "
                                 f"plusieurs passages ({e}).")
            save(r)
        return stats
    for r in pending:
        for m in verify_record(r, remote):
            notify.send_text(f"{r['label']} — {m}" if not m.startswith(("✅", "⚠️")) else m)
        stats["termines"] += r["status"] == "termine"
    cleanup()
    return stats


def cleanup(days: int = 14) -> None:
    limit = _now() - dt.timedelta(days=days)
    for r in load_all():
        if r.get("status") != "envoye" and dt.datetime.fromisoformat(r["created"]) < limit:
            _path(r["id"]).unlink(missing_ok=True)
