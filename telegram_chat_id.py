"""Trouve le TELEGRAM_CHAT_ID de Jos et le lui envoie DANS Telegram (jamais dans le journal public).

Avant : créer le bot avec @BotFather, mettre son jeton dans le secret TELEGRAM_BOT_TOKEN,
puis envoyer /start au bot depuis son Telegram. Ensuite lancer le workflow « Telegram - mon chat id ».
"""
from __future__ import annotations

import os
import sys

import requests


def main() -> int:
    jeton = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if not jeton:
        print("Le secret TELEGRAM_BOT_TOKEN est vide : ajoute d'abord le jeton donné par @BotFather.")
        return 1
    api = f"https://api.telegram.org/bot{jeton}"
    r = requests.get(f"{api}/getUpdates", timeout=30).json()
    if not r.get("ok"):
        print("Telegram refuse le jeton : recopie le jeton donné par @BotFather dans TELEGRAM_BOT_TOKEN.")
        return 1
    chats = []
    for u in r.get("result", []):
        msg = u.get("message") or u.get("edited_message") or {}
        chat = msg.get("chat") or {}
        if chat.get("type") == "private" and chat.get("id") not in chats:
            chats.append(chat["id"])
    if not chats:
        print("Aucun message reçu par le bot. Ouvre ton bot dans Telegram, appuie sur Démarrer (ou envoie "
              "/start), puis relance ce workflow dans la minute.")
        return 1
    for cid in chats:
        print(f"::add-mask::{cid}")
        requests.post(f"{api}/sendMessage", timeout=30, data={
            "chat_id": cid,
            "text": f"Ton TELEGRAM_CHAT_ID est :\n{cid}\n\nCopie ce nombre dans le secret TELEGRAM_CHAT_ID "
                    "du dépôt flair-robot (Settings > Secrets and variables > Actions)."})
    print(f"Envoyé dans Telegram ({len(chats)} conversation(s)). Regarde ton bot.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
