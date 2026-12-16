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
        fake_time = mock.Mock(monotonic=lambda: self.clock, sleep=lambda s: setattr(self, "clock", self.clock + s))
        for module, key, value in [(check_emails, "okou", self.cli), (work, "okou", self.cli), (work, "time", fake_time)]:
            patcher = mock.patch.object(module, key, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def cli(self, *args):
        if args[:2] == ("data", "describe"):
            return "{}" if args[2] in self.available else None
        tool, payload = args[2], json.loads(args[args.index("--input") + 1])
        self.assertEqual(tool == work.READER, "--refresh" in args)
        self.calls.append((tool, payload))
        data = self.answer(tool, payload)
        if data is None: return None
        file = self.folder / str(uuid4())
        file.write_text(json.dumps(data))
        return json.dumps({"file": str(file)})

    def test_reuse_dedup_and_stop_per_person(self):
        def answer(tool, payload):
            if tool == work.BATCH:
                self.assertEqual(payload, {"people": [person(i) for i in range(1, 6)]})
                return done([{"index": 4, "status": "mismatch"}, {"index": 2, "status": "unknown"},
                             {"index": 1, "status": "catch_all"}, {"index": 3, "status": "miss"},
                             {"index": 0, "status": "valid", "email": "a@company.example"}])
            self.assertEqual(payload["fields"], ["work-email"])
            self.assertEqual(payload["fallbackFrom"], work.BATCH)
            if payload["name"] == "Person 2":
                return done([{"index": 0, "status": "valid", "email": "b@company.example"}])
            return done([{"index": 0, "status": "catch_all"}])
        self.answer = answer
        rows = [person(0, emails=["ok@company.example"]), person(1), person(2, emails=["all@company.example"]),
                person(3), person(4), person(5), {"name": "person  1", "domain": DOMAIN.upper()}]
        out = work.resolve(rows, {"ok@company.example": "valid", "all@company.example": "accept_all"})
        self.assertEqual([p.get("source") for p in out], ["published", "batch", "fallback", None, None, None])
        self.assertEqual(out[2]["batch"], "catch_all")
        self.assertCountEqual([p["name"] for t, p in self.calls if t == work.FALLBACK],
                              [f"Person {i}" for i in (2, 3, 4, 5)])
        self.assertNotIn("@", json.dumps(self.calls))

    def test_command_uses_the_verification_report_to_skip_48_and_batch_52(self):
        verdicts = ["valid"] * 48 + ["accept_all"] * 49 + ["unknown"] * 2 + ["invalid"]
        rows = [person(i, emails=[f"person{i}@company.example"]) for i in range(100)]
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
            return done([{"index": 0, "status": "unknown"}])
        self.answer = answer
        out = io.StringIO()
        with mock.patch.object(sys, "argv", [work.__file__, str(selected_file), str(checks_file)]), contextlib.redirect_stdout(out):
            runpy.run_path(work.__file__, run_name="__main__")
        people = json.loads(out.getvalue())
        self.assertEqual([p.get("source") for p in people], ["published"] * 48 + ["batch"] * 51 + [None])
        self.assertEqual(people[-1]["fallback"], "unknown")
        self.assertEqual([tool for tool, _ in self.calls], [work.BATCH, work.FALLBACK])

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
        row, = work.resolve([person(1)], {"left@company.example": "invalid"})
        self.assertEqual((row["batch"], row["fallback"]), ("invalid", "mismatch"))
        self.assertNotIn("email", row)

    def test_unavailable_tools_and_bad_inputs_never_start_a_purchase(self):
        for bad in [person(2, phone="private"), person(2, domain="unknown"), person(2, emails=["unchecked@company.example"])]:
            with self.assertRaises(ValueError): work.resolve([person(1), bad], {})
        self.available.clear()
        self.assertEqual(work.resolve([person(1)], {})[0]["batch"], "unavailable")
        self.assertEqual(self.calls, [])
