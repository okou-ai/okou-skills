# Save results

## CSV from a People page

When the user asks for a CSV of a People shortlist, use that page's own **Export CSV**. Clone the latest private page, open the local copy offline in a clean browser, and download from Shortlist with all filters cleared for the full list. Apply only requested filters and ordering for a subset. For plan or history exports use that view. Verify header, row count, order, status and source links against the requested view, then deliver the unchanged download privately. An empty selection stays empty. Do not rebuild the rows, switch to CRM columns or publish the page just to export.

## Google Sheets, explicit CRM exports or lists without a People page

Use this section when the user wants to manage the delivered people. If they did not say how, ask: a Google Sheet in their Google Drive, or a CSV file.

Start from our blank template and fill it with the people already delivered. Do not search again, change who qualifies or their order, or design a new layout.

- `templates/crm-template.xlsx`: the full English CRM workbook: Clients, Unverified leads, Interactions, a CRM Overview with due follow-ups, Instructions, dropdowns and formulas. Used for Google Sheets.
- `templates/crm-empty.csv`: the same columns as a header-only CSV.
- `scripts/save_crm.py`: copies the template and fills it with your rows.

`S` is this skill's folder. If these files are not available there, download them from `https://raw.githubusercontent.com/okou-ai/okou-skills/main/people-search/` into a work folder with the same `scripts/` and `templates/` layout, and use that folder as `S`.

## 1. Write rows.json

Keep `rows.json` in the active private task folder so the export can report outstanding work. Keep progress data out of the export.

Write a JSON array with one object per delivered person, in delivered order, keyed by the template's column headings. Take the values from the delivered results (in Team search, `$R/people-final.md`) and copy the text as is; for a long list, extract it with a short script rather than retyping it.

| Column | Value |
| --- | --- |
| `Client ID` | `P001`, `P002`, … in delivered order |
| `Contact name`, `Company / organization`, `Role` | As delivered |
| `Professional contact`, `Contact provenance` | The delivered contact and where it was published; blank when none was found |
| `Match evidence`, `Evidence sources` | Why they match, and the source links |
| `Full profile` | The person's full delivered entry |
| `Verification notes` | `Confirmed` |

Add the unconfirmed leads after them with `Record type` set to `Unverified` and `Verification notes` set to what is still missing; they go to the Unverified leads tab. Set `Do not contact` to `Yes` only when the results record that the person does not want this kind of contact. Leave the other columns, such as stage, owner, dates and follow-up, blank unless the user gave them, and never fill the calculated columns.

## 2. Save the chosen format

- **CSV**: run `python3 "$S/scripts/save_crm.py" csv rows.json --out people.csv`, then deliver `people.csv` with the current integration's `upload-file` command.
- **Google Sheets**: check that Google Drive and Google Sheets are connected with `okou connector status google-drive` and `okou connector status google-sheets`; if not, ask the user to connect them. Then run `python3 "$S/scripts/save_crm.py" sheets rows.json --title "<list name>" --scenario <general|sales|recruiting|partnership> --time-zone <user's IANA time zone>`, choosing the scenario from the user's purpose (`general` when unclear). It imports a copy of the template into the user's Drive as a private Google Sheet, restores the template's dropdowns and date checks that the import drops, and fills only the input columns, so the formulas, overview and styles stay as in the template. Return the printed `spreadsheetUrl`. If it stops after printing `Created`, give the user that link and the error instead of running it again.

Do not share the sheet, contact anyone or set up syncing. When the user later asks to add people or record progress, update the same sheet or file.

A request to save the list changes no outreach permissions. If an outreach decision was already open in the conversation, resume it via `people-outreach` in the same reply alongside the exported file or link.
