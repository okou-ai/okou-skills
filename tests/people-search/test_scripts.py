"""people-search scripts: offline regression tests; no data calls or subagents are started.
run: python3 -m unittest discover -s tests/people-search"""
import json
import os
from pathlib import Path
import runpy
import struct
import sys
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[2] / "people-search"
sys.path.insert(0, str(ROOT / "scripts"))  # tick.py imports check_emails from its own folder
import check_emails  # noqa: E402

# Offline DNS: domain -> {record type: answers}; a domain missing here does not exist.
ZONE = {"live.example": {15: [b"\x00\x0a\x04mail\xc0\x0c"]}, "nullmx.example": {15: [b"\x00\x00\x00"]},
        "address.example": {1: [b"\x7f\x00\x00\x01"]}, "bare.example": {}}


def fake_ask(domain, qtype):
    if domain == "timeout.example":
        return None
    if domain not in ZONE:
        return True, False, []
    return False, False, ZONE[domain].get(qtype, [])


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

    @mock.patch.object(check_emails, "ask", fake_ask)
    def test_final_list_drops_an_email_whose_domain_is_gone(self):
        record = person("Wei Tan", "Old Studio", "https://example.invalid/wei")
        entry = profile(record, "Planner.").replace("Fit:", "- **Contact:** hello@gone.example, team@live.example\nFit:")
        summary, body = self.merge([record], entry)
        self.assertNotIn("hello@gone.example", summary + body)
        self.assertIn("(email removed: gone.example does not exist), team@live.example", body)
        self.assertIn("(email removed: gone.example does not exist)", summary)


class EmailCheckTest(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(check_emails, "ask", fake_ask)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_verdicts(self):
        self.assertEqual(check_emails.verdict("live.example"), "ok")
        self.assertEqual(check_emails.verdict("address.example"), "ok")  # no MX, mail goes to the A record
        self.assertEqual(check_emails.verdict("gone.example"), "no_domain")
        self.assertEqual(check_emails.verdict("nullmx.example"), "no_mail")
        self.assertEqual(check_emails.verdict("bare.example"), "no_mail")
        self.assertEqual(check_emails.verdict("timeout.example"), "unchecked")

    def test_fix_removes_only_unusable_addresses(self):
        text = ("Contact: hello@gone.example (from [directory](https://directory.example/x)); "
                "[mail](mailto:Sales@Gone.example?subject=Hi), <info@nullmx.example>, team@live.example, "
                "maybe@timeout.example, 邮箱a@gone.example。 kim@live.example이 "
                "https://cdn.example/photo@2x.png")
        checked = check_emails.check([text])
        fixed = check_emails.scrub(text, checked)
        for gone in ("hello@gone.example", "Sales@Gone.example", "info@nullmx.example", "a@gone.example"):
            self.assertNotIn(gone, fixed)
        self.assertIn("(email removed: gone.example does not exist) (from [directory](https://directory.example/x))", fixed)
        self.assertIn("(email removed: nullmx.example does not accept mail)", fixed)
        self.assertIn("邮箱(email removed: gone.example does not exist)。", fixed)
        for kept in ("team@live.example", "maybe@timeout.example", "kim@live.example이", "photo@2x.png"):
            self.assertIn(kept, fixed)
        self.assertEqual(check_emails.scrub(fixed, check_emails.check([fixed])), fixed)

    def test_reads_mx_answers_from_a_dns_reply(self):
        name = b"\x04live\x07example\x00"
        mx = b"\x00\x0a\x04mail\xc0\x0c"
        reply = (struct.pack(">HHHHHH", 1, 0x8180, 1, 2, 0, 0) + name + struct.pack(">HH", 15, 1)
                 + b"\xc0\x0c" + struct.pack(">HHIH", 5, 1, 60, 2) + b"\xc0\x0c"
                 + name + struct.pack(">HHIH", 15, 1, 60, len(mx)) + mx)
        self.assertEqual(check_emails.records(reply, 15), [mx])


def tool_answer(status):
    """What `okou mcp call zerobounce-mcp validate --json` prints: the raw MCP result."""
    text = json.dumps({"address": "someone@live.example", "status": status, "sub_status": ""}, indent=2)
    return json.dumps({"content": [{"type": "text", "text": text}], "structuredContent": {"result": text}})


class MailboxCheckTest(unittest.TestCase):
    ANSWERS = {"team@live.example": "valid", "left@live.example": "invalid", "any@live.example": "catch-all",
               "slow@live.example": "unknown"}
    TEXT = "Contact: team@live.example, Left@live.example, any@live.example, slow@live.example, old@gone.example"

    def setUp(self):
        for name, value in (("ask", fake_ask), ("okou", self.fake_okou), ("PACE", 0)):
            patcher = mock.patch.object(check_emails, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.connected, self.asked = True, []
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.cache = os.path.join(folder.name, ".zerobounce.json")

    def fake_okou(self, *args):
        if args[:2] == ("mcp", "list"):
            found = [{"slug": "zerobounce-mcp", "runtimeAvailable": True, "connectionStatus": "connected"}]
            return json.dumps({"connectors": found if self.connected else []})
        address = json.loads(args[args.index("--input") + 1])["email"]
        self.asked.append(address)
        return tool_answer(self.ANSWERS[address])

    def run_check(self):
        checked = check_emails.check([self.TEXT])
        return check_emails.mailboxes(checked, self.cache), check_emails.scrub(self.TEXT, checked)

    def test_removes_a_mailbox_zerobounce_reports_invalid(self):
        summary, fixed = self.run_check()
        self.assertNotIn("Left@live.example", fixed)
        self.assertIn("Contact: team@live.example, (email removed: the mailbox at live.example cannot receive mail), "
                      "any@live.example, slow@live.example, (email removed: gone.example does not exist)", fixed)
        self.assertEqual(sorted(self.asked), sorted(self.ANSWERS))  # the dead domain costs no credit
        self.assertEqual(summary, "ZeroBounce: 3 checked, 0 reused from an earlier run, 1 unknown or failed and kept")

    def test_a_rerun_asks_only_for_unknown_addresses(self):
        self.run_check()
        self.asked.clear()
        summary, fixed = self.run_check()
        self.assertEqual(self.asked, ["slow@live.example"])
        self.assertIn("(email removed: the mailbox at live.example cannot receive mail)", fixed)
        self.assertEqual(summary, "ZeroBounce: 0 checked, 3 reused from an earlier run, 1 unknown or failed and kept")
        with open(self.cache, encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"team@live.example": "valid", "left@live.example": "invalid",
                                            "any@live.example": "catch-all"})

    def test_skips_without_zerobounce(self):
        self.connected = False
        summary, fixed = self.run_check()
        self.assertEqual(summary, "skipped: ZeroBounce is not connected")
        self.assertEqual(self.asked, [])
        self.assertIn("Left@live.example", fixed)
        self.assertFalse(os.path.exists(self.cache))

    def test_reads_the_status_from_different_answer_shapes(self):
        nested = json.dumps({"email_batch": [{"address": "a@live.example", "status": "do_not_mail"}]})
        self.assertEqual(check_emails.status_in({"result": nested}), "do_not_mail")
        self.assertEqual(check_emails.status_in(["Status: catch-all\nSub-status: alias_address"]), "catch-all")
        self.assertIsNone(check_emails.status_in(["sub_status: mailbox_not_found"]))
        self.assertIsNone(check_emails.status_in({"status": "error", "message": "insufficient credits"}))


if __name__ == "__main__":
    unittest.main()
