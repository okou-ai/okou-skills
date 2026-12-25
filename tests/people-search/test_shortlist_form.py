"""Check the documented Web decisions in people-search."""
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

    def test_recurring_search_has_its_own_decision(self):
        choices = self.decision("references/continuous-search.md", "searchCadence")
        self.assertIn("Just this search", choices)
        self.assertIn("Custom frequency and time", choices)

    def test_pre_search_alignment_confirms_criteria_in_chat_without_outreach_checklist(self):
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("align on the Target Persona in plain chat", skill)
        self.assertIn("help the user decide rather than deciding for them", skill)
        self.assertIn("Align on direction first", skill)
        self.assertIn("verify or enrich specific people", skill)
        self.assertIn("wait for confirmation", skill)
        self.assertNotIn("next_step.py", skill)
        self.assertNotIn("outreach-checklist.md", skill)
        self.assertIn("https://raw.githubusercontent.com/okou-ai/okou-skills/main/people-outreach/SKILL.md", skill)
        self.assertIn("expanding an earlier lookup", skill)
