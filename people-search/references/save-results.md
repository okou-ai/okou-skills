# Save results

## CSV from a People page

When the user asks for a CSV of an existing People page, clone the page, open the local copy offline, and use its built-in **Export CSV** button (clear filters for the full shortlist, or apply only the requested filters/view). Verify the exported rows and deliver the file privately without rebuilding columns or republishing the page.

## Google Sheets or explicit CRM export

Use this section when the user wants a Google Sheet CRM in Drive, an explicit CRM CSV, or a spreadsheet for a list without a People page. If they didn't specify format, ask: Google Sheet or CSV.

Reuse the delivered people in their delivered order—do not search again or redesign the template. Use `$S` (this skill's folder; if unavailable locally, fetch `scripts/save_crm.py` and `templates/crm-empty.csv` / `crm-template.xlsx` from `https://raw.githubusercontent.com/okou-ai/okou-skills/main/people-search/`):

### 1. Build `rows.json`

Write a JSON array (one object per person in delivered order) keyed by template column headings:

| Column | Value |
| --- | --- |
| `Client ID` | `P001`, `P002`, … in delivered order |
| `Contact name`, `Company / organization`, `Role` | As delivered |
| `Professional contact`, `Contact provenance` | Delivered contact and source (blank if none) |
| `Match evidence`, `Evidence sources` | Why they match and source links |
| `Full profile` | Full delivered entry |
| `Verification notes` | `Confirmed` |

Append unconfirmed leads with `Record type: "Unverified"` and missing items in `Verification notes`. Set `Do not contact: "Yes"` only when recorded. Leave other columns blank unless provided; never fill calculated columns.

### 2. Run `save_crm.py`

- **CSV:** `python3 "$S/scripts/save_crm.py" csv rows.json --out people.csv`, then upload with the current integration's `upload-file`.
- **Google Sheets:** Verify `google-drive` and `google-sheets` connectors (`okou connector status ...`), ask to connect if missing, then run:
  ```bash
  python3 "$S/scripts/save_crm.py" sheets rows.json --title "<list name>" --scenario <general|sales|recruiting|partnership> --time-zone "<IANA time zone>"
  ```
  Return the printed `spreadsheetUrl` (if it fails after printing `Created`, return that link and the error rather than re-running).

Do not share the sheet, contact anyone, or set up syncing. Saving a list grants no outreach permission.
