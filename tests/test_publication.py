"""Tests hors ligne des contrôles automatiques et de la publication Postiz (aucune vraie requête).

  python -m unittest discover -s tests -v
"""
from __future__ import annotations

import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline import checks, config, postiz, publisher, uploadpost

CAPS = {"tiktok": "Arsenal favori ?\nMon verdict : Arsenal gagne.\n#football", "youtube_title":
        "Arsenal – Man United : 3 raisons et mon verdict ⚽ #shorts", "youtube_description":
        "Analyse #football #premierleague #shorts", "instagram": "Arsenal – Man United #foot",
        "facebook": "⚽ Arsenal – Man United #foot"}
INTEGS = [{"id": "tt1", "identifier": "tiktok", "name": "leflairfoot"},
          {"id": "yt1", "identifier": "youtube", "name": "Le Flair Foot"},
          {"id": "ig1", "identifier": "instagram", "name": "leflairfoot"},
          {"id": "fb1", "identifier": "facebook", "name": "Le Flair Foot"},
          {"id": "x1", "identifier": "x", "name": "autre"}]


def match(hours=5, mid=1001):
    ko = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=hours)
    return {"id": mid, "utc": ko.isoformat(), "competition": "PL",
            "home": {"short": "Arsenal", "name": "Arsenal FC"}, "away": {"short": "Man United", "name": "Man United FC"}}


class FakePostiz:
    def __init__(self):
        self.posts, self.remote, self.n = [], [], 0

    def _resp(self, payload, status=200):
        r = mock.Mock(status_code=status, text=json.dumps(payload))
        r.json.return_value = payload
        return r

    def post(self, url, **kw):
        if url.endswith("/upload"):
            return self._resp({"id": "m1", "path": "https://uploads.postiz.com/v.mp4"})
        if url.endswith("/posts"):
            self.posts.append(kw["json"])
            out = []
            for p in kw["json"]["posts"]:
                self.n += 1
                out.append({"postId": f"p{self.n}", "integration": p["integration"]["id"]})
            return self._resp(out)
        if "api.telegram.org" in url:
            return self._resp({"ok": True, "result": {"message_id": 1}})
        raise AssertionError(url)

    def get(self, url, **kw):
        if url.endswith("/integrations"):
            return self._resp(INTEGS)
        if url.endswith("/posts"):
            return self._resp({"posts": self.remote})
        raise AssertionError(url)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.video = root / "match.mp4"
        self.video.write_bytes(b"\0" * 1000)
        self.net = FakePostiz()
        self.sent = []
        self.patches = [
            mock.patch.object(config, "ETAT", root / "etat"),
            mock.patch.object(config, "POSTIZ_API_KEY", "key"),
            mock.patch.object(config, "POSTIZ_CANAUX", ["tt1", "yt1", "ig1", "fb1", "x1", "inconnu"]),
            mock.patch.object(config, "TEST_PRIVE", False),
            mock.patch.object(config, "LABEL_IA", True),
            mock.patch.object(config, "FOOTBALL_DATA_TOKEN", ""),
            mock.patch.object(config, "ESSAIS_EN_PLUS", 2),
            mock.patch.object(config, "PUBLIEUR", "postiz"),
            mock.patch("pipeline.postiz.requests.post", self.net.post),
            mock.patch("pipeline.postiz.requests.get", self.net.get),
            mock.patch("pipeline.notify.send_text", lambda t, **k: self.sent.append(t)),
            mock.patch("pipeline.checks.check_video", lambda p, f: []),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def publish(self, caps=CAPS, fmt="Match", m=None):
        return publisher.publish(self.video, fmt, "Arsenal – Man United (Match)", caps, [m or match()])


class PublishTest(Base):
    def test_publishes_alone_when_all_checks_pass(self):
        r = self.publish()
        self.assertTrue(r["ok"], r)
        body = self.net.posts[0]
        self.assertEqual(body["type"], "now")
        kinds = {p["settings"]["__type"]: p for p in body["posts"]}
        self.assertEqual(set(kinds), {"tiktok", "youtube", "instagram", "facebook"})
        self.assertEqual(kinds["tiktok"]["settings"]["content_posting_method"], "DIRECT_POST")
        self.assertEqual(kinds["tiktok"]["settings"]["privacy_level"], "PUBLIC_TO_EVERYONE")
        self.assertEqual(kinds["youtube"]["settings"]["type"], "public")
        rec = r["record"]
        self.assertEqual(rec["status"], "envoye")
        self.assertEqual({p["postId"] for p in rec["posts"]}, {"p1", "p2", "p3", "p4"})
        self.assertTrue(any("inconnu" in x for x in rec["ignored"]))

    def test_no_duplicate(self):
        m = match()
        self.assertTrue(self.publish(m=m)["ok"])
        r = self.publish(m=m)
        self.assertFalse(r["ok"])
        self.assertIn("déjà publiée", r["message"])
        self.assertEqual(len(self.net.posts), 1)

    def test_betting_formats_never_published(self):
        for fmt in ("Picks", "Deep"):
            self.assertFalse(self.publish(fmt=fmt)["ok"])
        self.assertEqual(self.net.posts, [])

    def test_banned_line_removed_then_published(self):
        caps = {**CAPS, "tiktok": CAPS["tiktok"] + "\nLe meilleur prono du jour"}
        r = self.publish(caps=caps)
        self.assertTrue(r["ok"])
        self.assertTrue(r["fixes"])
        sent = {p["settings"]["__type"]: p for p in self.net.posts[0]["posts"]}["tiktok"]["value"][0]["content"]
        self.assertNotIn("prono", sent)

    def test_caption_only_banned_is_replaced(self):
        r = self.publish(caps={**CAPS, "tiktok": "Mise sur Arsenal, cote 1.8 #football",
                               "youtube_title": "Le prono Arsenal #shorts"})
        self.assertTrue(r["ok"])
        posts = {p["settings"]["__type"]: p for p in self.net.posts[0]["posts"]}
        self.assertIn("mon analyse", posts["tiktok"]["value"][0]["content"])
        self.assertNotIn("prono", posts["youtube"]["settings"]["title"].lower())
        self.assertTrue(any("neutre" in f for f in r["fixes"]))

    def test_empty_caption_is_blocked(self):
        r = self.publish(caps={**CAPS, "facebook": ""})
        self.assertFalse(r["ok"])
        self.assertEqual(self.net.posts, [])

    def test_match_about_to_start_is_blocked(self):
        r = self.publish(m=match(hours=0.2))
        self.assertFalse(r["ok"])
        self.assertIn("commence", r["message"])

    def test_postponed_match_is_blocked(self):
        with mock.patch.object(config, "FOOTBALL_DATA_TOKEN", "tok"), \
             mock.patch("pipeline.data_football._get", return_value={"status": "POSTPONED"}):
            r = self.publish()
        self.assertFalse(r["ok"])
        self.assertIn("POSTPONED", r["message"])

    def test_bad_video_is_blocked(self):
        with mock.patch("pipeline.checks.check_video",
                        lambda p, f: [checks.problem("duree", "durée 4.0 s hors de 15-90 s")]):
            r = self.publish()
        self.assertFalse(r["ok"])
        self.assertEqual(self.net.posts, [])

    def test_private_test_mode(self):
        with mock.patch.object(config, "TEST_PRIVE", True):
            body, skipped = postiz.build_request({"id": "m", "path": "u"}, CAPS, INTEGS)
        kinds = {p["settings"]["__type"]: p["settings"] for p in body["posts"]}
        self.assertEqual(set(kinds), {"tiktok", "youtube"})
        self.assertEqual(kinds["tiktok"]["privacy_level"], "SELF_ONLY")
        self.assertEqual(kinds["youtube"]["type"], "private")


class VerifyTest(Base):
    def remote(self, pid, iid, state, **kw):
        return {"id": pid, "state": state, "integration": {"id": iid},
                "publishDate": dt.datetime.now(dt.timezone.utc).isoformat(), **kw}

    def test_all_published(self):
        self.publish()
        self.net.remote = [self.remote(f"p{i}", iid, "PUBLISHED", releaseURL=f"https://x/{i}")
                           for i, iid in enumerate(["tt1", "yt1", "ig1", "fb1"], 1)]
        stats = publisher.verify_all()
        self.assertEqual(stats["termines"], 1)
        self.assertIn("4/4", self.sent[-1])

    def test_refused_then_retried_then_final(self):
        self.publish()
        ok = [self.remote(f"p{i}", iid, "PUBLISHED") for i, iid in enumerate(["yt1", "ig1", "fb1"], 2)]
        self.net.remote = ok + [self.remote("p1", "tt1", "ERROR", error="vidéo trop courte")]
        publisher.verify_all()                                     # 1er refus -> 2e essai
        self.assertEqual(len(self.net.posts), 2)
        self.assertEqual([p["settings"]["__type"] for p in self.net.posts[1]["posts"]], ["tiktok"])
        self.net.remote = ok + [self.remote("p5", "tt1", "ERROR", error="vidéo trop courte")]
        publisher.verify_all()                                     # 2e refus -> 3e essai
        self.net.remote = ok + [self.remote("p6", "tt1", "ERROR", error="vidéo trop courte")]
        stats = publisher.verify_all()                             # 3e refus -> abandon
        self.assertEqual(len(self.net.posts), 3)
        self.assertEqual(stats["termines"], 1)
        self.assertIn("3/4", self.sent[-1])
        self.assertIn("trop courte", self.sent[-1])

    def test_stuck_in_queue_alerts(self):
        r = self.publish()
        rec = r["record"]
        rec["created"] = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=4)).isoformat()
        publisher.save(rec)
        self.net.remote = [self.remote(f"p{i}", iid, "QUEUE") for i, iid in enumerate(["tt1", "yt1", "ig1", "fb1"], 1)]
        publisher.verify_all()
        self.assertTrue(any("file d'attente" in t for t in self.sent))


class FakeUploadPost:
    """Imite l'API Upload-Post (réponses copiées des exemples de docs.upload-post.com)."""

    def __init__(self):
        self.uploads, self.retries, self.status = [], [], {}
        self.social = {
            "tiktok": {"handle": "leflairfoot", "capabilities": ["video_privacy", "draft"]},
            "youtube": {"display_name": "Le Flair Foot"},
            "instagram": {"handle": "leflairfoot"},
            "facebook": {"display_name": "Le Flair Foot"},
        }

    def _resp(self, payload, status=200):
        r = mock.Mock(status_code=status, text=json.dumps(payload))
        r.json.return_value = payload
        return r

    def get(self, url, **kw):
        if url.endswith("/uploadposts/users"):
            return self._resp({"success": True, "profiles": [
                {"username": "leflairfoot", "social_accounts": self.social},
                {"username": "lerecapfoot", "social_accounts": {}}]})
        if url.endswith("/uploadposts/status"):
            return self._resp(self.status.get(kw["params"]["request_id"], {"status": "pending", "results": []}))
        raise AssertionError(url)

    def post(self, url, **kw):
        if url.endswith("/upload"):
            self.uploads.append(kw)
            rid = dict(kw["data"])["request_id"]
            return self._resp({"success": True, "message": "Upload initiated successfully in background.",
                               "request_id": rid, "total_platforms": 4})
        if url.endswith("/uploadposts/posts/retry"):
            self.retries.append(kw["json"])
            return self._resp({"success": True, "message": "Retry scheduled", "request_id": f"retry{len(self.retries)}"})
        if "api.telegram.org" in url:
            return self._resp({"ok": True, "result": {"message_id": 1}})
        raise AssertionError(url)


def res(platform, ok, status, **kw):
    return {"platform": platform, "success": ok, "status": status, **kw}


class UploadPostTest(Base):
    def setUp(self):
        super().setUp()
        self.up = FakeUploadPost()
        self.more = [mock.patch.object(config, "PUBLIEUR", "uploadpost"),
                     mock.patch.object(config, "UPLOADPOST_API_KEY", "key"),
                     mock.patch.object(config, "UPLOADPOST_PROFIL", "leflairfoot"),
                     mock.patch.object(config, "UPLOADPOST_RESEAUX", []),
                     mock.patch.object(config, "UPLOADPOST_PAGE_FB", ""),
                     mock.patch("pipeline.uploadpost.requests.get", self.up.get),
                     mock.patch("pipeline.uploadpost.requests.post", self.up.post)]
        for p in self.more:
            p.start()

    def tearDown(self):
        for p in self.more:
            p.stop()
        super().tearDown()

    def fields(self, i=0):
        f = {}
        for k, v in self.up.uploads[i]["data"]:
            f.setdefault(k, []).append(v)
        return f

    def test_sends_to_profile_with_exact_fields(self):
        r = self.publish()
        self.assertTrue(r["ok"], r)
        f = self.fields()
        self.assertEqual(f["user"], ["leflairfoot"])
        self.assertEqual(f["platform[]"], ["tiktok", "youtube", "instagram", "facebook"])
        self.assertEqual(f["post_mode"], ["DIRECT_POST"])
        self.assertEqual(f["privacy_level"], ["PUBLIC_TO_EVERYONE"])
        self.assertEqual(f["privacyStatus"], ["public"])
        self.assertEqual(f["media_type"], ["REELS"])
        self.assertEqual(f["facebook_media_type"], ["REELS"])
        self.assertEqual(f["async_upload"], ["true"])
        self.assertIn("football", f["tags[]"])
        self.assertEqual(self.up.uploads[0]["headers"]["Authorization"], "Apikey key")
        self.assertEqual(r["record"]["service"], "uploadpost")
        self.assertEqual(self.net.posts, [])                       # rien chez Postiz

    def test_no_duplicate(self):
        m = match()
        self.publish(m=m)
        self.assertIn("déjà publiée", self.publish(m=m)["message"])
        self.assertEqual(len(self.up.uploads), 1)

    def test_private_test_mode(self):
        with mock.patch.object(config, "TEST_PRIVE", True):
            r = self.publish()
        f = self.fields()
        self.assertEqual(f["platform[]"], ["tiktok", "youtube"])
        self.assertEqual(f["privacy_level"], ["SELF_ONLY"])
        self.assertEqual(f["privacyStatus"], ["private"])
        self.assertTrue(any("instagram" in x for x in r["record"]["ignored"]))

    def test_test_mode_skips_tiktok_without_private_option(self):
        self.up.social["tiktok"]["capabilities"] = []
        with mock.patch.object(config, "TEST_PRIVE", True):
            self.publish()
        self.assertEqual(self.fields()["platform[]"], ["youtube"])

    def test_all_published(self):
        rec = self.publish()["record"]
        self.up.status[rec["request_id"]] = {"status": "completed", "results": [
            res(n, True, "completed", post_url=f"https://{n}/1") for n in ("tiktok", "youtube", "instagram", "facebook")]}
        stats = publisher.verify_all()
        self.assertEqual(stats["termines"], 1)
        self.assertIn("4/4", self.sent[-1])

    def test_still_processing_waits(self):
        rec = self.publish()["record"]
        self.up.status[rec["request_id"]] = {"status": "processing", "results": [
            res("tiktok", True, "processing"), res("youtube", True, "completed", post_url="u")]}
        stats = publisher.verify_all()
        self.assertEqual(stats["termines"], 0)
        self.assertEqual(self.up.retries, [])

    def test_failure_retried_then_final(self):
        rec = self.publish()["record"]
        ok = [res(n, True, "completed", post_url="u") for n in ("tiktok", "instagram", "facebook")]
        self.up.status[rec["request_id"]] = {"status": "retryable", "results": ok + [
            res("youtube", False, "retryable", error="Upload timed out", error_code="upload_timeout")]}
        publisher.verify_all()
        self.assertEqual(self.up.retries, [{"request_id": rec["request_id"]}])
        for i in (1, 2):
            self.up.status[f"retry{i}"] = {"status": "completed", "results": [
                res("youtube", False, "failed", error="Upload timed out")]}
            publisher.verify_all()
        self.assertEqual(len(self.up.retries), 2)                  # 2 nouveaux essais, puis arrêt
        self.assertIn("3/4", self.sent[-1])

    def test_spam_risk_never_retried(self):
        rec = self.publish()["record"]
        self.up.status[rec["request_id"]] = {"status": "completed", "results": [
            res("tiktok", False, "failed", error="spam_risk", error_code="content_rejected"),
            res("youtube", False, "failed", error="Upload timed out"),
            res("instagram", True, "completed", post_url="u"), res("facebook", True, "completed", post_url="u")]}
        publisher.verify_all()
        self.assertEqual(self.up.retries, [])
        self.assertTrue(any("pas de nouvel essai" in t for t in self.sent))
        self.assertIn("2/4", self.sent[-1])

    def test_tiktok_inbox_is_reported(self):
        rec = self.publish()["record"]
        self.up.status[rec["request_id"]] = {"status": "completed", "results": [
            res("tiktok", True, "completed", fallback_to_inbox=True, post_url="Video sent to Inbox (No Public URL)")]
            + [res(n, True, "completed", post_url="u") for n in ("youtube", "instagram", "facebook")]}
        publisher.verify_all()
        self.assertIn("boîte de réception", self.sent[-1])

    def test_missing_profile_blocks(self):
        with mock.patch.object(config, "UPLOADPOST_PROFIL", "inconnu"):
            r = self.publish()
        self.assertFalse(r["ok"])
        self.assertIn("introuvable", r["message"])

    # ---- limite quotidienne YouTube d'Upload-Post (mail du 22 déc. 2026)
    LIMITE = ("YouTube's daily upload limit for Upload-Post's Google Cloud project has been reached. "
              "It resets at midnight Pacific Time ({reset} 08:00 UTC).")

    def _quota(self, rec, rid=None, reset="2099-01-01"):
        ok = [res(n, True, "completed", post_url="u") for n in ("tiktok", "instagram", "facebook")]
        self.up.status[rid or rec["request_id"]] = {"status": "completed", "results": ok + [
            res("youtube", False, "failed", error=self.LIMITE.format(reset=reset))]}

    def _at(self, t):
        return mock.patch("pipeline.publisher._now", lambda: t)

    def test_limit_reset_parsed_from_message(self):
        now = dt.datetime(2026, 12, 22, 23, 16, tzinfo=dt.timezone.utc)
        t = uploadpost.limit_reset(self.LIMITE.format(reset="2026-12-23"), now)
        self.assertEqual(t, dt.datetime(2026, 12, 23, 8, 10, tzinfo=dt.timezone.utc))
        self.assertEqual(uploadpost.limit_reset("quota exceeded", now),
                         dt.datetime(2026, 12, 23, 8, 10, tzinfo=dt.timezone.utc))
        self.assertTrue(uploadpost.daily_limit(self.LIMITE))
        self.assertFalse(uploadpost.daily_limit("Upload timed out"))

    def test_bilan_waits_for_reset_then_one_retry(self):
        t0 = dt.datetime.now(dt.timezone.utc)
        reset = (t0 + dt.timedelta(hours=9)).replace(minute=0, second=0, microsecond=0)
        msg_reset = reset.strftime("%Y-%m-%d")
        rec = self.publish(fmt="Bilan")["record"]
        self.up.status[rec["request_id"]] = {"status": "completed", "results": [
            res(n, True, "completed", post_url="u") for n in ("tiktok", "instagram", "facebook")] + [
            res("youtube", False, "failed", error=f"daily upload limit reached ({msg_reset} {reset:%H:%M} UTC)")]}
        publisher.verify_all()
        self.assertEqual(self.up.retries, [])                      # pas d'essai inutile la nuit
        self.assertTrue(any("Un seul nouvel essai" in t for t in self.sent))
        for _ in range(3):                                         # contrôles de la nuit : rien ne bouge
            with self._at(reset - dt.timedelta(minutes=30)):
                publisher.verify_all()
        self.assertEqual(self.up.retries, [])
        with self._at(reset + dt.timedelta(minutes=15)):           # après la remise à zéro : 1 essai
            publisher.verify_all()
        self.assertEqual(self.up.retries, [{"request_id": rec["request_id"]}])
        self.up.status["retry1"] = {"status": "completed", "results": [res("youtube", True, "completed", post_url="y")]}
        with self._at(reset + dt.timedelta(minutes=20)):
            stats = publisher.verify_all()
        self.assertEqual(stats["termines"], 1)
        self.assertIn("4/4", self.sent[-1])

    def test_limit_again_after_reset_stops(self):
        rec = self.publish(fmt="Bilan")["record"]
        reset = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=2)).replace(second=0, microsecond=0)
        err = f"daily upload limit ({reset:%Y-%m-%d %H:%M} UTC)"
        self.up.status[rec["request_id"]] = {"status": "completed", "results": [
            res(n, True, "completed", post_url="u") for n in ("tiktok", "instagram", "facebook")] + [
            res("youtube", False, "failed", error=err)]}
        publisher.verify_all()
        later = reset + dt.timedelta(minutes=15)
        with self._at(later):
            publisher.verify_all()
        self.up.status["retry1"] = {"status": "completed", "results": [res("youtube", False, "failed", error=err)]}
        with self._at(later + dt.timedelta(minutes=5)):
            publisher.verify_all()
        self.assertEqual(len(self.up.retries), 1)                  # un seul essai, jamais plus
        self.assertTrue(any("encore atteinte" in t for t in self.sent))
        self.assertIn("3/4", self.sent[-1])

    def test_analysis_not_retried_after_kickoff(self):
        rec = self.publish(m=match(hours=5))["record"]             # le match commence avant la remise à zéro
        self._quota(rec, reset="2099-01-01")
        publisher.verify_all()
        self.assertEqual(self.up.retries, [])
        self.assertTrue(any("trop tard" in t for t in self.sent))
        self.assertIn("3/4", self.sent[-1])

    def test_quiz_waits_for_reset(self):
        rec = self.publish(fmt="Quiz", m={**match(), "utc": dt.datetime.now(dt.timezone.utc).isoformat()})["record"]
        reset = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=10)).replace(second=0, microsecond=0)
        self.up.status[rec["request_id"]] = {"status": "completed", "results": [
            res(n, True, "completed", post_url="u") for n in ("tiktok", "instagram", "facebook")] + [
            res("youtube", False, "failed", error=f"daily upload limit ({reset:%Y-%m-%d %H:%M} UTC)")]}
        publisher.verify_all()
        self.assertEqual(self.up.retries, [])
        with self._at(reset + dt.timedelta(minutes=15)):
            publisher.verify_all()
        self.assertEqual(len(self.up.retries), 1)

    def _expired_then_copy(self, artifacts_ok=True):
        """Bilan bloqué par la limite, puis relance refusée : Upload-Post n'a plus le fichier."""
        import io, os, zipfile
        env = {"GITHUB_RUN_ID": "4242", "GITHUB_REPOSITORY": "moi/robot", "GITHUB_TOKEN": "t"}
        with mock.patch.dict(os.environ, env):
            rec = self.publish(fmt="Bilan")["record"]
        self.assertEqual(rec["copie"], {"run": "4242", "repo": "moi/robot"})
        reset = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=2)).replace(second=0, microsecond=0)
        self.up.status[rec["request_id"]] = {"status": "completed", "results": [
            res(n, True, "completed", post_url="u") for n in ("tiktok", "instagram", "facebook")] + [
            res("youtube", False, "failed", error=f"daily upload limit ({reset:%Y-%m-%d %H:%M} UTC)")]}
        publisher.verify_all()
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr(f"2026-12-26/{rec['video']}", b"MP4")
        calls = []

        def gh_get(url, **kw):
            calls.append(url)
            if url.endswith("/actions/runs/4242/artifacts"):
                arts = [{"expired": False, "archive_download_url": "https://api.github.com/zip/1"}] if artifacts_ok else []
                return self.up._resp({"artifacts": arts})
            if url == "https://api.github.com/zip/1":
                r = mock.Mock(status_code=200, content=buf.getvalue())
                return r
            return self.up.get(url, **kw)              # même module requests : Upload-Post passe ici aussi

        real_post = self.up.post

        def post(url, **kw):
            if url.endswith("/uploadposts/posts/retry"):
                self.up.retries.append(kw["json"])
                return self.up._resp({"success": False, "message": "The original media for this post is no longer "
                                      "stored, so it cannot be retried.", "error_code": "retry_media_expired"}, 404)
            return real_post(url, **kw)

        with mock.patch("pipeline.uploadpost.requests.post", post), \
             mock.patch("pipeline.copie.requests.get", gh_get), \
             self._at(reset + dt.timedelta(minutes=15)):
            publisher.verify_all()
        return rec, calls

    def test_expired_media_resent_from_github_copy(self):
        rec, calls = self._expired_then_copy()
        self.assertEqual(len(self.up.uploads), 2)                  # 1er envoi + renvoi depuis la copie
        resend = dict(self.up.uploads[-1]["data"])
        self.assertEqual([v for k, v in self.up.uploads[-1]["data"] if k == "platform[]"], ["youtube"])
        self.assertTrue(resend["request_id"].endswith("-copie"))
        self.assertTrue(any("copie GitHub" in t for t in self.sent))
        saved = json.loads((config.ETAT / f"{rec['id']}.json").read_text())
        self.assertEqual(saved["request_id"], rec["id"] + "-copie")
        yt = next(p for p in saved["posts"] if p["platform"] == "youtube")
        self.assertEqual((yt["state"], yt["tries"]), ("QUEUE", 2))

    def test_expired_media_without_copy_stops(self):
        rec, _ = self._expired_then_copy(artifacts_ok=False)
        self.assertEqual(len(self.up.uploads), 1)
        self.assertTrue(any("nouvel essai impossible" in t for t in self.sent))

    def test_old_bilan_not_retried(self):
        rec = self.publish(fmt="Bilan")["record"]
        self._quota(rec, reset="2099-01-01")                       # remise à zéro trop lointaine
        publisher.verify_all()
        self.assertEqual(self.up.retries, [])
        self.assertTrue(any("trop tard" in t for t in self.sent))


class ScriptChecksTest(unittest.TestCase):
    def script(self, **over):
        from pipeline import writer
        s = writer.template_match({"home": {"short": "Arsenal", "position": 1, "points": 35, "form": "VVNVV"},
                                   "away": {"short": "Man United", "position": 19, "points": 12, "form": "DDNDV"}})
        s.update(over)
        return s

    def test_template_never_publishable(self):
        s = self.script(_template=True)
        codes = [p["code"] for p in checks.check_script(match(), s)]
        self.assertIn("modele", codes)

    def test_banned_word_is_fixable(self):
        s = self.script(caption_hook="Le prono du jour : Arsenal")
        pbs = checks.check_script(match(), s)
        self.assertTrue(any(p["code"] == "mots" and p["fix"] for p in pbs))


if __name__ == "__main__":
    unittest.main()
