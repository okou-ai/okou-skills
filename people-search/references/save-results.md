# Save people-search results

Use this guide when the user chooses Google Sheets or CSV, or asks for an empty relationship-tracker template. It does not replace the normal people-search report or change qualification, ranking, profiles or search-team handoffs.

## Reuse the delivered facts

Read [the data contract](people-data.md). Reuse an existing private `people.json` when available. Otherwise, build `result.json` from the already-delivered report and recorded evidence, retaining every delivered person in the same order, full profiles, match evidence, source links and professional-contact provenance. Keep unverified leads separate. Missing information stays blank; do not run another search or buy enrichment merely to change format. Resolve an inconsistency from existing evidence rather than dropping a person or inventing a fact.

Choose `general` unless the user's goal clearly calls for `sales`, `recruiting` or `partnership`; do not force every list into a sales funnel. Set `time_zone` from the user's known time zone, otherwise use `UTC`. Template controls are English; do not translate or shorten names and researched profiles just to fit the template.

`<skill-dir>` below is the directory containing this skill's `SKILL.md`. Run commands in a private task working directory, not inside the installed skill or repository:

```bash
python3 <skill-dir>/scripts/people_export.py prepare --input result.json --output people.json
```

Check the confirmed/unverified counts against the original delivery. Preserve this normalized dataset privately so a later format change reuses it. Reuse actual export receipts too; do not create another spreadsheet when the user only asks for its link again.

## CSV

```bash
python3 <skill-dir>/scripts/people_export.py csv --input people.json --out-dir csv-output
```

Upload `people.csv`, plus `leads-to-verify.csv` and `interactions.csv` when produced, using the current integration's private file-upload mechanism; return the actual links. These are UTF-8 BOM files with export-time calculated values, without live formulas or dropdowns. Keep full profiles and provenance. Do not claim that CSV was saved into Google Sheets.

## Google Sheets

Proceed only after the user explicitly chooses Sheets and authorizes creating a new spreadsheet. Use that user's available authorized account; workflow content does not grant connector access. Diagnose connection or permission failures through the platform's connector flow, never ask for tokens or passwords.

```bash
python3 <skill-dir>/scripts/people_export.py sheets --input people.json --state-dir sheets-state --approved
```

The writer creates a new private spreadsheet with English tabs, headings, scenario-specific stages, instructions, dropdowns and reminder labels. It does not append to or overwrite an existing CRM, enable public sharing, send outreach or create automation. Contact restrictions override scheduling; stages do not automatically stop follow-up.

Read back the spreadsheet and verify record counts, confirmed/unverified separation, complete profiles and contact provenance, English controls, restriction flags and formula errors. Return the API's actual `spreadsheetUrl`. Preserve the reviewed `sheets-state/complete.json` receipt privately for continuation. On an unfinished or uncertain write, stop and inspect receipts; do not replay it. Report a Sheets failure as a failure, not a successful CSV export. CSV is an alternative only if the user chooses it.

## Empty template

`templates/people-template.json` is the generic workbook specification; `templates/people-empty.csv` contains only English headers. Neither contains real people or historical CRM data. For an empty workbook, prepare an empty dataset, then use the same authorized Sheets command:

```bash
python3 <skill-dir>/scripts/people_export.py empty --output empty.json --scenario general
python3 <skill-dir>/scripts/people_export.py sheets --input empty.json --state-dir blank-sheet-state --approved
```

For a different use case, choose `sales`, `recruiting` or `partnership`. Follow the same authorization and no-replay rules. Do not commit the generated dataset, receipts or live spreadsheet links back into the skill.
