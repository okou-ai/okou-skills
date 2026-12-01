"""Structured capture regressions; all fixtures and execution are offline."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_scripts import ROOT, person, profile


def completed(record, detail, contacts=None, met=0):
    entry = profile(record, detail).replace("preferences met 0 of 0", f"preferences met {met} of 2")
    return {"name": record["name"], "affiliation": record["affiliation"],
            "links": record["links"], "entry": entry, "contacts": contacts or []}


class PersistenceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tick = ROOT / "scripts/tick.py"
        cls.tick = {"__file__": str(tick)}
        # Never execute the scheduler or launch a real agent/data call.
        exec(compile(tick.read_text().partition('\nsp = ')[0], str(tick), "exec"), cls.tick)

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.tick["R"] = directory.name
        offline = patch.object(self.tick["subprocess"], "run", side_effect=AssertionError("external call"))
        offline.start()
        self.addCleanup(offline.stop)

    def jsonl(self, filename, records):
        self.root.joinpath(filename).write_text(
            "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records), encoding="utf-8")

    def merge(self, people):
        summary = self.tick["merge"](people)
        return (summary, self.root.joinpath("people-final.md").read_text(encoding="utf-8"),
                json.loads(self.root.joinpath("people.json").read_text(encoding="utf-8")))

    def test_jsonl_keeps_report_ranking_full_profiles_and_all_finder_fields(self):
        alpha = person("Alex Kim", "Lab Alpha", "https://example.invalid/alex-alpha", 5)
        beta = person("Blair Chen", "Lab Beta", "https://example.invalid/blair-beta", 4)
        alpha.update({
            "why": "Qualified evidence, with the original link https://example.invalid/evidence.\n"
                   "第二段 " + "complete source detail " * 12,
            "excerpt": 'Original quotation: "specific work".\nSecond original passage.',
            "sources": [{"url": "https://example.invalid/evidence", "saved_file": "response.json", "item": 6}],
            "extra_finder_field": {"original": ["evidence", "kept"]},
        })
        contacts = [{"kind": "public_professional", "channel": "email", "value": "alex@example.invalid",
                     "source_url": "https://example.invalid/alex-alpha/contact"},
                    {"kind": "indirect", "channel": "website", "value": "https://example.invalid/lab/contact",
                     "source_url": "https://example.invalid/lab/team"}]
        a = completed(alpha, "First paragraph.\n\nSecond paragraph with [work](https://example.invalid/work).", contacts, 1)
        a["entry"] = a["entry"].replace("- **Profile:**", f"- **Affiliation:** Lab Alpha\n- **Why they match:** {alpha['why']}\n- **Profile:**")
        a["entry"] = a["entry"].replace("Fit:", "- **Contact:** alex@example.invalid ([source](https://example.invalid/alex-alpha/contact))\nFit:")
        b = completed(beta, "BETA_ONLY", met=2)
        legacy = self.root.joinpath("profiles-1.md")
        legacy.write_text(b["entry"] + a["entry"], encoding="utf-8")
        old_summary, old_body, old_result = self.merge([alpha, beta])
        old_alpha = next(p for p in old_result["people"] if p["name"] == alpha["name"])
        self.assertEqual(old_alpha["profile"], a["entry"].rstrip())
        self.assertEqual(old_alpha["contacts"], [])  # No contact inference from Markdown.
        legacy.unlink()
        self.jsonl("profiles-1.jsonl", [b, a])
        summary, body, result = self.merge([alpha, beta])
        self.assertEqual(summary, old_summary)
        self.assertEqual(body, old_body)
        self.assertEqual(list(result), ["request", "people", "leads", "coverage"])
        self.assertEqual(result["request"], "")
        self.assertEqual([p["name"] for p in result["people"]], [beta["name"], alpha["name"]])
        self.assertLess(body.index("### 1. Blair Chen"), body.index("### 2. Alex Kim"))
        for saved, original, capture in zip(result["people"], [beta, alpha], [b, a]):
            for key, value in original.items():
                self.assertEqual(saved[key], value)
            self.assertEqual(saved["profile"], capture["entry"])
            self.assertEqual(saved["contacts"], capture["contacts"])
            self.assertEqual(saved["person_id"], hashlib.sha256(original["links"][0].encode()).hexdigest())

    def test_same_name_and_affiliation_match_own_identity_not_citations(self):
        alpha = person("Alex Kim", "Lab", "https://example.invalid/alex-alpha", 5)
        beta = person("Alex Kim", "Lab", "https://example.invalid/alex-beta", 4)
        a = completed(alpha, "ALPHA_ONLY", [{"kind": "verified_work", "channel": "email",
                                             "value": "alpha@example.invalid", "source_url": alpha["links"][0]}])
        b = completed(beta, "BETA_ONLY; collaborator https://example.invalid/alex-alpha", [
            {"kind": "public_professional", "channel": "profile", "value": beta["links"][0],
             "source_url": "https://example.invalid/lab/team"}])
        self.jsonl("profiles-1.jsonl", [b, a])
        summary, body, result = self.merge([alpha, beta])
        self.assertIn("0 without a written profile", summary)
        self.assertEqual([p["profile"] for p in result["people"]], [a["entry"], b["entry"]])
        self.assertEqual([p["contacts"] for p in result["people"]], [a["contacts"], b["contacts"]])
        self.assertLess(body.index("ALPHA_ONLY"), body.index("BETA_ONLY"))

    def test_missing_profile_keeps_every_confirmed_identity_without_stealing(self):
        alpha = person("Alex Kim", "Lab", "https://example.invalid/alex-alpha", 4)
        beta = person("Alex Kim", "Lab", "https://example.invalid/alex-beta", 5)
        extra = person("Outside Person", "Other Lab", "https://example.invalid/alex-beta-extra")
        a = completed(alpha, "ALPHA_ONLY; collaborator https://example.invalid/alex-beta")
        self.jsonl("profiles-1.jsonl", [a, completed(extra, "EXTRA_ONLY")])
        with self.root.joinpath("profiles-1.jsonl").open("a", encoding="utf-8") as output:
            output.write('{"name": "unfinished"')
        summary, body, result = self.merge([beta, alpha])
        self.assertIn("**2 people recommended**", summary)
        self.assertIn("1 without a written profile", summary)
        self.assertNotIn("EXTRA_ONLY", body)
        saved = {p["links"][0]: p for p in result["people"]}
        self.assertEqual(saved[alpha["links"][0]]["profile"], a["entry"])
        fallback = saved[beta["links"][0]]
        self.assertEqual(fallback["why"], beta["why"])
        self.assertIn(beta["why"], fallback["profile"])
        self.assertNotIn("ALPHA_ONLY", fallback["profile"])
        self.assertEqual(fallback["contacts"], [])

    def test_json_identity_link_matches_changed_heading_and_overrides_legacy_md(self):
        selected = person("Alex Kim", "Lab Alpha", "https://example.invalid/alex")
        heading = person("Alex J. Kim", "Alpha Research", "http://www.example.invalid/alex/")
        capture = completed(heading, "CURRENT_JSON_PROFILE")
        self.jsonl("profiles-1.jsonl", [capture])
        self.root.joinpath("profiles-1.md").write_text(profile(selected, "STALE_MD_PROFILE"), encoding="utf-8")
        summary, body, result = self.merge([selected])
        self.assertIn("0 without a written profile", summary)
        self.assertIn("CURRENT_JSON_PROFILE", body)
        self.assertNotIn("STALE_MD_PROFILE", body)
        self.assertEqual(result["people"][0]["profile"], capture["entry"])
        self.assertEqual(result["people"][0]["links"], selected["links"])

    def test_request_original_unverified_objects_and_coverage_order_are_preserved(self):
        request = "# Find experts\n\nOriginal request, including language preferences.\n"
        leads = [{"name": "Lead One", "url": "https://example.invalid/lead-one",
                  "missing": ["current role", "specific work"], "original_detail": {"route": "one"}},
                 {"name": "Lead Two", "url": "https://example.invalid/lead-two", "missing": "Requirement not shown."}]
        coverage = ["Covered direction one.\n\nNot reached: direction two.\n", "覆盖方向三。\n"]
        self.root.joinpath("request.md").write_text(request, encoding="utf-8")
        self.jsonl("leads-2.jsonl", [leads[1]])
        self.jsonl("leads-1.jsonl", [leads[0]])
        for i, text in reversed(list(enumerate(coverage, 1))):
            self.root.joinpath(f"coverage-{i}.md").write_text(text, encoding="utf-8")
        _, body, result = self.merge([])
        self.assertEqual(result, {"request": request, "people": [], "leads": leads, "coverage": coverage})
        self.assertLess(body.index("Lead One"), body.index("Lead Two"))
        self.assertLess(body.index("Covered direction one."), body.index("覆盖方向三。"))
        self.assertIn(str(leads[0]["missing"]), body)

    def test_stable_ids_precede_ranking_and_weak_collisions_do_not_deduplicate(self):
        first = person("Sam Lee", "Lab", "", 1)
        first.update(links=[], why="First evidence.")
        second = dict(first, why="Second evidence.", relevance=5)
        existing = person("Other Person", "Lab", "https://example.invalid/other")
        existing["person_id"] = "already-assigned"
        _, _, initial = self.merge([first, second, existing])
        ids = {p["why"]: p["person_id"] for p in initial["people"]}
        self.assertEqual(len(initial["people"]), 3)
        self.assertEqual(ids[second["why"]], ids[first["why"]] + "-2")
        self.assertEqual(ids[existing["why"]], "already-assigned")
        first["relevance"], second["relevance"] = 5, 1
        _, _, reranked = self.merge([first, second, existing])
        self.assertNotEqual([p["why"] for p in initial["people"]], [p["why"] for p in reranked["people"]])
        self.assertEqual({p["why"]: p["person_id"] for p in reranked["people"]}, ids)
        self.assertNotIn("person_id", first)
        self.assertNotIn("profile", first)

    def test_atomic_result_replaces_only_after_complete_write_before_return(self):
        previous = '{"previous": "still available until replace"}\n'
        self.root.joinpath("people.json").write_text(previous, encoding="utf-8")
        original_replace = self.tick["os"].replace
        events = []

        def replace(source, destination):
            self.assertNotEqual(Path(source), Path(destination))
            self.assertEqual(Path(source).parent, self.root)
            self.assertEqual(Path(destination), self.root / "people.json")
            self.assertEqual(Path(destination).read_text(encoding="utf-8"), previous)
            self.assertEqual(len(json.loads(Path(source).read_text(encoding="utf-8"))["people"]), 1)
            self.assertTrue(self.root.joinpath("people-final.md").exists())
            events.append("replace")
            original_replace(source, destination)

        with patch.object(self.tick["os"], "replace", side_effect=replace) as atomic:
            _, _, result = self.merge([person("Expert", "Lab", "https://example.invalid/expert")])
            events.append("returned")
        atomic.assert_called_once()
        self.assertEqual(events, ["replace", "returned"])
        self.assertEqual(len(result["people"]), 1)
        self.assertEqual(list(self.root.glob(".people-*.tmp")), [])

    def test_failed_replace_keeps_previous_dataset_and_removes_temporary_file(self):
        previous = '{"previous": "intact"}\n'
        self.root.joinpath("people.json").write_text(previous, encoding="utf-8")
        with patch.object(self.tick["os"], "replace", side_effect=OSError("offline write failure")):
            with self.assertRaisesRegex(OSError, "offline write failure"):
                self.tick["merge"]([person("Expert", "Lab", "https://example.invalid/expert")])
        self.assertEqual(self.root.joinpath("people.json").read_text(encoding="utf-8"), previous)
        self.assertEqual(list(self.root.glob(".people-*.tmp")), [])

    def test_explicit_profile_contact_restriction_is_retained_without_inventing_stage(self):
        record = person("Fictional Expert", "Fictional Lab", "https://example.invalid/expert")
        capture = completed(record, "Explicitly prohibits outreach for this task: https://example.invalid/restriction")
        capture["crm"] = {"Do not contact": True}
        self.jsonl("profiles-1.jsonl", [capture])
        _, _, result = self.merge([record])
        self.assertEqual(result["people"][0]["crm"], {"Do not contact": True})
        self.assertIn("https://example.invalid/restriction", result["people"][0]["profile"])
        self.assertNotIn("stage", result["people"][0])

    def test_task_context_survives_source_capture_without_stale_people(self):
        context = {"title": "Fictional recruiting task", "scenario": "recruiting", "time_zone": "Asia/Tokyo", "people": [{"name": "Stale record"}]}
        self.root.joinpath("people.json").write_text(json.dumps(context))
        _, _, result = self.merge([person("Fictional Expert", "Fictional Lab", "https://example.invalid/expert")])
        for key in ("title", "scenario", "time_zone"):
            self.assertEqual(result[key], context[key])
        self.assertEqual([record["name"] for record in result["people"]], ["Fictional Expert"])

    def test_finder_contacts_are_not_lost_when_profiles_add_or_miss_contacts(self):
        record = person("Fictional Expert", "Fictional Lab", "https://example.invalid/fictional")
        known = {"kind": "public_professional", "channel": "email", "value": "fictional.known@example.invalid", "source_url": "https://example.invalid/source"}
        new = dict(known, value="fictional.new@example.invalid")
        record["contacts"] = [known]
        _, _, missing = self.merge([record])
        self.assertEqual(missing["people"][0]["contacts"], [known])
        self.jsonl("profiles-1.jsonl", [completed(record, "Complete profile.", [known, new])])
        _, _, enriched = self.merge([record])
        self.assertEqual(enriched["people"][0]["contacts"], [known, new])

    def test_conflicting_provided_ids_stop_instead_of_silent_renumbering(self):
        first = person("Fictional One", "Lab A", "https://example.invalid/one")
        second = person("Fictional Two", "Lab B", "https://example.invalid/two")
        first["person_id"], second["person_id"] = "KEEP-ID", "keep-id"
        with self.assertRaisesRegex(ValueError, "Conflicting provided person_id"):
            self.merge([first, second])
        self.assertFalse(self.root.joinpath("people.json").exists())

    def test_profiler_transport_is_one_immediate_jsonl_record_with_complete_entry(self):
        prompt = self.tick["PROFILER"].format(k=7, r="/tmp/offline-people")
        self.assertIn("profiles-7.jsonl", prompt)
        self.assertNotIn("profiles-7.md", prompt)
        self.assertIn("per completed person", prompt)
        self.assertIn("immediately", prompt)
        self.assertIn("entry (the complete Markdown entry as one string)", prompt)
        self.assertIn("{kind, channel, value, source_url}", prompt)
        self.assertIn("Identity: <the record's links, space-separated>", prompt)
        self.assertIn("Fit: preferences met <n> of <m>; evidence <direct|indirect>; relevance <1-5>", prompt)
        self.assertIn("Their qualification is already settled", prompt)


if __name__ == "__main__":
    unittest.main()
