# Fill the People artifact

Use this guide to build a new private People page (`sequence: null`) from a settled shortlist, or to [refresh the list](#refresh-the-list) with new research findings. For outreach sequence and reply updates on an existing People page, use `people-outreach`.

Build `people.json` from the delivered shortlist (keep the bundled HTML template unchanged). Preserve scope and order, including people without email; report unconfirmed leads separately; use `people: []` for zero matches.

## Choose comparison columns

Use the user's language. Give `title` a short purpose without a count. Put the confirmed target persona and metric definitions in `persona`. Pick 1–3 short, comparable `tableColumns` that distinguish candidates (their first two values also appear on cards):

| Decision | Possible columns |
| --- | --- |
| Creators / KOLs | Platform, median views, rate / posting frequency |
| B2B buyers | Company, team size, recent signal |
| Investors | Firm, stage, check size |
| Technical hires / speakers | Focus area, key contribution / talk, scale |
| Local SMB leads | City, rating, review count |

Use consistent windows and units across rows, and reuse the same `fields` key names across people for the same type of fact so CSV exports stay clean.

## Map each person

- Give each person a stable `id`, known `name`, `role`, `company`, `location`, and specific `evidence` linking their work to the request. Add exact profile, work, and source URLs in `links` (the template renders platform icons automatically and exports all links in one `Links` column).
- Put extra structured facts in `fields` (flat text, numbers, or booleans; keep measured zeroes, omit unknowns). Use `notes` for gaps or caveats.
- Omit `match` unless a comparable 0–100 score preserves the delivered order.
- Put the person's best usable professional email in `email`—including a published business, booking, agency, or team contact when that is how they accept inquiries (note the channel type in `notes` if it is an agency or shared inbox). Set `emailStatus` to `verified` when validated for that contact, `unverified` for unchecked, unknown, or catch-all addresses, and `missing` only when no email is available (remove invalid addresses). Initially use `On hold` for unavailable, unverified, restricted, or opted-out contacts. `Ready` grants no permission to send.

### Fictional example

```json
{
  "schema": "okou.people-sequence-artifact/v1",
  "title": "Creators of Mandarin Tutorials on Developer Tools",
  "persona": [{"label": "Content requirement", "value": "Show how to use developer tools in Mandarin."}],
  "tableColumns": [
    {"key": "focus", "label": "Tutorial topic"},
    {"key": "subscribers", "label": "Subscribers", "align": "right"}
  ],
  "people": [{
    "id": "p001",
    "name": "Example Author",
    "role": "Technical tutorial author",
    "evidence": "Two Mandarin tutorials show how to generate release notes from commit history and plan fixes from an issue list.",
    "fields": {"focus": "Open-source collaboration", "subscribers": 82000, "featuredTutorial": "From Commit History to Release Notes"},
    "links": [{"label": "Channel", "url": "https://example.org/channel"}, {"label": "Tutorial", "url": "https://example.org/tutorial"}],
    "emailStatus": "missing",
    "status": "On hold"
  }],
  "sequence": null
}
```

## Refresh the list

For [continuous search](continuous-search.md#one-search-run), clone the latest private page and put only additions/updates in `$D/changes.json` (omit empty sections; exclude search briefs, exclusions, or raw provider data):

```json
{
  "add": [{
    "id": "p002", "name": "Example Instructor", "role": "Developer educator",
    "evidence": "Gave a public demo in Mandarin showing how to generate release notes.",
    "links": [{"url": "https://example.org/instructor"}],
    "fields": {"focus": "Developer tools"}, "nextStep": "Pending review. Not enrolled in the email sequence."
  }],
  "update": {
    "p001": {
      "evidence": "Published a third hands-on demo in Mandarin.",
      "links": [{"url": "https://example.org/tutorial-3"}],
      "fields": {"subscribers": 83000}
    }
  }
}
```

- New people need unused IDs, evidence, and source links; the script appends them as `On hold` (never auto-enrolled).
- Update existing people by exact ID with refreshed `evidence`, `links`, and changed `fields`/`role`/`company`/`location`. The script preserves notes/history, resets verified email on employer changes, and flags affected unsent previews or drafts (`previewNeedsReview`) for recheck in `people-outreach`.
- Mark a person's own homepage link with `"kind": "personal"` (leave shared papers/company sites unmarked), and separate multiple projects in `fields.system`/`project`/`projects` with commas or slashes. Omit fixed counts from titles/subtitles.

```bash
python3 "$S/scripts/render_people_artifact.py" "$D/changes.json" \
  --refresh-from "$D/current/index.html" --out "$D/site/index.html"
```

Check `skipped` IDs for collisions or namesakes. Skip publishing if `added` and `updated` are empty; otherwise continue below.

## Render and deliver

Set `S` to the `people-search` skill or support directory, `D` to a private working folder outside `site`, `TITLE` to the display title, and `SLUG` to a short lowercase site slug. For updates, clone first (`okou host clone "$ALIAS" "$D/current" --json`) and use the returned `publicSlug` and `deploymentId`. Keep only `index.html` in `$D/site`.

For a new page (or use `--refresh-from` above for updates):

```bash
python3 "$S/scripts/render_people_artifact.py" "$D/people.json" --out "$D/site/index.html"
okou host screenshot "$D/site" --out "$D/cover.png" --json
```

Inspect the cover and page, then publish:

```bash
# New private page:
okou host "$D/site" --site "$SLUG" --title "$TITLE" --preview "$D/cover.png" --json

# Update existing page in-place (preserving permissions and layout):
okou host "$D/site" --site "$SLUG" --base-deployment "$DEPLOYMENT" --preview "$D/cover.png" --json
```

Verify `isActive`, visibility, and `previewImageUrl`, then return the exact `aliasUrl` (fallback `url`). On a conflict, re-clone and reconcile before publishing.
