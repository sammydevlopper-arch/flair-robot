"""Tests hors ligne du compte quiz (aucune vraie requête : réponses Wikidata enregistrées dans samples/quiz).

  python -m pytest tests/test_quiz.py -q
"""
from __future__ import annotations

import datetime as dt
import json
import random
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline import config, guard, publisher, quiz, quiz_data as qd

SAMPLES = config.ROOT / "samples" / "quiz"
TODAY = dt.date(2026, 12, 22)


def sp(club, label, start, end, refs=1, types="Q476028"):
    return {"club": club, "label": label, "start": start, "end": end, "types": set(types.split()), "refs": refs}


class CareerRules(unittest.TestCase):
    def test_youth_national_and_reserve_teams_removed(self):
        spells = [sp("Q1", "VV Bedum", 1989, 1996), sp("Q2", "FC Groningue", 2000, 2002),
                  sp("Q3", "équipe des Pays-Bas de football", 2003, 2017, types="Q135408445"),
                  sp("Q4", "Real Madrid Castilla", 2001, 2002, types="Q2412834 Q476028"),
                  sp("Q5", "Arsenal F.C. Reserves", 2002, 2002),
                  sp("Q6", "Chelsea FC", 2004, 2007), sp("Q7", "Real Madrid CF", 2007, 2009)]
        clubs, why = qd.career(spells, 1984, 2026)
        self.assertEqual([c["label"] for c in clubs], ["FC Groningue", "Chelsea FC", "Real Madrid CF"], why)

    def test_open_spell_refused(self):
        clubs, why = qd.career([sp("Q1", "Alpha", 2010, 2015), sp("Q2", "Beta", 2015, None)], 1990, 2026)
        self.assertIsNone(clubs)
        self.assertIn("sans date", why)

    def test_recent_career_refused(self):
        clubs, why = qd.career([sp("Q1", "Alpha", 2010, 2015), sp("Q2", "Beta", 2015, 2025)], 1990, 2026)
        self.assertIsNone(clubs)
        self.assertIn("2 ans", why)

    def test_unsourced_career_refused(self):
        clubs, why = qd.career([sp("Q1", "Alpha", 2000, 2005, 0), sp("Q2", "Beta", 2005, 2010, 0), sp("Q3", "Gamma", 2010, 2014, 1)],
                               1980, 2026)
        self.assertIsNone(clubs)
        self.assertIn("sourcés", why)

    def test_impossible_dates_refused(self):
        clubs, why = qd.career([sp("Q1", "Anji", 1, 2012), sp("Q2", "Beta", 2000, 2010)], 1973, 2026)
        self.assertIsNone(clubs)
        self.assertIn("impossibles", why)

    def test_consecutive_spells_same_club_merged(self):
        clubs, _ = qd.career([sp("Q1", "Atlético", 2001, 2007), sp("Q1", "Atlético", 2007, 2007),
                              sp("Q2", "Liverpool", 2007, 2011)], 1984, 2026)
        self.assertEqual([(c["label"], c["start"], c["end"]) for c in clubs],
                         [("Atlético", 2001, 2007), ("Liverpool", 2007, 2011)])

    def test_country_and_position(self):
        self.assertEqual(qd.national_team([sp("Q", "équipe de Côte d'Ivoire de football", 2002, 2014, types="Q135408445")]),
                         "Côte d'Ivoire")
        self.assertEqual(qd.national_team([sp("Q", "équipe du Brésil de football", 2002, 2014, types="Q135408445")]), "Brésil")
        self.assertEqual(qd.position({"pos": ["gardien de but"]}), "Gardien")
        self.assertEqual(qd.position({"pos": ["arrière latéral", "défenseur"]}), "Défenseur")
        self.assertIsNone(qd.position({"pos": ["défenseur", "attaquant"]}))
        self.assertEqual(qd.country({"sport": ["Cameroun"]}, []), "Cameroun")
        self.assertIsNone(qd.country({"sport": ["France", "Côte d'Ivoire"]}, []))

    def test_club_names(self):
        self.assertEqual(quiz.club_name("Q483020", "Paris Saint-Germain FC"), "PSG")
        self.assertEqual(quiz.club_name("Q483020", "Autre chose"), "Autre chose")  # identifiant non confirmé
        self.assertEqual(quiz.club_name("Q210864", "Le Mans Football Club"), "Le Mans")


class Samples(unittest.TestCase):
    """Défis construits sur de vraies réponses Wikidata (lues le 22 déc. 2026)."""

    def setUp(self):
        self.src = qd.Source(SAMPLES)

    def test_carriere_drogba(self):
        d, notes = quiz.build("carriere", self.src, TODAY, random.Random(1), {"defis": []}, players=["Q48892"])
        self.assertIsNotNone(d, notes)
        self.assertEqual(d["reponse_courte"], "Didier Drogba")
        self.assertEqual([s["club"] for s in d["steps"]][:4], ["Le Mans", "Guingamp", "Marseille", "Chelsea"])
        self.assertEqual(d["steps"][3]["annees"], "2004-2012")
        self.assertEqual(d["reponse"]["details"], "Côte d'Ivoire • Attaquant")

    def test_qui_suis_je_etoo(self):
        d, notes = quiz.build("qui_suis_je", self.src, TODAY, random.Random(1), {"defis": []}, players=["Q1255625"])
        self.assertIsNotNone(d, notes)
        lignes = [l for i in d["indices"] for l in i["lignes"]]
        self.assertIn("Sélection : Cameroun", lignes)
        self.assertIn("Né en 1981", lignes)
        self.assertIn("Passé par FC Barcelone", lignes)

    def test_deux_clubs_only_sourced_modern_answers(self):
        d, notes = quiz.build("deux_clubs", self.src, TODAY, random.Random(1), {"defis": []}, pairs=[("Q7156", "Q631")])
        self.assertIsNotNone(d, notes)
        self.assertEqual(d["clubs"], ["FC Barcelone", "Inter Milan"])
        self.assertEqual([r["nom"] for r in d["reponses"]], ["RONALDO", "ZLATAN IBRAHIMOVIĆ", "SAMUEL ETO'O"])
        rows = self.src.pair("Q7156", "Q631", 40)
        names = [r["name"] for r in quiz.pair_answers(rows, 2026)]
        self.assertNotIn("Arturo Vidal", names)       # passages sans source
        self.assertNotIn("Héctor Scarone", names)     # avant 1990
        self.assertNotIn("Luis Suárez", names)        # Suárez Miramontes, années 1950-60

    def test_random_player_passes_checks(self):
        for kind in ("carriere", "qui_suis_je"):
            d, notes = quiz.build(kind, self.src, TODAY, random.Random(3), {"defis": []})
            self.assertIsNotNone(d, notes)

    def test_history_blocks_repeat(self):
        h = {"defis": []}
        d, _ = quiz.build("carriere", self.src, TODAY, random.Random(1), h, players=["Q48892"])
        quiz.record(h, d, TODAY, dt.datetime(2026, 12, 22, 11, 30, tzinfo=dt.timezone.utc))
        d2, _ = quiz.build("carriere", self.src, TODAY + dt.timedelta(days=10), random.Random(1), h)
        self.assertNotEqual(d2["reponse_courte"], "Didier Drogba")
        self.assertIn("Q48892", quiz.recent_keys(h, TODAY + dt.timedelta(days=10)))
        self.assertNotIn("Q48892", quiz.recent_keys(h, TODAY + dt.timedelta(days=quiz.REPOS_JOURS + 1)))

    def test_rotation_least_recent_first(self):
        h = {"defis": [{"type": "carriere", "date": "2026-12-21", "quand": "2026-12-21T11:30:00+00:00", "cles": []},
                       {"type": "deux_clubs", "date": "2026-12-21", "quand": "2026-12-21T14:30:00+00:00", "cles": []}]}
        self.assertEqual(quiz.next_type(h)[0], "qui_suis_je")

    def test_no_betting_words_and_captions(self):
        for kind, kw in (("carriere", {"players": ["Q48892"]}), ("qui_suis_je", {"players": ["Q1255625"]}),
                         ("deux_clubs", {"pairs": [("Q7156", "Q631")]})):
            d, _ = quiz.build(kind, self.src, TODAY, random.Random(1), {"defis": []}, **kw)
            p, caps = quiz.props(d), quiz.captions(d)
            self.assertEqual(guard.check(p, caps), [])
            self.assertLessEqual(len(caps["youtube_title"]), 100)
            self.assertNotIn(d["reponse_courte"].split(",")[0], caps["tiktok"])  # pas de réponse dans la légende
            self.assertTrue(15 <= p["total"] <= 45, p["total"])
            self.assertNotIn("Flair", json.dumps(p) + json.dumps(caps))

    def test_voice_is_short(self):
        for kind, kw in (("carriere", {"players": ["Q48892"]}), ("deux_clubs", {"pairs": [("Q7156", "Q631")]})):
            d, _ = quiz.build(kind, self.src, TODAY, random.Random(1), {"defis": []}, **kw)
            c = quiz.voice_cost(d)
            self.assertLess(c["reponse"], 80)
            self.assertLess(c["accroche"], 90)

    def test_unknown_source_file_is_an_error_not_a_guess(self):
        d, notes = quiz.build("deux_clubs", self.src, TODAY, random.Random(1), {"defis": []}, pairs=[("Q1", "Q2")])
        self.assertIsNone(d)
        self.assertTrue(notes)


class Publication(unittest.TestCase):
    def test_quiz_publishes_without_match_checks(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(config, "ETAT", Path(tmp)), \
                mock.patch.object(publisher.checks, "check_video", return_value=[]), \
                mock.patch.object(publisher.checks, "check_matches", side_effect=AssertionError("pas de match")), \
                mock.patch.object(publisher.uploadpost, "send",
                                  return_value={"request_id": "r1", "notes": [],
                                                "posts": [{"platform": "tiktok", "state": "QUEUE", "tries": 1}]}):
            caps = quiz.captions({"type": "carriere", "question": "Devine le joueur grâce à sa carrière"})
            m = {"id": "quiz-carriere-abc", "utc": "2026-12-22T11:30:00+00:00"}
            r = publisher.publish(Path(tmp) / "v.mp4", "Quiz", "Quiz carriere : X", caps, [m], {"quiz": {"type": "carriere"}})
            self.assertTrue(r["ok"], r)
            self.assertTrue(r["record"]["id"].startswith("quiz-"))
            r2 = publisher.publish(Path(tmp) / "v.mp4", "Quiz", "Quiz carriere : X", caps, [m])
            self.assertFalse(r2["ok"])
            self.assertIn("déjà publiée", r2["message"])


if __name__ == "__main__":
    unittest.main()


class VoiceCache(unittest.TestCase):
    def test_paid_once_then_read_from_cache(self):
        import shutil
        import subprocess
        if not shutil.which("ffmpeg"):
            self.skipTest("ffmpeg absent")
        import run_quiz

        def fake(text, out):
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=f=440:d=1.2", str(out)], check=True)
            return []

        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(run_quiz, "VOIX_CACHE", Path(tmp) / "voix"), \
                mock.patch.object(run_quiz.render, "stage_voice", side_effect=lambda p: f"voix/{p.name}"), \
                mock.patch.object(run_quiz.voice, "elevenlabs", side_effect=fake) as el:
            stats = {"payes": 0, "cache": 0}
            f1, d1 = run_quiz.voice_clip("Qui suis-je ?", [], stats)
            f2, d2 = run_quiz.voice_clip("Qui suis-je ?", [], stats)
            self.assertEqual(el.call_count, 1)
            self.assertEqual(f1, f2)
            self.assertAlmostEqual(d1, 1.2, delta=0.1)
            self.assertEqual(stats, {"payes": len("Qui suis-je ?"), "cache": len("Qui suis-je ?")})


class NouveauxDefis(unittest.TestCase):
    def setUp(self):
        self.src = qd.Source(SAMPLES)

    def test_trois_clubs_henry(self):
        d, notes = quiz.build("trois_clubs", self.src, TODAY, random.Random(1), {"defis": []},
                              pairs=[("Q180305", "Q1422", "Q9617")])
        self.assertIsNotNone(d, notes)
        self.assertEqual(d["clubs"], ["Monaco", "Juventus", "Arsenal"])
        self.assertEqual([r["nom"] for r in d["reponses"]], ["THIERRY HENRY"])
        self.assertIn("Arsenal (1999)", d["reponses"][0]["detail"])  # 1re arrivée, pas le prêt de 2012
        p = quiz.props(d)
        self.assertEqual(len(p["tl"]["clubs"]), 3)
        self.assertEqual(guard.check(p, quiz.captions(d)), [])

    def test_history_facts_rules(self):
        fs = quiz.facts(self.src, 2026)
        wc = {f["saison"]: f["nom"] for f in fs if f["comp"] == "Q19317"}
        self.assertEqual(wc["1930"], "Uruguay")
        self.assertEqual(wc["2018"], "France")
        self.assertEqual(wc["2022"], "Argentine")      # sans source mais vieille de 3 ans ou plus
        self.assertNotIn("2026", wc)                   # trop récente et sans source : écartée
        euro = {f["saison"] for f in fs if f["comp"] == "Q260858"}
        self.assertNotIn("2004", euro)                 # deux vainqueurs dans Wikidata : écartée
        firsts = {f["comp"]: f["nom"] for f in fs if f["premier"]}
        self.assertEqual(firsts, {"Q19317": "Uruguay", "Q260858": "Union soviétique", "Q18756": "Real Madrid"})
        # Ballon d'Or : série incomplète dans Wikidata (1956 absent) -> jamais de question « premier Ballon d'Or »
        self.assertFalse(any(f["premier"] for f in fs if f["comp"] == quiz.BALLON_OR))
        bdo = {f["saison"]: f["nom"] for f in fs if f["comp"] == quiz.BALLON_OR}
        self.assertEqual(bdo["1998"], "Zinedine Zidane")
        self.assertEqual(bdo["2018"], "Luka Modrić")
        self.assertNotIn("2024", bdo)                  # récent et sans source : écarté

    def test_histoire_questions(self):
        for seed in range(6):
            d, notes = quiz.build("histoire", self.src, TODAY, random.Random(seed), {"defis": []})
            self.assertIsNotNone(d, notes)
            self.assertEqual(len(d["questions"]), 3)
            for q in d["questions"]:
                self.assertEqual(len(set(q["options"])), 4)
                self.assertEqual(q["options"][q["bonne"]], q["reponse"])
            p = quiz.props(d)
            self.assertEqual(guard.check(p, quiz.captions(d)), [])
            self.assertTrue(25 <= p["total"] <= 45, p["total"])
            self.assertEqual(len(p["tl"]["questions"]), 3)

    def test_first_question_wording(self):
        d, _ = quiz.build("histoire", self.src, TODAY, random.Random(3), {"defis": []})
        qs = [q["q"] for q in d["questions"]]
        self.assertTrue(any("toute première Coupe du monde (1930)" in q or "première Coupe des clubs champions" in q
                            or "tout premier Euro" in q for q in qs), qs)


class Photos(unittest.TestCase):
    def test_licences(self):
        ok = {"License": "cc-by-sa-4.0", "Artist": "<a href='x'>Y.Leclercq©</a>", "AttributionRequired": "true",
              "Restrictions": "", "thumb": "https://x/y.jpg", "LicenseShortName": "CC BY-SA 4.0"}
        self.assertEqual(qd.photo_ok(ok), (True, ""))
        self.assertEqual(qd.credit(ok), "Photo : Y.Leclercq, CC BY-SA 4.0, Wikimedia Commons")
        self.assertFalse(qd.photo_ok({**ok, "License": "cc-by-nc-4.0"})[0])      # pas d'usage commercial
        self.assertFalse(qd.photo_ok({**ok, "License": "fair use"})[0])
        self.assertFalse(qd.photo_ok({**ok, "Restrictions": "personality"})[0])  # droit à l'image signalé
        self.assertFalse(qd.photo_ok({**ok, "Artist": ""})[0])                    # crédit obligatoire, auteur inconnu
        self.assertTrue(qd.photo_ok({**ok, "License": "cc0", "AttributionRequired": "false", "Artist": ""})[0])
        self.assertTrue(qd.photo_ok({**ok, "License": "pd"})[0])

    def test_saved_commons_answers(self):
        src = qd.Source(SAMPLES)
        files = src.images(["Q45901", "Q615"])
        meta = src.commons(files["Q45901"] + files["Q615"])
        self.assertTrue(qd.photo_ok(meta[files["Q45901"][0]])[0])
        self.assertFalse(qd.photo_ok(meta[files["Q615"][0]])[0])  # photo de Messi : restriction « personality »

    def test_credit_in_captions_and_props(self):
        d = {"type": "carriere", "question": "Devine le joueur grâce à sa carrière"}
        caps = quiz.captions(d, "Photo : Web Summit, CC BY 2.0, Wikimedia Commons")
        for k in ("tiktok", "youtube_description", "instagram", "facebook"):
            self.assertIn("Web Summit, CC BY 2.0", caps[k])
        self.assertNotIn("Web Summit", caps["youtube_title"])

    def test_photo_download_only_when_licence_ok(self):
        import run_quiz
        src = qd.Source(SAMPLES)
        alerts = []
        self.assertIsNone(run_quiz.photo_for(src, "Q615", alerts))  # restriction -> pas de photo
        self.assertTrue(any("restriction" in a for a in alerts))
        live = qd.Source(None)
        resp = mock.Mock(status_code=200, content=b"\xff\xd8jpeg", headers={"content-type": "image/jpeg"})
        resp.raise_for_status = lambda: None
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(run_quiz, "PHOTOS", Path(tmp)), \
                mock.patch.object(live, "images", return_value={"Q45901": ["H.jpg"]}), \
                mock.patch.object(live, "commons", return_value={"H.jpg": {
                    "License": "cc-by-2.0", "LicenseShortName": "CC BY 2.0", "Artist": "Web Summit",
                    "AttributionRequired": "true", "Restrictions": "", "thumb": "https://thumb/x.jpg"}}), \
                mock.patch("requests.get", return_value=resp):
            ph = run_quiz.photo_for(live, "Q45901", [])
            self.assertEqual(ph["src"], "quiz_photos/Q45901.jpg")
            self.assertEqual(ph["credit"], "Photo : Web Summit, CC BY 2.0, Wikimedia Commons")
            self.assertTrue((Path(tmp) / "Q45901.jpg").exists())


class Presentateur(unittest.TestCase):
    def test_slots_add_time_and_work_without_clips(self):
        src = qd.Source(SAMPLES)
        d, _ = quiz.build("carriere", src, TODAY, random.Random(1), {"defis": []}, players=["Q48892"])
        p0 = quiz.props(d)
        self.assertIsNone(p0["intro"])
        p1 = quiz.props(d, intro={"src": "presentateur/intro.mp4", "dur": 4.0},
                        outro={"src": "presentateur/conclusion.mp4", "dur": 3.0})
        self.assertAlmostEqual(p1["total"], p0["total"] + 7.0, places=1)
        self.assertEqual(p1["tl"], p0["tl"])  # le quiz garde son minutage, décalé dans la vidéo


class CompteLeFlairFoot(unittest.TestCase):
    """Quiz publié sur Le Flair Foot (QUIZ_COMPTE=leflairfoot) : marque, historique à part, pas de mot de paris."""

    def setUp(self):
        import importlib
        import os
        self._old = os.environ.get("QUIZ_COMPTE")
        os.environ["QUIZ_COMPTE"] = "leflairfoot"
        from pipeline import quiz as q
        self.q = importlib.reload(q)

    def tearDown(self):
        import importlib
        import os
        if self._old is None:
            os.environ.pop("QUIZ_COMPTE", None)
        else:
            os.environ["QUIZ_COMPTE"] = self._old
        from pipeline import quiz as q
        importlib.reload(q)

    def test_marque_et_historique(self):
        m = self.q.marque()
        self.assertEqual(m["handle"], "@leflairfoot")
        self.assertEqual(m["police"], "Anton")
        self.assertTrue(str(self.q.ETAT).endswith("etat/quiz_leflairfoot"))
        self.assertIn("LIEN EN BIO", m["abonne"])

    def test_props_et_legendes(self):
        import datetime as dt
        import random
        from pipeline import guard, quiz_data
        src = quiz_data.Source(Path(__file__).resolve().parents[1] / "samples" / "quiz")
        d, _ = self.q.build("histoire", src, dt.date(2026, 12, 23), random.Random(1), {"defis": []})
        self.assertIsNotNone(d)
        p = self.q.props(d)
        caps = self.q.captions(d)
        self.assertEqual(p["police"], "Anton")
        self.assertEqual(p["handle"], "@leflairfoot")
        self.assertIn("#leflairfoot", caps["tiktok"])
        self.assertIn("lien en bio", caps["instagram"])
        self.assertEqual(guard.check(p, caps), [])


class AucunMatch(unittest.TestCase):
    def test_repere_jour_sans_match(self):
        import subprocess
        import sys
        import tempfile
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            empty = Path(tmp) / "matchs.json"
            empty.write_text("[]")
            out = Path(tmp) / "out"
            subprocess.run([sys.executable, "run_daily.py", "--data", str(empty), "--no-voice", "--no-render",
                            "--no-publish", "--out", str(out), "--date", "2026-12-24"],
                           cwd=root, check=True, capture_output=True, env={"PATH": "/usr/bin:/bin"})
            self.assertEqual((out / "aucun_match").read_text(), "2026-12-24")


class Accroches(unittest.TestCase):
    def test_pas_de_faux_chiffres(self):
        for kind, bank in quiz.HOOKS.items():
            self.assertGreaterEqual(len(bank), 4, kind)
            for big, sub, voix in bank:
                self.assertNotIn("%", big + sub + voix)
                self.assertLessEqual(len(voix), 80, voix)
                self.assertEqual(guard.check({"t": big + " " + sub}, {"v": voix}), [])

    def test_pas_la_meme_accroche_que_les_derniers_quiz(self):
        quiz._HIST = {"defis": [{"accroche": h[2]} for h in quiz.HOOKS["histoire"][:-1]]}
        try:
            for seed in range(10):
                self.assertEqual(quiz.pick_hook("histoire", random.Random(seed)), quiz.HOOKS["histoire"][-1])
        finally:
            quiz._HIST = {}


class VoixOff(unittest.TestCase):
    def test_script_et_minutage(self):
        from pipeline import quiz_voix
        d = {"type": "trois_clubs", "clubs": ["Monaco", "Juventus", "Arsenal"], "voix_accroche": "Seul un vrai vétéran.",
             "voix_reponse": "C'était Thierry Henry !", "hook": {"big": "A", "sub": "B"}}
        s = quiz_voix.script(d, "Lien en bio.")
        self.assertEqual(s["elements"], ["Monaco.", "Juventus.", "Arsenal."])
        self.assertTrue(s["fin"].endswith("Lien en bio."))
        dur = {"accroche": 3.0, "elements": [1.5, 1.5, 1.5], "rebours": 1.2, "compte": [0.5, 0.5, 0.5],
               "reponse": 1.4, "fin": 5.0}
        tl = quiz.timeline(d, dur=dur)
        cues = tl["voix"]
        self.assertEqual(cues[0], ("accroche", 0, 0.2))
        self.assertGreaterEqual(tl["clubs"][0], 3.4)                      # après l'accroche
        self.assertGreaterEqual(tl["clubs"][1] - tl["clubs"][0], 1.7)     # le temps de dire le club
        starts = [x for _, _, x in cues]
        self.assertEqual(starts, sorted(starts))                          # jamais deux phrases dans le désordre
        self.assertGreaterEqual(tl["total"], tl["outro"] + 5.0)          # la fin est dite en entier
        for name in ("piper", "edge"):
            self.assertIn(name, quiz_voix.MOTEURS)
