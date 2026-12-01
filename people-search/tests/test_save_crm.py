"""Offline checks of the real CRM asset, saved-result mapping and opt-in filling."""
import copy
import csv
from datetime import date, timedelta
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import save_crm as crm


def example():
    return {'scenario': 'sales', 'time_zone': 'UTC', 'people': [
        {'person_id': 'FICTIONAL_A', 'name': 'Fictional Person', 'affiliation': 'Fictional Lab', 'role': 'Researcher',
         'links': ['https://example.invalid/person-a'], 'why': 'Fictional matching evidence.',
         'profile': 'Complete fictional profile.\nUnicode: 虚构人物.\n"Quotes", commas and newlines stay intact.',
         'excerpt': 'Original fictional passage.',
         'sources': [{'url': 'https://example.invalid/evidence', 'label': 'First requirement', 'quote': 'First proof.'},
                     {'url': 'https://example.invalid/evidence', 'label': 'Second requirement', 'quote': 'Second proof.'}],
         'contacts': [{'kind': 'public_professional', 'channel': 'email', 'value': 'fictional.one@example.invalid', 'source_url': 'https://example.invalid/source-a'},
                      {'kind': 'verified_work', 'channel': 'email', 'value': 'fictional.two@example.invalid', 'source_url': 'https://example.invalid/source-b'}]},
        {'person_id': 'FICTIONAL_B', 'name': 'Fictional Person', 'affiliation': 'Other Fictional Lab',
         'links': ['https://example.invalid/person-b'], 'why': 'Other fictional evidence.', 'profile': 'Other complete profile.',
         'sources': ['https://example.invalid/other-evidence'], 'contacts': []}],
        'leads': [{'person_id': 'FICTIONAL_LEAD', 'name': 'Fictional Lead', 'url': 'https://example.invalid/lead', 'missing': ['Current role']}],
        'coverage': ['Fictional offline data only.'],
        'interactions': [{'person_id': 'FICTIONAL_A', 'date': (date.today() - timedelta(days=1)).isoformat(),
                          'channel': 'Email', 'summary': 'Explicitly fictional dated interaction.', 'source_url': 'https://example.invalid/interaction'}]}


class CrmTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.output = Path(self.temp.name)
        guard = mock.patch('urllib.request.urlopen', side_effect=AssertionError('No live network in tests'))
        guard.start()
        self.addCleanup(guard.stop)

    def read_csv(self, filename):
        return list(csv.DictReader(io.StringIO((self.output / filename).read_text(encoding='utf-8-sig'), newline='')))

    def test_real_workbook_headers_match_csv_and_keep_original_crm_fields(self):
        with zipfile.ZipFile(crm.TEMPLATES / 'crm-template.xlsx') as package:
            ns = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
            book = ET.fromstring(package.read('xl/workbook.xml'))
            self.assertEqual([sheet.attrib['name'] for sheet in book.find('s:sheets', ns)],
                             ['CRM Overview', 'Clients', 'Unverified leads', 'Interactions', 'Instructions', 'Options'])
            self.assertEqual(book.find('s:sheets', ns)[-1].attrib.get('state'), 'hidden')
            strings = []
            if 'xl/sharedStrings.xml' in package.namelist():
                strings = [''.join(node.itertext()) for node in ET.fromstring(package.read('xl/sharedStrings.xml'))]
            sheet = ET.fromstring(package.read('xl/worksheets/sheet2.xml'))
            row = sheet.find("s:sheetData/s:row[@r='4']", ns)
            values = []
            for cell in row:
                if cell.attrib['r'] == 'AA4':
                    continue
                stored = cell.find('s:v', ns)
                values.append(strings[int(stored.text)] if cell.attrib.get('t') == 's' else ''.join(node.text or '' for node in cell.findall('.//s:t', ns)))
            self.assertEqual(values, crm.headers())
            self.assertEqual(len(values), 26)
            for title in ('Lead source', 'Priority', 'Estimated value (CNY)', 'Follow-up plan', 'Do not contact', 'Created on', 'Closed on', 'Full profile', 'Contact provenance'):
                self.assertIn(title, values)
            self.assertTrue(any(name.startswith('xl/charts/chart') for name in package.namelist()))
            self.assertTrue(sheet.findall('s:dataValidations/s:dataValidation', ns))
            for cell in sheet.findall('s:sheetData/s:row/s:c', ns):
                coordinate = cell.attrib['r']
                column = coordinate.rstrip('0123456789')
                if int(coordinate[len(column):]) >= 5 and column not in ('M', 'N', 'O', 'AA'):
                    self.assertIsNone(cell.find('s:f', ns), coordinate)
                    self.assertFalse(cell.find('s:v', ns) is not None and cell.find('s:v', ns).text, coordinate)
                    self.assertFalse(''.join(node.text or '' for node in cell.findall('.//s:t', ns)), coordinate)

    def test_drive_validation_restore_reads_rules_from_the_committed_workbook(self):
        ids = {title: n for n, title in enumerate(('CRM Overview', 'Clients', 'Unverified leads', 'Interactions', 'Instructions', 'Options'))}
        rules = crm.template_validations((crm.TEMPLATES / 'crm-template.xlsx').read_bytes(), ids)
        self.assertEqual(len(rules), 26)
        self.assertTrue(all(rule['setDataValidation']['rule']['strict'] for rule in rules))
        client = [rule['setDataValidation'] for rule in rules if rule['setDataValidation']['range']['sheetId'] == ids['Clients']]
        self.assertEqual(len(client), 11)
        self.assertTrue(all(rule['range']['endRowIndex'] == 3004 for rule in client))
        stage = next(rule for rule in client if rule['range']['startColumnIndex'] == 5)
        self.assertEqual(stage['rule']['condition'], {'type': 'ONE_OF_RANGE', 'values': [{'userEnteredValue': "='Options'!$B$5:$B$12"}]})
        identifier = next(rule for rule in client if rule['range']['startColumnIndex'] == 0)
        formula = identifier['rule']['condition']['values'][0]['userEnteredValue']
        self.assertIn('INDIRECT(', formula)
        self.assertIn("'Unverified leads'!$A$5:$A$3004", formula)
        self.assertNotIn('COUNTIF(UnverifiedIDs', formula)

    def test_csv_preserves_every_person_full_profile_and_evidence(self):
        data = example()
        before = copy.deepcopy(data)
        result = crm.export_csv(data, self.output)
        self.assertEqual(data, before)
        self.assertEqual((result['confirmed_count'], result['unverified_count']), (2, 1))
        rows = self.read_csv('people.csv')
        self.assertEqual([row['Client ID'] for row in rows], ['FICTIONAL_A', 'FICTIONAL_B'])
        self.assertEqual(rows[0]['Full profile'], data['people'][0]['profile'])
        evidence = json.loads(rows[0]['Evidence sources'])
        self.assertEqual(evidence['sources'], data['people'][0]['sources'])
        self.assertEqual(evidence['excerpt'], data['people'][0]['excerpt'])
        self.assertEqual(json.loads(rows[0]['Contact provenance']), data['people'][0]['contacts'])
        self.assertEqual(rows[1]['Professional contact'], '')
        lead = self.read_csv('leads-to-verify.csv')[0]
        self.assertIn('Current role', lead['Verification notes'])
        self.assertEqual(json.loads(lead['Evidence sources'])['url'], data['leads'][0]['url'])
        self.assertTrue((self.output / 'people.csv').read_bytes().startswith(b'\xef\xbb\xbf'))

    def test_export_uses_captured_json_without_the_markdown_report(self):
        task = self.output / 'captured'
        task.mkdir()
        source = ROOT / 'scripts/tick.py'
        tick = {'__file__': str(source)}
        exec(compile(source.read_text().partition('\nsp = ')[0], str(source), 'exec'), tick)
        tick['R'] = str(task)
        data = example()
        profiles = []
        for person in data['people']:
            entry = f"### {person['name']} — {person['affiliation']}\nIdentity: {person['links'][0]}\n- **Profile:** {person['profile']}\nFit: preferences met 0 of 0; evidence direct; relevance 3\n"
            profiles.append({'name': person['name'], 'affiliation': person['affiliation'], 'links': person['links'], 'entry': entry, 'contacts': person['contacts']})
        (task / 'profiles-1.jsonl').write_text(''.join(json.dumps(record, ensure_ascii=False) + '\n' for record in profiles))
        with mock.patch.object(tick['subprocess'], 'run', side_effect=AssertionError('No search or subprocess')):
            tick['merge'](data['people'])
        saved = json.loads((task / 'people.json').read_text())
        (task / 'people-final.md').unlink()
        crm.export_csv(saved, self.output)
        exported = self.read_csv('people.csv')
        self.assertEqual([row['Full profile'] for row in exported], [record['entry'] for record in profiles])
        self.assertEqual(json.loads(exported[0]['Contact provenance']), data['people'][0]['contacts'])

    def test_unknown_business_fields_stay_blank_and_history_is_not_invented(self):
        crm.export_csv(example(), self.output)
        row = self.read_csv('people.csv')[0]
        for name in ('Lead source', 'Relationship stage', 'Priority', 'Owner', 'Estimated value (CNY)', 'Next follow-up', 'Created on', 'Closed on', 'Do not contact'):
            self.assertEqual(row[name], '', name)
        self.assertEqual(row['Interaction count (calculated)'], '1')
        interaction = self.read_csv('interactions.csv')[0]
        self.assertEqual(interaction['Organization (calculated)'], 'Fictional Lab')
        self.assertEqual(interaction['Record type (calculated)'], 'Actual')

    def test_terminal_stage_does_not_stop_followup_and_restriction_wins(self):
        data = example()
        data['people'][0]['crm'] = {'Relationship stage': 'Won', 'Next follow-up': (date.today() + timedelta(days=1)).isoformat()}
        self.assertEqual(crm.rows(data)['Clients'][0][13], 'Scheduled')
        for flag, plan, status in ((None, 'Pause', 'Paused'), (None, 'No follow-up', 'No follow-up'), (True, 'Pause', 'Do not contact')):
            data['people'][0]['crm'].update({'Do not contact': flag, 'Follow-up plan': plan})
            self.assertEqual(crm.rows(data)['Clients'][0][13], status)
        data['leads'][0]['crm'] = {'Do not contact': True}
        self.assertEqual(crm.rows(data)['Unverified leads'][0][13], 'Do not contact')

    def test_noncanonical_contact_flags_cannot_silently_schedule_outreach(self):
        for flag in ('yes', 'YES', 'unknown', 1):
            data = example()
            data['people'][0]['crm'] = {'Do not contact': flag, 'Next follow-up': date.today().isoformat()}
            with self.subTest(flag=flag), self.assertRaises(ValueError):
                crm.rows(data)
        for flag, expected in ((None, ''), (False, 'No'), (True, 'Yes')):
            data = example()
            data['people'][0]['crm'] = {'Do not contact': flag}
            self.assertEqual(crm.rows(data)['Clients'][0][17], expected)

    def test_ids_stay_distinct_and_case_conflicts_stop_export(self):
        data = example()
        for person in data['people']:
            person.pop('person_id')
        data['interactions'] = []
        first = crm.records(data)
        self.assertNotEqual(first[0][0]['person_id'], first[1][0]['person_id'])
        self.assertEqual(first, crm.records(data))
        data = example()
        data['people'][1]['person_id'] = 'fictional_a'
        with self.assertRaises(ValueError):
            crm.rows(data)

    def test_csv_safety_and_long_profiles_are_not_truncated(self):
        for text in ('=SUM(A1:A2)', '+0000000000', '@SUM(A1)', '\t=1', '0000000000', '001', '0'):
            self.assertTrue(crm.csv_safe(text).startswith("'"))
        profile = '\nMultiline text\n"quotes", intact.'
        self.assertEqual(crm.csv_safe(profile), profile)
        data = example()
        data['people'][0]['profile'] = 'Long fictional profile. ' * 3000
        crm.export_csv(data, self.output)
        self.assertEqual(self.read_csv('people.csv')[0]['Full profile'], data['people'][0]['profile'])
        with mock.patch.object(crm, 'request') as call, self.assertRaises(ValueError):
            crm.save_sheet(data, self.output / 'large', approved=True)
        call.assert_not_called()
        self.assertFalse((self.output / 'large').exists())

    def test_invalid_historical_dates_and_unproven_contacts_stop_before_write(self):
        for change in ('future-history', 'undated-interaction', 'missing-contact-source'):
            data = example()
            if change == 'future-history':
                data['people'][0]['crm'] = {'Created on': (date.today() + timedelta(days=2)).isoformat()}
            elif change == 'undated-interaction':
                data['interactions'][0]['date'] = ''
            else:
                data['people'][0]['contacts'][0].pop('source_url')
            with self.subTest(change=change), mock.patch.object(crm, 'request') as call, self.assertRaises(ValueError):
                crm.save_sheet(data, self.output, approved=True)
            call.assert_not_called()

    def test_approval_is_checked_before_any_io(self):
        with mock.patch.object(crm, 'rows', side_effect=AssertionError('No I/O before approval')):
            with self.assertRaises(RuntimeError):
                crm.save_sheet({}, self.output / 'not-created')
        self.assertFalse((self.output / 'not-created').exists())

    def fake_request(self, method, url, token_name, state, payload=None, content_type='application/json'):
        if url == crm.DRIVE_UPLOAD:
            self.assertIn((crm.TEMPLATES / 'crm-template.xlsx').read_bytes(), payload)
            self.assertIn(b'application/vnd.google-apps.spreadsheet', payload)
            return {'id': 'FICTIONAL_SHEET_ID_1234567890'}
        if method == 'GET':
            return {'spreadsheetId': 'FICTIONAL_SHEET_ID_1234567890', 'spreadsheetUrl': 'https://example.invalid/fictional-sheet',
                    'sheets': [{'properties': {'title': title, 'sheetId': n}} for n, title in enumerate(('CRM Overview', 'Clients', 'Unverified leads', 'Interactions', 'Instructions', 'Options'))]}
        if url.endswith(':batchUpdate') and not url.endswith('/values:batchUpdate'):
            self.assertEqual(sum('setDataValidation' in item for item in payload['requests']), 26)
        if url.endswith('/values:batchUpdate'):
            self.assertEqual(payload['valueInputOption'], 'RAW')
            ranges = [block['range'] for block in payload['data']]
            self.assertIn("'CRM Overview'!H4", ranges)
            self.assertTrue(all(not value.endswith(('M5', 'N5', 'O5')) for value in ranges))
            self.assertTrue(any(block['range'] == "'Clients'!P5" and block['values'][0][6] == example()['people'][0]['profile'] for block in payload['data']))
        return {}

    def test_imports_real_template_and_reuses_completed_state_by_get_only(self):
        state = self.output / 'state'
        with mock.patch.dict('os.environ', {'GOOGLE_DRIVE_TOKEN': 'fictional-placeholder', 'GOOGLE_SHEETS_TOKEN': 'fictional-placeholder'}), mock.patch.object(crm, 'request', side_effect=self.fake_request) as call:
            result = crm.save_sheet(example(), state, approved=True)
            self.assertEqual(sum(args.args[1] == crm.DRIVE_UPLOAD for args in call.call_args_list), 1)
            call.reset_mock()
            again = crm.save_sheet(example(), state, approved=True)
            self.assertEqual(result['spreadsheetId'], again['spreadsheetId'])
            self.assertTrue(again['reused_existing'])
            self.assertEqual(call.call_count, 1)
            self.assertEqual(call.call_args.args[0], 'GET')
            changed = example()
            changed['people'][0]['profile'] += ' Modified.'
            with self.assertRaises(RuntimeError):
                crm.save_sheet(changed, state, approved=True)
            self.assertEqual(call.call_count, 1)

    def test_uncertain_create_is_not_replayed(self):
        state = self.output / 'uncertain'
        with mock.patch.dict('os.environ', {'GOOGLE_DRIVE_TOKEN': 'fictional-placeholder', 'GOOGLE_SHEETS_TOKEN': 'fictional-placeholder'}), mock.patch.object(crm, 'request', side_effect=RuntimeError('Unknown outcome')) as call:
            with self.assertRaises(RuntimeError):
                crm.save_sheet(example(), state, approved=True)
            self.assertEqual(call.call_count, 1)
            call.reset_mock()
            with self.assertRaises(RuntimeError):
                crm.save_sheet(example(), state, approved=True)
            call.assert_not_called()


if __name__ == '__main__':
    unittest.main()
