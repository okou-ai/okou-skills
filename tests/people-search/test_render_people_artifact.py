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

    def render(self):
        self.source.write_text(json.dumps(self.data), encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(self.source), "--out", str(self.output)],
            capture_output=True, text=True,
        )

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
                       {"status": "OOO", "stepsSent": [1], "repliedAtStep": 1}):
            with self.subTest(fields=fields):
                self.data["people"] = [{"name": "A", **fields}]
                self.assertNotEqual(self.render().returncode, 0)
                self.assertFalse(self.output.exists())
