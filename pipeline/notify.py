"""Messages Telegram à Jos (son propre bot) : comptes rendus, corrections faites, problèmes.
Facultatif : sans clés, le robot écrit seulement dans le journal. Aucune réponse n'est attendue."""
from __future__ import annotations

from pathlib import Path

import requests

from . import config


def _ok() -> bool:
    return bool(config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID)


def _api(method: str, **kw) -> dict:
    r = requests.post(f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/{method}",
                      timeout=kw.pop("timeout", 60), **kw)
    try:
        j = r.json()
    except ValueError:
        j = {"ok": False, "description": r.text[:200]}
    if not j.get("ok"):
        print(f"[telegram] {method} refusé : {j.get('description')}")
    return j


def send_text(text: str, reply_markup: str | None = None, reply_to: int | None = None,
              journal: bool = True) -> int | None:
    """journal=False : le texte n'est pas recopié dans le journal GitHub (public), ex. soldes et montants."""
    print("[telegram]", text[:500] if journal else "(message envoyé, contenu non recopié ici)")
    if not _ok():
        return None
    data = {"chat_id": config.TELEGRAM_CHAT_ID, "text": text[:4000]}
    if reply_markup:
        data["reply_markup"] = reply_markup
    if reply_to:
        data["reply_to_message_id"] = reply_to
    j = _api("sendMessage", data=data, timeout=30)
    return (j.get("result") or {}).get("message_id")


def send_video(path: Path, caption: str, reply_markup: str | None = None) -> int | None:
    """Envoie la vidéo ; renvoie l'identifiant du message (None si rien n'est parti)."""
    if not _ok():
        return None
    if path.stat().st_size > 49 * 1024 * 1024:  # limite des bots Telegram : 50 Mo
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
