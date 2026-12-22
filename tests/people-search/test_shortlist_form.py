"""Check the documented Web decisions. See outreach-flow.md for turn-by-turn checks."""
import json
from pathlib import Path
import re
import unittest


SKILL = Path(__file__).resolve().parents[2] / "people-search"


class ShortlistFormTest(unittest.TestCase):
    def decision(self, guide, key):
        text = (SKILL / guide).read_text(encoding="utf-8")
        examples = [json.loads(block) for block in re.findall(r"```json\n(.*?)\n```", text, re.S)]
        forms = [example for example in examples if "properties" in example]
        self.assertEqual(len(forms), 1)
        form = forms[0]
        self.assertEqual(list(form["properties"]), [key])
        self.assertEqual(form["required"], [key])
        field = form["properties"][key]
        self.assertNotIn("default", field)
        return field["enum"]

    def test_host_can_accept_change_or_decline_the_invitation_plan(self):
        choices = self.decision("scenarios/outreach-drafting.md", "emailTiming")
        self.assertEqual(choices[0], "Recommended plan (one follow-up on Day 5)")
        self.assertCountEqual(choices[1:], ["First email only", "Customize timing", "Skip outreach"])

    def test_recurring_search_has_its_own_decision(self):
        choices = self.decision("references/continuous-search.md", "searchCadence")
        self.assertIn("Just this search", choices)
        self.assertIn("Custom frequency and time", choices)
