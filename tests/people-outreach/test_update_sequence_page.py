"""Offline checks for in-place sequence updates on a cloned People page."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[2]
RENDER_SCRIPT = REPO / "people-search/scripts/render_people_artifact.py"
UPDATE_SCRIPT = REPO / "people-outreach/scripts/update_sequence_page.py"
DATA = re.compile(r'<script id="okou-artifact-data" type="application/json">(.*?)</script>', re.S)


class UpdateSequencePageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.initial_json = self.dir / "initial.json"
        self.cloned_html = self.dir / "current" / "index.html"
        self.updated_json = self.dir / "people.json"
        self.output_html = self.dir / "site" / "index.html"

        initial = {
            "schema": "okou.people-sequence-artifact/v1",
            "title": "Database migration speakers",
            "persona": [{"label": "Topic", "value": "Online database schema migrations"}],
            "tableColumns": [{"key": "talk", "label": "Representative work"}],
            "people": [
                {
                    "id": "p001", "name": "Lin", "email": "lin@example.org", "emailStatus": "verified",
                    "status": "Ready", "fields": {"talk": "Rollback workshop"},
                    "links": [{"label": "Talk", "url": "https://example.org/lin"}],
                },
                {
                    "id": "p002", "name": "Ji", "email": "ji@example.org", "emailStatus": "verified",
                    "status": "Ready", "fields": {"talk": "Zero-downtime DDL"},
                    "links": [{"label": "Post", "url": "https://example.org/ji"}],
                },
            ],
            "sequence": None,
        }
        self.initial_json.write_text(json.dumps(initial), encoding="utf-8")
        subprocess.run(
            [sys.executable, str(RENDER_SCRIPT), str(self.initial_json), "--out", str(self.cloned_html)],
            check=True, capture_output=True, text=True,
        )
        self.base_html = self.cloned_html.read_text(encoding="utf-8")
        self.data = json.loads(DATA.search(self.base_html)[1])

    def update(self, data=None, *, source=None, out=None):
        payload = self.data if data is None else data
        self.updated_json.write_text(json.dumps(payload), encoding="utf-8")
        return subprocess.run(
            [
                sys.executable, str(UPDATE_SCRIPT), str(self.updated_json),
                "--from", str(source or self.cloned_html),
                "--out", str(out or self.output_html),
            ],
            capture_output=True, text=True,
        )

    def test_updates_sequence_sends_and_replies_preserving_original_html_chrome(self):
        self.data["status"] = "Daily checks on"
        self.data["subtitle"] = "2 people · Scheduled checks on · Gmail reply monitoring on"
        self.data["sequence"] = {
            "version": 1,
            "timeZone": "Asia/Shanghai",
            "approach": "Invite for 20-min migration talk",
            "cadenceSummary": "Days 1 and 5 in one thread",
            "stopRules": "Stop on human reply or bounce.",
            "steps": [
                {"step": 1, "name": "Invite", "dayLabel": "Day 1", "delayDays": 0, "threading": "New thread",
                 "subject": "Speaking at our migration session", "body": "Would you share your rollback exercise?"},
                {"step": 2, "name": "Follow-up", "dayLabel": "Day 5", "delayDays": 4, "threading": "Same thread reply",
                 "subject": "Re: Speaking at our migration session", "body": "Happy to send a 1-page outline."},
            ],
        }
        reply_note = "Interested in speaking </script> next month"
        self.data["people"][0].update({
            "stepsSent": [1],
            "sentAtByStep": {"1": "2026-12-18T09:00:00+08:00"},
            "status": "Positive",
            "repliedAtStep": 1,
            "replySummary": reply_note,
            "lastActivity": "Replied on Dec 19",
            "nextStep": "Stopped after positive reply",
            "nextSend": "No further email",
        })
        self.data["people"][1].update({
            "stepsSent": [1],
            "sentAtByStep": {"1": "2026-12-18T09:05:00+08:00"},
            "nextDueAt": "2026-12-22T09:05:00+08:00",
            "status": "In sequence",
            "lastActivity": "Invite sent on Dec 18",
            "nextStep": "Check for a reply before drafting step 2",
            "nextSend": "Review due Dec 22",
        })

        result = self.update()
        self.assertEqual(result.returncode, 0, result.stderr)
        summary = json.loads(result.stdout)
        self.assertEqual((summary["people"], summary["verified"], summary["contacted"], summary["replied"]), (2, 2, 2, 1))
        self.assertIn("next_step.py", summary["next"])

        updated_html = self.output_html.read_text(encoding="utf-8")
        self.assertEqual(DATA.sub("", updated_html), DATA.sub("", self.base_html))
        self.assertNotIn("next_step.py", updated_html)
        self.assertNotIn("</script> next month", updated_html)
        parsed = json.loads(DATA.search(updated_html)[1])
        self.assertEqual(parsed["people"][0]["replySummary"], reply_note)
        self.assertEqual(parsed["sequence"]["steps"][1]["dayLabel"], "Day 5")
        self.assertEqual(self.cloned_html.read_text(encoding="utf-8"), self.base_html)

    def test_only_checked_drafts_replace_check_dates_and_replays_are_stable(self):
        def sync():
            result = self.update()
            self.assertEqual(result.returncode, 0, result.stderr)
            html = self.output_html.read_text()
            self.cloned_html.write_text(html)
            self.data = json.loads(DATA.search(html)[1])
            return self.data["people"][0]

        self.data["sequence"] = {"steps": [{"subject": "Hi", "body": "Talk?"},
                                           {"subject": "Re: Hi", "body": "Outline?"}]}
        row = sync()
        self.assertNotIn("pendingDraftStep", row)
        row.update(pendingDraftStep=1, lastCheckedAt="2026-04-01T01:00:00Z", nextStep="Review first draft")
        row = sync()
        self.assertEqual(row["pendingDraftStep"], 1)
        self.assertFalse(row.get("stepsSent"))
        row.update(status="In sequence", stepsSent=[1], nextDueAt="2026-04-05T01:00:00Z")
        row = sync()
        self.assertTrue({"pendingDraftStep", "nextStep"}.isdisjoint(row))
        self.assertIn("nextDueAt", row)
        row.update(pendingDraftStep=2, lastCheckedAt="2026-04-05T09:05:00+08:00", nextStep="Review reminder")
        row = sync()
        self.assertEqual(row["pendingDraftStep"], 2)
        self.assertEqual(row["stepsSent"], [1])
        self.assertNotIn("nextDueAt", row)
        row["email"] = "new@example.org"
        self.assertNotEqual(self.update().returncode, 0)
        row["email"] = "lin@example.org"
        snapshot = self.output_html.read_bytes()
        row = sync()
        self.assertEqual(snapshot, self.output_html.read_bytes())
        row.pop("pendingDraftStep")
        row = sync()
        self.assertNotIn("nextStep", row)
        self.assertEqual(row["stepsSent"], [1])

    def test_stops_override_a_pending_review(self):
        self.data["sequence"] = {"steps": [{"subject": "Hi", "body": "Talk?"}] * 2}
        row = self.data["people"][0]
        row.update(stepsSent=[1], pendingDraftStep=2, lastCheckedAt="2026-04-01T01:00:00Z")
        for status in ("Paused", "Replied", "Positive", "OOO", "Bounced"):
            with self.subTest(status=status):
                row["status"] = status
                result = self.update()
                self.assertEqual(result.returncode, 0, result.stderr)
                actual = json.loads(DATA.search(self.output_html.read_text())[1])["people"][0]
                self.assertNotIn("pendingDraftStep", actual)
                self.assertEqual(actual["status"], status)

    def test_invalid_draft_evidence_cannot_be_published(self):
        self.data["sequence"] = {"steps": [{"subject": "Hi", "body": "Talk?"}] * 2}
        for patch in ({"pendingDraftStep": True}, {"pendingDraftStep": 2}, {"pendingDraftStep": 3},
                      {"lastCheckedAt": None}, {"lastCheckedAt": "2026-04-01T10:00:00"},
                      {"previewNeedsReview": True}, {"emailStatus": "unverified"}):
            with self.subTest(patch=patch):
                row = self.data["people"][0].copy()
                row.update(pendingDraftStep=1, lastCheckedAt="2026-04-01T10:00:00Z")
                row.update(patch)
                self.assertNotEqual(self.update({**self.data, "people": [row, self.data["people"][1]]}).returncode, 0)
        self.data["sequence"]["previewOnly"] = True
        self.data["people"][0].update(pendingDraftStep=1, lastCheckedAt="2026-04-01T10:00:00Z")
        self.assertNotEqual(self.update().returncode, 0)

    def test_rejects_inconsistent_outreach_state_and_unsafe_paths(self):
        cases = [
            {"status": "Replied"},
            {"stepsSent": [1, 1], "status": "In sequence"},
            {"email": "x@example.org", "emailStatus": "unverified", "status": "Ready"},
            {"status": "Enrolled"},
            {"status": "OOO", "stepsSent": [1], "repliedAtStep": 1},
            {"links": [{"url": "javascript:alert(1)"}]},
        ]
        for patch in cases:
            with self.subTest(patch=patch):
                bad = json.loads(json.dumps(self.data))
                bad["people"] = [{"id": "x", "name": "Test", **patch}]
                res = self.update(bad)
                self.assertNotEqual(res.returncode, 0)
                self.assertFalse(self.output_html.exists())

        # Overwriting source HTML must be refused
        same_out = self.update(out=self.cloned_html)
        self.assertNotEqual(same_out.returncode, 0)

        # Non-People HTML must be refused
        other_html = self.dir / "other.html"
        other_html.write_text("<html><body>no data block</body></html>", encoding="utf-8")
        bad_src = self.update(source=other_html)
        self.assertNotEqual(bad_src.returncode, 0)
        self.assertFalse(self.output_html.exists())
