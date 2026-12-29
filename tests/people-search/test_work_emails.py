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

    def test_individual_lookup_only_advances_completed_unresolved_rows(self):
        self.available.add(work.LOOKUP)
        profile = "https://www.linkedin.com/in/person-2"

        def answer(tool, payload):
            if tool == work.BATCH:
                return done([{"index": 0, "status": "valid", "email": "p0@company.example"}] +
                            [{"index": i, "status": "miss"} for i in range(1, 8)])
            i = int(payload["name"].split()[1])
            if tool == work.LOOKUP:
                self.assertEqual(payload, person(i, **({"linkedinUrl": profile} if i == 2 else {})))
                if i == 1: return done([{"index": 0, "status": "valid", "email": "p1@company.example"}])
                if i == 2: return done([{"index": 0, "status": "miss"}])
                if i == 3: return done([{"index": 0, "status": "blocked"}])
                if i == 4: return None
                if i == 5: return done([{"index": 0, "status": "valid", "email": "p5@old.example"}])
                if i == 6: return done([{"index": 0, "status": "valid", "email": "bad@company.example"}])
                if i == 7: return done([{"index": 0, "status": "error"}])
                self.fail("Unnecessary lookup")
            self.assertEqual(tool, work.FALLBACK)
            self.assertEqual(payload["fields"], ["work-email"])
            if i == 2 and payload["fallbackFrom"] == work.BATCH:
                return done([{"index": 0, "status": "miss"}])
            self.assertEqual(payload["fallbackFrom"], work.FALLBACK if i == 2 else work.BATCH)
            return done([{"index": 0, "status": "valid", "email": f"p{i}@company.example"}])

        self.answer = answer
        rows = [person(i) for i in range(8)] + [person(2, linkedinUrl=profile)]
        out = work.resolve(rows, {"bad@company.example": "invalid"})
        self.assertEqual([p.get("source") for p in out], ["batch", "lookup", "final", None, None, "fallback", "fallback", None])
        self.assertEqual([p.get("lookup") for p in out], [None, "valid", "miss", "blocked", "error", "mismatch", "invalid", "error"])
        self.assertCountEqual([p["name"] for t, p in self.calls if t == work.LOOKUP], [f"Person {i}" for i in range(1, 8)])
        self.assertCountEqual([p["name"] for t, p in self.calls if t == work.FALLBACK], ["Person 2", "Person 2", "Person 5", "Person 6"])

    def test_profile_lookup_replaces_one_domain_lookup_and_holds_matches_for_review(self):
        self.available.add(work.LOOKUP)
        profile = "https://www.linkedin.com/in/person-1"

        def answer(tool, payload):
            if tool == work.BATCH:
                return done([{"index": i, "status": "mismatch"} for i in range(2)])
            self.assertEqual(tool, work.LOOKUP)
            if "linkedinUrl" in payload:
                self.assertEqual(payload, {"linkedinUrl": profile})
                return done([{"index": 0, "status": "valid", "email": "p1@group.example"}])
            self.assertEqual(payload, person(2))
            return done([{"index": 0, "status": "valid", "email": "p2@company.example"}])

        self.answer = answer
        candidate, known = work.resolve([person(1, linkedinUrl=profile), person(2)], {})
        self.assertEqual(candidate["lookup"], "needs_review")
        self.assertEqual(candidate["reviewEmail"], "p1@group.example")
        self.assertNotIn("email", candidate)
        self.assertNotIn("source", candidate)
        self.assertEqual(known["email"], "p2@company.example")
        self.assertEqual([t for t, _ in self.calls], [work.BATCH, work.LOOKUP, work.LOOKUP])

    def test_profile_miss_or_rejected_address_keeps_domain_checks_on_later_stages(self):
        self.available.add(work.LOOKUP)
        profile = "https://www.linkedin.com/in/person-1"
        for lookup in ({"status": "miss"}, {"status": "valid", "email": "old@group.example"}):
            def answer(tool, payload):
                if tool == work.BATCH: return done([{"index": 0, "status": "mismatch"}])
                if tool == work.LOOKUP: return done([{"index": 0, **lookup}])
                self.assertEqual((payload["domain"], payload["linkedinUrl"]), (DOMAIN, profile))
                return done([{"index": 0, "status": "valid", "email": "p1@company.example"}])
            self.answer = answer
            row, = work.resolve([person(1, linkedinUrl=profile)], {"old@group.example": "invalid"})
            self.assertEqual(row["source"], "fallback")
            self.assertNotIn("reviewEmail", row)

    def test_pending_or_lost_lookup_never_buys_the_next_stage(self):
        self.available.add(work.LOOKUP)
        for failure in ("pending", "read_failed"):
            def answer(tool, payload):
                if tool == work.BATCH: return done([{"index": 0, "status": "unknown"}])
                if tool == work.READER and failure == "read_failed": return None
                return {"status": "submitted", "jobId": "saved"}
            self.calls.clear()
            self.answer = answer
            row = work.resolve([person(1)], {})[0]
            self.assertEqual((row["lookup"], row["jobId"]), (failure, "saved"))
            self.assertEqual([t for t, _ in self.calls if t != work.READER], [work.BATCH, work.LOOKUP])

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

    def test_reads_saved_job_and_splits_at_100(self):
        def answer(tool, payload):
            if tool == work.BATCH: return {"jobId": str(len(payload["people"])), "status": "submitted"}
            return done([{"index": i, "email": f"a{i}@company.example", "status": "valid"}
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
