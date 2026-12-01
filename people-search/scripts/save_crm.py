#!/usr/bin/env python3
"""Fill the committed CRM workbook or export CSV from saved people.json. No search."""
import argparse
import csv
from datetime import date, datetime
import hashlib
import io
import json
import math
import os
from pathlib import Path
import posixpath
import re
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo
import xml.etree.ElementTree as ET
import zipfile

TEMPLATES = Path(__file__).resolve().parents[1] / 'templates'
SHEETS = 'https://sheets.googleapis.com/v4/spreadsheets/'
DRIVE_UPLOAD = 'https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id'
CAPACITY = 3000


def digest(value):
    return hashlib.sha256(value).hexdigest()


def save_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = path.with_name(path.name + '.tmp')
    pending.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
    pending.replace(path)


def headers():
    with (TEMPLATES / 'crm-empty.csv').open(encoding='utf-8-sig', newline='') as stream:
        return next(csv.reader(stream))


def source_url(value):
    parsed = urllib.parse.urlsplit(value)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('Evidence/contact sources must be HTTP(S) URLs without credentials.')
    return value


def records(data):
    """Retain finder records and saved order; assign IDs only when absent."""
    if not isinstance(data, dict):
        raise ValueError('people.json must contain an object.')
    result, used = [], set()
    for group in ('people', 'leads'):
        if not isinstance(data.get(group, []), list):
            raise ValueError(group + ' must be an array.')
        for person in data.get(group, []):
            person = dict(person)
            if group == 'people' and not (person.get('name') and (person.get('why') or person.get('match_reason')) and person.get('sources')):
                raise ValueError('Confirmed records require name, match evidence and sources.')
            if group == 'leads' and not person.get('missing'):
                raise ValueError('Unverified leads need their missing requirements.')
            for source in person.get('sources', []):
                source_url(source if isinstance(source, str) else source['url'])
            for contact in person.get('contacts', []):
                if not contact.get('value') or not contact.get('source_url'):
                    raise ValueError('Every contact needs its value and provenance.')
                if contact['source_url'] != 'user_provided' or contact.get('kind') != 'user_provided':
                    source_url(contact['source_url'])
            identity = next(iter(person.get('links') or []), '') or person.get('url') or '|'.join(str(person.get(k, '')) for k in ('name', 'affiliation', 'role'))
            base = person.get('person_id') or 'PER-' + digest(identity.encode())[:14]
            identifier, suffix = base, 1
            while identifier.casefold() in used and not person.get('person_id'):
                suffix += 1
                identifier = base + '-' + str(suffix)
            if identifier.casefold() in used or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', identifier):
                raise ValueError('Conflicting or invalid person_id; do not merge or omit a person.')
            used.add(identifier.casefold())
            person['person_id'] = identifier
            result.append((person, group == 'leads'))
    return result


def day(value):
    if value is None or value == '':
        return None
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        raise ValueError('Dates must be YYYY-MM-DD, or blank when unknown.')
    return date.fromisoformat(value)


def rows(data):
    """Map saved facts to the original CRM columns, leaving unknown inputs blank."""
    names = headers()
    try:
        today = datetime.now(ZoneInfo(data.get('time_zone') or 'UTC')).date()
    except (KeyError, ValueError, TypeError):
        raise ValueError('time_zone must be an IANA time zone.') from None
    people = records(data)
    identifiers = {person['person_id'] for person, _ in people}
    events = data.get('interactions', [])
    for event in events:
        if event['person_id'] not in identifiers or not event.get('summary') or not day(event.get('date')) or day(event['date']) > today or not event.get('source_url'):
            raise ValueError('Interactions require an existing ID, actual dated facts and a source.')
        if event['source_url'] != 'user_provided':
            source_url(event['source_url'])
    result = {'Clients': [], 'Unverified leads': [], 'Interactions': []}
    for person, unverified in people:
        crm = {name: (person.get('crm') or {}).get(name, '') for name in names}
        for field in ('Created on', 'Closed on'):
            if day(crm[field]) and day(crm[field]) > today:
                raise ValueError(field + ' cannot be in the future.')
        if day(crm['Created on']) and day(crm['Closed on']) and day(crm['Closed on']) < day(crm['Created on']):
            raise ValueError('Closed on cannot precede Created on.')
        amount = crm['Estimated value (CNY)']
        if amount not in ('', None) and (type(amount) not in (int, float) or not math.isfinite(amount) or amount < 0):
            raise ValueError('Estimated value must be an explicit nonnegative number, or blank.')
        restriction = crm['Do not contact']
        if restriction is not None and type(restriction) is not bool and restriction not in ('', 'Yes', 'No'):
            raise ValueError('Do not contact must be Yes, No, a boolean, or blank; unknown is not consent.')
        crm['Do not contact'] = 'Yes' if restriction is True else 'No' if restriction is False else restriction or ''
        plan = crm['Follow-up plan'] or ''
        if plan not in ('', 'Continue', 'Pause', 'No follow-up'):
            raise ValueError('Unknown follow-up plan.')
        due = day(crm['Next follow-up'])
        status = ('Do not contact' if crm['Do not contact'] == 'Yes' else 'Unverified' if unverified else
                  'Paused' if plan == 'Pause' else 'No follow-up' if plan == 'No follow-up' else
                  'Needs scheduling' if due is None else 'Overdue' if due < today else 'Due today' if due == today else 'Scheduled')
        occurred = [event['date'] for event in events if event['person_id'] == person['person_id']]
        contacts = person.get('contacts', [])
        missing = person.get('missing', '')
        crm.update({'Client ID': person['person_id'], 'Company / organization': person.get('affiliation') or person.get('organization', ''),
                    'Contact name': person.get('name', 'Name unverified'), 'Professional contact': '\n'.join(contact['value'] for contact in contacts),
                    'Role': person.get('role', ''), 'Full profile': person.get('profile', ''),
                    'Match evidence': person.get('why') or person.get('match_reason', ''),
                    'Evidence sources': json.dumps({'sources': person.get('sources', []), 'excerpt': person.get('excerpt', ''), 'links': person.get('links', []), 'url': person.get('url', '')}, ensure_ascii=False, indent=2),
                    'Contact provenance': json.dumps(contacts, ensure_ascii=False, indent=2) if contacts else '',
                    'Verification notes': ('Unverified: ' + (missing if isinstance(missing, str) else '; '.join(missing))) if unverified else 'Confirmed',
                    'Record type': 'Unverified' if unverified else 'Actual',
                    'Last contact (calculated)': max(occurred, default=''), 'Interaction count (calculated)': len(occurred),
                    'Follow-up status (calculated)': status})
        result['Unverified leads' if unverified else 'Clients'].append([crm[name] if crm[name] is not None else '' for name in names])
    lookup = {person['person_id']: (person.get('affiliation') or person.get('organization', ''), unverified) for person, unverified in people}
    result['Interactions'] = [[event['date'], event['person_id'], lookup[event['person_id']][0]] +
                              [event.get(key, '') for key in ('channel', 'summary', 'feedback', 'recorded_by', 'next_action', 'source_url')] +
                              ['Unverified' if lookup[event['person_id']][1] else 'Actual'] for event in events]
    return result


def csv_safe(value):
    text = '' if value is None else str(value)
    control = ''.join(chr(n) for n in range(33)) + '\ufeff'
    if text.lstrip(control).startswith(('=', '+', '-', '@')) or (text and ord(text[0]) < 32 and text[0] not in '\r\n') or (isinstance(value, str) and re.fullmatch(r'[0-9]+', text)):
        return "'" + text
    return text


def export_csv(data, directory):
    mapped = rows(data)
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    files = []
    for title, filename in (('Clients', 'people.csv'), ('Unverified leads', 'leads-to-verify.csv'), ('Interactions', 'interactions.csv')):
        if title != 'Clients' and not mapped[title]:
            continue
        columns = headers() if title != 'Interactions' else ['Date', 'Client ID', 'Organization (calculated)', 'Channel', 'Summary', 'Feedback / outcome', 'Recorded by', 'Next action', 'Source URL', 'Record type (calculated)']
        path = directory / filename
        with path.open('w', encoding='utf-8-sig', newline='') as stream:
            writer = csv.writer(stream, quoting=csv.QUOTE_ALL)
            writer.writerow(columns)
            writer.writerows([[csv_safe(value) for value in row] for row in mapped[title]])
        files.append(str(path))
    return {'files': files, 'confirmed_count': len(mapped['Clients']), 'unverified_count': len(mapped['Unverified leads'])}


def template_validations(template, sheet_ids):
    """Copy XLSX rules that Drive conversion drops; business rules stay in the asset."""
    ns = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    rel_ns = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    with zipfile.ZipFile(io.BytesIO(template)) as package:
        book = ET.fromstring(package.read('xl/workbook.xml'))
        names = {node.attrib['name']: node.text.lstrip('=') for node in book.findall('s:definedNames/s:definedName', ns)}
        paths = {node.attrib['Id']: node.attrib['Target'] for node in ET.fromstring(package.read('xl/_rels/workbook.xml.rels'))}
        result = []
        for sheet in book.find('s:sheets', ns):
            title = sheet.attrib['name']
            path = paths[sheet.attrib['{' + rel_ns + '}id']]
            path = path.lstrip('/') if path.startswith('/') else posixpath.normpath('xl/' + path)
            xml = ET.fromstring(package.read(path))
            for rule in xml.findall('s:dataValidations/s:dataValidation', ns):
                formula = rule.findtext('s:formula1', '', ns)
                kind = rule.attrib['type']
                if kind == 'list':
                    reference = names.get(formula.lstrip('='), formula.lstrip('='))
                    if '!' not in reference:
                        raise ValueError('Unsupported template list reference: ' + reference)
                    condition = {'type': 'ONE_OF_RANGE', 'values': [{'userEnteredValue': '=' + reference}]}
                elif kind == 'custom':
                    # Sheets custom validations require INDIRECT for cross-sheet names.
                    formula = re.sub(r'"(?:[^"]|"")*"|\b[A-Za-z_][A-Za-z0-9_]*\b',
                                     lambda match: 'INDIRECT("' + names[match[0]].replace('"', '""') + '")' if match[0] in names else match[0], formula)
                    condition = {'type': 'CUSTOM_FORMULA', 'values': [{'userEnteredValue': formula if formula.startswith('=') else '=' + formula}]}
                elif kind == 'decimal' and rule.attrib.get('operator') == 'greaterThanOrEqual':
                    condition = {'type': 'NUMBER_GREATER_THAN_EQ', 'values': [{'userEnteredValue': formula}]}
                else:
                    raise ValueError('Unsupported template validation: ' + kind)
                for area in rule.attrib['sqref'].split():
                    first, _, last = area.replace('$', '').partition(':')
                    first, last = re.fullmatch(r'([A-Z]+)([0-9]+)', first), re.fullmatch(r'([A-Z]+)([0-9]+)', last or first)
                    def column(letters):
                        index = 0
                        for letter in letters: index = index * 26 + ord(letter) - 64
                        return index
                    region = {'sheetId': sheet_ids[title], 'startRowIndex': int(first[2]) - 1, 'endRowIndex': int(last[2]),
                              'startColumnIndex': column(first[1]) - 1, 'endColumnIndex': column(last[1])}
                    result.append({'setDataValidation': {'range': region, 'rule': {'condition': condition, 'strict': rule.attrib.get('showErrorMessage') == '1',
                                   'showCustomUi': kind == 'list', 'inputMessage': rule.attrib.get('prompt', '')}}})
        return result


def request(method, url, token_name, state, payload=None, content_type='application/json'):
    token = os.environ.get(token_name)
    if not token:
        raise RuntimeError('Connector unavailable: diagnose ' + token_name + ' before proceeding.')
    body = json.dumps(payload, ensure_ascii=False).encode() if isinstance(payload, dict) else payload
    req = urllib.request.Request(url, data=body, method=method, headers={'Authorization': 'Bearer ' + token, 'Content-Type': content_type})
    try:
        with urllib.request.urlopen(req, timeout=180) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as error:
        (state / 'http-error.json').write_bytes(error.read())
        raise RuntimeError(f'{method} {url}: HTTP {error.code}; inspect http-error.json and diagnose the connector before any retry.') from None
    except (urllib.error.URLError, TimeoutError):
        save_json(state / 'uncertain.json', {'method': method, 'url': url})
        raise RuntimeError('Outcome uncertain. Inspect this export state; do not automatically replay.') from None


def save_sheet(data, state_dir, approved=False):
    if not approved:
        raise RuntimeError('Create a spreadsheet only after the user explicitly chooses and authorizes it.')
    mapped = rows(data)
    if max(map(len, mapped.values()), default=0) > CAPACITY:
        raise ValueError('Extend the workbook template beyond 3000 records before saving; never truncate results.')
    if any(len(str(cell)) > 45000 for table in mapped.values() for row in table for cell in row):
        raise ValueError('Cell exceeds workbook limit; preserve the complete profile separately, never truncate it.')
    scenario = data.get('scenario') or 'general'
    if scenario not in ('general', 'sales', 'recruiting', 'partnership'):
        raise ValueError('Unknown scenario.')
    template = (TEMPLATES / 'crm-template.xlsx').read_bytes()
    intent = {'dataset_sha256': digest(json.dumps(data, ensure_ascii=False, sort_keys=True).encode()), 'template_sha256': digest(template)}
    state = Path(state_dir)
    state.mkdir(parents=True, exist_ok=True)
    if (state / 'intent.json').exists():
        if json.loads((state / 'intent.json').read_text()) != intent:
            raise RuntimeError('This state belongs to a different dataset/template; do not overwrite its workbook.')
        if not (state / 'complete.json').exists():
            raise RuntimeError('Unfinished intent: inspect the receipt/actual workbook; never blindly repeat creation or writes.')
        done = json.loads((state / 'complete.json').read_text())
        request('GET', SHEETS + done['spreadsheetId'] + '?fields=spreadsheetId,spreadsheetUrl', 'GOOGLE_SHEETS_TOKEN', state)
        return dict(done, reused_existing=True)
    if not all(os.environ.get(name) for name in ('GOOGLE_DRIVE_TOKEN', 'GOOGLE_SHEETS_TOKEN')):
        raise RuntimeError('Connect the authorized Google Drive and Sheets accounts before creating anything.')
    save_json(state / 'intent.json', intent)
    boundary = 'okou-crm-' + digest(template)[:24]
    metadata = json.dumps({'name': data.get('title') or 'People Search CRM', 'mimeType': 'application/vnd.google-apps.spreadsheet'}).encode()
    body = (f'--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n'.encode() + metadata +
            f'\r\n--{boundary}\r\nContent-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet\r\n\r\n'.encode() + template + f'\r\n--{boundary}--\r\n'.encode())
    created = request('POST', DRIVE_UPLOAD, 'GOOGLE_DRIVE_TOKEN', state, body, 'multipart/related; boundary=' + boundary)
    identifier = created['id']
    if not re.fullmatch(r'[A-Za-z0-9_-]{20,200}', identifier):
        raise RuntimeError('Unexpected created file ID; stop before writing.')
    save_json(state / 'created.json', created)
    info = request('GET', SHEETS + identifier + '?fields=spreadsheetId,spreadsheetUrl,sheets(properties)', 'GOOGLE_SHEETS_TOKEN', state)
    by_title = {sheet['properties']['title']: sheet['properties']['sheetId'] for sheet in info['sheets']}
    if set(by_title) != {'CRM Overview', 'Clients', 'Unverified leads', 'Interactions', 'Instructions', 'Options'}:
        raise RuntimeError('Imported workbook layout differs from the committed template; stop before filling.')
    request('POST', SHEETS + identifier + ':batchUpdate', 'GOOGLE_SHEETS_TOKEN', state,
            {'requests': [{'updateSpreadsheetProperties': {'properties': {'locale': 'en_US', 'timeZone': data.get('time_zone') or 'UTC', 'autoRecalc': 'HOUR'}, 'fields': 'locale,timeZone,autoRecalc'}}] + template_validations(template, by_title)})
    values = [{'range': "'CRM Overview'!H4", 'values': [[scenario]]}]
    for title, table in mapped.items():
        if not table:
            continue
        blocks = [(0, 12), (15, 26)] if title != 'Interactions' else [(0, 2), (3, 9)]
        for start, end in blocks:
            prepared = []
            for row in table:
                row = list(row)
                for col in ([10, 18, 19] if title != 'Interactions' else [0]):
                    if row[col]:
                        row[col] = (day(row[col]) - date(1899, 12, 30)).days
                prepared.append(row[start:end])
            column = chr(65 + start)
            values.append({'range': f"'{title}'!{column}5", 'values': prepared})
    request('POST', SHEETS + identifier + '/values:batchUpdate', 'GOOGLE_SHEETS_TOKEN', state, {'valueInputOption': 'RAW', 'data': values})
    done = dict(intent, spreadsheetId=identifier, spreadsheetUrl=info['spreadsheetUrl'], confirmed_count=len(mapped['Clients']), unverified_count=len(mapped['Unverified leads']))
    save_json(state / 'complete.json', done)
    return done


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('format', choices=['csv', 'sheets'])
    parser.add_argument('--input', required=True)
    parser.add_argument('--out-dir', default='csv-output')
    parser.add_argument('--state-dir', default='sheets-state')
    parser.add_argument('--approved', action='store_true')
    args = parser.parse_args()
    data = json.loads(Path(args.input).read_text(encoding='utf-8-sig'))
    result = export_csv(data, args.out_dir) if args.format == 'csv' else save_sheet(data, args.state_dir, args.approved)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, RuntimeError) as error:
        raise SystemExit(str(error))
