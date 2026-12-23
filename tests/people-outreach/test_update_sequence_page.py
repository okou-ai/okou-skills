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

    def test_stale_snapshot_cannot_restore_old_status_or_drop_a_new_contact(self):
        self.data["people"][0].update(status="Positive", stepsSent=[1], repliedAtStep=1,
                                      replySummary="Interested", sentAtByStep={"1": "2026-12-20T09:00:00Z"})
        self.assertEqual(self.update().returncode, 0)
        current = self.output_html.read_text(encoding="utf-8")
        latest = json.loads(DATA.search(current)[1])
        self.assertEqual(latest["pageRevision"], 1)
        out = self.dir / "next.html"
        stale = self.update(source=self.output_html, out=out)
        self.assertNotEqual(stale.returncode, 0)
        self.assertIn("Stale page revision", stale.stderr)
        self.assertFalse(out.exists())

        for field in ("person", "replySummary", "stepsSent", "repliedAtStep", "sentAtByStep", "status"):
            with self.subTest(field=field):
                edited = json.loads(DATA.search(current)[1])
                row = edited["people"][0]
                if field == "person":
                    edited["people"].pop()
                elif field == "status":
                    row.update(status="In sequence")
                    row.pop("repliedAtStep")
                elif field == "stepsSent":
                    edited["people"][0] = json.loads(DATA.search(self.base_html)[1])["people"][0]
                else:
                    row.pop(field)
                result = self.update(edited, source=self.output_html, out=out)
                self.assertNotEqual(result.returncode, 0, field)
                self.assertFalse(out.exists())
        self.assertEqual(self.output_html.read_text(encoding="utf-8"), current)
        replay = self.update(latest, source=self.output_html, out=out)
        self.assertEqual(replay.returncode, 0, replay.stderr)
        self.assertEqual(out.read_text(encoding="utf-8"), current)

    def test_activity_log_survives_status_changes_and_rejects_lost_events(self):
        away = {"type": "ooo", "at": "2026-12-18T09:12:00Z", "summary": "Away until Monday"}
        reply = {"type": "reply", "at": "2026-12-21T09:30:00Z", "summary": "Available this week"}
        self.data["people"][0].update(status="OOO", stepsSent=[1], activity=[away])
        self.assertEqual(self.update().returncode, 0)
        current = json.loads(DATA.search(self.output_html.read_text())[1])
        out = self.dir / "next.html"
        row = current["people"][0]
        row.update(status="Replied", replySummary=reply["summary"])
        for bad in ([], [reply], [reply, away], [away, {"type": "sent", "summary": "Draft"}]):
            row["activity"] = bad
            self.assertNotEqual(self.update(current, source=self.output_html, out=out).returncode, 0)
            self.assertFalse(out.exists())
        row["activity"] = [away, reply]
        self.assertEqual(self.update(current, source=self.output_html, out=out).returncode, 0)
        self.assertEqual(json.loads(DATA.search(out.read_text())[1])["people"][0]["activity"], [away, reply])

    def test_confirmed_bounce_revokes_verification(self):
        self.data["people"][0].update(status="Bounced", stepsSent=[1], bounceReason="Unknown address")
        result = self.update()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["verified"], 1)
        updated = json.loads(DATA.search(self.output_html.read_text(encoding="utf-8"))[1])
        row = updated["people"][0]
        self.assertEqual((row["status"], row["emailStatus"]), ("Bounced", "unverified"))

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
