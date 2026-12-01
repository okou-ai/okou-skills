# Save the delivered people into the CRM template

The reusable template is the complete [English CRM workbook](../templates/crm-template.xlsx), not a field specification. Open it directly in Excel or upload it to Google Drive. It already contains the client database, interaction log, overview, chart, formulas, dropdowns, scenario choices and instructions. Exporting fills a new copy; it does not rebuild the workbook or overwrite an existing CRM.

## Reuse the saved result

Use the task's private `people.json`, created during research and preserved before delivery. Team search writes it together with `people-final.md`; single-agent work keeps it alongside `people.md`. If the file is no longer local, download its actual private artifact ID. Do not re-search, buy enrichment or reconstruct the final Markdown report to change format. If no structured result was retained, disclose the missing input rather than inventing a dataset.

The file retains the existing finder records in delivered order: `people` for confirmed people, `leads` with the unproven requirements, and `coverage`. Each confirmed record keeps its original identity, matching facts, excerpts and evidence sources, plus its stable `person_id`, full `profile` and sourced `contacts`. Contacts retain their kind, channel, value and source together. Missing contacts never remove a qualified person. Keep the full report too; the CRM does not replace it.

Optional task metadata is `title`, `scenario` (`general`, `sales`, `recruiting`, `partnership`) and IANA `time_zone` (default `UTC`). Choose from the user's purpose, not from guessed sales intent. The workbook's scenario selector remains editable. Optional `crm` fields use the workbook's English column headings; fill them only from explicit facts. Unknown owner, stage, amount, priority, contact restriction and historical dates stay blank. Lookup, registration, booking and export dates are not contact history. Only explicitly dated, sourced interactions belong in optional `interactions`.

## Load the bundled resources

`S` is the directory containing this skill's `SKILL.md`; work in the task's private output directory, not in the skill source. Installed packages already contain the workbook and helper. Only if those resources are absent in a raw-download task, fetch them into that task's skill directory:

```bash
mkdir -p "$S/scripts" "$S/templates"
B=https://raw.githubusercontent.com/okou-ai/okou-skills/main/people-search
for f in scripts/save_crm.py templates/crm-template.xlsx templates/crm-empty.csv; do curl -fsSL "$B/$f" -o "$S/$f"; done
```

## Save the chosen format

For CSV, run `python3 "$S/scripts/save_crm.py" csv --input people.json --out-dir csv-output`. Privately upload `people.csv` and, when produced, `leads-to-verify.csv` and `interactions.csv`; return their actual links. CSV preserves full profiles and provenance as literal text, with computed values as snapshots. It has no live formulas, chart or dropdowns.

For Google Sheets, proceed only after the user chooses and authorizes creating a new spreadsheet. Check the current authorized Google Drive and Google Sheets connectors with `okou connector status google-drive --json` and `okou connector status google-sheets --json`; both must be connected to the intended same Google account. Diagnose permissions through the platform's connector flow, never collect tokens or passwords. Then run:

```bash
python3 "$S/scripts/save_crm.py" sheets --input people.json --state-dir sheets-state --approved
```

The helper imports the committed workbook into a new private Google spreadsheet, restores the original XLSX dropdown/date/ID validation rules that Drive conversion drops, then fills only input cells using literal values. The rules are read from the workbook, not redefined as a second design. Template formulas, chart and styles remain in the copy. It does not share publicly, contact anyone or create synchronization. Do-not-contact overrides every reminder, unverified leads stay outside the formal due list, and relationship stages do not decide whether follow-up continues.

Read back counts, verification groups, full profiles, contact provenance, dropdowns and formula errors. Return the actual `spreadsheetUrl`; privately retain the dataset and reviewed completion receipt. The state directory binds the dataset and workbook hashes. A completed state returns the existing workbook by GET only; an unfinished or uncertain create/write stops for inspection, never automatic replay. Do not change the state directory merely to evade an unfinished attempt. Report a Sheets failure accurately; CSV is an alternative only when the user chooses it. Appending to or replacing an existing workbook requires a separate request and conflict handling.
