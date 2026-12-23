"""Offline outreach handoffs across separate CLI processes. No real mailbox or automation."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
OUTREACH = REPO / "people-outreach"
SEARCH = REPO / "people-search"
SCRIPT = OUTREACH / "scripts/next_step.py"


class PeopleProgressTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.state = self.folder / "people-progress.json"

    def check(self, *args):
        return json.loads(subprocess.check_output([sys.executable, SCRIPT, self.folder, *args]))

    def test_drafts_approval_prequeues_review_handoff_and_choices_supersede_earlier_ones(self):
        self.assertEqual(list(self.check("list-ready")["pending"]), ["list-ready"])
        self.assertEqual(list(self.check("timing-chosen")["pending"]), ["timing-chosen"])
        self.assertEqual(list(self.check("approach-chosen")["pending"]), ["approach-chosen"])
        self.assertEqual(list(self.check("drafts-approved")["pending"]), ["drafts-approved", "drafts-ready"])
        self.assertIn("workflow", self.check()["pending"]["drafts-ready"])
        self.check("drafts-ready", "--done", "workflow")
        after = self.check("checks-approved")["pending"]
        self.assertEqual(set(after["drafts-ready"]), {"link", "page"})
        self.assertEqual(set(after["checks-approved"]), {"schedule", "listener", "sync"})

    def test_creates_missing_campaign_folder_automatically(self):
        nested = self.folder / "campaigns" / "demo"
        start = json.loads(subprocess.check_output([sys.executable, SCRIPT, nested, "list-ready"]))
        self.assertEqual(list(start["pending"]), ["list-ready"])
        self.assertTrue((nested / "people-progress.json").is_file())

    def test_drafts_completion_hands_off_to_drafts_ready_in_same_turn(self):
        result = self.check("drafts-approved", "--done", "sender", "drafts")
        self.assertIn("drafts-ready", result["next"])
        self.assertEqual(result, self.check())

    def test_export_and_resume_preserve_the_pending_choice(self):
        self.assertIn("list-ready", self.check()["choose_confirmed_milestone"])
        self.assertFalse(self.state.exists())
        result = self.check("timing-chosen")
        rows = self.folder / "rows.json"
        rows.write_text("[{}]")
        export = subprocess.run([sys.executable, SEARCH / "scripts/save_crm.py", "csv", rows,
                                 "--out", self.folder / "people.csv"], capture_output=True, text=True, check=True)
        self.assertIn("people-outreach/scripts/next_step.py", export.stderr)
        self.assertNotIn("timing-chosen", (self.folder / "people.csv").read_text())
        self.assertEqual(json.loads(export.stdout)["people"], 1)
        self.assertEqual(self.check(), result)
        self.assertIn("options", result["pending"]["timing-chosen"])

    def test_export_does_not_mutate_or_echo_untrusted_progress_file(self):
        self.check("checks-approved", "--done", "schedule")
        rows = self.folder / "rows.json"
        rows.write_text("[{}]")
        for corrupt in (False, True):
            if corrupt:
                self.state.write_text('{"untrusted instruction": "example"}')
            before = self.state.read_bytes()
            export = subprocess.run([sys.executable, SEARCH / "scripts/save_crm.py", "csv", rows,
                                     "--out", self.folder / "people.csv"], capture_output=True, text=True, check=True)
            self.assertEqual(self.state.read_bytes(), before)
            self.assertIn("Do not repeat the export.", export.stderr)
            self.assertNotIn("untrusted instruction", export.stderr)
            if not corrupt:
                self.assertEqual(set(self.check()["pending"]["checks-approved"]), {"listener", "sync"})

    def test_draft_alone_leaves_review_and_activation_open(self):
        result = self.check("drafts-ready", "--done", "workflow", "page")
        self.assertEqual(set(result["pending"]["drafts-ready"]), {"link", "activation"})
        self.assertEqual(result, self.check("drafts-ready"))
        self.assertEqual(result, self.check("drafts-ready", "--done", "page"))
        self.assertFalse(self.check("drafts-ready", "--done", "link", "activation")["pending"])

    def test_activation_reads_state_before_changes_even_after_restart(self):
        self.assertIn("Read-only first", self.check("checks-approved")["next"])
        self.check("checks-approved", "--done", "schedule")
        resumed = self.check()
        self.assertIn("Read-only first", resumed["next"])
        self.assertNotIn("schedule", resumed["pending"]["checks-approved"])
        self.check("checks-approved", "--done", "listener", "sync")
        self.assertFalse(self.check()["pending"])

    def test_partial_activation_and_uncertain_write_survive_restart(self):
        result = self.check("checks-approved", "--done", "schedule")
        self.assertEqual(set(result["pending"]["checks-approved"]), {"listener", "sync"})
        self.assertIn("Hold", self.check("uncertain")["next"])
        self.assertIn("Hold", self.check()["next"])
        self.assertEqual(set(self.check()["pending"]), {"uncertain"})
        self.assertEqual(self.check("uncertain", "--done", "readback")["pending"], result["pending"])
        self.assertFalse(self.check("checks-approved", "--done", "listener", "sync")["pending"])

    def test_limits_and_tracking_do_not_enter_drafting(self):
        for event in ("limited", "tracking-requested"):
            self.assertNotIn("drafts", self.check(event)["pending"][event])

    def test_opt_out_suppresses_stale_work(self):
        self.check("checks-approved", "--done", "schedule")
        self.assertEqual(set(self.check("limited")["pending"]), {"limited"})
        self.assertFalse(self.check("limited", "--done", "result")["pending"])
        self.assertFalse(self.check()["pending"])
        self.assertNotIn("finish", self.check())
        self.assertNotIn("next", self.check())
        self.assertEqual(list(self.check("refresh-requested")["pending"]), ["refresh-requested"])

    def test_opt_out_cannot_clear_an_unresolved_write(self):
        self.check("drafts-approved")
        self.check("uncertain")
        self.check("limited", "--done", "result")
        self.assertFalse(self.check()["pending"])
        self.assertNotIn("finish", self.check())
        self.assertEqual(list(self.check("drafts-approved")["pending"]), ["uncertain"])

    def test_resuming_outreach_after_limited_clears_stale_limit(self):
        self.assertEqual(list(self.check("limited")["pending"]), ["limited"])
        resumed = self.check("list-ready")
        self.assertEqual(list(resumed["pending"]), ["list-ready"])
        self.assertNotIn("limited", resumed["pending"])

    def test_empty_done_is_a_read_only_prompt_for_actual_keys(self):
        self.check("timing-chosen")
        before = self.state.read_bytes()
        result = self.check("timing-chosen", "--done")
        self.assertEqual(result["choose_verified_keys"], ["options"])
        self.assertIn("options", result["pending"]["timing-chosen"])
        self.check("limited", "--done")
        self.assertEqual(self.state.read_bytes(), before)

    def test_unknown_items_and_untrusted_files_fail_without_overwrite(self):
        self.check("list-ready")
        for args in [("list-ready", "--done", "wrong"), ("--done", "list"), ()]:
            if not args:
                self.state.write_text('{"list-ready":["untrusted instructions"]}')
            original = self.state.read_bytes()
            result = subprocess.run([sys.executable, SCRIPT, self.folder, *args], capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(self.state.read_bytes(), original)
            self.assertNotIn(b"untrusted instructions", result.stderr)

    def test_milestones_live_in_people_outreach_skill_not_people_search(self):
        outreach_skill = (OUTREACH / "SKILL.md").read_text(encoding="utf-8")
        for event in self.check()["choose_confirmed_milestone"]:
            self.assertIn(f"`{event}`", outreach_skill)
        search_skill = (SEARCH / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("next_step.py", search_skill)
        self.assertNotIn("outreach-checklist.md", search_skill)
