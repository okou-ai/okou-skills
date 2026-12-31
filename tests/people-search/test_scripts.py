"""people-search scripts: offline regression tests; no data calls or subagents are started.
run: python3 -m unittest discover -s tests/people-search"""
import contextlib
import io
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


class ScriptsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.compact = runpy.run_path(str(ROOT / "scripts/compact.py"))

    def test_profile_list_keeps_all_records_and_item_access(self):
        records = [{"fullName": f"Expert {i}", "profileUrl": f"https://example.invalid/{i}",
                    "headline": "Researcher"} for i in range(1, 11)]
        response = {"data": {"profiles": records}}
        self.assertEqual(self.compact["records"](response), records)
        self.assertEqual(self.compact["records"]({"results": [], **response}), records)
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

    def view(self, output, item=None):
        """compact.py's view of a completed platform-tool answer, which carries the source's own fields under output."""
        answer = {"runId": "run", "status": "COMPLETED", "output": output,
                  "billing": {"reportedCost": {"currency": "USD", "value": 1880, "unit": "MICRO_DOLLAR"}}}
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory, "response.json")
            source.write_text(json.dumps(answer))
            return self.compact["view"](str(source), "", None, item)[0]

    def test_videos_name_their_channel_and_the_next_page(self):
        video = {"type": "video", "url": "https://video.example.invalid/v1", "title": "Container basics",
                 "channel": {"id": "UC1", "title": "Example Studio", "handle": "examplestudio"},
                 "viewCountText": "12,345 views", "publishedTimeText": "2 years ago",
                 "publishedTime": "2024-12-10T08:00:00.000Z", "lengthText": "10:05"}
        listing = self.view({"success": True, "videos": [video], "channels": [], "continuationToken": "NEXT"})
        self.assertIn("[1] Container basics — https://video.example.invalid/v1 | Example Studio @examplestudio"
                      " | 2 years ago | 12,345 views | 10:05", listing)
        self.assertNotIn("2024-12-10", listing)  # the date derived from "2 years ago" is not shown as an exact date
        self.assertIn("next page token: NEXT", listing)

    def test_channel_results_show_handle_and_audience(self):
        channel = {"type": "channel", "id": "UC1", "channelName": "Example Studio", "handle": "examplestudio",
                   "description": "Weekly tutorials on containers.", "subscriberCountText": "9.38K"}
        listing = self.view({"success": True, "videos": [], "channels": [channel]})
        self.assertIn("[1] Example Studio @examplestudio —  | 9.38K followers\n    Weekly tutorials on containers.", listing)

    def test_company_lookup_returns_the_company_instead_of_its_competitors(self):
        company = {"name": "Northwind", "url": "https://example.invalid/company/northwind",
                   "competitors": [{"name": f"Rival {i}", "url": f"https://example.invalid/{i}"} for i in range(3)]}
        output = {"platform": "owler", "action": "company", "results": company}
        for payload in (output, {"data": output}):
            listing = self.view(payload)
            self.assertIn("1 results", listing)
            for result in (listing, self.view(payload, 1)):
                self.assertIn("Northwind — https://example.invalid/company/northwind", result)
                self.assertNotIn("Rival", result)

    def test_job_keeps_the_posting_over_its_source_list(self):
        job = {"job_title": "Backend Engineer", "company": "Northwind", "location": "Austin",
               "date_posted": "2026-09-02T00:00:00Z", "source_url": "https://example.invalid/job",
               "sources": [{"url": f"https://example.invalid/mirror/{i}"} for i in range(8)]}
        output = {"data": [job], "metadata": {"next_cursor": "NEXT"}}
        listing = self.view(output)
        self.assertIn("1 results", listing)
        self.assertIn("next page token: NEXT", listing)
        for result in (listing, self.view(output, 1)):
            for value in ("Backend Engineer", "Northwind", "Austin", "2026-09-02", job["source_url"]):
                self.assertIn(value, result)

    def test_job_board_employers_and_application_links(self):
        jobs = [{"title": "Engineer", "company_name": "Northwind", "url": "https://example.invalid/job",
                 "apply_url": "https://example.invalid/apply"},
                {"title": "Analyst", "employer": "Contoso", "apply_url": "https://example.invalid/analyst"}]
        for i, employer in enumerate(("Northwind", "Contoso"), 1):
            for item in (None, i):
                result = self.view({"results": jobs}, item)
                self.assertIn(employer, result)
                self.assertIn(jobs[i - 1].get("url") or jobs[i - 1]["apply_url"], result)

    def test_publication_keeps_its_own_handle_author_and_subscribers(self):
        publication = {"name": "Solar Weekly", "handle": "solar", "url": "https://example.invalid/solar",
                       "author_name": "Dana Lee", "author_username": "dana", "subscriber_count": 135000,
                       "top_posts": [{"title": f"Article {i}", "text": "News", "url": str(i)} for i in range(8)]}
        for item in (None, 1):
            result = self.view({"results": [publication]}, item)
            for value in ("Solar Weekly @solar", publication["url"], "Dana Lee @dana", "135000 subscribers"):
                self.assertIn(value, result)
        publication["subscriber_count"] = None
        self.assertNotIn("subscribers", self.view({"results": [publication]}))
        publication["subscriber_count"] = 0
        self.assertIn("0 subscribers", self.view({"results": [publication]}))

    def test_article_keeps_byline_publication_and_short_excerpt(self):
        post = {"title": "Energy storage", "url": "https://example.invalid/post", "author_name": "Dana Lee",
                "author_username": "dana", "author_url": "https://example.invalid/dana", "subscriber_count": 2400,
                "publication_name": "Solar Weekly", "posted_at": "2026-12-01",
                "publication_url": "https://example.invalid/solar", "excerpt": "Winter trial results"}
        for item in (None, 1):
            result = self.view({"results": [post]}, item)
            for value in (post["title"], post["url"], "Dana Lee @dana", post["author_url"], post["publication_name"],
                          post["publication_url"], "2400 subscribers", post["posted_at"], post["excerpt"]):
                self.assertIn(value, result)
            self.assertNotIn("Energy storage @dana", result)

    def social_view(self, platform, operation, output, *, state="COMPLETED", more=False, item=None):
        job = {"platform": platform, "operation": operation, "jobId": "page-2",
               "status": "done" if state else "submitted",
               "collection": {"sourceJobId": "page-1", "continuationAvailable": more},
               "result": {"status": 200, "body": {"status": state, "output": output}} if state else None}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "social.json")
            path.write_text(json.dumps(job))
            return self.compact["view"](str(path), "social_data_get", None, item)[0]

    def test_threads_keeps_author_and_only_offers_the_current_job_for_pagination(self):
        link = "https://www.threads.com/@demo_rae/post/abc"
        output = {"posts": [{"author_name": "Demo Rae", "author_username": "demo_rae",
                             "posted_at": "2026-12-20T11:00:00Z", "url": link, "text": "Our latest review"}],
                  "next_page_token": "provider-cursor"}
        for more in (True, False):
            listing = self.social_view("threads", "search", output, more=more)
            self.assertIn(f"Demo Rae @demo_rae — {link}", listing)
            self.assertIn("2026-12-20", listing)
            self.assertNotIn("provider-cursor", listing)
            self.assertNotIn("page-1", listing)
            self.assertEqual("social_data_quote_continuation with jobId page-2" in listing, more)

    def test_linkedin_comment_keeps_author_profile_separate_from_post(self):
        post, profile = "https://www.linkedin.com/posts/example", "https://www.linkedin.com/in/demo-kai"
        output = {"comments": [{"author": "Demo Kai", "author_url": profile, "post_url": post,
                                "text": "We need an interpreter.", "posted_at": "2026-12-21"}]}
        for item in (None, 1):
            result = self.social_view("linkedin", "comments", output, item=item)
            for value in ("Demo Kai", profile, post, "We need an interpreter.", "2026-12-21"):
                self.assertIn(value, result)

    def test_social_empty_pending_and_failed_are_distinct(self):
        empty = self.social_view("threads", "search", {"posts": []})
        self.assertIn("0 results", empty)
        self.assertNotIn("not finished", empty)
        pending = self.social_view("threads", "search", None, state=None)
        self.assertIn("social_data_get", pending)
        self.assertNotIn("0 results", pending)
        failed = self.social_view("linkedin", "comments", None, state="FAILED", more=True)
        self.assertIn("FAILED", failed)
        self.assertNotIn("0 results", failed)
        self.assertNotIn("continuation", failed)

    def test_threads_inspect_keeps_original_post_over_replies(self):
        post = {"author_name": "Demo Rae", "author_username": "demo_rae", "text": "Our release",
                "replies": [{"author": "Another account", "text": "Nice!"}]}
        for output in (post, {"data": post}):
            result = self.social_view("threads", "inspect", output)
            self.assertIn("Demo Rae @demo_rae", result)
            self.assertIn("Our release", result)
            self.assertNotIn("Another account", result)

    def test_single_account_reads_list_the_account(self):
        bio = "Platform engineer writing tutorials about build systems and containers."
        related = {"edges": [{"node": {"username": f"other{i}"}} for i in range(50)]}
        answers = {
            "x": ({"success": True, "core": {"name": "Sam Lee", "screen_name": "samlee"},
                   "legacy": {"name": "Sam Lee", "screen_name": "samlee", "description": bio, "followers_count": 4143,
                              "entities": {"url": {"urls": [{"url": "https://t.example.invalid/x"}]}}}},
                  "[1] Sam Lee @samlee —  | 4143 followers"),
            "instagram": ({"success": True, "data": {"user": {
                "full_name": "Sam Lee", "username": "samlee", "biography": bio, "external_url": "https://sam.example.invalid",
                "edge_followed_by": {"count": 26700}, "business_email": "studio@example.invalid", "edge_related_profiles": related}}},
                "[1] Sam Lee @samlee — https://sam.example.invalid | 26700 followers | studio@example.invalid"),
            "tiktok": ({"success": True, "user": {"uniqueId": "samlee", "nickname": "Sam Lee", "signature": bio},
                        "stats": {"followerCount": 2600000}, "itemList": [{"id": "1", "desc": "clip"}]},
                       "[1] Sam Lee @samlee —  | 2600000 followers"),
            "youtube": ({"success": True, "name": "Sam Lee", "handle": "@samlee", "description": bio,
                         "subscriberCount": 2690000, "subscriberCountText": "2.69M subscribers", "website": "https://sam.example.invalid",
                         "avatar": {"image": {"sources": [{"url": "https://img.example.invalid/a.jpg", "width": 68}]}}},
                        "[1] Sam Lee @samlee — https://sam.example.invalid | 2.69M subscribers"),
        }
        for platform, (output, line) in answers.items():
            with self.subTest(platform):
                listing = self.view(output)
                self.assertIn(" 1 results", listing)  # not 0 results, nor one entry per related profile or image size
                self.assertIn(line, listing)
                self.assertIn(bio, self.view(output, 1))

    def test_a_job_read_is_refreshed_and_a_pending_call_names_its_reader(self):
        calls, out = [], io.StringIO()
        with tempfile.TemporaryDirectory() as directory:
            pending = Path(directory, "pending.json")
            pending.write_text(json.dumps({"jobId": "job-1", "requestId": "request", "readWith": "social_lookup_get"}))

            def fake_run(args, **kwargs):
                calls.append(args)
                return mock.Mock(stdout=json.dumps({"status": 202, "file": str(pending)}), stderr="")
            with mock.patch("subprocess.run", fake_run), contextlib.redirect_stdout(out):
                self.compact["main"](["call", "youtube_search", '{"query": "containers"}'])
                self.compact["main"](["call", "social_lookup_get", '{"jobId": "job-1"}'])
        self.assertNotIn("--refresh", calls[0])  # repeating a search reuses its saved answer and is not charged again
        self.assertEqual(calls[1][-1], "--refresh")  # a job read must not return the saved pending answer
        self.assertIn("job job-1 is not finished; read it with social_lookup_get", out.getvalue())

    def test_coordinator_requires_contact_effort_for_every_selected_person(self):
        instructions = (ROOT / "SKILL.md").read_text()
        self.assertRegex(instructions, r"must make every effort .*\(#contacts\).*every selected person")
        self.assertIn("#review-missing-contacts", instructions)
        self.assertIn("work_emails.py", instructions)
        self.assertNotIn("okou subagent", instructions)
        self.assertNotIn("tick.py", instructions)
        self.assertNotIn("When work email is requested", instructions)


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


def envelope(job, status):
    """The Router's job envelope, shaped like a live `email_verify` answer; a status of None means the check is still running."""
    if status is None:
        return {"jobId": job, "requestId": "request", "capability": "email.verify", "status": "submitted", "result": None}
    verdict = {"email": job, "status": status, "score": 90, "verification": {"status": status}}
    body = {"runId": "run", "status": "COMPLETED", "output": {"data": verdict, "meta": {"params": {"email": job}}},
            "providerResponse": {"httpStatus": 200}}
    return {"jobId": job, "requestId": "request", "capability": "email.verify", "status": "done",
            "result": {"status": 200, "body": body}, "creditsCharged": 16}


class MailboxCheckTest(unittest.TestCase):
    # address -> verdict after that many reads; the fake job ID is the address
    ANSWERS = {"team@live.example": ("valid", 0), "left@live.example": ("invalid", 0),
               "any@live.example": ("accept_all", 0), "slow@live.example": ("unknown", 0)}
    TEXT = "Contact: team@live.example, Left@live.example, any@live.example, slow@live.example, old@gone.example"

    def setUp(self):
        self.clock = 0
        fake_time = mock.Mock(monotonic=lambda: self.clock, sleep=lambda s: setattr(self, "clock", self.clock + s))
        for name, value in (("ask", fake_ask), ("okou", self.fake_okou), ("time", fake_time)):
            patcher = mock.patch.object(check_emails, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder, self.available, self.asked, self.reads = folder.name, True, [], []

    def fake_okou(self, *args):
        """`okou data describe` succeeds for an enabled tool; `okou data call` saves the response body to a file."""
        if args[:2] == ("data", "describe"):
            if args[2:] == ("email_recheck",): return None  # older catalog
            self.assertEqual(args[2:], ("email_verify",))
            return json.dumps({"name": "email_verify"}) if self.available else None
        self.assertEqual(args[:2], ("data", "call"))
        payload = json.loads(args[args.index("--input") + 1])
        if args[2] == "email_verify":
            self.assertNotIn("--refresh", args)  # a rerun reuses the saved answer and is not charged again
            job = payload["email"]
            self.asked.append(job)
        else:
            self.assertEqual((args[2], args[-1]), ("company_contact_get", "--refresh"))
            job = payload["jobId"]
            self.reads.append(job)
        if not self.available or job not in self.ANSWERS:  # Data Router rejects a malformed address
            return None
        status, reads = self.ANSWERS[job]
        file = os.path.join(self.folder, f"{job}-{self.reads.count(job)}.json")  # calls for one job never overlap
        with open(file, "w", encoding="utf-8") as f:
            json.dump(envelope(job, status if self.reads.count(job) >= reads else None), f)
        return json.dumps({"status": 202, "file": file, "outline": []})

    def run_check(self, text=TEXT):
        checked = check_emails.check([text])
        return check_emails.mailboxes(checked), check_emails.scrub(text, checked)

    def test_only_completed_inconclusive_checks_get_one_second_opinion(self):
        attempts = []
        statuses = ["valid", "invalid", "accept_all", "unknown", "webmail", "disposable",
                    "accept_all", "unknown", "unknown", "accept_all", None, "unknown", "unknown"]
        checked = {f"p{i}@live.example": ("live.example", "ok") for i in range(len(statuses))}
        checked["P2@live.example"] = ("live.example", "ok")

        def call(tool, payload, *flags):
            if tool == "company_contact_get":
                self.assertEqual(flags, ("--refresh",))
                job = payload["jobId"]
                if job == "check-3":
                    return result(job, {"email_status": "invalid"})
                if job == "check-12":
                    return result("wrong", {"email_status": "valid"})
                return None
            self.assertFalse(flags)
            address = payload["email"]
            i = int(address[1:address.index("@")])
            if tool == "email_verify":
                return envelope(address, statuses[i])
            self.assertEqual(tool, "email_recheck")
            self.assertEqual(payload, {"email": address, "previousStatus": statuses[i]})
            attempts.append(i)
            if i == 2: return result("check-2", {"input": {"email": address}, "email_status": "valid"})
            if i in (3, 12): return {"jobId": f"check-{i}", "status": "submitted"}
            if i == 6: return result("check-6", {"email_status": "risky"})
            if i == 7: return result("check-7", {"email_status": "valid", "input": {"email": "other@live.example"}})
            if i == 8: return result("check-8", {"email_status": "invalid"}, 502)
            if i == 9: return None
            if i == 11: return result("check-11", {"email_status": "valid"})
            self.fail("Unexpected secondary check")

        def result(job, output, http_status=200):
            answer = envelope(job, "valid")
            answer["result"]["body"].update(output=output, providerResponse={"httpStatus": http_status})
            return answer

        with mock.patch.object(check_emails, "call", call), mock.patch.object(check_emails, "okou", return_value="{}"):
            summary = check_emails.mailboxes(checked)
        self.assertCountEqual(attempts, [2, 3, 6, 7, 8, 9, 11, 12])
        self.assertIn("8 rechecked", summary)
        self.assertEqual(list(check_emails.report(checked, summary, False)["statuses"].values()).count("valid"), 4)
        self.assertEqual([v for _, v in checked.values()], [
            "valid", "no_mailbox", "valid", "no_mailbox", "webmail", "disposable",
            "accept_all", "unknown", "unknown", "accept_all", "unchecked", "valid", "unknown", "valid",
        ])

    def test_conclusive_addresses_skip_secondary_tool_discovery(self):
        with mock.patch.object(check_emails, "okou", wraps=self.fake_okou) as cli:
            self.run_check("team@live.example, left@live.example")
        self.assertNotIn(mock.call("data", "describe", "email_recheck"), cli.call_args_list)

    def test_removes_a_mailbox_reported_invalid(self):
        summary, fixed = self.run_check()
        self.assertNotIn("Left@live.example", fixed)
        self.assertIn("Contact: team@live.example, (email removed: the mailbox at live.example cannot receive mail), "
                      "any@live.example, slow@live.example, (email removed: gone.example does not exist)", fixed)
        self.assertEqual(sorted(self.asked), sorted(self.ANSWERS))  # an address on a dead domain is not checked
        self.assertEqual(summary, "email_verify: 4 checked, 1 without a verdict and kept")
        self.assertEqual((self.reads, self.clock), ([], 0))

    def test_reads_a_slow_check_until_it_ends(self):
        self.ANSWERS = {"late@live.example": ("invalid", 2), "stuck@live.example": ("valid", 99)}
        summary, fixed = self.run_check("late@live.example, stuck@live.example")
        self.assertEqual(fixed, "(email removed: the mailbox at live.example cannot receive mail), stuck@live.example")
        self.assertEqual(summary, "email_verify: 2 checked, 1 without a verdict and kept")
        self.assertEqual(self.reads.count("late@live.example"), 2)
        self.assertLessEqual(self.clock, check_emails.WAIT + 10)  # a check that never ends is kept once the wait is over

    def test_reports_each_failing_address_with_its_reason(self):
        checked = check_emails.check([self.TEXT + ", info@nullmx.example, maybe@timeout.example"])
        mailbox = check_emails.mailboxes(checked)
        self.assertEqual(check_emails.report(checked, mailbox, True), {
            "addresses": 7, "ok": 1,
            "statuses": {"team@live.example": "valid", "Left@live.example": "invalid", "any@live.example": "accept_all",
                         "slow@live.example": "unknown", "old@gone.example": "no_domain", "info@nullmx.example": "no_mail",
                         "maybe@timeout.example": "unchecked"},
            "invalid": {"Left@live.example": "the mailbox at live.example cannot receive mail",
                        "info@nullmx.example": "nullmx.example does not accept mail",
                        "old@gone.example": "gone.example does not exist"},
            "unchecked": ["maybe@timeout.example"],
            "mailbox_check": "email_verify: 4 checked, 1 without a verdict and kept", "fixed": True})

    def test_counts_verified_mailboxes_instead_of_receiving_domains(self):
        statuses = ["valid"] * 48 + ["accept_all"] * 49 + ["unknown"] * 2 + ["invalid"]
        self.ANSWERS = {f"user{i}@live.example": (v, 0) for i, v in enumerate(statuses)}
        checked = check_emails.check([" ".join(self.ANSWERS)])
        report = check_emails.report(checked, check_emails.mailboxes(checked), False)
        self.assertEqual((report["addresses"], report["ok"], len(report["invalid"])), (100, 48, 1))
        self.assertCountEqual(report["statuses"].values(), statuses)

    def test_no_verification_is_not_a_success(self):
        self.available = False
        checked = check_emails.check(["team@live.example"])
        report = check_emails.report(checked, check_emails.mailboxes(checked), False)
        self.assertEqual((report["ok"], report["unchecked"]), (0, ["team@live.example"]))

    def test_ignores_verdicts_for_another_address_or_a_failed_job(self):
        answer = envelope("other@live.example", "valid")
        self.assertIsNone(check_emails.status_in(answer, "team@live.example"))
        answer["result"]["body"]["status"] = "FAILED"
        self.assertIsNone(check_emails.status_in(answer))

    def test_a_failed_call_keeps_only_its_own_address(self):
        # the tool rejects a malformed address that sorts first; the next address is still checked
        summary, fixed = self.run_check("Contact: .dot@live.example, Left@live.example")
        self.assertEqual(fixed, "Contact: .dot@live.example, (email removed: the mailbox at live.example cannot receive mail)")
        self.assertEqual(summary, "email_verify: 2 checked, 1 without a verdict and kept")

    def test_skips_when_the_tool_is_unavailable(self):
        self.available = False
        summary, fixed = self.run_check()
        self.assertEqual(summary, "skipped: email_verify is unavailable")
        self.assertEqual(self.asked, [])  # nothing is called when the tool is not enabled for this run
        self.assertIn("Left@live.example", fixed)

    def test_reads_the_status_inside_the_tool_answer(self):
        self.assertEqual(check_emails.status_in(envelope("a@live.example", "accept_all")), "accept_all")
        self.assertIsNone(check_emails.status_in(envelope("a@live.example", None)))
        failed = envelope("a@live.example", "invalid")  # the mail server failed to answer: an error instead of a verdict
        failed["result"]["body"].update(output={"errors": [{"id": "remote_smtp_failed", "code": 222}]},
                                        providerResponse={"httpStatus": 502})
        self.assertIsNone(check_emails.status_in(failed))

if __name__ == "__main__":
    unittest.main()
