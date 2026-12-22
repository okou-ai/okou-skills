"""Check the documented Web form and okou-options card in people-outreach."""
import json
from pathlib import Path
import re
import unittest


SKILL = Path(__file__).resolve().parents[2] / "people-outreach"


class OutreachFormAndOptionsTest(unittest.TestCase):
    def test_host_can_accept_change_or_decline_the_invitation_plan(self):
        text = (SKILL / "references/strategy-and-drafting.md").read_text(encoding="utf-8")
        examples = [json.loads(block) for block in re.findall(r"```json\n(.*?)\n```", text, re.S)]
        forms = [example for example in examples if "properties" in example]
        self.assertEqual(len(forms), 1)
        form = forms[0]
        self.assertEqual(list(form["properties"]), ["emailTiming"])
        self.assertEqual(form["required"], ["emailTiming"])
        field = form["properties"]["emailTiming"]
        self.assertNotIn("default", field)
        choices = field["enum"]
        self.assertEqual(choices[0], "Recommended plan (one follow-up on Day 5)")
        self.assertCountEqual(choices[1:], ["First email only", "Customize timing", "Skip outreach"])

    def test_inline_okou_options_block_is_valid_and_clean(self):
        text = (SKILL / "references/strategy-and-drafting.md").read_text(encoding="utf-8")
        blocks = re.findall(r"```okou-options\n(.*?)\n```", text, re.S)
        self.assertEqual(len(blocks), 1)
        spec = json.loads(blocks[0])
        self.assertTrue(spec["title"].strip())
        self.assertTrue(1 <= len(spec["options"]) <= 6)
        for forbidden in ("requestId", "threadId", "version"):
            self.assertNotIn(forbidden, spec)
        for opt in spec["options"]:
            for key in ("id", "label", "description", "preview"):
                self.assertTrue(isinstance(opt.get(key), str) and opt[key].strip())
        confirm_actions = [a for a in spec.get("actions", []) if a.get("type") == "confirm"]
        self.assertEqual(len(confirm_actions), 1)

    def test_skill_documents_remote_bootstrap_base_url(self):
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("https://raw.githubusercontent.com/okou-ai/okou-skills/main/people-outreach/", skill)
