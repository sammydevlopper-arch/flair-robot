"""Publication autonome : contrôles -> corrections -> envoi (Upload-Post, ou Postiz en secours)
-> vérifications après envoi.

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

from . import checks, config, copie, notify, postiz, uploadpost

FINAL = ("PUBLISHED", "ERROR_FINAL", "INTROUVABLE", "SKIPPED", "INBOX")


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
    # Un envoi de test (privé) ne bloque pas la vraie publication publique du même match.
    base = fmt + ":" + ",".join(sorted(str(m["id"]) for m in matches))
    return ("test:" + base) if config.TEST_PRIVE else base


def already_done(key: str) -> dict | None:
    return next((r for r in load_all() if r.get("key") == key and r.get("status") in ("envoye", "termine")), None)


def _nom(service: str) -> str:
    return "Postiz" if service == "postiz" else "Upload-Post"


def publish(video: Path, fmt: str, label: str, captions: dict, matches: list[dict], extra: dict | None = None) -> dict:
    """Contrôle et publie une vidéo. Renvoie {ok, label, message, record?}.
    extra : informations gardées dans la trace (ex. le verdict d'une analyse, relu par le Bilan du lendemain)."""
    res = {"ok": False, "label": label}
    if fmt not in config.FORMATS_PUBLICS:
        res["message"] = f"format {fmt} réservé à WhatsApp / Telegram, jamais publié"
        return res
    key = _key(fmt, matches)
    if already_done(key):
        res["message"] = "déjà publiée (pas de doublon)"
        return res
    if fmt == "Quiz":  # défi du compte quiz : pas d'équipes ni de match
        teams = []
    else:
        teams = [m["home"]["short"] for m in matches[:1]] + [m["away"]["short"] for m in matches[:1]]
    caps, fixes, left = checks.fix_captions(captions, teams if fmt != "Rapid" else [])
    if fmt in ("Bilan", "Quiz"):  # match terminé, ou pas de match du tout : rien à contrôler sur l'heure
        fresh = matches
    else:
        match_pb, fresh = checks.check_matches(matches, config.MIN_AVANT_MATCH)
        left += match_pb
    vid_pb = checks.blocking(checks.check_video(video, fmt))
    left += vid_pb
    if left:
        res["message"] = "bloquée : " + checks.summary(left)
        res["fixes"] = fixes
        return res
    now = _now()
    rid = ("quiz-" if fmt == "Quiz" else "flair-") + hashlib.sha1(f"{key}|{now.isoformat()}".encode()).hexdigest()[:12]
    service = config.PUBLIEUR
    try:
        if service == "postiz":
            integs, notes = postiz.chosen_integrations()
            media = postiz.upload(video)
            posts, skipped = postiz.create_posts(media, caps, integs)
            request_id = None
        else:
            sent = uploadpost.send(video, caps, rid)
            posts, skipped, media, request_id = sent["posts"], sent["notes"], None, sent["request_id"]
            notes = []
    except Exception as e:
        res["message"] = f"envoi à {_nom(service)} impossible : {e}"
        res["fixes"] = fixes
        return res
    if not posts:
        res["message"] = "aucun compte publiable (" + ", ".join(skipped + notes) + ")"
        return res
    rec = {"id": rid, "key": key, "service": service, "request_id": request_id,
           "label": label, "format": fmt, "created": _iso(now), "media": media, "captions": caps,
           "matches": [{"id": m["id"], "utc": m["utc"]} for m in fresh], "corrections": fixes,
           "ignored": skipped + notes, "posts": posts, "status": "envoye", "passes": 0,
           "video": video.name, "copie": copie.trace(), **(extra or {})}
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
    msgs += _finish(rec)
    save(rec)
    return msgs


def _finish(rec: dict) -> list[str]:
    """Compte rendu final quand chaque réseau a un résultat définitif."""
    if not all(p["state"] in FINAL for p in rec["posts"]):
        return []
    rec["status"] = "termine"
    ok = [p for p in rec["posts"] if p["state"] == "PUBLISHED"]
    lines = [f"{'✅' if len(ok) == len(rec['posts']) else '⚠️'} « {rec['label']} » : "
             f"publiée sur {len(ok)}/{len(rec['posts'])} comptes."]
    lines += [f"- {p['platform']} : {p.get('url') or 'en ligne (lien pas encore donné)'}" for p in ok]
    lines += [f"- {p['platform']} : non publiée ({p.get('error') or p['state']})" for p in rec["posts"]
              if p["state"] != "PUBLISHED"]
    return ["\n".join(lines)]


RELANCE_MAX = dt.timedelta(hours=36)  # au-delà, un Bilan ou un quiz est trop vieux pour sortir sur YouTube
SANS_MATCH_A_VENIR = ("Bilan", "Quiz")  # vidéos qui ne dépendent pas d'un match à venir


def _cotonou(t: dt.datetime) -> str:
    return (t + dt.timedelta(hours=1)).strftime("%d/%m à %Hh%M")


def _relance_utile(rec: dict, when: dt.datetime) -> bool:
    """Un nouvel essai à l'heure `when` a-t-il encore un sens ?
    Bilan, quiz : oui s'ils restent récents. Analyse : seulement si le match n'a pas encore commencé."""
    if rec.get("format") in SANS_MATCH_A_VENIR:
        return when - dt.datetime.fromisoformat(rec["created"]) <= RELANCE_MAX
    debuts = [dt.datetime.fromisoformat(m["utc"]) for m in rec.get("matches") or [] if m.get("utc")]
    return bool(debuts) and when + dt.timedelta(minutes=config.MIN_AVANT_MATCH) <= min(debuts)


def _relance_reportee(rec: dict, now: dt.datetime) -> list[str] | None:
    """Réseaux bloqués par la limite quotidienne de YouTube : rien avant la remise à zéro,
    puis un seul nouvel essai. Renvoie None s'il n'y a rien en attente de ce genre."""
    waiting = [p for p in rec["posts"] if p["state"] == "REPORTE"]
    if not waiting or not rec.get("relance_apres"):
        return None
    if now < dt.datetime.fromisoformat(rec["relance_apres"]):
        save(rec)
        return []
    nets = ", ".join(p["platform"] for p in waiting)
    how = "nouvel essai lancé"
    try:
        rec["request_id"] = uploadpost.retry(rec["request_id"])
    except Exception as e:
        resent = _renvoi_copie(rec, waiting) if uploadpost.media_expired(str(e)) else None
        if resent is None:
            for p in waiting:
                p["state"] = "ERROR_FINAL"
            msgs = [f"nouvel essai impossible après la remise à zéro de la limite ({e}) pour {nets}."] + _finish(rec)
            save(rec)
            return msgs
        rec["request_id"] = resent
        how = "vidéo renvoyée depuis sa copie GitHub (Upload-Post ne l'avait plus)"
    rec["sent"], rec["relance_faite"] = _iso(now), True
    rec.pop("relance_apres", None)
    for p in waiting:
        p.update(state="QUEUE", tries=p["tries"] + 1)
    save(rec)
    return [f"limite YouTube remise à zéro : {how} pour {nets}."]


def _renvoi_copie(rec: dict, waiting: list[dict]) -> str | None:
    """Renvoie la vidéo depuis l'artefact GitHub de son passage, sur les seuls réseaux qui attendent.
    Renvoie le nouveau request_id, ou None si la copie est introuvable ou l'envoi impossible."""
    import tempfile
    try:
        with tempfile.TemporaryDirectory() as tmp:
            video = copie.fetch(rec.get("copie"), rec.get("video") or "", Path(tmp))
            if video is None:
                return None
            sent = uploadpost.send(video, rec["captions"], rec["id"] + "-copie",
                                   only=[p["platform"] for p in waiting])
    except Exception as e:
        print(f"[relance] copie GitHub inutilisable : {e}")
        return None
    return sent.get("request_id") if sent.get("posts") else None


def verify_uploadpost(rec: dict) -> list[str]:
    """Un passage de contrôle d'une publication Upload-Post."""
    msgs, now = [], _now()
    rec["passes"] = rec.get("passes", 0) + 1
    reported = _relance_reportee(rec, now)
    if reported is not None:
        return reported
    age = now - dt.datetime.fromisoformat(rec.get("sent") or rec["created"])
    st = uploadpost.status(rec["request_id"])
    top = (st.get("status") or "").lower()
    final = top in ("completed", "failed", "retryable")
    for res in st.get("results") or []:
        p = next((x for x in rec["posts"] if x["platform"] == res.get("platform")), None)
        if p is not None and p["state"] not in FINAL:
            uploadpost.apply_result(p, res, final)
    open_ = [p for p in rec["posts"] if p["state"] not in FINAL and p["state"] != "ERROR"]
    if top == "failed" and open_:  # aucune activité depuis 1 h : on traite comme un échec réessayable
        for p in open_:
            p["state"], p["error"] = "ERROR", st.get("message") or "aucune nouvelle de l'envoi depuis 1 h"
    elif top == "not_found" and age > dt.timedelta(hours=3):
        for p in open_:
            p["state"], p["error"] = "INTROUVABLE", "envoi introuvable chez Upload-Post"
    elif open_ and age > dt.timedelta(hours=3) and not final:
        for p in open_:
            p["state"], p["error"] = "INTROUVABLE", "toujours en cours chez Upload-Post après 3 h"
        msgs.append("toujours en cours chez Upload-Post après 3 h : " + ", ".join(p["platform"] for p in open_))
    failed = [p for p in rec["posts"] if p["state"] == "ERROR"]
    still_running = [p for p in rec["posts"] if p["state"] not in FINAL and p["state"] != "ERROR"]
    if failed and not still_running:
        hopeless = [p for p in failed if not uploadpost.retryable(p["error"])]
        quota = [p for p in failed if uploadpost.daily_limit(p["error"])]
        tries = max(p["tries"] for p in failed)
        if quota and not hopeless:
            # Limite quotidienne de YouTube (partagée par tous les clients d'Upload-Post) : réessayer
            # tout de suite échouerait encore. Un seul essai, après la remise à zéro, s'il a encore un sens.
            when = max(uploadpost.limit_reset(p["error"], now) for p in quota)
            nets = ", ".join(p["platform"] for p in failed)
            if rec.get("relance_faite"):
                for p in failed:
                    p["state"] = "ERROR_FINAL"
                msgs.append(f"{nets} : limite YouTube encore atteinte après la remise à zéro, pas d'autre essai.")
            elif not _relance_utile(rec, when):
                for p in failed:
                    p["state"] = "ERROR_FINAL"
                msgs.append(f"{nets} : limite quotidienne YouTube atteinte ; elle se remet à zéro le "
                            f"{_cotonou(when)} (heure de Cotonou), trop tard pour cette vidéo.")
            else:
                for p in failed:
                    p["state"] = "REPORTE"
                rec["relance_apres"] = _iso(when)
                msgs.append(f"{nets} : limite quotidienne YouTube atteinte. Un seul nouvel essai automatique "
                            f"après le {_cotonou(when)} (heure de Cotonou), au premier contrôle qui suit.")
        elif hopeless or tries > config.ESSAIS_EN_PLUS:
            # Pas de nouvel essai : refus définitif (ex. spam_risk de TikTok) ou essais épuisés.
            # La relance d'Upload-Post renvoie TOUS les réseaux en échec, donc aucun si l'un ne doit pas l'être.
            for p in failed:
                p["state"] = "ERROR_FINAL"
            msgs += [f"{p['platform']} : refus ({p['error']}), pas de nouvel essai." for p in hopeless]
        else:
            try:
                rec["request_id"] = uploadpost.retry(rec["request_id"])
                rec["sent"] = _iso(now)
                for p in failed:
                    p.update(state="QUEUE", tries=p["tries"] + 1)
                msgs.append("nouvel essai lancé pour " + ", ".join(f"{p['platform']} ({p['error']})" for p in failed))
            except Exception as e:
                for p in failed:
                    p["state"] = "ERROR_FINAL"
                msgs.append(f"nouvel essai impossible ({e}) pour " + ", ".join(p["platform"] for p in failed))
    msgs += _finish(rec)
    save(rec)
    return msgs


def verify_all() -> dict:
    """Un passage de vérification. Tous ses messages partent en UN seul message Telegram."""
    with notify.groupe():
        return _verify_all()


def _verify_all() -> dict:
    pending = [r for r in load_all() if r.get("status") == "envoye"]
    stats = {"a_verifier": len(pending), "termines": 0}
    up = [r for r in pending if r.get("service", "postiz") == "uploadpost"]
    pz = [r for r in pending if r.get("service", "postiz") == "postiz"]
    for r in up:
        try:
            msgs = verify_uploadpost(r)
        except Exception as e:
            print(f"[vérification] Upload-Post illisible : {e} (nouvel essai au prochain passage)")
            r["passes"] = r.get("passes", 0) + 1
            msgs = [f"⚠️ impossible de lire l'état chez Upload-Post depuis plusieurs passages ({e})."] \
                if r["passes"] == 6 else []
            save(r)
        _send(r, msgs)
        stats["termines"] += r["status"] == "termine"
    if pz:
        start = min(dt.datetime.fromisoformat(r["created"]) for r in pz) - dt.timedelta(hours=1)
        try:
            remote = postiz.list_posts(start, _now() + dt.timedelta(days=1))
        except Exception as e:
            print(f"[vérification] Postiz illisible : {e} (nouvel essai au prochain passage)")
            for r in pz:
                r["passes"] = r.get("passes", 0) + 1
                if r["passes"] == 6:
                    notify.send_text(f"⚠️ « {r['label']} » : impossible de lire l'état chez Postiz depuis "
                                     f"plusieurs passages ({e}).")
                save(r)
            remote = None
        for r in pz if remote is not None else []:
            _send(r, verify_record(r, remote))
            stats["termines"] += r["status"] == "termine"
    cleanup()
    return stats


def _send(rec: dict, msgs: list[str]) -> None:
    for m in msgs:
        notify.send_text(m if m.startswith(("✅", "⚠️")) else f"{rec['label']} — {m}")


def cleanup(days: int = 14) -> None:
    limit = _now() - dt.timedelta(days=days)
    for r in load_all():
        if r.get("status") != "envoye" and dt.datetime.fromisoformat(r["created"]) < limit:
            _path(r["id"]).unlink(missing_ok=True)
