"""Offline regression tests; no data calls or subagents are started."""
import json
from pathlib import Path
import runpy
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


def person(name, affiliation, url, relevance=3):
    return {"name": name, "affiliation": affiliation, "role": "Researcher",
            "links": [url], "why": f"Qualified at {affiliation}.", "relevance": relevance}


def profile(record, detail):
    return (f"### {record['name']} — {record['affiliation']}\n"
            f"Identity: {record['links'][0]}\n"
            f"- **Role:** Researcher\n- **Profile:** {detail}\n"
            f"- **Sources:** {record['links'][0]}\n"
            "Fit: preferences met 0 of 0; evidence direct; relevance 3\n\n")


class ScriptsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.compact = runpy.run_path(str(ROOT / "scripts/compact.py"))
        # Item views note what was opened next to the script; keep that out of the repository.
        cls.scratch = tempfile.TemporaryDirectory()
        cls.compact["view"].__globals__["R"] = cls.scratch.name
        tick = ROOT / "scripts/tick.py"
        cls.tick = {"__file__": str(tick)}
        # Load helpers without executing the scheduler's file/CLI operations.
        exec(compile(tick.read_text().partition('\nsp = ')[0], str(tick), "exec"), cls.tick)

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def merge(self, people, profiles=""):
        with tempfile.TemporaryDirectory() as directory:
            self.tick["R"] = directory
            Path(directory, "profiles-1.md").write_text(profiles)
            summary = self.tick["merge"](people)
            return summary, Path(directory, "people-final.md").read_text()

    def test_profile_list_keeps_all_records_and_item_access(self):
        records = [{"fullName": f"Expert {i}", "profileUrl": f"https://example.invalid/{i}",
                    "headline": "Researcher"} for i in range(1, 11)]
        response = {"data": {"profiles": records}}
        self.assertEqual(self.compact["records"](response), records)
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory, "response.json")
            source.write_text(json.dumps(response))
            listing, _ = self.compact["view"](str(source), "", None, None)
            sixth, _ = self.compact["view"](str(source), "", None, 6)
        self.assertIn("10 results", listing)
        self.assertIn("[6] Expert 6", sixth)

    def test_single_profile_still_works(self):
        record = {"fullName": "Expert", "profileUrl": "https://example.invalid/expert",
                  "headline": "Researcher"}
        self.assertEqual(self.compact["records"]({"data": record}), [record])

    def test_web_results_still_work(self):
        records = [{"title": f"Page {i}", "url": f"https://example.invalid/{i}",
                    "text": "Public source text"} for i in (1, 2)]
        self.assertEqual(self.compact["records"]({"results": records}), records)

    def test_same_name_different_affiliations_keep_their_own_profiles(self):
        alpha = person("Alex Kim", "Lab Alpha", "https://example.invalid/alex-alpha", 5)
        beta = person("Alex Kim", "Lab Beta", "https://example.invalid/alex-beta", 4)
        summary, body = self.merge([alpha, beta], profile(beta, "BETA_ONLY") + profile(alpha, "ALPHA_ONLY"))
        self.assertIn("| 1 | Alex Kim (Researcher · Lab Alpha) | Qualified at Lab Alpha.", summary)
        self.assertIn("| 2 | Alex Kim (Researcher · Lab Beta) | Qualified at Lab Beta.", summary)
        self.assertIn("ALPHA_ONLY", body)
        self.assertIn("BETA_ONLY", body)
        self.assertIn("0 without a written profile", summary)

    def test_exact_identity_wins_over_another_profiles_citation(self):
        alpha = person("Alex Kim", "Lab Alpha", "https://example.invalid/alex-alpha", 5)
        beta = person("Alex Kim", "Lab Beta", "https://example.invalid/alex-beta", 4)
        beta_profile = profile(beta, "BETA_ONLY") + "- Collaborator: https://example.invalid/alex-alpha\n"
        summary, body = self.merge([alpha, beta], beta_profile + profile(alpha, "ALPHA_ONLY"))
        self.assertIn("| 1 | Alex Kim (Researcher · Lab Alpha) | Qualified at Lab Alpha.", summary)
        self.assertIn("ALPHA_ONLY", body)
        self.assertIn("BETA_ONLY", body)
        self.assertIn("0 without a written profile", summary)

    def test_a_cited_identity_does_not_replace_a_missing_profile(self):
        alpha = person("Alex Kim", "Lab Alpha", "https://example.invalid/alex-alpha", 5)
        beta = person("Alex Kim", "Lab Beta", "https://example.invalid/alex-beta", 4)
        beta_profile = profile(beta, "BETA_ONLY") + "- Collaborator: https://example.invalid/alex-alpha\n"
        summary, body = self.merge([alpha, beta], beta_profile)
        self.assertIn("Alex Kim (Researcher · Lab Alpha) | Qualified at Lab Alpha.", summary)
        self.assertIn("BETA_ONLY", body)
        self.assertIn("1 without a written profile", summary)

    def test_name_and_url_prefixes_do_not_add_unqualified_people(self):
        selected = person("Jordan Lee", "Lab", "https://example.invalid/lee")
        junior = person("Jordan Lee Jr", "Lab", "https://example.invalid/lee-jr")
        extra = person("Outside Person", "Other Lab", "https://example.invalid/outside")
        summary, body = self.merge([selected], profile(junior, "JUNIOR_ONLY") + profile(extra, "EXTRA_ONLY"))
        self.assertIn("**1 people recommended**", summary)
        self.assertNotIn("JUNIOR_ONLY", body)
        self.assertNotIn("EXTRA_ONLY", body)
        self.assertIn("### 1. Jordan Lee — Lab", body)

    def test_identity_link_matches_a_changed_profile_heading(self):
        selected = person("Alex Kim", "Lab Alpha", "https://example.invalid/alex")
        heading = person("Alex J. Kim", "Alpha Research", "http://www.example.invalid/alex/")
        summary, body = self.merge([selected], profile(heading, "CORRECT_PROFILE"))
        self.assertIn("CORRECT_PROFILE", body)
        self.assertIn("0 without a written profile", summary)

    def test_missing_profiles_keep_every_qualified_person(self):
        people = [person(f"Expert {i}", "Lab", f"https://example.invalid/{i}") for i in (1, 2)]
        summary, body = self.merge(people)
        self.assertIn("**2 people recommended**", summary)
        self.assertIn("2 without a written profile", summary)
        self.assertIn("Expert 1", body)
        self.assertIn("Expert 2", body)

    def run_compact(self, directory, *args):
        import contextlib, io, sys
        g = {"__name__": "__main__", "__file__": str(Path(directory, "compact.py"))}
        out, argv = io.StringIO(), sys.argv
        sys.argv = ["compact.py", *args]
        try:
            with contextlib.redirect_stdout(out):
                exec(compile((ROOT / "scripts/compact.py").read_text(), "compact.py", "exec"), g)
        finally:
            sys.argv = argv
        return out.getvalue()

    def test_confirm_copies_fields_and_lists_hide_recorded_people(self):
        records = [{"fullName": "Alice Moore", "headline": "Head of Growth", "location": "London, United Kingdom",
                    "profileUrl": "https://example.invalid/alice", "about": "We built our agent with Claude.",
                    "currentPosition": {"title": "Head of Growth", "companyName": "Acme"}},
                   {"fullName": "Bob Lee", "headline": "VP Sales", "location": "Berlin, Germany",
                    "profileUrl": "https://example.invalid/bob", "about": "Sales leader."},
                   {"title": "How we ship agents", "url": "https://example.invalid/post", "text": "Dan Wu uses Claude daily."}]
        with tempfile.TemporaryDirectory() as directory:
            source = str(Path(directory, "response.json"))
            Path(source).write_text(json.dumps({"data": {"results": records}}))
            Path(directory, "checks.json").write_text(json.dumps({
                "fields": [{"label": "Location", "field": "location", "any": ["United Kingdom", "London"]}],
                "requirements": [{"label": "Uses Claude", "terms": "Claude"}]}))
            listing = self.run_compact(directory, source)
            self.assertIn("Location: ✓ London, United Kingdom", listing)
            self.assertIn("Uses Claude: ✓", listing)
            self.assertIn("Fail a field requirement, hidden: [2] Bob Lee", listing)
            receipt = self.run_compact(directory, "confirm", source, "--item", "1", "--finder", "1",
                                       "--why", "Leads growth; uses Claude.", "--relevance", "4", "--terms", "Claude")
            self.assertIn("confirmed: Alice Moore — Head of Growth @ Acme", receipt)
            row = json.loads(Path(directory, "candidates-1.jsonl").read_text())
            self.assertEqual(row["links"], ["https://example.invalid/alice"])
            self.assertIn("Claude", row["excerpt"])
            self.assertEqual(row["sources"][0]["item"], 1)
            self.assertIn("already listed", self.run_compact(directory, "confirm", source, "--item", "1", "--finder", "2", "--why", "x"))
            self.assertIn("names no person", self.run_compact(directory, "confirm", source, "--item", "3", "--finder", "2", "--why", "x"))
            self.assertIn("confirmed: Dan Wu", self.run_compact(directory, "confirm", source, "--item", "3", "--finder", "2",
                                                                "--name", "Dan Wu", "--why", "Uses Claude daily.", "--relevance", "3"))
            self.assertIn("Already recorded, hidden: [1] Alice Moore (listed)", self.run_compact(directory, source))

    def test_confirm_quotes_the_person_on_a_page_and_refuses_the_wrong_result(self):
        intro = "Top 25 Australian beauty influencers for your brand. " + "Brands love these creators. " * 30
        records = [{"title": "Top Australian beauty influencers", "url": "https://example.invalid/list",
                    "text": intro + "7. Chloe Morello (@chloemorello) is a Sydney beauty YouTuber with 2.6M subscribers. " + "Other creators follow. " * 30},
                   {"fullName": "Omar Hamza", "headline": "Inventory Section head", "profileUrl": "https://example.invalid/omar",
                    "about": "Inventory management at a Cairo plant."}]
        with tempfile.TemporaryDirectory() as directory:
            source = str(Path(directory, "response.json"))
            Path(source).write_text(json.dumps({"data": {"results": records}}))
            receipt = self.run_compact(directory, "confirm", source, "--item", "1", "--finder", "1", "--name", "Chloe Morello",
                                       "--why", "Sydney beauty YouTuber.", "--relevance", "4", "--terms", "beauty|Australian")
            self.assertIn("confirmed: Chloe Morello", receipt)
            row = json.loads(Path(directory, "candidates-1.jsonl").read_text())
            self.assertIn("Chloe Morello (@chloemorello) is a Sydney beauty YouTuber", row["excerpt"])
            self.assertIn("does not mention Ahmed Gaber (it is about Omar Hamza)",
                          self.run_compact(directory, "confirm", source, "--item", "2", "--finder", "1", "--name", "Ahmed Gaber", "--why", "x"))

    def test_selection_follows_the_delivered_order(self):
        people = [person(f"Expert {i}", "Lab", f"https://example.invalid/{i}", relevance=6 - i) for i in range(1, 6)]
        with tempfile.TemporaryDirectory() as directory:
            self.tick["R"] = directory
            summary = self.tick["listing"](people, "test")
            self.assertIn("**5 people found** (test)", summary)
            self.assertIn("| 1 | Expert 1", summary)
            pick = lambda a: [p["name"] for p in self.tick["select"](a, people)]
            self.assertEqual(pick("top 2"), ["Expert 1", "Expert 2"])
            self.assertEqual(pick("1,3-4"), ["Expert 1", "Expert 3", "Expert 4"])
            self.assertEqual(pick("Expert 5"), ["Expert 5"])
            self.assertEqual(len(pick("all")), 5)


if __name__ == "__main__":
    unittest.main()
