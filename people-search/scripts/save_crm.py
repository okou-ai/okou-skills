#!/usr/bin/env python3
"""Fill a copy of the blank CRM template with the delivered people. No search.

  python3 save_crm.py csv    rows.json --out people.csv
  python3 save_crm.py sheets rows.json --title "Seed investors" --scenario general --time-zone Asia/Shanghai

rows.json is a JSON array with one object per person, keyed by the column headings of
templates/crm-empty.csv. Rows whose "Record type" is "Unverified" go to the Unverified
leads tab. Calculated columns are left to the template's formulas.
"""
import argparse, csv, io, json, os, posixpath, re, sys, urllib.error, urllib.request, zipfile
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path
from zoneinfo import ZoneInfo

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"
with open(TEMPLATES / "crm-empty.csv", encoding="utf-8-sig", newline="") as f:
    COLUMNS = next(csv.reader(f))
CALC = [i for i, c in enumerate(COLUMNS) if c.endswith("(calculated)")]
BLOCKS = ((0, CALC[0]), (CALC[-1] + 1, len(COLUMNS)))  # input columns A:L and P:Z
DATES = {"Next follow-up", "Created on", "Closed on"}
CAPACITY = 3000  # prepared rows per tab (5:3004)
SHEETS = "https://sheets.googleapis.com/v4/spreadsheets/"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id"


def load(path):
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        sys.exit("rows.json must be a JSON array of objects.")
    for row in rows:
        unknown = set(row) - {c for i, c in enumerate(COLUMNS) if i not in CALC}
        if unknown:
            sys.exit(f"Not an input column of the template: {sorted(unknown)}")
    return rows


def cell(column, value):
    if value is None or value == "":
        return ""
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, list):  # several sources or contacts: one per line
        return "\n".join(map(str, value))
    if column in DATES:  # YYYY-MM-DD -> spreadsheet date serial
        return (date.fromisoformat(value) - date(1899, 12, 30)).days
    return value


def save_csv(rows, out):
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, quoting=csv.QUOTE_ALL)
        writer.writerow(COLUMNS)
        for row in rows:
            values = [cell(None, row.get(c)) for c in COLUMNS]
            # A leading = + - @ would run as a formula when the CSV is opened; keep it as text.
            writer.writerow(["'" + v if isinstance(v, str) and v[:1] and v[0] in "=+-@" else v for v in values])
    print(json.dumps({"file": out, "people": len(rows)}))


def api(method, url, token, body=None, content_type="application/json"):
    data = json.dumps(body).encode() if isinstance(body, dict) else body
    request = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": "Bearer " + os.environ[token], "Content-Type": content_type})
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as error:
        sys.exit(f"{method} {url} -> HTTP {error.code}: {error.read()[:800].decode(errors='replace')}")


def grid(area, sheet_id):
    first, _, last = area.replace("$", "").partition(":")
    (c1, r1), (c2, r2) = (re.fullmatch(r"([A-Z]+)(\d+)", ref).groups() for ref in (first, last or first))
    col = lambda letters: sum((ord(ch) - 64) * 26 ** i for i, ch in enumerate(reversed(letters)))
    return {"sheetId": sheet_id, "startRowIndex": int(r1) - 1, "endRowIndex": int(r2),
            "startColumnIndex": col(c1) - 1, "endColumnIndex": col(c2)}


def validations(xlsx, tabs):
    """Drive's XLSX import drops the template's dropdowns and date/ID checks; rebuild them from the XLSX."""
    ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    rid = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    requests = []
    with zipfile.ZipFile(io.BytesIO(xlsx)) as z:
        book = ET.fromstring(z.read("xl/workbook.xml"))
        names = {n.attrib["name"]: n.text.lstrip("=") for n in book.findall("s:definedNames/s:definedName", ns)}
        targets = {r.attrib["Id"]: r.attrib["Target"] for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        for sheet in book.find("s:sheets", ns):
            target = targets[sheet.attrib[rid]]
            path = target.lstrip("/") if target.startswith("/") else posixpath.normpath("xl/" + target)
            for rule in ET.fromstring(z.read(path)).findall("s:dataValidations/s:dataValidation", ns):
                kind, formula = rule.attrib["type"], rule.findtext("s:formula1", "", ns).lstrip("=")
                if kind == "list":  # =LeadSources -> ='Options'!$A$5:$A$10
                    condition = {"type": "ONE_OF_RANGE", "values": [{"userEnteredValue": "=" + names.get(formula, formula)}]}
                elif kind == "custom":  # Sheets needs INDIRECT to reach named ranges on other tabs
                    formula = re.sub(r'"(?:[^"]|"")*"|\b[A-Za-z_]\w*\b', lambda m: 'INDIRECT("' + names[m[0]].replace('"', '""') + '")'
                                     if m[0] in names else m[0], formula)
                    condition = {"type": "CUSTOM_FORMULA", "values": [{"userEnteredValue": "=" + formula}]}
                elif kind == "decimal" and rule.attrib.get("operator") == "greaterThanOrEqual":
                    condition = {"type": "NUMBER_GREATER_THAN_EQ", "values": [{"userEnteredValue": formula}]}
                else:
                    sys.exit("Unsupported validation in the template: " + kind)
                for area in rule.attrib["sqref"].split():
                    requests.append({"setDataValidation": {"range": grid(area, tabs[sheet.attrib["name"]]), "rule": {
                        "condition": condition, "strict": rule.attrib.get("showErrorMessage") == "1",
                        "showCustomUi": kind == "list", "inputMessage": rule.attrib.get("prompt", "")}}})
    return requests


def save_sheets(rows, title, scenario, time_zone):
    missing = [t for t in ("GOOGLE_DRIVE_TOKEN", "GOOGLE_SHEETS_TOKEN") if not os.environ.get(t)]
    if missing:
        sys.exit("Connect Google Drive and Google Sheets first (missing " + ", ".join(missing) + ").")
    groups = {"Clients": [r for r in rows if r.get("Record type") != "Unverified"],
              "Unverified leads": [r for r in rows if r.get("Record type") == "Unverified"]}
    if max(map(len, groups.values())) > CAPACITY:
        sys.exit(f"The template holds {CAPACITY} rows per tab; split the list instead of dropping people.")
    if time_zone:
        ZoneInfo(time_zone)  # fail before creating anything
    data = [{"range": "'CRM Overview'!H4", "values": [[scenario]]}]
    for tab, group in groups.items():
        for start, end in BLOCKS if group else ():
            data.append({"range": f"'{tab}'!{chr(65 + start)}5",
                         "values": [[cell(c, r.get(c)) for c in COLUMNS[start:end]] for r in group]})
    # 1. Import a copy of the blank template into the user's Drive as a Google Sheet.
    xlsx, boundary = (TEMPLATES / "crm-template.xlsx").read_bytes(), "crm-template-part"
    meta = json.dumps({"name": title, "mimeType": "application/vnd.google-apps.spreadsheet"})
    body = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{meta}\r\n--{boundary}\r\n"
            "Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet\r\n\r\n").encode()
    body += xlsx + f"\r\n--{boundary}--\r\n".encode()
    file_id = api("POST", UPLOAD, "GOOGLE_DRIVE_TOKEN", body, "multipart/related; boundary=" + boundary)["id"]
    print(f"Created https://docs.google.com/spreadsheets/d/{file_id}/edit", file=sys.stderr, flush=True)
    info = api("GET", SHEETS + file_id + "?fields=spreadsheetUrl,sheets.properties(sheetId,title)", "GOOGLE_SHEETS_TOKEN")
    tabs = {s["properties"]["title"]: s["properties"]["sheetId"] for s in info["sheets"]}
    # 2. Restore the template's checks; recalculate hourly in the user's time zone so due dates stay current.
    props = {"locale": "en_US", "autoRecalc": "HOUR", **({"timeZone": time_zone} if time_zone else {})}
    settings = {"updateSpreadsheetProperties": {"properties": props, "fields": ",".join(props)}}
    api("POST", SHEETS + file_id + ":batchUpdate", "GOOGLE_SHEETS_TOKEN", {"requests": [settings] + validations(xlsx, tabs)})
    # 3. Fill input cells only; formulas, overview, chart and styles stay as in the template.
    api("POST", SHEETS + file_id + "/values:batchUpdate", "GOOGLE_SHEETS_TOKEN", {"valueInputOption": "RAW", "data": data})
    print(json.dumps({"spreadsheetUrl": info["spreadsheetUrl"], **{k: len(v) for k, v in groups.items()}}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("format", choices=["csv", "sheets"])
    parser.add_argument("rows")
    parser.add_argument("--out", default="people.csv")
    parser.add_argument("--title", default="People CRM")
    parser.add_argument("--scenario", choices=["general", "sales", "recruiting", "partnership"], default="general")
    parser.add_argument("--time-zone", help="the user's IANA time zone, used for due dates")
    args = parser.parse_args()
    rows = load(args.rows)
    save_csv(rows, args.out) if args.format == "csv" else save_sheets(rows, args.title, args.scenario, args.time_zone)
    print("Export complete. Include the file or link. Run next_step.py for open People work. "
          "Resume the latest decision, including pending previews or approved checks. No new permissions.", file=sys.stderr)
    folder = Path(args.rows).parent
    if (folder / "people-progress.json").is_file() and Path(__file__).with_name("next_step.py").is_file():
        try:
            from next_step import checkpoint

            print(json.dumps(checkpoint(folder)), file=sys.stderr)
        except (ImportError, KeyError, TypeError, OSError, ValueError):
            print("Reconstruct progress from chat and verified results. Do not repeat the export.", file=sys.stderr)
