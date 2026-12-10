"""Linked JSON results through compact.py's command entry point; no paid calls."""
import contextlib
import io
import json
from pathlib import Path
import runpy
import stat
import tempfile
import unittest
from unittest import mock
import urllib.error


SCRIPT = Path(__file__).resolve().parents[2] / "people-search/scripts/compact.py"


def videos():
    return {"success": True, "has_more": 1, "max_cursor": 123456, "aweme_list": [
        {"aweme_id": str(i), "desc": f"Container tutorial {i}: building reliable systems with public examples.",
         "share_url": f"https://www.tiktok.com/@example/video/{i}",
         "author": {"nickname": "Example Studio", "unique_id": "example"},
         "statistics": {"play_count": 1200}, "create_time_utc": "2026-12-09T12:00:00Z",
         "video": {"covers": [{"url": f"https://img.example.invalid/{n}"} for n in range(30)]}}
        for i in range(1, 11)]}


def reels():
    return {"success": True, "status": "ok", "paging_info": {"max_id": "NEXT", "more_available": True},
            "items": [{"media": {"id": str(i), "url": f"https://www.instagram.com/reel/example{i}/",
                                 "video_dash_manifest": "<MPD>" + "encoded media configuration " * 500 + "</MPD>",
                                 "caption": {"text": f"Container tutorial {i}: building reliable systems with public examples."},
                                 "user": {"full_name": "Example Studio", "username": "example"},
                                 "play_count": 800, "created_at": "2026-12-09T12:00:00Z",
                                 "image_versions2": {"candidates": [{"url": f"https://img.example.invalid/{n}"} for n in range(30)]}}}
                      for i in range(1, 13)]}


class DownloadTest(unittest.TestCase):
    def setUp(self):
        self.compact = runpy.run_path(str(SCRIPT))
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.source = self.folder / "response.json"
        self.link = "https://files.example.invalid/result?signature=private-signature"
        self.answer = {"status": "COMPLETED", "output": {"data": {
            "download_link": self.link, "content_type": "application/json",
            "link_expires_at": "2026-12-10T09:00:00Z"}},
            "billing": {"reportedCost": {"value": 1880, "unit": "MICRO_DOLLAR", "currency": "USD"}}}

    def save(self, answer=None):
        self.source.write_text(json.dumps(self.answer if answer is None else answer))

    def command(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.compact["main"](list(args) or [str(self.source)])
        return out.getvalue()

    def test_call_downloads_all_videos_and_details_reuse_the_saved_json(self):
        self.save()
        original = self.source.read_bytes()
        payload = json.dumps(videos()).encode()
        cli = mock.Mock(stdout=json.dumps({"status": 200, "file": str(self.source)}), stderr="")
        with mock.patch("subprocess.run", return_value=cli) as calls, \
             mock.patch("urllib.request.OpenerDirector.open", return_value=io.BytesIO(payload)):
            listing = self.command("call", "tiktok_channel_videos", '{"url":"https://www.tiktok.com/@example"}')
        self.assertEqual(calls.call_count, 1)
        self.assertIn("10 results · $0.00188", listing)
        self.assertIn("Example Studio @example | 1200 views | 2026-12-09", listing)
        self.assertIn("https://www.tiktok.com/@example/video/10", listing)
        self.assertIn("next page token: 123456", listing)
        self.assertIn("Container tutorial 10", listing)
        cached = list(self.folder.glob("*.download-*.json"))
        self.assertEqual(len(cached), 1)
        self.assertEqual(cached[0].read_bytes(), payload)
        self.assertEqual(stat.S_IMODE(cached[0].stat().st_mode), 0o600)
        self.assertIn(str(cached[0]), listing)
        self.assertEqual(self.source.read_bytes(), original)
        # The remote link is now unusable; saved list/detail views must still work.
        with mock.patch("urllib.request.OpenerDirector.open", side_effect=AssertionError("link expired")), \
             mock.patch("subprocess.run", side_effect=AssertionError("unexpected paid query")):
            tenth = self.command(str(self.source), "--item", "10", "--terms", "reliable")
            again = self.command()
        self.assertIn("Container tutorial 10: building reliable systems", tenth)
        self.assertEqual(again, listing.replace("tiktok_channel_videos:", "response:", 1))

    def test_completed_job_downloads_reels_with_author_caption_and_pagination(self):
        self.save({"jobId": "job-1", "status": "done", "result": {"status": 200, "body": self.answer}})
        with mock.patch("urllib.request.OpenerDirector.open", return_value=io.BytesIO(json.dumps(reels()).encode())):
            listing = self.command()
        detail = self.command(str(self.source), "--item", "12", "--full")
        self.assertIn("12 results · $0.00188", listing)
        self.assertIn("https://www.instagram.com/reel/example12/ | Example Studio @example", listing)
        self.assertIn("800 views | 2026-12-09", listing)
        self.assertIn("next page token: NEXT", listing)
        self.assertIn("Container tutorial 12: building reliable systems", detail)

    def test_inline_platform_lists_have_the_same_entries(self):
        for payload, count in ((videos(), 10), (reels(), 12)):
            with self.subTest(count=count):
                self.save({"output": payload})
                with mock.patch("urllib.request.OpenerDirector.open", side_effect=AssertionError("inline result needs no download")):
                    listing = self.command()
                self.assertIn(f"{count} results", listing)
                self.assertIn(f"Container tutorial {count}", listing)
                self.assertIn("Example Studio @example", listing)

    def test_a_completed_empty_download_is_an_empty_list(self):
        self.save({"jobId": "job-1", "status": "done", "result": {"status": 200, "body": self.answer}})
        with mock.patch("urllib.request.OpenerDirector.open", return_value=io.BytesIO(b'{"aweme_list":[]}')):
            listing = self.command()
        self.assertIn("0 results · $0.00188", listing)
        self.assertIn("downloaded response", listing)
        self.assertNotIn("not finished", listing)

    def test_a_changed_link_at_the_same_path_reads_its_own_result(self):
        self.save()
        with mock.patch("urllib.request.OpenerDirector.open", return_value=io.BytesIO(json.dumps(videos()).encode())):
            self.assertIn("10 results", self.command())
        self.answer["output"]["data"]["download_link"] += "-new"
        self.save()
        with mock.patch("urllib.request.OpenerDirector.open", return_value=io.BytesIO(json.dumps(reels()).encode())):
            self.assertIn("12 results", self.command())

    def test_expired_link_reports_failure_without_leaking_or_resubmitting(self):
        self.save()
        error = urllib.error.HTTPError(self.link, 403, "Expired", {}, None)
        with mock.patch("urllib.request.OpenerDirector.open", side_effect=error), \
             mock.patch("subprocess.run", side_effect=AssertionError("unexpected paid query")):
            result = self.command()
        self.assertIn("download failed (HTTP 403)", result)
        self.assertIn(str(self.source), result)
        self.assertNotIn("0 results", result)
        self.assertNotIn("private-signature", result)
        self.assertEqual(list(self.folder.glob("*.download-*.json")), [])

    def test_unusable_downloads_are_not_saved_as_results(self):
        self.save()
        for payload, reason in ((b"<html>unavailable</html>", "invalid JSON"),
                                (b" " * (10 * 1024 * 1024 + 1), "exceeds 10 MiB")):
            with self.subTest(reason=reason), \
                 mock.patch("urllib.request.OpenerDirector.open", return_value=io.BytesIO(payload)):
                self.assertIn(reason, self.command())
                self.assertEqual(list(self.folder.iterdir()), [self.source])

    def test_a_download_link_cannot_read_local_files(self):
        self.answer["output"]["data"]["download_link"] = self.source.as_uri()
        self.save()
        result = self.command()
        self.assertIn("download failed (download link must use HTTPS)", result)
        self.assertEqual(list(self.folder.iterdir()), [self.source])


if __name__ == "__main__":
    unittest.main()
