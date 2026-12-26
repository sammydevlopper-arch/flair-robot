"""Tests hors ligne des envois Telegram : espacement, refus 429, regroupement, album, une alerte par jour."""
from __future__ import annotations

import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import controle
from pipeline import config, notify


def rep(payload, status=200):
    r = mock.Mock(status_code=status, text=json.dumps(payload))
    r.json.return_value = payload
    return r


class TestNotify(unittest.TestCase):
    def setUp(self):
        p = mock.patch.multiple(config, TELEGRAM_BOT_TOKEN="b", TELEGRAM_CHAT_ID="1")
        p.start()
        self.addCleanup(p.stop)
        notify._dernier_envoi[0] = 0.0
        self.horloge = [100.0]
        self.attentes = []

        def dormir(s):
            self.attentes.append(s)
            self.horloge[0] += s
        for cible, f in (("time.monotonic", lambda: self.horloge[0]), ("time.sleep", dormir)):
            q = mock.patch(f"pipeline.notify.{cible}", f)
            q.start()
            self.addCleanup(q.stop)

    def test_espacement_entre_deux_envois(self):
        with mock.patch.object(notify.requests, "post", return_value=rep({"ok": True, "result": {}})) as post:
            notify.send_text("un")
            notify.send_text("deux")
        self.assertEqual(post.call_count, 2)
        self.assertTrue(any(a >= notify.ESPACE - 0.01 for a in self.attentes))

    def test_429_attend_le_delai_demande_puis_renvoie(self):
        reponses = [rep({"ok": False, "error_code": 429, "parameters": {"retry_after": 7}}, 429),
                    rep({"ok": True, "result": {"message_id": 5}})]
        with mock.patch.object(notify.requests, "post", side_effect=reponses) as post:
            mid = notify.send_text("alerte")
        self.assertEqual(mid, 5)
        self.assertEqual(post.call_count, 2)
        self.assertIn(8, self.attentes)

    def test_groupe_un_seul_message(self):
        with mock.patch.object(notify.requests, "post", return_value=rep({"ok": True, "result": {}})) as post:
            with notify.groupe():
                notify.send_text("✅ vidéo A publiée")
                notify.send_text("✅ vidéo B publiée")
                notify.send_text("⚠️ vidéo C refusée")
        self.assertEqual(post.call_count, 1)
        texte = post.call_args.kwargs["data"]["text"]
        self.assertIn("vidéo A", texte)
        self.assertIn("vidéo C", texte)

    def test_groupe_vide_n_envoie_rien(self):
        with mock.patch.object(notify.requests, "post") as post:
            with notify.groupe():
                pass
        post.assert_not_called()

    def test_album_une_video_texte_court_un_message(self):
        with tempfile.TemporaryDirectory() as d:
            v = Path(d) / "a.mp4"
            v.write_bytes(b"x")
            with mock.patch.object(notify.requests, "post", return_value=rep({"ok": True, "result": {}})) as post:
                notify.send_album("Quiz du jour : réponse Henry", [(v, "légende")])
        self.assertEqual(post.call_count, 1)
        self.assertTrue(post.call_args.args[0].endswith("/sendVideo"))

    def test_album_deux_videos_deux_envois(self):
        with tempfile.TemporaryDirectory() as d:
            vs = []
            for n in ("a", "b"):
                p = Path(d) / f"{n}.mp4"
                p.write_bytes(b"x")
                vs.append((p, n))
            with mock.patch.object(notify.requests, "post", return_value=rep({"ok": True, "result": {}})) as post:
                notify.send_album("compte rendu", vs)
        self.assertEqual(post.call_count, 2)
        self.assertTrue(post.call_args_list[1].args[0].endswith("/sendMediaGroup"))

    def test_long_texte_coupe_en_morceaux(self):
        with mock.patch.object(notify.requests, "post", return_value=rep({"ok": True, "result": {}})) as post:
            notify.send_text("\n".join("ligne %d " % i + "x" * 90 for i in range(100)))
        self.assertEqual(post.call_count, 3)


class TestUneAlerteParJour(unittest.TestCase):
    def test_meme_alerte_pas_renvoyee_le_meme_jour(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(controle, "MEMOIRE", str(Path(d) / "m.json")):
            jour = dt.date(2026, 12, 26)
            a = controle._pas_encore_envoyees(["⚠️ OpenRouter : 2.95 $ restants"], jour)
            b = controle._pas_encore_envoyees(["⚠️ OpenRouter : 2.40 $ restants", "🛑 GitHub : panne"], jour)
            c = controle._pas_encore_envoyees(["⚠️ OpenRouter : 2.10 $ restants"], jour + dt.timedelta(days=1))
        self.assertEqual(len(a), 1)
        self.assertEqual(b, ["🛑 GitHub : panne"])
        self.assertEqual(len(c), 1)


if __name__ == "__main__":
    unittest.main()
