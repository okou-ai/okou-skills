"""Offline coverage of work-email routing with synthetic saved CLI responses."""
import contextlib
import io
import json
import runpy
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "people-search/scripts"))
import work_emails as work
import check_emails

DOMAIN = "company.example"


def person(i, **extra):
    return {"name": f"Person {i}", "domain": DOMAIN, **extra}


def done(results, job="one"):
    return {"status": "done", "jobId": job, "result": {"status": 200, "body": {"results": results}}}


class WaterfallTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.calls = []
        self.clock = 0
        self.available = {work.BATCH, work.FALLBACK}
        self.enrich_description = json.dumps({
            "inputSchema": {
                "properties": {
                    "linkedinUrl": {"type": "string"},
                    "fallbackFrom": {"enum": [work.BATCH, work.FALLBACK]},
                }
            }
        })
        fake_time = mock.Mock(monotonic=lambda: self.clock, sleep=lambda s: setattr(self, "clock", self.clock + s))
        for module, key, value in [(check_emails, "okou", self.cli), (work, "okou", self.cli), (work, "time", fake_time)]:
            patcher = mock.patch.object(module, key, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def cli(self, *args):
        if args[:2] == ("data", "describe"):
            if args[2] not in self.available: return None
            return self.enrich_description if args[2] == work.FALLBACK else "{}"
        tool, payload = args[2], json.loads(args[args.index("--input") + 1])
        self.assertEqual(tool == work.READER, "--refresh" in args)
        self.calls.append((tool, payload))
        data = self.answer(tool, payload)
        if data is None: return None
        file = self.folder / str(uuid4())
        file.write_text(json.dumps(data))
        return json.dumps({"file": str(file)})

    def test_reuse_dedup_linkedin_and_stop_per_person(self):
        li3 = "https://www.linkedin.com/in/person-3"
        li4 = "https://www.linkedin.com/in/person-4"

        def answer(tool, payload):
            if tool == work.BATCH:
                self.assertEqual(payload, {"people": [person(i) for i in range(1, 6)]})
                return done([{"index": 4, "status": "mismatch"}, {"index": 2, "status": "unknown"},
                             {"index": 1, "status": "catch_all"}, {"index": 3, "status": "miss"},
                             {"index": 0, "status": "valid", "email": "a@company.example"}])
            self.assertEqual(payload["fields"], ["work-email"])
            if payload["fallbackFrom"] == work.BATCH:
                if payload["name"] == "Person 2":
                    return done([{"index": 0, "status": "valid", "email": "b@company.example"}])
                if payload["name"] == "Person 3":
                    self.assertEqual(payload.get("linkedinUrl"), li3)
                return done([{"index": 0, "status": "catch_all"}])
            self.assertEqual(payload["fallbackFrom"], work.FALLBACK)
            self.assertIn("linkedinUrl", payload)
            if payload["name"] == "Person 3":
                self.assertEqual(payload.get("linkedinUrl"), li3)
                return done([{"index": 0, "status": "valid", "email": "c@company.example"}])
            if payload["name"] == "Person 4":
                self.assertEqual(payload.get("linkedinUrl"), li4)
                return done([{"index": 0, "status": "catch_all"}])
            self.fail(f"Unexpected stage-3 call for {payload}")

        self.answer = answer
        rows = [
            person(0, emails=["ok@company.example"]),
            person(1),
            person(2, emails=["all@company.example"]),
            person(3, linkedinUrl=li3),
            person(4, linkedinUrl=li4),
            person(5),
            {"name": "person  1", "domain": DOMAIN.upper()},
        ]
        out = work.resolve(rows, {"ok@company.example": "valid", "all@company.example": "accept_all"})
        self.assertEqual([p.get("source") for p in out], ["published", "batch", "fallback", "final", None, None])
        self.assertEqual(out[2]["batch"], "catch_all")
        self.assertEqual(out[3]["email"], "c@company.example")
        self.assertEqual(out[4]["final"], "catch_all")
        self.assertNotIn("email", out[4])
        self.assertNotIn("final", out[5])
        self.assertCountEqual(
            [p["name"] for t, p in self.calls if t == work.FALLBACK and p["fallbackFrom"] == work.BATCH],
            [f"Person {i}" for i in (2, 3, 4, 5)],
        )
        self.assertCountEqual(
            [p["name"] for t, p in self.calls if t == work.FALLBACK and p["fallbackFrom"] == work.FALLBACK],
            ["Person 3", "Person 4"],
        )
        self.assertNotIn("@", json.dumps(self.calls))

    def test_command_uses_the_verification_report_to_skip_48_and_batch_52(self):
        verdicts = ["valid"] * 48 + ["accept_all"] * 49 + ["unknown"] * 2 + ["invalid"]
        rows = [
            person(
                i,
                emails=[f"person{i}@company.example"],
                **({"linkedinUrl": f"https://www.linkedin.com/in/person-{i}"} if i == 99 else {}),
            )
            for i in range(100)
        ]
        checked = {p["emails"][0]: (DOMAIN, "no_mailbox" if v == "invalid" else v)
                   for p, v in zip(rows, verdicts)}
        selected_file, checks_file = self.folder / "selected.json", self.folder / "checks.json"
        selected_file.write_text(json.dumps(rows))
        checks_file.write_text(json.dumps(check_emails.report(checked, "synthetic", False)))

        def answer(tool, payload):
            if tool == work.BATCH:
                self.assertEqual(payload["people"], [person(i) for i in range(48, 100)])
                return done([{"index": i, "email": f"new{i}@company.example", "status": "valid"}
                             for i in range(51)] + [{"index": 51, "status": "catch_all"}])
            self.assertEqual(payload["name"], "Person 99")
            if payload["fallbackFrom"] == work.BATCH:
                return done([{"index": 0, "status": "unknown"}])
            return done([{"index": 0, "status": "valid", "email": "person99@company.example"}])

        self.answer = answer
        out = io.StringIO()
        with mock.patch.object(sys, "argv", [work.__file__, str(selected_file), str(checks_file)]), contextlib.redirect_stdout(out):
            runpy.run_path(work.__file__, run_name="__main__")
        people = json.loads(out.getvalue())
        self.assertEqual([p.get("source") for p in people], ["published"] * 48 + ["batch"] * 51 + [None])
        self.assertEqual(people[-1]["fallback"], "unknown")
        self.assertEqual(people[-1]["final"], "invalid")
        self.assertEqual([tool for tool, _ in self.calls], [work.BATCH, work.FALLBACK, work.FALLBACK])

    def test_shortlist_checks_public_contacts_and_runs_all_eligible_stages(self):
        li = "https://www.linkedin.com/in/second"
        direct, general, agent = ("first@company.example", "INFO@company.example", "pat@company.example")
        rows = [
            person(1, id="a", direct=[direct]),
            person(2, id="b", direct=[general], indirect=[agent], linkedinUrl=li),
            person(3, id="c"),
            {"id": "d", "name": "Fourth Person", "indirect": [agent]},
            {"id": "e"},
            {"id": "f", "skip": "budget"},
            {"id": "g", "skip": "excluded"},
        ]
        self.available.add(check_emails.TOOL)

        def answer(tool, payload):
            if tool == check_emails.TOOL:
                data = {"email": payload["email"], "status": "valid"}
                return {"status": "done", "result": {"status": 200, "body": {
                    "status": "COMPLETED", "output": {"data": data}}}}
            if tool == work.BATCH:
                self.assertEqual(payload, {"people": [person(2), person(3)]})
                return done([{"index": 0, "status": "valid", "email": agent}, {"index": 1, "status": "miss"}])
            if payload["name"] == "Person 3":
                self.assertEqual(payload["fallbackFrom"], work.BATCH)
                return done([{"index": 0, "status": "miss"}])
            self.assertEqual(payload["linkedinUrl"], li)
            if payload["fallbackFrom"] == work.BATCH:
                return done([{"index": 0, "status": "valid", "email": "contact@company.example"}])
            return done([{"index": 0, "status": "valid", "email": "second@company.example"}])

        self.answer = answer
        contacts = self.folder / "contacts.json"
        contacts.write_text(json.dumps(rows))
        out = io.StringIO()
        argv = [work.__file__, "--shortlist", "7", str(contacts)]
        with mock.patch.object(check_emails, "verdict", return_value="ok"), \
                mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(out):
            runpy.run_path(work.__file__, run_name="__main__")
        report = json.loads(out.getvalue())
        self.assertEqual([r["id"] for r in report], list("abcdefg"))
        self.assertEqual([r["outcome"] for r in report],
                         ["published", "final", "no_linkedin", "missing_domain", "missing_name", "budget", "excluded"])
        self.assertEqual(report[1]["email"], "second@company.example")
        self.assertEqual(report[1]["indirect"], {general.lower(): "valid", agent: "valid", "contact@company.example": "valid"})
        self.assertCountEqual([p["email"] for t, p in self.calls if t == check_emails.TOOL],
                              [direct, general.lower(), agent])
        self.assertNotIn("email", report[3])

    def test_verified_agency_settles_each_represented_person_without_paid_lookup(self):
        inbox = "booking@talent.example"
        rows = [
            person(1, id="one", agency=[inbox], linkedinUrl="https://linkedin.com/in/one"),
            person(2, id="two", agency=[inbox.upper()], direct=["two@company.example"]),
            {"id": "three", "agency": [inbox]},
        ]
        self.available.add(check_emails.TOOL)

        def verify(tool, payload):
            self.assertEqual((tool, payload), (check_emails.TOOL, {"email": inbox}))
            return {"status": "done", "result": {"status": 200, "body": {
                "status": "COMPLETED", "output": {"data": {"email": inbox, "status": "valid"}}}}}

        self.answer = verify
        with mock.patch.object(check_emails, "verdict", return_value="ok"):
            report = work.shortlist(rows, 3, {"two@company.example": "valid"})
        self.assertEqual(len(self.calls), 1)
        self.assertEqual([p["outcome"] for p in report], ["agency", "published", "agency"])
        self.assertEqual([p.get("email") for p in report], [None, "two@company.example", None])
        for item in report:
            self.assertEqual(item["agencyEmail"], inbox)
            self.assertEqual(item["indirect"], {inbox: "valid"})

    def test_only_designated_verified_agency_contacts_stop_the_waterfall(self):
        agent = "manager@talent.example"
        rows = [person(1, id="a", agency=[agent]), person(2, id="b", indirect=[agent])]
        statuses = {agent: "valid"}
        for i, status in enumerate(("unknown", "invalid", "accept_all", "unchecked"), 3):
            addr = f"agent{i}@talent.example"
            rows.append(person(i, id=str(i), agency=[addr]))
            statuses[addr] = status

        def answer(tool, payload):
            self.assertEqual(tool, work.BATCH)
            self.assertEqual(payload, {"people": [person(i) for i in range(2, 7)]})
            return done([{"index": i, "status": "valid", "email": f"result{i}@company.example"} for i in range(5)])

        self.answer = answer
        report = work.shortlist(rows, 6, statuses)
        self.assertEqual([p["outcome"] for p in report], ["agency"] + ["batch"] * 5)
        self.assertTrue(all("agencyEmail" not in item for item in report[1:]))
        self.assertEqual(len(self.calls), 1)

    def test_explicit_direct_request_preserves_agent_but_never_promotes_them(self):
        agent = "lee@company.example"
        rows = [person(1, id="a", agency=[agent])]
        self.answer = lambda t, _: done([{"index": 0, "status": "valid",
                                         "email": agent if t == work.BATCH else "alex@company.example"}])
        result, = work.shortlist(rows, 1, {agent: "valid"}, direct_only=True)
        self.assertEqual(result["outcome"], "fallback")
        self.assertEqual(result["agencyEmail"], agent)
        self.assertEqual(result["email"], "alex@company.example")
        self.assertEqual([t for t, _ in self.calls], [work.BATCH, work.FALLBACK])

    def test_shortlist_reuses_checks_and_keeps_unresolved_people(self):
        rows = [person(i, id=str(i), direct=[f"p{i}@company.example"],
                       linkedinUrl=f"https://linkedin.com/in/p{i}") for i in range(4)]
        checks = {row["direct"][0]: status for row, status in
                  zip(rows, ("accept_all", "unknown", "invalid", "unchecked"))}
        self.answer = lambda tool, p: done([{"index": i, "status": "miss"} for i in range(
            len(p["people"]) if tool == work.BATCH else 1)])
        with mock.patch.object(check_emails, "check", side_effect=AssertionError("double verification")):
            result = work.shortlist(rows, len(rows), checks)
        self.assertEqual([p["outcome"] for p in result], ["exhausted"] * 4)
        self.assertEqual([p for t, p in self.calls if t == work.BATCH], [{"people": [person(i) for i in range(4)]}])
        self.assertEqual(len(self.calls), 9)
        self.assertTrue(all("email" not in p for p in result))

    def test_shortlist_rejects_omissions_and_bad_input_before_any_spend(self):
        first = person(1, id="first", direct=["one@company.example"])
        with mock.patch.object(check_emails, "check", side_effect=AssertionError("premature verification")):
            for second in (None, {"id": "first"}, person(1, id="duplicate"), {"id": "bad", "notes": "private"},
                           person(2, id="bad", linkedinUrl="https://other.example/in/x"),
                           {"id": "bad", "direct": ["not an address"]}, {"id": "bad", "agency": "not an array"},
                           {"id": "bad", "agency": ["invalid"]}, {"id": "bad", "skip": "no email"}):
                rows = [first, second] if second else [first]
                with self.assertRaises(ValueError): work.shortlist(rows, 2, {})
        self.assertFalse(self.calls)

    def test_shared_addresses_never_settle_a_person(self):
        self.answer = lambda tool, p: done([{"index": 0, "status": "miss"}])
        addr = "info+events@company.example"
        row, = work.resolve([person(1, emails=[addr])], {addr: "valid"})
        self.assertNotIn("email", row)
        self.assertEqual(row["indirect"][addr], "valid")
        self.assertEqual(row["fallback"], "miss")
        shared = "named@company.example"
        rows = [{"id": uid, "direct": [shared]} for uid in ("one", "two")]
        for item in work.shortlist(rows, 2, {shared: "valid"}):
            self.assertNotIn("email", item)
            self.assertEqual(item["indirect"][shared], "valid")

    def test_stale_domain_and_repeated_provider_address_keep_searching(self):
        rows = [person(1, id="x", direct=["x@former.example"]), person(2, id="y")]

        def answer(tool, payload):
            if tool == work.BATCH:
                self.assertEqual(payload["people"], [person(1), person(2)])
                return done([{"index": i, "status": "valid", "email": "same@company.example"} for i in range(2)])
            return done([{"index": 0, "status": "valid", "email": f"p{payload['name'][-1]}@company.example"}])
        self.answer = answer
        results = work.shortlist(rows, 2, {"x@former.example": "valid"})
        self.assertEqual(results[0]["direct"]["x@former.example"], "mismatch")
        self.assertEqual([p["outcome"] for p in results], ["fallback", "fallback"])
        self.assertEqual([p["email"] for p in results], ["p1@company.example", "p2@company.example"])

    def test_reads_saved_job_and_splits_at_100(self):
        def answer(tool, payload):
            if tool == work.BATCH: return {"jobId": str(len(payload["people"])), "status": "submitted"}
            # Each job starts at index zero. Use different people across the two batches.
            return done([{"index": i, "email": f"a{payload['jobId']}-{i}@company.example", "status": "valid"}
                         for i in range(int(payload["jobId"]))], payload["jobId"])
        self.answer = answer
        out = work.resolve([person(i) for i in range(101)], {})
        self.assertEqual(len(out), 101)
        self.assertTrue(all(p["source"] == "batch" for p in out))
        self.assertEqual([t for t, _ in self.calls], [work.BATCH, work.READER] * 2)
        self.assertEqual([len(p["people"]) for t, p in self.calls if t == work.BATCH], [100, 1])

    def test_pending_failed_or_malformed_results_are_not_misses(self):
        pending = {"jobId": "one", "status": "submitted"}
        for answer, status in [
            (lambda *_: pending, "pending"),
            (lambda t, p: pending if t == work.BATCH else None, "read_failed"),
            (lambda *_: None, "error"),
            (lambda *_: done([{"index": 0, "status": "miss"}] * 2), "error"),
            (lambda *_: done([]), "error"),
        ]:
            self.calls.clear()
            self.answer = answer
            row, = work.resolve([person(1)], {})
            self.assertEqual(row["batch"], status)
            if status != "error": self.assertEqual(row["jobId"], "one")
            self.assertEqual([t for t, _ in self.calls if t != work.READER], [work.BATCH])

    def test_no_conflicting_mailbox_is_promoted(self):
        self.answer = lambda t, _: done([{"index": 0, "status": "valid",
                                         "email": "left@company.example" if t == work.BATCH else "a@old.example"}])
        row, = work.resolve([person(1, linkedinUrl="https://www.linkedin.com/in/person-1")], {"left@company.example": "invalid"})
        self.assertEqual((row["batch"], row["fallback"], row["final"]), ("invalid", "mismatch", "mismatch"))
        self.assertNotIn("email", row)

    def test_unavailable_tools_and_bad_inputs_never_start_a_purchase(self):
        for bad in [
            person(2, phone="private"),
            person(2, domain="unknown"),
            person(2, emails=["unchecked@company.example"]),
            person(2, linkedinUrl="https://www.linkedin.com/company/acme"),
            person(2, linkedinUrl="http://www.linkedin.com/in/person-2"),
            person(2, linkedinUrl="https://www.linkedin.com/in/person-2?trk=foo"),
            person(2, linkedinUrl="https://linkedin.com:8443/in/person-2"),
            person(2, linkedinUrl="https://user@www.linkedin.com/in/person-2"),
        ]:
            with self.assertRaises(ValueError): work.resolve([person(1), bad], {})
        with self.assertRaises(ValueError):
            work.resolve([
                person(1, linkedinUrl="https://www.linkedin.com/in/a"),
                person(1, linkedinUrl="https://www.linkedin.com/in/b"),
            ], {})
        self.available.clear()
        self.assertEqual(work.resolve([person(1)], {})[0]["batch"], "unavailable")
        self.assertEqual(self.calls, [])

    def test_final_followup_only_runs_for_people_with_completed_unresolved_stage2_and_linkedin(self):
        def answer(tool, payload):
            if tool == work.BATCH:
                return done([{"index": i, "status": "miss"} for i in range(10)])
            if tool == work.READER: return None
            i = int(payload["name"].split()[-1])
            if payload["fallbackFrom"] == work.FALLBACK:
                self.assertIn(i, range(5))
                self.assertIn("linkedinUrl", payload)
                return done([{"index": 0, "status": "miss"}])
            if i == 6: return None
            if i == 7: return {"jobId": "saved", "status": "submitted"}
            if i == 8: return done([{"index": 0, "status": "valid", "email": "ok@company.example"}])
            if i == 9: return done([{"index": 0, "status": "miss"}])
            return done([{"index": 0, "status": ["miss", "catch_all", "unknown", "invalid", "mismatch", "error"][i]}])

        self.answer = answer
        rows = [
            person(i, linkedinUrl=f"https://www.linkedin.com/in/person-{i}")
            for i in range(9)
        ] + [person(9)]
        out = work.resolve(rows, {})
        self.assertEqual([p.get("final") for p in out], ["miss"] * 5 + [None] * 5)
        self.assertEqual((out[7]["fallback"], out[7]["jobId"]), ("read_failed", "saved"))
        self.assertEqual(out[8]["source"], "fallback")
        self.assertNotIn("final", out[9])
        self.assertEqual(sum(t == work.FALLBACK and p["fallbackFrom"] == work.FALLBACK for t, p in self.calls), 5)

    def test_older_catalog_skips_final_followup_cleanly(self):
        self.answer = lambda *_: done([{"index": 0, "status": "miss"}])
        for description in (
            '{"inputSchema":{"properties":{"linkedinUrl":{"type":"string"},"fallbackFrom":{"const":"work_email_batch"}}}}',
            'bad response',
        ):
            self.calls.clear()
            self.enrich_description = description
            row, = work.resolve([person(1, linkedinUrl="https://www.linkedin.com/in/person-1")], {})
            self.assertEqual(row["final"], "unavailable")
            self.assertEqual([tool for tool, _ in self.calls], [work.BATCH, work.FALLBACK])
            self.assertNotIn("linkedinUrl", self.calls[1][1])

    def test_pending_jobs_stop_at_the_current_stage_without_paid_retries(self):
        pending = {"jobId": "saved", "status": "submitted"}
        for stage in ("fallback", "final"):
            def answer(tool, payload):
                if tool == work.READER: return pending
                if tool == work.FALLBACK and payload["fallbackFrom"] == (work.BATCH if stage == "fallback" else work.FALLBACK):
                    return pending
                return done([{"index": 0, "status": "miss"}])
            self.calls.clear()
            self.answer = answer
            row, = work.resolve([person(1, linkedinUrl="https://www.linkedin.com/in/person-1")], {})
            self.assertEqual((row[stage], row["jobId"]), ("pending", "saved"))
            self.assertEqual(
                sum(t == work.FALLBACK for t, _ in self.calls),
                1 if stage == "fallback" else 2,
            )

    def test_no_final_followup_after_a_verified_or_unavailable_stage2(self):
        def answer(tool, _):
            if tool == work.BATCH: return done([{"index": 0, "status": "miss"}])
            return done([{"index": 0, "status": "valid", "email": "ok@company.example"}])

        self.answer = answer
        for expected in ("valid", "unavailable"):
            self.calls.clear()
            row, = work.resolve([person(1)], {})
            self.assertEqual(row["fallback"], expected)
            self.assertNotIn("final", row)
            self.assertEqual(sum(t == work.BATCH for t, _ in self.calls), 1)
            self.available.discard(work.FALLBACK)

    def test_slow_initial_batch_reaches_both_followups_without_resubmitting(self):
        pending = {"jobId": "initial", "status": "submitted"}

        def answer(tool, payload):
            if tool == work.READER:
                self.assertEqual(payload, {"jobId": "initial"})
                if self.clock < 375: return pending
                return done([{"index": 0, "status": "miss"}], "initial")
            if tool == work.FALLBACK and payload["fallbackFrom"] == work.BATCH:
                return done([{"index": 0, "status": "miss"}])
            if tool == work.FALLBACK and payload["fallbackFrom"] == work.FALLBACK:
                return done([{"index": 0, "status": "valid", "email": "final@company.example"}])
            return pending

        self.answer = answer
        row, = work.resolve([person(1, linkedinUrl="https://www.linkedin.com/in/person-1")], {})
        self.assertEqual(row.get("source"), "final")
        self.assertEqual([t for t, _ in self.calls if t != work.READER], [work.BATCH, work.FALLBACK, work.FALLBACK])
