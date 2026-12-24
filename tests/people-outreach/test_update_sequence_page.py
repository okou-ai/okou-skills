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

    def test_stops_block_extra_sends_even_without_reply_step(self):
        self.data["sequence"] = {"steps": [{"subject": "Hi", "body": "Ask"}, {"subject": "Re", "body": "Check"}]}
        for row, status in zip(self.data["people"], ["Replied", "Bounced"]):
            row.update(stepsSent=[1], status=status)
        self.advance()
        for row in self.data["people"]:
            row["stepsSent"] = [1, 2]
            self.assertIn("Outreach stopped", self.update().stderr)
            row["stepsSent"] = [1]
        self.data["people"][0]["replySummary"] = "No thanks"
        self.assertEqual(self.advance()["replySummary"], "No thanks")

    def test_opt_out_survives_replacement_and_omission(self):
        self.data["people"][0].update(status="On hold", doNotContact=True)
        row = self.advance()
        row["status"] = "Ready"
        self.assertNotEqual(self.update().returncode, 0)
        row.pop("doNotContact")
        self.assertNotEqual(self.update().returncode, 0)

    def test_dates_duplicate_email_and_missing_first_step(self):
        self.data["sequence"] = {"steps": [{"subject": "Hi", "body": "Ask"}, {"subject": "Re", "body": "Check"}]}
        row = self.data["people"][0]
        row.update(status="In sequence", stepsSent=[2])
        self.assertNotEqual(self.update().returncode, 0)
        row["stepsSent"] = [1]
        for t in ("2026-02-30T10:00:00Z", "2026-12-23T10:00:00", "tomorrow"):
            row["nextDueAt"] = t
            self.assertNotEqual(self.update().returncode, 0)
        row["nextDueAt"] = "2026-12-23T10:00:00+08:00"
        self.data["sequence"]["timeZone"] = "Imaginary/Zone"
        self.assertNotEqual(self.update().returncode, 0)
        self.data["sequence"]["timeZone"] = "Asia/Shanghai"
        row.update(nextSend="Review Dec 23", nextStep="Prepare reminder")
        row = self.advance()
        row["status"] = "Paused"
        row = self.advance()
        self.assertTrue({"nextSend", "nextDueAt", "nextStep"}.isdisjoint(row))
        row["email"] = "JI@example.org"
        self.assertNotEqual(self.update().returncode, 0)

    def test_preview_cannot_become_a_send_or_clear_review_by_omission(self):
        self.data["sequence"] = {"previewOnly": True, "steps": [{"subject": "Hi", "body": "Call?"}]}
        self.data["people"][0].update(status="On hold", email="", emailStatus="missing",
                                      personalizedSubject="Hi Lin", personalizedBody="Question", previewNeedsReview=True)
        row = self.advance()
        row.pop("previewNeedsReview")
        self.assertTrue(self.advance()["previewNeedsReview"])
        self.data["people"][1].update(status="In sequence", stepsSent=[1])
        self.assertNotEqual(self.update().returncode, 0)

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

    def advance(self):
        result = self.update()
        self.assertEqual(result.returncode, 0, result.stderr)
        html = self.output_html.read_text(encoding="utf-8")
        self.cloned_html.write_text(html, encoding="utf-8")
        self.data = json.loads(DATA.search(html)[1])
        return self.data["people"][0]

    def test_replayed_activities_are_idempotent_but_later_replies_count(self):
        reply = {"type": "reply", "at": "2026-12-23T02:15:00Z", "summary": "Interested"}
        self.data["people"][0].update(stepsSent=[1], status="Replied", activity=[reply, reply])
        row = self.advance()
        self.assertEqual(row["activity"], [reply])
        revision = self.data["pageRevision"]
        row["activity"].append({**reply, "at": "2026-12-23T10:15:00+08:00"})
        row = self.advance()
        self.assertEqual(row["activity"], [reply])
        self.assertEqual(self.data["pageRevision"], revision)
        later = {**reply, "at": "2026-12-23T02:16:00Z"}
        row["activity"].append(later)
        self.assertEqual(self.advance()["activity"], [reply, later])

    def test_old_auto_reply_survives_a_personal_reply_without_an_invented_time(self):
        self.data["people"][0].update(stepsSent=[1], status="OOO", oooNote="On leave")
        row = self.advance()
        event = {"type": "reply", "summary": "Back today"}
        row.update(status="Positive", activity=[event], replySummary="Back today")
        row.pop("oooNote")
        self.assertEqual(self.advance()["activity"], [{"type": "ooo", "summary": "On leave"}, event])

    def test_distinct_reply_preserves_a_legacy_summary(self):
        self.data["people"][0].update(stepsSent=[1], status="Replied", replySummary="Thursday")
        row = self.advance()
        row.update(replySummary="Friday", activity=[{"type": "reply", "summary": "Friday"}])
        self.assertEqual([e["summary"] for e in self.advance()["activity"]], ["Thursday", "Friday"])

    def test_reschedule_drops_obsolete_label(self):
        self.data["people"][0].update(stepsSent=[1], status="In sequence", nextSend="Review Dec 22",
                                      nextDueAt="2026-12-22T10:00:00Z")
        row = self.advance()
        row["nextDueAt"] = "2026-12-24T10:00:00Z"
        self.assertNotIn("nextSend", self.advance())

    def test_historical_preview_survives_template_and_variable_changes(self):
        self.data["sequence"] = {"steps": [{"subject": "Your {{topic}}", "body": "Hi {{First name}}"}]}
        self.data["people"][0].update(stepsSent=[1], status="In sequence", variables={"topic": "testing"})
        row = self.advance()
        expected = {"subject": "Your testing", "body": "Hi Lin"}
        self.assertEqual(row["firstEmailPreview"], expected)
        row["variables"]["topic"] = "deployment"
        self.data["sequence"]["steps"][0]["body"] = "Changed"
        row.pop("firstEmailPreview")
        self.assertEqual(self.advance()["firstEmailPreview"], expected)

    def test_legacy_preview_is_captured_before_template_revision(self):
        self.data["sequence"] = {"steps": [{"subject": "Hello", "body": "Original"}]}
        self.data["people"][0].update(stepsSent=[1], status="In sequence", personalizedSubject="Hi Lin")
        self.cloned_html.write_text(DATA.sub(lambda m: m[0].replace(m[1], json.dumps(self.data)),
                                             self.base_html), encoding="utf-8")
        self.data["sequence"]["steps"][0]["body"] = "Changed"
        self.assertEqual(self.advance()["firstEmailPreview"], {"subject": "Hi Lin", "body": "Original"})

    def test_confirmed_bounce_revokes_verification(self):
        self.data["people"][0].update(status="Bounced", stepsSent=[1], bounceReason="Unknown address")
        result = self.update()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["verified"], 1)
        updated = json.loads(DATA.search(self.output_html.read_text(encoding="utf-8"))[1])
        row = updated["people"][0]
        self.assertEqual((row["status"], row["emailStatus"]), ("Bounced", "unverified"))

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
