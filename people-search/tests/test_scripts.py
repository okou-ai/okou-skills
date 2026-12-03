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
            summary = self.tick["merge"](self.tick["entries"](people), self.tick["WORDS"]["en"], None)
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
        self.assertIn("2 people, 2 with profiles", summary)

    def test_exact_identity_wins_over_another_profiles_citation(self):
        alpha = person("Alex Kim", "Lab Alpha", "https://example.invalid/alex-alpha", 5)
        beta = person("Alex Kim", "Lab Beta", "https://example.invalid/alex-beta", 4)
        beta_profile = profile(beta, "BETA_ONLY") + "- Collaborator: https://example.invalid/alex-alpha\n"
        summary, body = self.merge([alpha, beta], beta_profile + profile(alpha, "ALPHA_ONLY"))
        self.assertIn("| 1 | Alex Kim (Researcher · Lab Alpha) | Qualified at Lab Alpha.", summary)
        self.assertIn("ALPHA_ONLY", body)
        self.assertIn("BETA_ONLY", body)
        self.assertIn("2 people, 2 with profiles", summary)

    def test_a_cited_identity_does_not_replace_a_missing_profile(self):
        alpha = person("Alex Kim", "Lab Alpha", "https://example.invalid/alex-alpha", 5)
        beta = person("Alex Kim", "Lab Beta", "https://example.invalid/alex-beta", 4)
        beta_profile = profile(beta, "BETA_ONLY") + "- Collaborator: https://example.invalid/alex-alpha\n"
        summary, body = self.merge([alpha, beta], beta_profile)
        self.assertIn("Alex Kim (Researcher · Lab Alpha) | Qualified at Lab Alpha.", summary)
        self.assertIn("BETA_ONLY", body)
        self.assertIn("2 people, 1 with profiles", summary)

    def test_name_and_url_prefixes_do_not_add_unqualified_people(self):
        selected = person("Jordan Lee", "Lab", "https://example.invalid/lee")
        junior = person("Jordan Lee Jr", "Lab", "https://example.invalid/lee-jr")
        extra = person("Outside Person", "Other Lab", "https://example.invalid/outside")
        summary, body = self.merge([selected], profile(junior, "JUNIOR_ONLY") + profile(extra, "EXTRA_ONLY"))
        self.assertIn("1 people, 0 with profiles", summary)
        self.assertNotIn("JUNIOR_ONLY", body)
        self.assertNotIn("EXTRA_ONLY", body)
        self.assertIn("### 1. Jordan Lee — Lab", body)

    def test_identity_link_matches_a_changed_profile_heading(self):
        selected = person("Alex Kim", "Lab Alpha", "https://example.invalid/alex")
        heading = person("Alex J. Kim", "Alpha Research", "http://www.example.invalid/alex/")
        summary, body = self.merge([selected], profile(heading, "CORRECT_PROFILE"))
        self.assertIn("CORRECT_PROFILE", body)
        self.assertIn("1 people, 1 with profiles", summary)

    def test_missing_profiles_keep_every_qualified_person(self):
        people = [person(f"Expert {i}", "Lab", f"https://example.invalid/{i}") for i in (1, 2)]
        summary, body = self.merge(people)
        self.assertIn("2 people, 0 with profiles", summary)
        self.assertIn("Expert 1", body)
        self.assertIn("Expert 2", body)

    def test_a_profile_keeps_the_quotes_that_confirmed_the_person(self):
        people = [person("Expert 1", "Lab", "https://example.invalid/1")]
        people[0]["evidence"] = [{"requirement": "Based in the UK", "quote": "Expert 1 works in London.", "url": "https://example.invalid/1"}]
        summary, body = self.merge(people, profile(people[0], "BUILDS_TOOLS"))
        self.assertIn("1 people, 1 with profiles", summary)
        self.assertIn("BUILDS_TOOLS", body)
        self.assertIn("Based in the UK: “Expert 1 works in London.”", body)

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
            self.assertIn("Claude", row["evidence"][0]["quote"])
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

    def test_requirements_need_every_word_group_and_a_quote_before_confirming(self):
        records = [{"fullName": "Ann Lee", "headline": "Partner at Acme Ventures", "profileUrl": "https://example.invalid/ann",
                    "about": "Founders say Ann helped their open-source library grow. Reach me at ann@acme.vc",
                    "website": "https://acme.vc/contact"},
                   {"title": "Acme Ventures thesis", "url": "https://example.invalid/thesis",
                    "text": "Ann Lee writes the first check at seed for developer tools companies."}]
        with tempfile.TemporaryDirectory() as directory:
            source = str(Path(directory, "response.json"))
            Path(source).write_text(json.dumps({"data": {"results": records}}))
            Path(directory, "checks.json").write_text(json.dumps({"requirements": [
                {"label": "Investor", "terms": "partner|investor"},
                {"label": "Seed devtools focus", "terms": ["seed|first check", "developer tools|devtools"]}]}))
            listing = self.run_compact(directory, source)
            self.assertIn("Seed devtools focus: ? not shown", listing)
            self.assertIn("Seed devtools focus: ✓", listing.split("[2]")[1])
            refused = self.run_compact(directory, "confirm", source, "--item", "1", "--finder", "1", "--why", "x", "--relevance", "4")
            self.assertIn("not recorded", refused)
            self.assertIn("Seed devtools focus", refused)
            receipt = self.run_compact(directory, "confirm", source, "--item", "1", "--finder", "1", "--why", "Partner; seed devtools.",
                                       "--relevance", "4", "--also", f"{source}:2")
            self.assertIn("confirmed: Ann Lee", receipt)
            row = json.loads(Path(directory, "candidates-1.jsonl").read_text())
            self.assertEqual([x["url"] for x in row["evidence"]], ["https://example.invalid/ann", "https://example.invalid/thesis"])
            self.assertIn("first check at seed for developer tools", row["evidence"][1]["quote"])
            self.assertEqual(row["contacts"], ["ann@acme.vc", "https://acme.vc/contact"])

    def test_an_organization_requirement_accepts_a_page_about_the_organization(self):
        records = [{"fullName": "Amy Rowe", "headline": "Repair Lead at Fernhill", "profileUrl": "https://example.invalid/amy",
                    "about": "I run intake and pricing for the Fernhill repair service."},
                   {"title": "Fernhill repairs", "url": "https://example.invalid/repairs",
                    "text": "Fernhill repairs jackets for customers across the UK from its Cornwall workshop."}]
        with tempfile.TemporaryDirectory() as directory:
            source = str(Path(directory, "response.json"))
            Path(source).write_text(json.dumps({"data": {"results": records}}))
            requirements = [{"label": "Runs the service", "terms": "intake|pricing"},
                            {"label": "Repairs for UK customers", "terms": ["repair|repairs", "UK|Britain|British"]}]
            Path(directory, "checks.json").write_text(json.dumps({"requirements": requirements}))
            confirm = ["confirm", source, "--item", "1", "--finder", "1", "--why", "x", "--relevance", "4", "--affiliation", "Fernhill Ltd", "--also", f"{source}:2"]
            self.assertIn("not recorded", self.run_compact(directory, *confirm))
            requirements[1]["about"] = "organization"
            Path(directory, "checks.json").write_text(json.dumps({"requirements": requirements}))
            self.assertIn("confirmed: Amy Rowe", self.run_compact(directory, *confirm))
            row = json.loads(Path(directory, "candidates-1.jsonl").read_text())
            self.assertEqual(row["evidence"][1]["url"], "https://example.invalid/repairs")

    def test_page_has_the_table_and_a_content_named_csv(self):
        people = [person(f"Expert {i}", "Lab", f"https://example.invalid/{i}", relevance=6 - i) for i in (1, 2)]
        people[0]["contacts"] = ["expert1@lab.example"]
        people[0]["evidence"] = [{"requirement": "Works on agents", "quote": "Expert 1 builds agents.", "url": "https://example.invalid/1"}]
        with tempfile.TemporaryDirectory() as directory:
            self.tick["R"] = directory
            Path(directory, "profiles-1.md").write_text(profile(people[1], "BUILDS_TOOLS"))
            es = self.tick["entries"](people)
            site = self.tick["page"](es, self.tick["WORDS"]["en"], "People found")
            csvs = list(Path(site).glob("people-*.csv"))
            self.assertEqual(len(csvs), 1)
            index = Path(site, "index.html").read_text()
            self.assertIn(f'href="{csvs[0].name}" download', index)
            text = csvs[0].read_text(encoding="utf-8-sig")
            self.assertIn("expert1@lab.example", text)
            self.assertIn("Works on agents: “Expert 1 builds agents.”", text)
            self.assertIn("https://example.invalid/2", index)
            self.assertIn("| 1 | Expert 2", "\n".join(self.tick["table"](es, self.tick["WORDS"]["en"])))

if __name__ == "__main__":
    unittest.main()
