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

    def test_handoff_stays_outside_the_page(self):
        self.data["people"] = [{"id": "a", "name": "A", "email": "a@example.org",
                                "emailStatus": "verified", "status": "Ready"}]
        self.assertIn("next_step.py", json.loads(self.render().stdout)["next"])
        self.assertNotIn("next_step.py", self.output.read_text())
        self.data["people"][0]["status"] = "On hold"
        self.assertNotIn("follow-up days", json.loads(self.render().stdout)["next"])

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
                       {"status": "OOO", "stepsSent": [1], "repliedAtStep": 1}):
            with self.subTest(fields=fields):
                self.data["people"] = [{"name": "A", **fields}]
                self.assertNotEqual(self.render().returncode, 0)
                self.assertFalse(self.output.exists())

    def test_new_shortlist_checks_coverage_and_rejects_indirect_recipients(self):
        report = self.source.with_name("emails.json")
        first = {"id": "a", "outcome": "final", "email": "alex@example.org",
                 "indirect": {"Manager@Example.org": "valid"},
                 "direct": {"Bad@Example.org": "invalid"}}
        second = {"id": "b", "outcome": "missing_domain"}
        alex = {"id": "a", "name": "Alex", "emailStatus": "verified", "email": first["email"], "status": "Ready"}
        self.data["people"] = [alex, {"id": "b", "name": "Bo"}]
        for results in ([first], [second, first], [first, {"id": "b"}]):
            report.write_text(json.dumps(results))
            self.assertNotEqual(self.render("--email-report", report).returncode, 0)
        report.write_text(json.dumps([first, second]))
        for wrong in ("manager@example.org", "MANAGER@example.org", "bad@example.org", "somebody@example.org"):
            alex["email"] = wrong
            self.assertNotEqual(self.render("--email-report", report).returncode, 0)
        alex["email"] = "bad@example.org"
        alex["emailStatus"] = "unverified"
        alex["status"] = "On hold"
        self.assertNotEqual(self.render("--email-report", report).returncode, 0)
        self.assertFalse(self.output.exists())
        alex["email"] = first["email"]
        alex["emailStatus"] = "verified"
        alex["status"] = "Ready"
        result = self.render("--email-report", report)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["verified"], 1)
        self.assertNotIn("Manager@Example.org", self.output.read_text())

    def test_refresh_checks_only_the_added_people_and_keeps_them_on_hold(self):
        self.data["people"] = [{"id": "old", "name": "Original"}]
        current = self.source.with_name("current.html")
        current.write_text(self.current_page())
        report = self.source.with_name("emails.json")
        self.data = {"add": [{"id": "new", "name": "New", "evidence": "Talk",
                              "links": [{"url": "https://example.org/talk"}],
                              "email": "new@example.org", "emailStatus": "verified"}]}
        report.write_text(json.dumps([{"id": "new", "outcome": "no_linkedin"}]))
        self.assertNotEqual(self.render("--refresh-from", current, "--email-report", report).returncode, 0)
        report.write_text(json.dumps([{"id": "new", "outcome": "batch", "email": "new@example.org"}]))
        result = self.render("--refresh-from", current, "--email-report", report)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["added"], ["new"])
        self.assertEqual(json.loads(DATA.search(self.output.read_text())[1])["people"][-1]["status"], "On hold")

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
        self.assertEqual(after["sequence"], before["sequence"])
        first, second = after["people"]
        self.assertEqual(first, {**before["people"][0], "fields": {"city": "Tokyo", "posts": 3},
                                 "evidence": "New post", "links": [{"url": "https://example.org/a"}, source]})
        self.assertEqual(second, {**changes["add"][0], "status": "On hold"})
        report, retry = self.refresh(html, changes)
        self.assertEqual((report["added"], report["updated"], report["skipped"]), ([], [], ["b"]))
        self.assertEqual(retry, html)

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
