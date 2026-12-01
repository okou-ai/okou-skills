"""Regressions for evidence and contact-to-source associations; offline only."""
import copy
import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import people_export as core
import sheets_writer as sheets


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.network = mock.patch('urllib.request.urlopen', side_effect=AssertionError('Offline tests only'))
        self.network.start()
        self.addCleanup(self.network.stop)
        self.temp = tempfile.TemporaryDirectory(prefix='people-provenance-')
        self.addCleanup(self.temp.cleanup)
        self.out = Path(self.temp.name)
        self.data = json.loads((ROOT / 'tests/fixtures/people-example.json').read_text())
        self.data['people'] = self.data['people'][:1]
        self.data['interactions'] = []
        self.data['coverage'] = []

    def csv_row(self, data, name):
        core.export_csv(data, self.out / name)
        with (self.out / name / 'people.csv').open(encoding='utf-8-sig', newline='') as stream:
            return next(csv.DictReader(stream))

    def sheet_value(self, data, column):
        plan = sheets.build_plan(data, capacity=10)
        for request in plan['requests']:
            update = request.get('updateCells', {})
            start = update.get('start', {})
            if start == {'sheetId': sheets.SID['People'], 'rowIndex': 4, 'columnIndex': 0}:
                return update['rows'][0]['values'][column]['userEnteredValue']['stringValue']
        self.fail('Missing first person row')

    def test_same_url_distinct_evidence_survives_normalization_csv_and_sheets(self):
        evidence = [
            {'url': 'https://example.invalid/fictional/evidence', 'label': 'Role evidence',
             'quote': 'Fictional evidence for the first requirement.'},
            {'url': 'https://example.invalid/fictional/evidence', 'label': 'Project evidence',
             'quote': 'Different fictional evidence for the second requirement.',
             'details': {'section': 'Methods', 'page': 2}},
        ]
        self.data['people'][0]['sources'] = evidence
        self.assertEqual(core.normalize_dataset(self.data)['people'][0]['sources'], evidence)
        csv_value = self.csv_row(self.data, 'evidence')['Sources']
        self.assertEqual(self.sheet_value(self.data, 6), csv_value)
        for source in evidence:
            self.assertIn(source['url'], csv_value)
            self.assertIn(source['label'], csv_value)
            self.assertIn(source['quote'], csv_value)
        self.assertIn(json.dumps(evidence[1]['details']), csv_value)

    def contact_data(self, origins):
        data = copy.deepcopy(self.data)
        data['people'][0]['contacts'] = [
            {'kind': kind, 'channel': 'email', 'value': f'fictional.{i}@example.invalid',
             'source_url': f'https://example.invalid/fictional/source-{origin}'}
            for i, (kind, origin) in enumerate(zip(
                ['public_professional', 'verified_work', 'indirect'], origins), 1)
        ]
        return data

    def test_shared_sources_keep_their_contact_associations_in_both_formats(self):
        first = self.contact_data(['a', 'a', 'b'])
        second = self.contact_data(['a', 'b', 'b'])
        a = self.csv_row(first, 'first')['Contact sources']
        b = self.csv_row(second, 'second')['Contact sources']
        self.assertNotEqual(a, b)
        self.assertEqual(self.sheet_value(first, 8), a)
        self.assertEqual(self.sheet_value(second, 8), b)
        for data, rendered in ((first, a), (second, b)):
            blocks = rendered.split('\n\n')
            self.assertEqual(len(blocks), 3)
            for contact, block in zip(data['people'][0]['contacts'], blocks):
                self.assertIn(contact['value'], block)
                self.assertIn(contact['source_url'], block)

    def test_contact_kind_is_preserved_with_identical_value_and_source(self):
        first = self.contact_data(['a', 'a', 'b'])
        second = copy.deepcopy(first)
        second['people'][0]['contacts'][1]['kind'] = 'public_professional'
        a, b = self.csv_row(first, 'work'), self.csv_row(second, 'public')
        self.assertNotEqual(a['Professional contact'], b['Professional contact'])
        self.assertNotEqual(a['Contact sources'], b['Contact sources'])
        self.assertIn('Verified work', a['Contact sources'])
        self.assertNotIn('Verified work', b['Contact sources'])


if __name__ == '__main__':
    unittest.main()
