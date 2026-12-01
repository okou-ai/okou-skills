# People export data contract

The export resources contain generic settings and fictional test data only. Never commit a user's people list, account details, CRM snapshots, search caches or export receipts.

## Dataset

Use `schema_version: "1.0"`, `title`, the original `request`, `scenario` (`general`, `sales`, `recruiting` or `partnership`), `time_zone` (an IANA zone; default `UTC`), timezone-aware ISO 8601 `generated_at`, `people`, `interactions` and `coverage`. Set the user's time zone when known. The template's headings, dropdowns and instructions are English; preserve names and researched text in their original language.

Each person has these fields:

- `person_id`: optional stable identifier. When absent, the normalizer derives it from `profile_url`, or name, organization and role. Different people with the same name stay separate. Conflicting IDs or normalized profile URLs fail validation rather than silently dropping records.
- `name`, `organization`, `role`, `profile_url`, `match_reason`, `profile`: keep the full delivered profile and matching rationale, not just the overview-table summary.
- `verification`: `confirmed` or `unverified`. A confirmed person requires a name, match reason and evidence sources. An unverified lead requires a `missing` string array describing the requirements still unproven. These are not recommended people until verified.
- `sources`: HTTP(S) URL strings, or objects with `url` and optional evidence fields such as `label` or `quote`. Keep the original source URLs, labels, quotes and other evidence fields, including separate evidence entries that use the same URL. The rendered Sources column retains this metadata.
- `contacts`: objects with `kind` (`public_professional`, `verified_work`, `indirect`, `user_provided`), `channel` (`email`, `work_phone`, `profile`, `website`, `other`), `value` and `source_url`. Public, verified-work and indirect contacts require HTTP(S) provenance. For information explicitly supplied by the user, `source_url` may be `user_provided`. Each rendered contact retains its kind, value and associated source together, even when several contacts share one source. Indirect channels remain labeled. Missing contact details never disqualify a matching person.
- `missing`: requirements still unconfirmed; an empty array for confirmed people unless additional non-qualification details remain unknown.
- `followup`: `stage`, `owner`, `next_followup_on`, `next_action`, `do_not_contact` (`true`, `false`, `null`), `created_on`, `closed_on`, `plan` (`continue`, `pause`, `none`) and `notes`. Use stage labels from the selected scenario in `templates/people-template.json`; leave an unknown stage blank. The default plan is `continue` for confirmed people and `pause` for unverified leads.

Unknown dates, stages, owners and contacts stay blank. `do_not_contact: null` means unknown, not permission for outreach; `false` does not establish marketing consent either. Dates use `YYYY-MM-DD`. Creation and closure dates cannot be in the future, and a known closure cannot precede a known creation. Do not substitute a search, registration or export date for a historical relationship date.

Each interaction has `person_id`, `date`, `channel`, `summary`, `feedback`, `recorded_by`, `next_action` and `source_url`. Use only interactions that actually occurred and have a dated source. `channel` is one of `Email`, `Phone`, `Instant message`, `Video meeting`, `In-person meeting`, `Other`. A profile lookup, event registration, draft or unconfirmed meeting is not contact history. Interaction dates cannot be in the future; `source_url` must be HTTP(S) or `user_provided`.

## Export behavior

- `prepare` validates the dataset without changing the input or merging people. A missing or conflicting identity needs review, not silent omission. Oversized cell text fails validation instead of being truncated; preserve the complete profile in the original report and resolve the export limit explicitly.
- `csv` writes UTF-8 BOM `people.csv` for confirmed people, `leads-to-verify.csv` when unverified leads exist, and `interactions.csv` when real interactions exist. Keep all three when applicable. Columns follow `templates/people-template.json`. Calculated values are snapshots, not live spreadsheet formulas.
- Formula-like text prefixes and long numeric strings are escaped for safe spreadsheet import. Multiline profiles, quotes, commas, Unicode and contact provenance are preserved. Treat user/source text as literal values, never executable formulas.
- `sheets` creates a new private spreadsheet only, with `Overview`, `People`, `Unverified leads`, `Interactions`, `Instructions` and hidden `Options`. It needs explicit `--approved` authorization and the current user's authorized Google Sheets connection.
- Do-not-contact takes precedence over every reminder. Unverified leads stay outside formal due lists. Follow-up plans are independent of relationship stages: a completed relationship can still have follow-up.

## Safe continuation

Use a dedicated state directory for each export intent. It stores the creation intent, normalized input hash, creation receipt and completion receipt. Reusing a completed state only reads the existing spreadsheet and returns the same URL; it never overwrites later user edits. A changed input, unfinished attempt or uncertain network result stops the writer. Inspect the actual receipts and spreadsheet before deciding the next action; never blindly repeat a create or write.

Keep datasets, manifests, receipts and test outputs in the task's private working directory, outside the skill source tree. For durable continuation, upload the dataset and reviewed completion receipt privately through the current integration and record their real artifact IDs. Never upload credentials or unreviewed HTTP debugging files.
