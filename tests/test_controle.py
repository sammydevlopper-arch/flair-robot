"""Tests hors ligne du contrôle des crédits (aucune vraie requête).

  python -m unittest tests.test_controle -v
"""
from __future__ import annotations

import datetime as dt
import json
import unittest
from unittest import mock

import controle
from pipeline import config

TZ = controle.TZ
MATIN = dt.datetime(2026, 12, 24, 7, 30, tzinfo=TZ)   # jeudi


def rep(payload, status=200):
    r = mock.Mock(status_code=status, text=json.dumps(payload))
    r.json.return_value = payload
    return r


class Faux:
    """Répond selon le début de l'adresse."""
    def __init__(self, table):
        self.table, self.appels = table, []

    def __call__(self, url, **kw):
        self.appels.append((url, kw))
        for debut, reponse in self.table.items():
            if url.startswith(debut):
                return reponse
        return rep({}, 404)


class TestControle(unittest.TestCase):
    def setUp(self):
        p = mock.patch.multiple(config, OPENROUTER_API_KEY="sk-or-x", ELEVENLABS_API_KEY="el",
                                UPLOADPOST_API_KEY="up", FOOTBALL_DATA_TOKEN="fd", ANTHROPIC_API_KEY="")
        p.start()
        self.addCleanup(p.stop)

    def lancer(self, f, table, env=None, quand=MATIN):
        etat = controle.Etat()
        with mock.patch.object(controle.requests, "get", Faux(table)), mock.patch.dict("os.environ", env or {}):
            f(etat, quand)
        return etat

    def test_openrouter_solde_bas_avec_cle_de_gestion(self):
        t = {"https://openrouter.ai/api/v1/key": rep({"data": {"usage_weekly": 2.0, "usage_monthly": 6.0,
                                                               "limit_remaining": None}}),
             "https://openrouter.ai/api/v1/credits": rep({"data": {"total_credits": 10, "total_usage": 8}})}
        e = self.lancer(controle.openrouter, t, {"OPENROUTER_CLE_GESTION": "mk"})
        self.assertEqual(len(e.alertes), 1)
        self.assertIn("2.00 $ restants", e.alertes[0])

    def test_openrouter_solde_ok_pas_d_alerte(self):
        t = {"https://openrouter.ai/api/v1/key": rep({"data": {"usage_weekly": 0.4, "usage_monthly": 2.4}}),
             "https://openrouter.ai/api/v1/credits": rep({"data": {"total_credits": 20, "total_usage": 2}})}
        e = self.lancer(controle.openrouter, t, {"OPENROUTER_CLE_GESTION": "mk"})
        self.assertEqual(e.alertes, [])
        self.assertTrue(any("18.00 $" in i for i in e.infos))

    def test_openrouter_jours_restants(self):
        # 6 $ restants mais 1 $/jour -> moins de 7 jours -> alerte
        t = {"https://openrouter.ai/api/v1/key": rep({"data": {"usage_weekly": 4.0, "usage_monthly": 24.0,
                                                               "limit_remaining": 6.0}})}
        e = self.lancer(controle.openrouter, t)
        self.assertEqual(len(e.alertes), 1)
        self.assertIn("jours", e.alertes[0])

    def test_openrouter_cle_refusee(self):
        e = self.lancer(controle.openrouter, {"https://openrouter.ai/api/v1/key": rep({}, 401)})
        self.assertIn("refuse la clé", e.alertes[0])

    def test_openrouter_solde_illisible_info_seulement(self):
        e = self.lancer(controle.openrouter, {"https://openrouter.ai/api/v1/key": rep({"data": {"usage": 1}})})
        self.assertEqual(e.alertes, [])
        self.assertTrue(any("OPENROUTER_CLE_GESTION" in i for i in e.infos))

    def test_elevenlabs_caracteres_et_paiement(self):
        paiement = int(dt.datetime(2026, 12, 27, 10, tzinfo=TZ).timestamp())   # J-3
        t = {"https://api.elevenlabs.io": rep({"status": "active", "character_limit": 100000,
                                               "character_count": 90000, "currency": "usd",
                                               "next_invoice": {"amount_due_cents": 2200,
                                                                "next_payment_attempt_unix": paiement}})}
        e = self.lancer(controle.elevenlabs, t)
        self.assertEqual(len(e.alertes), 2)
        self.assertIn("10 000 caractères", e.alertes[0])
        self.assertIn("dans 3 jours", e.alertes[1])

    def test_elevenlabs_paiement_rate(self):
        e = self.lancer(controle.elevenlabs, {"https://api.elevenlabs.io": rep({"status": "past_due"})})
        self.assertTrue(e.alertes[0].startswith("🛑"))

    def test_elevenlabs_droit_manquant_pas_d_alerte(self):
        e = self.lancer(controle.elevenlabs, {"https://api.elevenlabs.io": rep(
            {"detail": {"status": "missing_permissions"}}, 401)})
        self.assertEqual(e.alertes, [])
        self.assertTrue(any("User : Read" in i for i in e.infos))

    def test_uploadpost_rappel_j1_et_offre_perdue(self):
        t = {"https://api.upload-post.com": rep({"plan": "Default", "api_usage": {"unlimited": True}})}
        e = self.lancer(controle.uploadpost, t, {"UPLOADPOST_JOUR_RENOUVELLEMENT": "25"})
        self.assertEqual(len(e.alertes), 2)
        self.assertIn("n'est plus active", e.alertes[0])
        self.assertIn("demain", e.alertes[1])

    def test_uploadpost_rappel_par_defaut_le_21(self):
        t = {"https://api.upload-post.com": rep({"plan": "Basic", "api_usage": {"unlimited": True}})}
        e = self.lancer(controle.uploadpost, t, quand=dt.datetime(2027, 1, 18, 7, 30, tzinfo=TZ))
        self.assertEqual(len(e.alertes), 1)
        self.assertIn("21 janv.", e.alertes[0])
        self.assertIn("dans 3 jours", e.alertes[0])

    def test_uploadpost_tout_va_bien(self):
        t = {"https://api.upload-post.com": rep({"plan": "Basic", "api_usage": {"limit": 100, "remaining": 80}})}
        e = self.lancer(controle.uploadpost, t, {"UPLOADPOST_JOUR_RENOUVELLEMENT": "22"})
        self.assertEqual(e.alertes, [])

    def test_uploadpost_envois_bas(self):
        t = {"https://api.upload-post.com": rep({"plan": "Basic", "api_usage": {"limit": 100, "remaining": 5}})}
        e = self.lancer(controle.uploadpost, t, {"UPLOADPOST_JOUR_RENOUVELLEMENT": "10"})
        self.assertEqual(len(e.alertes), 1)

    def test_prochain_jour_du_mois(self):
        f = controle._prochain_jour_du_mois
        self.assertEqual(f(22, dt.date(2026, 12, 24)), dt.date(2027, 1, 22))
        self.assertEqual(f(31, dt.date(2027, 2, 3)), dt.date(2027, 2, 28))
        self.assertEqual(f(24, dt.date(2026, 12, 24)), dt.date(2026, 12, 24))

    def test_github_passage_manquant_et_panne(self):
        vieux = (MATIN - dt.timedelta(hours=40)).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        base = "https://api.github.com/repos/x/y/actions"
        t = {f"{base}/workflows?": rep({"workflows": [
                {"id": 1, "path": ".github/workflows/flair-daily.yml", "state": "active"},
                {"id": 2, "path": ".github/workflows/flair-quiz.yml", "state": "disabled_inactivity"}]}),
             f"{base}/workflows/1/runs": rep({"workflow_runs": [{"created_at": vieux}]}),
             f"{base}/runs": rep({"workflow_runs": [{"name": "Le Flair Foot - quiz du jour", "conclusion": "failure"}]})}
        e = self.lancer(controle.github, t, {"GITHUB_TOKEN": "t", "GITHUB_REPOSITORY": "x/y"})
        self.assertEqual(len(e.alertes), 3)

    def test_main_sans_telegram_n_envoie_rien(self):
        with mock.patch.object(controle.requests, "get", Faux({})), \
             mock.patch.object(config, "TELEGRAM_BOT_TOKEN", ""), \
             mock.patch.object(controle.notify, "send_text") as envoi, \
             mock.patch("sys.argv", ["controle.py"]):
            controle.main()
        envoi.assert_not_called()

    def test_main_essai_envoie_et_cache_le_journal(self):
        with mock.patch.object(controle.requests, "get", Faux({})), \
             mock.patch.multiple(config, TELEGRAM_BOT_TOKEN="b", TELEGRAM_CHAT_ID="1"), \
             mock.patch.object(controle.notify, "send_text") as envoi, \
             mock.patch("sys.argv", ["controle.py", "--essai"]):
            controle.main()
        self.assertTrue(envoi.called)
        for c in envoi.call_args_list:
            self.assertIs(c.kwargs.get("journal"), False)


if __name__ == "__main__":
    unittest.main()
