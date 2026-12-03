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
        tick = ROOT / "scripts/tick.py"
        cls.tick = {"__file__": str(tick)}
        # Load helpers without executing the scheduler's file/CLI operations.
        exec(compile(tick.read_text().partition('\nsp = ')[0], str(tick), "exec"), cls.tick)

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

    def test_page_has_the_table_and_a_content_named_csv(self):
        people = [person(f"Expert {i}", "Lab", f"https://example.invalid/{i}", relevance=6 - i) for i in (1, 2)]
        people[0]["contact"] = "expert1@lab.example"
        people[0]["excerpt"] = "Expert 1 builds agents."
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
            self.assertIn("Expert 1 builds agents.", text)
            self.assertIn("expert1@lab.example", "\n".join(self.tick["table"](es, self.tick["WORDS"]["en"])))
            self.assertIn("https://example.invalid/2", index)
            self.assertIn("| 1 | Expert 2", "\n".join(self.tick["table"](es, self.tick["WORDS"]["en"])))

if __name__ == "__main__":
    unittest.main()
