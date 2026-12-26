"""Messages Telegram à Jos (son propre bot) : comptes rendus, corrections faites, problèmes.
Facultatif : sans clés, le robot écrit seulement dans le journal. Aucune réponse n'est attendue.

Pour ne jamais dépasser les limites de Telegram :
  - au moins TELEGRAM_ESPACE secondes (3 par défaut) entre deux envois du même passage ;
  - en cas de refus « trop de requêtes » (429), attente du délai demandé par Telegram puis nouvel essai ;
  - regroupement : dans un bloc `with notify.groupe():`, tous les textes partent en UN seul message ;
  - vidéos d'un même passage envoyées en un seul album (send_album).
"""
from __future__ import annotations

import contextlib
import os
import time
from pathlib import Path

import requests

from . import config

ESPACE = float(os.environ.get("TELEGRAM_ESPACE") or "3")   # secondes minimum entre deux envois
ESSAIS_429 = 3        # nouveaux essais après un refus « trop de requêtes »
_dernier_envoi = [0.0]
_tampon: list[list[str]] = []   # pile des groupes ouverts


def _ok() -> bool:
    return bool(config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID)


def _attendre_tour():
    reste = _dernier_envoi[0] + ESPACE - time.monotonic()
    if reste > 0:
        time.sleep(reste)


def _api(method: str, **kw) -> dict:
    timeout = kw.pop("timeout", 60)
    fichiers = kw.pop("files", None)
    j: dict = {"ok": False}
    for essai in range(ESSAIS_429 + 1):
        _attendre_tour()
        if fichiers:  # les fichiers doivent être relus à chaque essai
            for f in fichiers.values():
                f[1].seek(0)
        try:
            r = requests.post(f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/{method}",
                              timeout=timeout, files=fichiers, **kw)
        except requests.RequestException as e:
            _dernier_envoi[0] = time.monotonic()
            print(f"[telegram] {method} injoignable : {type(e).__name__}")
            return {"ok": False, "description": str(e)[:200]}
        _dernier_envoi[0] = time.monotonic()
        try:
            j = r.json()
        except ValueError:
            j = {"ok": False, "description": r.text[:200]}
        if r.status_code == 429 or j.get("error_code") == 429:
            attente = int((j.get("parameters") or {}).get("retry_after") or 5) + 1
            print(f"[telegram] Telegram demande d'attendre {attente} s (essai {essai + 1}).")
            time.sleep(attente)
            continue
        break
    if not j.get("ok"):
        print(f"[telegram] {method} refusé : {j.get('description')}")
    return j


@contextlib.contextmanager
def groupe(titre: str | None = None):
    """Tous les send_text faits dans ce bloc partent en un seul message à la fin."""
    _tampon.append([])
    try:
        yield
    finally:
        textes = _tampon.pop()
        if textes:
            corps = "\n\n".join(textes)
            send_text(f"{titre}\n\n{corps}" if titre else corps)


def _morceaux(texte: str, taille: int = 4000) -> list[str]:
    morceaux, cur = [], ""
    for ligne in texte.split("\n"):
        while len(ligne) > taille:
            morceaux.append(ligne[:taille])
            ligne = ligne[taille:]
        if len(cur) + len(ligne) + 1 > taille:
            morceaux.append(cur)
            cur = ""
        cur = f"{cur}\n{ligne}" if cur else ligne
    if cur:
        morceaux.append(cur)
    return morceaux


def send_text(text: str, reply_markup: str | None = None, reply_to: int | None = None,
              journal: bool = True) -> int | None:
    """journal=False : le texte n'est pas recopié dans le journal GitHub (public), ex. soldes et montants."""
    if _tampon and not reply_markup and not reply_to:
        _tampon[-1].append(text)
        return None
    print("[telegram]", text[:500] if journal else "(message envoyé, contenu non recopié ici)")
    if not _ok():
        return None
    morceaux = _morceaux(text)
    msg_id = None
    for i, m in enumerate(morceaux):
        data = {"chat_id": config.TELEGRAM_CHAT_ID, "text": m}
        if reply_markup and i == len(morceaux) - 1:
            data["reply_markup"] = reply_markup
        if reply_to and i == 0:
            data["reply_to_message_id"] = reply_to
        j = _api("sendMessage", data=data, timeout=30)
        msg_id = (j.get("result") or {}).get("message_id") or msg_id
    return msg_id


TROP_LOURD = 49 * 1024 * 1024  # limite des bots Telegram : 50 Mo


def send_video(path: Path, caption: str, reply_markup: str | None = None) -> int | None:
    """Envoie la vidéo ; renvoie l'identifiant du message (None si rien n'est parti)."""
    if not _ok():
        return None
    if path.stat().st_size > TROP_LOURD:
        return send_text(f"Vidéo trop lourde pour Telegram : {path.name}. Récupère-la dans l'onglet Actions "
                         f"de GitHub.\n\n{caption}", reply_markup=reply_markup)
    data = {"chat_id": config.TELEGRAM_CHAT_ID, "caption": caption[:1000], "supports_streaming": "true"}
    if reply_markup:
        data["reply_markup"] = reply_markup
    with path.open("rb") as f:
        j = _api("sendVideo", data=data, files={"video": (path.name, f, "video/mp4")}, timeout=300)
    if not j.get("ok") and reply_markup:  # la vidéo n'est pas passée : les boutons doivent arriver quand même
        return send_text(f"Vidéo non envoyée sur Telegram ({path.name}), elle est dans l'onglet Actions.\n\n"
                         f"{caption}", reply_markup=reply_markup)
    return (j.get("result") or {}).get("message_id")


def send_album(texte: str, videos: list[tuple[Path, str]]) -> None:
    """Compte rendu + vidéos d'un passage avec le moins d'envois possible :
    une seule vidéo et un texte court -> 1 message ; sinon le texte, puis toutes les vidéos en un album."""
    videos = [(p, c) for p, c in videos if p.exists()]
    lourdes = [p for p, _ in videos if p.stat().st_size > TROP_LOURD]
    videos = [(p, c) for p, c in videos if p.stat().st_size <= TROP_LOURD]
    if lourdes:
        texte += "\n\nTrop lourde(s) pour Telegram, dans l'onglet Actions : " + ", ".join(p.name for p in lourdes)
    if not _ok():
        print("[telegram]", texte[:500])
        return
    if len(videos) == 1 and len(texte) <= 1000:
        send_video(videos[0][0], texte)
        return
    send_text(texte)
    if not videos:
        return
    if len(videos) == 1:
        send_video(*videos[0])
        return
    for debut in range(0, len(videos), 10):  # 10 vidéos au plus par album
        lot = videos[debut:debut + 10]
        ouverts = [p.open("rb") for p, _ in lot]
        try:
            media = [{"type": "video", "media": f"attach://v{i}", "caption": c[:1000], "supports_streaming": True}
                     for i, (_, c) in enumerate(lot)]
            import json
            fichiers = {f"v{i}": (p.name, f, "video/mp4") for i, ((p, _), f) in enumerate(zip(lot, ouverts))}
            _api("sendMediaGroup", data={"chat_id": config.TELEGRAM_CHAT_ID, "media": json.dumps(media)},
                 files=fichiers, timeout=600)
        finally:
            for f in ouverts:
                f.close()
