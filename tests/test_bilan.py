"""Tests hors ligne de la vidéo Bilan (aucune vraie requête).

  python -m unittest discover -s tests -v
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline import bilan, checks, config, guard, publisher, results

ARS = {"id": 57, "short": "Arsenal", "name": "Arsenal FC", "tla": "ARS"}
MUN = {"id": 66, "short": "Man United", "name": "Manchester United FC", "tla": "MUN"}
SCP = {"id": 498, "short": "Sporting CP", "name": "Sporting Clube de Portugal", "tla": "SPO"}
EST = {"id": 582, "short": "Estoril Praia", "name": "GD Estoril Praia", "tla": "EST"}


def det(tid, typ, minute, who="", **flags):
    d = {"type": {"text": typ}, "clock": {"displayValue": minute}, "team": {"id": tid}, "scoringPlay": False,
         "redCard": False, "yellowCard": False, "penaltyKick": False, "ownGoal": False, "shootout": False}
    d.update(flags)
    if who:
        d["athletesInvolved"] = [{"displayName": who}]
    return d


def espn_event(hs, as_, details, home="Arsenal", away="Manchester United", date="2026-12-20T16:30Z",
               status="STATUS_FULL_TIME"):
    return {"id": "401879204", "date": date, "competitions": [{
        "status": {"type": {"name": status, "completed": status.startswith("STATUS_F")}},
        "competitors": [{"homeAway": "home", "score": str(hs), "team": {"id": "1", "displayName": home}},
                        {"homeAway": "away", "score": str(as_), "team": {"id": "2", "displayName": away}}],
        "details": details}]}


ARS_MUN = espn_event(3, 2, [det("1", "Goal", "7'", "Christos Tzolis", scoringPlay=True),
                            det("1", "Goal - Header", "32'", "Piero Hincapié", scoringPlay=True),
                            det("2", "Yellow Card", "35'", "Mason Mount", yellowCard=True),
                            det("2", "Penalty - Scored", "45'+4'", "Bruno Fernandes", scoringPlay=True, penaltyKick=True),
                            det("1", "Goal", "49'", "Kai Havertz", scoringPlay=True),
                            det("2", "Goal - Header", "52'", "Bruno Fernandes", scoringPlay=True)])


def res_of(event, home=ARS, away=MUN, utc="2026-12-20T16:30:00+00:00"):
    e = results.parse_espn_event(event)
    return {"state": "fini", "match": {"id": 1, "utc": utc, "competition": "PL", "home": home, "away": away},
            "score": e["score"], "facts": e["facts"], "source": "ESPN"}


def pred(outcome, home=ARS, away=MUN, lines=("ARSENAL", "GAGNE")):
    return {"outcome": outcome, "lines": list(lines), "home": home, "away": away}


class VerdictTextTest(unittest.TestCase):
    def test_parse(self):
        p = lambda t: bilan.parse_verdict_text(t, ARS, MUN)
        self.assertEqual(p("ARSENAL GAGNE"), "home")
        self.assertEqual(p("UNITED S'IMPOSE"), "away")
        self.assertEqual(p("ARSENAL NE PERD PAS"), "home_or_draw")
        self.assertEqual(p("MAN UNITED INVAINCU"), "away_or_draw")
        self.assertEqual(p("MATCH NUL"), "draw")
        self.assertEqual(p("ARSENAL GAGNE MAIS UNITED MARQUE"), "home")
        self.assertIsNone(p("UNITED VA MARQUER"))   # pas de verdict sur le vainqueur : jamais deviné
        self.assertIsNone(p("BEAU MATCH"))

    def test_legacy_record_from_caption(self):
        rec = {"captions": {"tiktok": "24 points d'écart.\nMon verdict : Sporting gagne. Et toi ?"}}
        p = bilan.prediction_from_record(rec, SCP, EST)
        self.assertEqual(p["outcome"], "home")
        self.assertEqual(p["lines"], ["SPORTING", "GAGNE"])

    def test_judge(self):
        self.assertTrue(bilan.judge("home", {"home": 3, "away": 2}))
        self.assertFalse(bilan.judge("home", {"home": 2, "away": 2}))
        self.assertTrue(bilan.judge("home_or_draw", {"home": 2, "away": 2}))
        self.assertFalse(bilan.judge("away_or_draw", {"home": 1, "away": 0}))
        self.assertTrue(bilan.judge("draw", {"home": 0, "away": 0}))

    def test_script_check_catches_mismatch(self):
        from pipeline import writer
        s = writer.template_match({"home": {"short": "Arsenal", "position": 1}, "away": {"short": "Man United", "position": 19}})
        m = {"home": {"short": "Arsenal", "name": "Arsenal FC"}, "away": {"short": "Man United", "name": "Man United FC"}}
        self.assertFalse([p for p in checks.check_script(m, s) if p["code"] == "verdict"])
        s["prediction"] = {"outcome": "away"}
        self.assertTrue([p for p in checks.check_script(m, s) if p["code"] == "verdict"])


class EspnTest(unittest.TestCase):
    def test_parse_event(self):
        e = results.parse_espn_event(ARS_MUN)
        self.assertEqual(e["score"], {"home": 3, "away": 2})
        kinds = [(f["kind"], f["side"], f["minute"]) for f in e["facts"]]
        self.assertIn(("penalty", "away", "45+4"), kinds)
        self.assertIn(("jaune", "away", "35"), kinds)
        self.assertEqual(kinds[0], ("but", "home", "7"))

    def test_match_found_by_names(self):
        ev = espn_event(1, 0, [], home="Sporting CP", away="Estoril", date="2026-12-22T20:45Z")
        with mock.patch("pipeline.results._get_json", return_value={"events": [ev]}):
            r = results.espn_result({"competition": "PPL", "utc": "2026-12-22T20:45:00+00:00", "home": SCP, "away": EST})
        self.assertEqual(r["score"], {"home": 1, "away": 0})

    def test_wrong_teams_not_matched(self):
        ev = espn_event(1, 0, [], home="Braga", away="Académico de Viseu", date="2026-12-22T18:45Z")
        with mock.patch("pipeline.results._get_json", return_value={"events": [ev]}):
            r = results.espn_result({"competition": "PPL", "utc": "2026-12-22T20:45:00+00:00", "home": SCP, "away": EST})
        self.assertIsNone(r)


class FinalResultTest(unittest.TestCase):
    M = {"id": 7, "utc": "2026-12-20T16:30:00+00:00", "competition": "PL", "home": ARS, "away": MUN}

    def run_with(self, espn, fd, tsdb=None, ol=None, m=None):
        with mock.patch("pipeline.results.espn_result", return_value=espn), \
                mock.patch("pipeline.results.fd_result", return_value=fd), \
                mock.patch("pipeline.results.tsdb_result", return_value=tsdb), \
                mock.patch("pipeline.results.openliga_result", return_value=ol):
            return results.final_result(dict(m or self.M))

    def test_third_source_disagrees_waits(self):
        r = self.run_with(results.parse_espn_event(ARS_MUN), None,
                          tsdb={"score": {"home": 2, "away": 2}, "finished": True, "facts": []})
        self.assertEqual(r["state"], "attente")
        self.assertIn("TheSportsDB 2-2", r["why"])

    def test_espn_down_thesportsdb_score_and_red_card(self):
        r = self.run_with(None, None, tsdb={"score": {"home": 3, "away": 2}, "finished": True,
                                            "facts": [{"kind": "rouge", "side": "home", "minute": "30", "player": "W. Saliba"}]})
        self.assertEqual((r["state"], r["source"]), ("fini", "TheSportsDB"))
        self.assertEqual(r["facts"][0]["kind"], "rouge")
        self.assertFalse(r["facts_complets"])

    def test_espn_down_openligadb_goals_for_bundesliga(self):
        goals = [{"kind": "but", "side": "home", "minute": "12", "player": "Harry Kane"},
                 {"kind": "penalty", "side": "home", "minute": "70", "player": "Harry Kane"}]
        m = {**self.M, "competition": "BL1"}
        r = self.run_with(None, {"status": "FINISHED", "score": {"home": 2, "away": 0}, "home": ARS, "away": MUN},
                          ol={"score": {"home": 2, "away": 0}, "finished": True, "facts": goals}, m=m)
        self.assertEqual(r["source_faits"], "OpenLigaDB")
        self.assertTrue(r["facts_complets"])
        self.assertEqual(r["source"], "football-data.org + OpenLigaDB")

    def test_incomplete_goal_list(self):
        ev = espn_event(2, 1, [det("1", "Goal", "10'", "Kai Havertz", scoringPlay=True),
                               det("2", "Goal", "90'+3'", "Bruno Fernandes", scoringPlay=True)])
        r = self.run_with(results.parse_espn_event(ev), None)
        self.assertFalse(r["facts_complets"])

    def test_two_sources_agree(self):
        r = self.run_with(results.parse_espn_event(ARS_MUN),
                          {"status": "FINISHED", "score": {"home": 3, "away": 2}, "home": ARS, "away": MUN})
        self.assertEqual(r["state"], "fini")
        self.assertEqual(r["source"], "ESPN + football-data.org")

    def test_sources_disagree_waits(self):
        r = self.run_with(results.parse_espn_event(ARS_MUN),
                          {"status": "FINISHED", "score": {"home": 3, "away": 3}, "home": ARS, "away": MUN})
        self.assertEqual(r["state"], "attente")

    def test_football_data_alone(self):
        r = self.run_with(None, {"status": "FINISHED", "score": {"home": 3, "away": 2}, "home": ARS, "away": MUN})
        self.assertEqual((r["state"], r["facts"]), ("fini", []))

    def test_postponed(self):
        r = self.run_with(None, {"status": "POSTPONED", "score": {"home": None, "away": None}, "home": ARS, "away": MUN})
        self.assertEqual(r["state"], "annule")


class SecoursTest(unittest.TestCase):
    """TheSportsDB et OpenLigaDB : lecture des réponses (réseau simulé)."""

    def test_thesportsdb(self):
        def fake(url, params):
            if url.endswith("searchevents.php"):
                return {"event": [{"idEvent": "9", "strSport": "Soccer", "intHomeScore": "1", "intAwayScore": "1",
                                   "strStatus": "Match Finished"}]}
            return {"timeline": [
                {"strTimeline": "Card", "strTimelineDetail": "Yellow Card", "intTime": "6", "strPlayer": "A", "strHome": "No"},
                {"strTimeline": "Card", "strTimelineDetail": "Red Card", "intTime": "33", "strPlayer": "William Saliba", "strHome": "Yes"},
                {"strTimeline": "Goal", "strTimelineDetail": "Normal Goal", "intTime": "40", "strPlayer": "B", "strHome": "No"}]}
        with mock.patch("pipeline.results._get_json", side_effect=fake):
            r = results.tsdb_result({"utc": "2026-12-20T16:30:00+00:00", "home": ARS, "away": MUN})
        self.assertEqual(r["score"], {"home": 1, "away": 1})
        self.assertTrue(r["finished"])
        self.assertEqual(r["facts"], [{"kind": "rouge", "side": "home", "minute": "33", "player": "William Saliba"}])

    def test_thesportsdb_not_found(self):
        with mock.patch("pipeline.results._get_json", return_value={"event": None}):
            self.assertIsNone(results.tsdb_result({"utc": "2026-12-20T16:30:00+00:00", "home": ARS, "away": MUN}))

    def test_openligadb(self):
        rows = [{"matchDateTimeUTC": "2026-12-19T19:30:00Z", "matchIsFinished": True,
                 "team1": {"teamName": "FC Bayern München", "shortName": "Bayern"},
                 "team2": {"teamName": "Borussia Dortmund", "shortName": "BVB"},
                 "matchResults": [{"resultName": "Halbzeit", "pointsTeam1": 1, "pointsTeam2": 0},
                                  {"resultName": "Endergebnis", "pointsTeam1": 2, "pointsTeam2": 1}],
                 "goals": [{"matchMinute": 20, "scoreTeam1": 1, "scoreTeam2": 0, "goalGetterName": "Harry Kane", "isPenalty": True},
                           {"matchMinute": 55, "scoreTeam1": 1, "scoreTeam2": 1, "goalGetterName": "Dayot Upamecano", "isOwnGoal": True},
                           {"matchMinute": 88, "scoreTeam1": 2, "scoreTeam2": 1, "goalGetterName": "Jamal Musiala"}]}]
        bay = {"short": "Bayern", "name": "FC Bayern München", "tla": "FCB"}
        bvb = {"short": "Dortmund", "name": "Borussia Dortmund", "tla": "BVB"}
        with mock.patch("pipeline.results._get_json", return_value=rows):
            r = results.openliga_result({"competition": "BL1", "utc": "2026-12-19T19:30:00+00:00", "home": bay, "away": bvb})
        self.assertEqual(r["score"], {"home": 2, "away": 1})
        self.assertEqual([(f["kind"], f["side"]) for f in r["facts"]], [("penalty", "home"), ("csc", "home"), ("but", "home")])
        self.assertIsNone(results.openliga_result({"competition": "PL", "utc": "2026-12-19T19:30:00+00:00", "home": bay, "away": bvb}))


class ReasonTest(unittest.TestCase):
    def test_validated_highlight_is_from_winning_team(self):
        b = bilan.build({"id": "a"}, pred("home"), res_of(ARS_MUN), {"entrees": []}, dt.date(2026, 12, 21))
        self.assertTrue(b["ok"])
        self.assertIn("TZOLIS", b["why"]["text"])   # pas Fernandes (doublé, mais côté United)

    def test_red_card_reason(self):
        ev = espn_event(0, 1, [det("1", "Red Card", "20'", "William Saliba", redCard=True),
                               det("2", "Goal", "60'", "Bruno Fernandes", scoringPlay=True)])
        with mock.patch.object(config, "OPENROUTER_API_KEY", ""), mock.patch.object(config, "ANTHROPIC_API_KEY", ""), \
                mock.patch.object(config, "LLM_OK", False):
            b = bilan.build({"id": "a"}, pred("home"), res_of(ev), {"entrees": []}, dt.date(2026, 12, 21))
        self.assertFalse(b["ok"])
        self.assertEqual(b["why"]["title"], "CARTON ROUGE")
        self.assertIn("20e", b["why"]["voice"])

    def test_missed_penalty_reason(self):
        ev = espn_event(0, 0, [det("1", "Penalty - Missed", "70'", "Bukayo Saka", penaltyKick=True)])
        b = bilan.build({"id": "a"}, pred("home"), res_of(ev), {"entrees": []}, dt.date(2026, 12, 21))
        self.assertEqual(b["why"]["title"], "PENALTY RATÉ")

    def test_late_goal_reason(self):
        ev = espn_event(1, 1, [det("1", "Goal", "10'", "Kai Havertz", scoringPlay=True),
                               det("2", "Goal", "90'+3'", "Bruno Fernandes", scoringPlay=True)])
        b = bilan.build({"id": "a"}, pred("home"), res_of(ev), {"entrees": []}, dt.date(2026, 12, 21))
        self.assertEqual(b["why"]["title"], "BUT TARDIF")

    def test_incomplete_goals_no_late_goal_claim(self):
        ev = espn_event(1, 1, [det("1", "Goal", "10'", "Kai Havertz", scoringPlay=True),
                               det("2", "Goal", "90'+3'", "Bruno Fernandes", scoringPlay=True)])
        res = {**res_of(ev), "facts_complets": False}
        with mock.patch.object(config, "LLM_OK", False):
            b = bilan.build({"id": "a"}, pred("home"), res, {"entrees": []}, dt.date(2026, 12, 21))
        self.assertIsNone(b["why"])                # on ne sait pas si c'était le dernier but

    def test_no_fact_no_llm_means_no_reason(self):
        ev = espn_event(0, 2, [det("2", "Goal", "30'", "Bruno Fernandes", scoringPlay=True),
                               det("2", "Goal", "60'", "Amad Diallo", scoringPlay=True)])
        with mock.patch.object(config, "LLM_OK", False):
            b = bilan.build({"id": "a"}, pred("home"), res_of(ev), {"entrees": []}, dt.date(2026, 12, 21))
        self.assertFalse(b["ok"])
        self.assertIsNone(b["why"])                # juste « Raté », aucune excuse inventée
        self.assertNotIn("Pourquoi", bilan.voice_text(b))

    def test_web_reason_filter(self):
        ok = {"trouve": True, "titre": "BLESSURE", "texte": "SALIBA SORT À LA 10E", "phrase": "Saliba est sorti blessé à la 10e.",
              "source": "https://www.lequipe.fr/Football/article"}
        self.assertEqual(bilan.check_web_reason(ok)["source"], "lequipe.fr")
        self.assertIsNone(bilan.check_web_reason({**ok, "source": "blog-foot-pas-fiable.com"}))
        self.assertIsNone(bilan.check_web_reason({**ok, "trouve": False}))
        self.assertIsNone(bilan.check_web_reason({**ok, "phrase": "L'arbitre a été nul ce soir."}))
        self.assertIsNone(bilan.check_web_reason({**ok, "texte": "LA COTE ÉTAIT TROP BASSE"}))
        self.assertIsNone(bilan.check_web_reason({**ok, "texte": "X" * 60}))


class CounterTest(unittest.TestCase):
    def test_misses_count_and_no_duplicates(self):
        h = {"entrees": []}
        bilan.record_verdict(h, {"match_id": 1, "date": "2026-12-22", "etat": "valide"})
        bilan.record_verdict(h, {"match_id": 2, "date": "2026-12-23", "etat": "rate"})
        bilan.record_verdict(h, {"match_id": 2, "date": "2026-12-23", "etat": "valide"})  # jamais réécrit
        bilan.record_verdict(h, {"match_id": 3, "date": "2026-12-24", "etat": "annule"})  # pas compté
        self.assertEqual(bilan.counter(h), {"n": 1, "total": 2, "since": "2026-12-22"})
        self.assertEqual(bilan.since_label("2026-12-22"), "22 décembre")

    def test_safe_links(self):
        self.assertTrue(bilan.safe_link("https://www.youtube.com/shorts/abc"))
        self.assertTrue(bilan.safe_link("https://www.facebook.com/reel/123"))
        self.assertIsNone(bilan.safe_link("http://www.youtube.com/shorts/abc"))
        self.assertIsNone(bilan.safe_link("https://youtube.com.piege.xyz/abc"))
        self.assertIsNone(bilan.safe_link(None))

    def test_captions_clean_and_linked(self):
        rec = {"id": "a", "posts": [{"platform": "youtube", "state": "PUBLISHED", "url": "https://youtube.com/shorts/x"},
                                    {"platform": "tiktok", "state": "PUBLISHED", "url": "https://www.tiktok.com/@a/video/1"}]}
        for ev, outcome in ((ARS_MUN, "home"), (ARS_MUN, "away")):
            b = bilan.build(rec, pred(outcome), res_of(ev), {"entrees": []}, dt.date(2026, 12, 21))
            caps = bilan.bilan_captions(b)
            self.assertEqual(guard.check(caps), [])
            self.assertIn("https://youtube.com/shorts/x", caps["youtube_description"])
            self.assertNotIn("http", caps["tiktok"])          # TikTok : pas de lien, « sur le profil »
            self.assertIn("sur le profil", caps["tiktok"])
            p = bilan.bilan_props(b, [[i * 0.3, i * 0.3 + 0.25, w] for i, w in enumerate(bilan.voice_text(b).split())], "")
            self.assertEqual(guard.check(p), [])
            self.assertFalse([w for w in p["words"] if w[2] in (":", "!")])  # pas de ponctuation seule à l'écran
            self.assertLess(p["t"]["score"], p["t"]["stamp"])
            self.assertLess(p["t"]["stamp"], p["t"]["counter"])


def published_record(mid=401, hours_ago=12, test=False, state="PUBLISHED", prediction=True):
    ko = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=hours_ago)
    r = {"id": f"flair-{mid}", "key": ("test:" if test else "") + f"Match:{mid}", "format": "Match",
         "label": "Sporting CP – Estoril Praia (Match)", "created": ko.isoformat(), "status": "termine",
         "matches": [{"id": mid, "utc": ko.isoformat()}],
         "captions": {"tiktok": "Mon verdict : Sporting gagne. Et toi ?"},
         "posts": [{"platform": "youtube", "state": state, "url": "https://youtube.com/shorts/z"}]}
    if prediction:
        r["match_info"] = {"home": SCP, "away": EST, "competition": "PPL"}
        r["prediction"] = pred("home", SCP, EST, ("SPORTING", "GAGNE"))
    return r


class PendingTest(unittest.TestCase):
    def test_filters(self):
        now = dt.datetime.now(dt.timezone.utc)
        recs = [published_record(1), published_record(2, test=True), published_record(3, state="ERROR_FINAL"),
                published_record(4, hours_ago=-3), published_record(5, hours_ago=24 * 6), published_record(6)]
        h = {"entrees": [{"match_id": 6, "date": "x", "etat": "valide", "video": "publiee"}]}
        ids = [x["match"]["id"] for x in bilan.pending(recs, h, now)]
        self.assertEqual(ids, [1])

    def test_waits_for_the_end_of_the_match(self):
        now = dt.datetime.now(dt.timezone.utc)
        h = {"entrees": []}
        self.assertEqual(bilan.pending([published_record(1, hours_ago=2)], h, now), [])   # match en cours
        self.assertEqual(len(bilan.pending([published_record(1, hours_ago=2.5)], h, now)), 1)

    def test_judged_but_not_published_is_retried(self):
        now = dt.datetime.now(dt.timezone.utc)
        h = {"entrees": [{"match_id": 1, "date": "x", "etat": "valide"}]}
        self.assertEqual(len(bilan.pending([published_record(1)], h, now)), 1)


class RunBilanTest(unittest.TestCase):
    """Le passage du matin, de bout en bout, sans réseau ni rendu."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.patches = [mock.patch.object(bilan, "HIST", root / "etat" / "bilan" / "historique.json"),
                        mock.patch.object(config, "ETAT", root / "etat" / "publications"),
                        mock.patch.object(config, "LLM_OK", False)]
        for p in self.patches:
            p.start()
        self.out = root / "out"
        self.out.mkdir()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def go(self, recs, result):
        import run_daily
        args = argparse.Namespace(no_voice=True, no_render=True)
        report, alerts = {"videos": []}, []
        with mock.patch("pipeline.results.final_result", return_value=result):
            run_daily.run_bilan(dt.date.today(), self.out, args, alerts, report, False, records=recs)
        return report, alerts

    def test_legacy_record_validated(self):
        rec = published_record(9, prediction=False)  # analyse publiée avant cette mise à jour
        ev = espn_event(2, 0, [det("1", "Goal", "12'", "Luis Suárez", scoringPlay=True),
                               det("1", "Goal", "70'", "Luis Suárez", scoringPlay=True)], home="Sporting CP", away="Estoril")
        res = res_of(ev, SCP, EST, utc=rec["matches"][0]["utc"])
        res["match"]["id"] = 9
        report, alerts = self.go([rec], res)
        self.assertEqual(len(report["videos"]), 1, alerts)
        v = report["videos"][0]
        self.assertEqual(v["format"], "Bilan")
        self.assertIn("VALIDÉ", v["captions"]["tiktok"])
        self.assertIn("Doublé de Suárez", v["script_voix"])
        h = json.loads(bilan.HIST.read_text())
        self.assertEqual(h["entrees"][0]["etat"], "valide")
        props = json.loads((self.out / "bilan_sportingcp_estorilpraia.props.json").read_text())
        self.assertTrue(props["ok"])

    def test_unreadable_verdict_blocks(self):
        rec = published_record(9, prediction=False)
        rec["captions"] = {"tiktok": "Beau match en vue"}
        res = res_of(espn_event(1, 0, [], home="Sporting CP", away="Estoril"), SCP, EST)
        report, alerts = self.go([rec], res)
        self.assertEqual(report["videos"], [])
        self.assertTrue(any("illisible" in a for a in alerts))

    def test_postponed_not_counted(self):
        res = {"state": "annule", "match": {"id": 9}, "why": "match POSTPONED", "notes": []}
        report, alerts = self.go([published_record(9)], res)
        h = json.loads(bilan.HIST.read_text())
        self.assertEqual(bilan.counter(h)["total"], 0)
        self.assertEqual(report["videos"], [])


class SoirTest(RunBilanTest):
    """Passage du soir (run_bilan.py)."""

    def test_pret_without_requests(self):
        import run_bilan
        pub = config.ETAT
        pub.mkdir(parents=True, exist_ok=True)
        (pub / "a.json").write_text(json.dumps(published_record(1, hours_ago=3)))
        (pub / "b.json").write_text(json.dumps(published_record(2, hours_ago=1)))
        self.assertEqual(run_bilan.pret(), {"bilan": 1, "verif": 0})

    def test_quiet_wait_in_the_evening(self):
        import run_daily
        rec = published_record(9, hours_ago=3)
        args = argparse.Namespace(no_voice=True, no_render=True)
        wait = {"state": "attente", "match": {"id": 9}, "why": "aucune source", "notes": []}
        for quiet, expected in ((5, 0), (0, 1)):
            report, alerts = {"videos": []}, []
            with mock.patch("pipeline.results.final_result", return_value=wait):
                run_daily.run_bilan(dt.date.today(), self.out, args, alerts, report, False, records=[rec], quiet_hours=quiet)
            self.assertEqual(len(alerts), expected)

    def test_wording_same_evening_and_next_day(self):
        rec = published_record(9, hours_ago=3)
        res = res_of(espn_event(1, 0, [det("1", "Goal", "12'", "Luis Suárez", scoringPlay=True)], home="Sporting CP",
                                away="Estoril"), SCP, EST, utc=rec["matches"][0]["utc"])
        pub = dt.datetime.fromisoformat(rec["created"]).date()
        b = bilan.build(rec, pred("home", SCP, EST, ("SPORTING", "GAGNE")), res, {"entrees": []}, pub)
        self.assertTrue(bilan.voice_text(b).startswith("Ce matin, on t'avait dit"))
        b = bilan.build(rec, pred("home", SCP, EST, ("SPORTING", "GAGNE")), res, {"entrees": []}, pub + dt.timedelta(days=1))
        self.assertTrue(bilan.voice_text(b).startswith("Hier, on t'avait dit"))


class EssaisTest(RunBilanTest):
    def test_failed_publication_retried_three_times_then_abandoned(self):
        import run_daily
        bilan.save_history({"entrees": [{"match_id": 9, "date": "2026-12-22", "etat": "valide"}]})
        v = {"file": "b.mp4", "format": "Bilan", "label": "Sporting – Estoril (Bilan)", "publiable": True, "checks": [],
             "captions": {"tiktok": "x"}, "matches": [{"id": 9}], "bilan_match_id": 9}
        args = argparse.Namespace()
        with mock.patch("pipeline.publisher.publish", return_value={"ok": False, "label": "x", "message": "refus"}), \
                mock.patch("pipeline.notify.send_text"), mock.patch("pipeline.notify.send_video"), \
                mock.patch.object(config, "TEST_PRIVE", False):
            for i in range(3):
                alerts = []
                run_daily.finish(dt.date.today(), self.out, {"videos": [dict(v)]}, alerts, [], True, [], args)
        e = json.loads(bilan.HIST.read_text())["entrees"][0]
        self.assertEqual((e["essais"], e["video"]), (3, "abandon"))
        self.assertTrue(any("abandonnée" in a for a in alerts))
        self.assertEqual(bilan.counter(json.loads(bilan.HIST.read_text()))["total"], 1)  # le verdict reste compté


class PublishBilanTest(unittest.TestCase):
    def test_finished_match_not_blocked_and_extra_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "b.mp4"
            video.write_bytes(b"\0" * 1000)
            caps = {"tiktok": "Arsenal 3-2 Man United : VALIDÉ", "youtube_title": "Arsenal 3-2 Man United #shorts",
                    "youtube_description": "Arsenal 3-2 Man United : VALIDÉ #shorts", "instagram": "Arsenal 3-2 Man United",
                    "facebook": "Arsenal 3-2 Man United : VALIDÉ"}
            m = {"id": 77, "utc": "2026-12-20T16:30:00+00:00", "home": ARS, "away": MUN}
            sent = {"request_id": "r1", "posts": [{"platform": "youtube", "state": "QUEUE", "tries": 1}], "notes": []}
            with mock.patch.object(config, "ETAT", Path(tmp) / "etat"), mock.patch.object(config, "TEST_PRIVE", False), \
                    mock.patch.object(config, "PUBLIEUR", "uploadpost"), \
                    mock.patch("pipeline.checks.check_video", lambda p, f: []), \
                    mock.patch("pipeline.uploadpost.send", return_value=sent):
                r = publisher.publish(video, "Bilan", "Arsenal – Man United (Bilan)", caps, [m], {"bilan": {"etat": "valide"}})
                self.assertTrue(r["ok"], r)
                self.assertEqual(r["record"]["bilan"], {"etat": "valide"})
                again = publisher.publish(video, "Bilan", "Arsenal – Man United (Bilan)", caps, [m])
                self.assertIn("déjà publiée", again["message"])


if __name__ == "__main__":
    unittest.main()
