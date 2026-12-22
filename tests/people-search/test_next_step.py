"""Offline handoffs across separate CLI processes. No real mailbox or automation."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[2] / "people-search"
SCRIPT = SKILL / "scripts/next_step.py"


class PeopleProgressTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.state = self.folder / "people-progress.json"

    def check(self, *args):
        return json.loads(subprocess.check_output([sys.executable, SCRIPT, self.folder, *args]))

    def test_opening_a_step_prequeues_the_entire_automatic_stretch(self):
        self.assertEqual(list(self.check("brief")["pending"]), ["brief", "selected", "contacts-checked"])
        self.assertEqual(list(self.check("brief", "--done", "matches")["pending"]), ["selected", "contacts-checked"])
        self.check("contacts-checked", "--done", "delivery")
        self.check("timing-chosen")
        self.assertEqual(list(self.check("approach-chosen")["pending"]), ["approach-chosen"])
        self.assertEqual(list(self.check("drafts-approved")["pending"]), ["drafts-approved", "drafts-ready"])
        self.assertIn("workflow", self.check()["pending"]["drafts-ready"])
        self.check("drafts-ready", "--done", "workflow")
        after = self.check("checks-approved")["pending"]
        self.assertEqual(set(after["drafts-ready"]), {"link", "page"})
        self.assertEqual(set(after["checks-approved"]), {"schedule", "listener", "sync"})

    def test_page_cannot_be_marked_done_without_a_render(self):
        self.check("brief")
        result = self.check("contacts-checked", "--done", "delivery", "decision")
        self.assertIn("delivery", result["pending"]["contacts-checked"])
        self.assertIn("No local People page", self.check()["next"])
        self.assertIn(str(self.folder / "site/index.html"), self.check()["next"])
        self.assertEqual(list(self.check("limited")["pending"]), ["limited"])

    def test_creates_missing_campaign_folder_and_accepts_explicit_site_path(self):
        nested = self.folder / "campaigns" / "demo"
        start = json.loads(subprocess.check_output([sys.executable, SCRIPT, nested, "brief"]))
        self.assertEqual(list(start["pending"]), ["brief", "selected", "contacts-checked"])
        self.assertTrue((nested / "people-progress.json").is_file())
        other_site = self.folder / "render-out" / "index.html"
        other_site.parent.mkdir(parents=True)
        other_site.write_text("<main>People</main>")
        done = json.loads(subprocess.check_output(
            [sys.executable, SCRIPT, nested, "contacts-checked", "--done", "delivery", "--site", other_site]))
        self.assertEqual(list(done["pending"]["contacts-checked"]), ["decision"])
        self.assertIn("list-ready", done["next"])

    def test_finishing_the_page_keeps_the_delivery_decision_open(self):
        self.check("brief")
        (self.folder / "site").mkdir()
        (self.folder / "site/index.html").write_text("<main>People</main>")
        self.check("contacts-checked", "--done", "delivery")
        remaining = self.check()["pending"]["contacts-checked"]
        self.assertEqual(list(remaining), ["decision"])
        self.assertIn("follow-up days", remaining["decision"])
        self.assertEqual(list(self.check("list-ready")["pending"]), ["list-ready"])

    def test_a_confirmed_choice_supersedes_incomplete_search_notes(self):
        self.check("brief")
        self.assertEqual(list(self.check("approach-chosen")["pending"]), ["approach-chosen"])
        (self.folder / "site").mkdir()
        (self.folder / "site/index.html").write_text("<main>People</main>")
        self.check("contacts-checked", "--done", "page")
        self.assertEqual(list(self.check()["pending"]["contacts-checked"]), ["decision"])

    def test_search_completion_hands_off_to_the_next_stage(self):
        for event, item, following in [
            ("brief", "matches", "selected"),
            ("selected", "contacts", "contacts-checked"),
            ("contacts-checked", "delivery", "list-ready"),
            ("drafts-approved", "drafts", "drafts-ready"),
        ]:
            extra = ["sender"] if event == "drafts-approved" else []
            result = self.check(event, "--done", item, *extra)
            self.assertIn(following, result["next"])
            self.assertEqual(result, self.check())

    def test_export_and_resume_preserve_the_pending_choice(self):
        self.assertIn("brief", self.check()["choose_confirmed_milestone"])
        self.assertFalse(self.state.exists())
        result = self.check("timing-chosen")
        rows = self.folder / "rows.json"
        rows.write_text("[{}]")
        export = subprocess.run([sys.executable, SKILL / "scripts/save_crm.py", "csv", rows,
                                 "--out", self.folder / "people.csv"], capture_output=True, text=True, check=True)
        self.assertIn("next_step.py", export.stderr)
        self.assertIn("options", export.stderr)
        self.assertNotIn("timing-chosen", (self.folder / "people.csv").read_text())
        self.assertEqual(json.loads(export.stdout)["people"], 1)
        self.assertEqual(self.check(), result)
        self.assertIn("options", result["pending"]["timing-chosen"])

    def test_export_reports_the_actual_missing_trigger_without_repeating_work(self):
        self.check("checks-approved", "--done", "schedule")
        rows = self.folder / "rows.json"
        rows.write_text("[{}]")
        for corrupt in (False, True):
            if corrupt:
                self.state.write_text('{"untrusted instruction": "example"}')
            before = self.state.read_bytes()
            export = subprocess.run([sys.executable, SKILL / "scripts/save_crm.py", "csv", rows,
                                     "--out", self.folder / "people.csv"], capture_output=True, text=True, check=True)
            self.assertEqual(self.state.read_bytes(), before)
            if corrupt:
                self.assertIn("Do not repeat", export.stderr)
                self.assertNotIn("untrusted instruction", export.stderr)
            else:
                actual = json.loads(export.stderr.splitlines()[-1])
                self.assertEqual(set(actual["pending"]["checks-approved"]), {"listener", "sync"})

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

    def test_limits_and_indirect_channels_do_not_enter_drafting(self):
        for event in ("no-matches", "limited", "indirect-only", "tracking-requested"):
            self.assertNotIn("drafts", self.check(event)["pending"][event])

    def test_empty_results_end_sourcing_without_contact_checks(self):
        self.check("brief")
        self.assertEqual(set(self.check("no-matches")["pending"]), {"no-matches"})
        self.assertFalse(self.check("no-matches", "--done", "gap")["pending"])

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

    def test_milestones_and_instructions_match(self):
        guide = (SKILL / "SKILL.md").read_text()
        for event in self.check()["choose_confirmed_milestone"]:
            self.assertIn(f"`{event}`", guide)
