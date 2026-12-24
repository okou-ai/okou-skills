"""Offline checks for the read-only People page and its embedded data."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[2] / "people-search"
SCRIPT = SKILL / "scripts/render_people_artifact.py"
TEMPLATE = SKILL / "templates/people-artifact-empty.html"
DATA = re.compile(r'<script id="okou-artifact-data" type="application/json">(.*?)</script>', re.S)


class PeopleArtifactTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.source = Path(folder.name) / "people.json"
        self.output = Path(folder.name) / "site" / "index.html"
        self.template = TEMPLATE.read_text(encoding="utf-8")
        self.data = json.loads(DATA.search(self.template)[1])
        self.data["title"] = "Tutorial authors"

    def render(self, *args):
        self.source.write_text(json.dumps(self.data), encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(self.source), "--out", str(self.output), *args],
            capture_output=True, text=True,
        )

    def test_personal_profile_alias_but_not_shared_evidence(self):
        profile = {"label": "Research profile", "url": "https://example.org/people/lin/"}
        person = {"id": "a", "name": "Alex Lin", "links": [profile], "evidence": "Paper"}
        self.data["people"] = [person]
        report, _ = self.refresh(self.current_page(), {"add": [
            {**person, "name": "A. Lin", "id": "b"},
            {**person, "name": "A. Lin", "id": "c", "links": [{"label": "Paper", "url": profile["url"]}]},
        ]})
        self.assertEqual((report["added"], report["skipped"]), (["c"], ["b"]))

    def test_professional_bio_aliases_are_independent_of_link_caption(self):
        bio = {"label": "Professional bio", "url": "https://www.example.org/ana/"}
        company = {"label": "Company", "url": "https://example.org/team"}
        person = {"id": "a", "name": "Ana Lee", "links": [bio, company], "evidence": "Talk"}
        self.data["people"] = [person]
        other = {**person, "name": "A. Lee"}
        url = "https://example.org/ana"
        report, _ = self.refresh(self.current_page(), {"add": [
            {**other, "id": "b", "links": [{"label": "Homepage", "url": url}]},
            {**other, "id": "c", "links": [{"kind": "personal", "label": "About Ana", "url": url}]},
            {**other, "id": "d", "links": [company]},
        ]})
        self.assertEqual((report["added"], report["skipped"]), (["d"], ["b", "c"]))

    def test_new_employer_requires_rechecking_address_and_copy(self):
        self.data["sequence"] = {"steps": [{"subject": "Talk", "body": "Join?"}]}
        self.data["people"] = [{"id": "a", "name": "Alex", "company": "Lab A", "email": "a@example.org",
                                "emailStatus": "verified", "status": "Ready"}]
        patch = {"role": "Researcher", "company": "Lab B", "evidence": "New lab",
                 "links": [{"url": "https://example.org/b"}]}
        _, html = self.refresh(self.current_page(), {"update": {"a": patch}})
        row = json.loads(DATA.search(html)[1])["people"][0]
        self.assertEqual((row["company"], row["role"]), ("Lab B", "Researcher"))
        self.assertEqual((row["status"], row["emailStatus"]), ("On hold", "unverified"))
        self.assertTrue(row["previewNeedsReview"])

    def test_handoff_stays_outside_the_page(self):
        self.data["people"] = [{"id": "a", "name": "A", "email": "a@example.org",
                                "emailStatus": "verified", "status": "Ready"}]
        self.assertIn("people-outreach", json.loads(self.render().stdout)["next"])
        self.assertNotIn("people-outreach", self.output.read_text())
        self.data["people"][0]["status"] = "On hold"
        self.assertIn("No direct email enrollment", json.loads(self.render().stdout)["next"])

    def test_empty_template_and_unverified_addresses(self):
        self.assertEqual(self.data["people"], [])
        self.assertIsNone(self.data["sequence"])
        evidence = "示例 </script> & <video>"
        self.data["people"] = [
            {"name": "Alex", "id": "a", "evidence": evidence, "email": "a@example.org"},
            {"name": "Alex", "id": "b", "fields": {"views": 0}},
        ]
        result = self.render()
        self.assertEqual(result.returncode, 0, result.stderr)
        html = self.output.read_text(encoding="utf-8")
        self.assertEqual(DATA.sub("", html), DATA.sub("", self.template))
        first, second = json.loads(DATA.search(html)[1])["people"]
        self.assertEqual(first["evidence"], evidence)
        self.assertEqual(first["emailStatus"], "unverified")
        self.assertEqual(second["emailStatus"], "missing")
        self.assertEqual(second["fields"]["views"], 0)

    def test_activity_entries_preserve_summary_text_and_do_not_create_sends(self):
        event = {"type": "note", "summary": "Review </script> details"}
        self.data["people"] = [{"id": "a", "name": "Alex", "activity": [event]}]
        original = self.current_page()
        self.assertNotIn(event["summary"], original)
        report, html = self.refresh(original, {"update": {"a": {
            "evidence": "New talk", "links": [{"url": "https://example.org/talk"}]}}})
        self.assertEqual(report["contacted"], 0)
        self.assertEqual(json.loads(DATA.search(html)[1])["people"][0]["activity"], [event])

    def test_only_confirmed_sends_count_as_contacted(self):
        self.data["sequence"] = {"steps": [{"subject": "Invitation", "body": "Interested?"}]}
        self.data["people"] = [
            {"name": "A", "status": "In sequence", "stepsSent": [1]},
            {"name": "B", "email": "b@example.org", "emailStatus": "verified", "status": "Ready"},
        ]
        result = self.render()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["contacted"], 1)

    def test_rejects_inconsistent_progress_before_writing(self):
        for fields in ({"status": "Replied"}, {"stepsSent": [1, 1]},
                       {"email": "a@example.org", "status": "Ready"},
                       {"status": "Enrolled"},
                       {"activity": "sent"}, {"activity": [{"type": "reply", "summary": "No prior send"}]},
                       {"activity": [{"type": "sent", "summary": "Draft"}]},
                       {"status": "OOO", "stepsSent": [1], "repliedAtStep": 1}):
            with self.subTest(fields=fields):
                self.data["people"] = [{"name": "A", **fields}]
                self.assertNotEqual(self.render().returncode, 0)
                self.assertFalse(self.output.exists())

    def current_page(self):
        result = self.render()
        self.assertEqual(result.returncode, 0, result.stderr)
        return self.output.read_text(encoding="utf-8")

    def refresh(self, html, changes, *, invalid=False):
        current = self.source.with_name("current.html")
        current.write_text(html, encoding="utf-8")
        self.data = changes
        result = self.render("--refresh-from", current)
        self.assertEqual(current.read_text(encoding="utf-8"), html)
        if invalid:
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(self.output.exists())
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout), self.output.read_text(encoding="utf-8")

    def test_refresh_preserves_latest_reply_and_keeps_new_people_out_of_the_batch(self):
        self.data["sequence"] = {"version": 2, "steps": [{"subject": "Invite", "body": "Interested?"}]}
        self.data["people"] = [{
            "id": "a", "name": "Alex", "email": "a@example.org", "emailStatus": "verified",
            "stepsSent": [1], "status": "Replied", "repliedAtStep": 1, "replySummary": "Interested",
            "notes": "Keep my notes", "fields": {"city": "Tokyo", "posts": 2},
            "links": [{"url": "https://example.org/a"}],
        }]
        original = self.current_page()
        before = json.loads(DATA.search(original)[1])
        source = {"url": "https://example.org/joint-work"}
        changes = {
            "update": {"a": {"fields": {"posts": 3}, "evidence": "New post", "links": [source]}},
            "add": [{"id": "b", "name": "Alex", "email": "b@example.org", "emailStatus": "verified",
                     "evidence": "Coauthor </script>", "links": [source], "nextStep": "Review"}],
        }
        report, html = self.refresh(original, changes)
        after = json.loads(DATA.search(html)[1])
        self.assertEqual((report["added"], report["updated"], report["contacted"]), (["b"], ["a"], 1))
        self.assertEqual(DATA.sub("", original), DATA.sub("", html))
        self.assertEqual(after["pageRevision"], 1)
        self.assertEqual(after["sequence"], before["sequence"])
        first, second = after["people"]
        self.assertEqual(first, {**before["people"][0], "fields": {"city": "Tokyo", "posts": 3},
                                 "evidence": "New post", "links": [{"url": "https://example.org/a"}, source]})
        self.assertEqual(second, {**changes["add"][0], "status": "On hold"})
        report, retry = self.refresh(html, changes)
        self.assertEqual((report["added"], report["updated"], report["skipped"]), ([], [], ["b"]))
        self.assertEqual(retry, html)

    def test_refresh_flags_changed_unsent_copy_but_not_new_sources(self):
        self.data["sequence"] = {"steps": [{"subject": "Workshop", "body": "Your {{topic}} talk"}]}
        self.data["people"] = [{"id": "a", "name": "Alex", "evidence": "Original",
                                "variables": {"topic": "testing"}, "fields": {"area": "Testing"}}]
        change = {"evidence": "Original", "links": [{"url": "https://example.org/another"}]}
        _, sourced = self.refresh(self.current_page(), {"update": {"a": change}})
        self.assertNotIn("previewNeedsReview", json.loads(DATA.search(sourced)[1])["people"][0])
        for facts in ({"evidence": "Corrected"}, {"fields": {"area": "Deployment"}}):
            patch = {"update": {"a": {**change, **facts}}}
            _, updated = self.refresh(sourced, patch)
            self.assertTrue(json.loads(DATA.search(updated)[1])["people"][0]["previewNeedsReview"])
            self.assertEqual(self.refresh(updated, patch)[1], updated)

    def test_profile_correction_invalidates_only_the_affected_draft_prompt(self):
        self.data["sequence"] = {"steps": [{"subject": "Invite", "body": "Talk?"}] * 2}
        self.data["people"] = [
            {"id": uid, "name": uid, "email": uid + "@example.org", "emailStatus": "verified",
             "stepsSent": [1], "status": "In sequence", "evidence": "Original", "pendingDraftStep": 2,
             "lastCheckedAt": "2026-01-01T10:00:00Z", "nextStep": "Review draft", "nextSend": "Review"}
            for uid in ("a", "b")
        ]
        change = {"evidence": "Original", "links": [{"url": "https://example.org/another"}]}
        _, sourced = self.refresh(self.current_page(), {"update": {"a": change}})
        self.assertEqual(json.loads(DATA.search(sourced)[1])["people"][0]["pendingDraftStep"], 2)
        _, updated = self.refresh(sourced, {"update": {"a": {**change, "evidence": "Corrected"}}})
        first, second = json.loads(DATA.search(updated)[1])["people"]
        self.assertTrue(first["previewNeedsReview"])
        self.assertTrue({"pendingDraftStep", "nextStep", "nextSend"}.isdisjoint(first))
        self.assertEqual(first["stepsSent"], [1])
        self.assertEqual(second["pendingDraftStep"], 2)

    def test_bounced_address_is_not_verified_or_reintroduced_as_a_new_profile(self):
        self.data["people"] = [{"id": "a", "name": "Alex", "status": "Bounced", "stepsSent": [1],
                                "email": "a@example.org", "emailStatus": "verified"}]
        html = self.current_page()
        self.assertEqual(json.loads(DATA.search(html)[1])["people"][0]["emailStatus"], "unverified")
        report, _ = self.refresh(html, {"add": [{
            "id": "b", "name": "Alex", "email": "A@example.org", "emailStatus": "verified",
            "evidence": "Talk", "links": [{"url": "https://example.org/a"}],
        }]})
        self.assertEqual((report["verified"], report["skipped"]), (0, ["b"]))

    def test_refresh_recognizes_duplicate_profiles_and_verified_addresses(self):
        person = {"name": "Author", "evidence": "Talk", "links": [{"url": "https://www.linkedin.com/in/abc/"}]}
        rows = [
            {**person, "id": "a", "email": "a@example.org", "emailStatus": "verified"},
            {**person, "id": "b", "links": [{"url": "https://uk.linkedin.com/in/ABC?trk=search"}]},
            {**person, "id": "c", "links": [{"url": "https://example.org/post"}],
             "email": "A@example.org", "emailStatus": "verified"},
            {**person, "id": "d", "links": [{"url": "https://www.tiktok.com/@creator"}]},
            {**person, "id": "e", "links": [{"url": "https://tiktok.com/@Creator/?lang=en"}]},
            {**person, "id": "f", "links": [{"url": "https://github.com/DevHandle/"}]},
            {**person, "id": "g", "links": [{"url": "https://www.github.com/devhandle"}]},
            {**person, "id": "h", "links": [{"url": "https://twitter.com/FounderX"}]},
            {**person, "id": "i", "links": [{"url": "https://x.com/@founderx"}]},
            {**person, "id": "j", "links": [{"url": "https://www.instagram.com/StudioName/"}]},
            {**person, "id": "k", "links": [{"url": "https://instagram.com/studioname"}]},
            {**person, "id": "l", "links": [{"url": "https://github.com/devhandle/repo"}]},
            {**person, "id": "m", "links": [{"url": "https://github.com/orgs"}]},
            {**person, "id": "n", "links": [{"url": "https://github.com/orgs"}]},
        ]
        report, html = self.refresh(self.current_page(), {"add": rows})
        self.assertEqual(
            (report["added"], report["skipped"]),
            (["a", "d", "f", "h", "j", "l", "m", "n"], ["b", "c", "e", "g", "i", "k"]),
        )
        self.assertIsNone(json.loads(DATA.search(html)[1])["sequence"])

    def test_refresh_rejects_scope_changes(self):
        person = {"id": "x", "name": "Author", "evidence": "Talk", "links": [{"url": "https://example.org/x"}]}
        _, html = self.refresh(self.current_page(), {"add": [person]})
        self.output = self.output.with_name("unwritten.html")
        proof = {"evidence": "Updated", "links": person["links"]}
        for changes in ({"sequence": None}, {"update": {"unknown": proof}}, {"add": [{"id": "y", "name": "Y"}]},
                        {"update": {"x": {**proof, "notes": "overwrite"}}},
                        {"update": {"x": {**proof, "email": "other@example.org"}}},
                        {"add": [{**person, "id": "y", "status": "Ready", "stepsSent": [1]}]}):
            with self.subTest(changes=changes):
                self.refresh(html, changes, invalid=True)
