#!/usr/bin/env python3
"""html_apply.py: deterministic valid/invalid-input tests; no browser or network required.
run: python3 -m unittest discover -s tests/slides-motion"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / 'slides-motion' / 'scripts' / 'html_apply.py'
HTML = '''<!doctype html><html><head><title>Fixture</title></head><body>
<div class="deck"><!-- BEGIN SLIDES --><div class="slide"><div class="stage"><div class="fit"><h1>Original title</h1><p>Original value: 70.0%</p></div></div></div><!-- END SLIDES --></div>
<script data-deck-navigation>window.oldNavigation = true;</script></body></html>'''


class BuilderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.source = self.base / 'input'
        self.source.mkdir()
        (self.source / 'index.html').write_text(HTML)
        (self.source / 'asset.txt').write_text('unchanged asset')
        self.output = self.base / 'output'

    def tearDown(self):
        self.temp.cleanup()

    def run_builder(self, *args, replace=True):
        command = [sys.executable, str(SCRIPT), '--input', str(self.source), '--output', str(self.output)]
        if replace:
            command += ['--replace-nav-attr', 'data-deck-navigation']
        return subprocess.run(command + list(args), capture_output=True, text=True)

    def test_valid_build_preserves_source_and_assets(self):
        run = self.run_builder()
        self.assertEqual(run.returncode, 0, run.stderr)
        result = (self.output / 'index.html').read_text()
        self.assertEqual((self.source / 'index.html').read_text(), HTML)
        extract = lambda text: text.split('<!-- BEGIN SLIDES -->')[1].split('<!-- END SLIDES -->')[0]
        self.assertEqual(extract(result), extract(HTML))
        self.assertNotIn('window.oldNavigation = true', result)
        self.assertEqual((self.output / 'asset.txt').read_text(), 'unchanged asset')
        self.assertEqual(json.loads(run.stdout)['visibleUIAdded'], False)

    def test_script_html_strings_are_not_document_insertion_points(self):
        snippet = '<script>window.originalSnippet="<html><head></head><body>Inner</body></html>";</script>'
        (self.source / 'index.html').write_text(HTML.replace('</head>', snippet + '</head>'))
        run = self.run_builder()
        self.assertEqual(run.returncode, 0, run.stderr)
        result = (self.output / 'index.html').read_text()
        self.assertIn(snippet, result)
        self.assertGreaterEqual(result.index('<style data-hsm-style>'), result.index(snippet) + len(snippet))
        self.assertGreater(result.index('<script data-hsm-runtime>'), result.index('<!-- END SLIDES -->'))

    def test_requires_explicit_existing_navigation_replacement(self):
        run = self.run_builder(replace=False)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn('Existing keyboard owner', run.stderr)

    def test_rejects_in_place_output(self):
        self.output = self.source
        run = self.run_builder()
        self.assertNotEqual(run.returncode, 0)
        self.assertIn('separate and non-nested', run.stderr)

    def test_rejects_existing_output(self):
        self.output.mkdir()
        (self.output / 'keep.txt').write_text('must survive')
        self.assertNotEqual(self.run_builder().returncode, 0)
        self.assertEqual((self.output / 'keep.txt').read_text(), 'must survive')

    def test_rejects_unknown_motion(self):
        plan = self.base / 'bad-plan.json'
        plan.write_text(json.dumps({'slides': [{'slide': 1, 'beats': [{'show': ['h1'], 'motion': 'bounce'}]}]}))
        run = self.run_builder('--plan', str(plan))
        self.assertNotEqual(run.returncode, 0)
        self.assertIn('motion must be fade, rise or grow', run.stderr)

    def test_beats_become_steps_and_accents(self):
        plan = self.base / 'plan.json'
        plan.write_text(json.dumps({'format': 'html', 'slides': [{'slide': 1, 'beats': [
            {'show': ['h1'], 'motion': 'rise'},
            {'show': [{'selector': 'p', 'count': 1}], 'motion': 'fade', 'highlight': 'p', 'pulse': 'h1'}]}]}))
        run = self.run_builder('--plan', str(plan))
        self.assertEqual(run.returncode, 0, run.stderr)
        html = (self.output / 'index.html').read_text()
        config = json.loads(html.split('<script type="application/json" data-hsm-config>')[1].split('</script>')[0])
        self.assertEqual([(g['selector'], g['step'], g['effect']) for g in config['groups']], [('h1', 1, 'rise'), ('p', 2, 'fade')])
        self.assertEqual([(a['kind'], a['step']) for a in config['accents']], [('highlight', 2), ('pulse', 2)])

    def test_narration_only_beats_take_no_click_and_targets_can_override_motion(self):
        plan = self.base / 'plan.json'
        plan.write_text(json.dumps({'slides': [{'slide': 1, 'beats': [
            {'say': 'Introduce the slide first.'},
            {'show': ['h1', {'selector': 'p', 'motion': 'fade'}], 'motion': 'grow'}]}]}))
        run = self.run_builder('--plan', str(plan))
        self.assertEqual(run.returncode, 0, run.stderr)
        html = (self.output / 'index.html').read_text()
        config = json.loads(html.split('<script type="application/json" data-hsm-config>')[1].split('</script>')[0])
        self.assertEqual([(g['selector'], g['step'], g['effect']) for g in config['groups']], [('h1', 1, 'grow'), ('p', 1, 'fade')])

    def test_plan_without_beats_adds_no_element_motion(self):
        run = self.run_builder()
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout)['reveals'], 0)

    def test_rejects_missing_navigation_marker(self):
        run = self.run_builder('--replace-nav-attr', 'data-missing')
        self.assertNotEqual(run.returncode, 0)
        self.assertIn('found 0', run.stderr)

    def test_rejects_symlink_assets(self):
        (self.source / 'escape.txt').symlink_to(self.base / 'private.txt')
        run = self.run_builder()
        self.assertNotEqual(run.returncode, 0)
        self.assertIn('symlinks', run.stderr)

    def test_rejects_duplicate_runtime(self):
        (self.source / 'index.html').write_text(HTML.replace('<body>', '<body><script data-hsm-runtime></script>'))
        run = self.run_builder()
        self.assertNotEqual(run.returncode, 0)
        self.assertIn('Existing motion runtime', run.stderr)


if __name__ == '__main__':
    unittest.main()
