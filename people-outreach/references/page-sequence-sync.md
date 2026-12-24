# Sync outreach state to an existing People page

Update an existing private People page (created by `people-search`) in-place as outreach progresses, keeping its original layout, URL, and access permissions. If the user only provided a plain-text list with no People page, skip page updates cleanly.

## Core rules

- **Preview vs. active outreach:** When the user only wants copy previews, show the copy on the page without touching mailboxes, due dates, or monitoring.
- **Mailbox is the source of truth:** Reflect verified reality—keep scheduled checks (`nextDueAt`), verified open drafts awaiting review (`pendingDraftStep` + `lastCheckedAt`), and confirmed sends (`stepsSent`, `sentAtByStep`) distinct. Never infer a send from a preview, draft, review link, or missing draft, and never refresh `lastCheckedAt` on a failed check.
- **Keep private data out of HTML:** Exclude credentials, provider IDs, review URLs, internal notes, and raw replies from the page JSON.
- **Preserve history & opt-outs:** Edit only the affected contacts starting from the cloned `#okou-artifact-data` JSON. Keep past sends, replies, bounces, and `doNotContact: true`. Leave newly searched contacts outside the approved batch.
- **Let the script validate and reconcile:** `update_sequence_page.py` validates schemas, protects history, deduplicates activity entries, clears obsolete check dates or review prompts, and rejects stale writes. On a conflict, re-clone the latest page and reconcile without repeating mailbox actions.

## Preview without enrollment

For copy previews before any mailbox work:
- Set `sequence.previewOnly: true` with `approach`, `cadenceSummary`, `stopRules`, and `steps`, and set top-level `status` to `"Preview only"`.
- On each selected person, set `personalizedSubject`, `personalizedBody`, optional `previewStrategy`, and `variables` for follow-ups. Keep unverified/missing contacts `On hold` with no due dates, sends, drafts, or monitoring.
- Clear preview fields from withdrawn contacts (or set `sequence: null` to withdraw the entire preview). If a profile edit sets `previewNeedsReview: true`, recheck the copy and variables before clearing it.

## JSON fields to set

Start from the cloned `#okou-artifact-data` JSON and update only what changed. Use ISO 8601 timestamps with UTC offsets (leave unknown times absent).

- **Top-level:** `status` (e.g., `"Preview only"`, `"Plan ready"`, `"Daily checks on"`, `"Completed"`) and `subtitle` (verified state of applicable triggers or summary).
- **`sequence`:** Keep `null` until copy or timing is settled. When set, include `version`, `timeZone` (IANA), `approach`, `cadenceSummary`, `stopRules`, optional `sender`, and `steps` numbered from 1 (`step`, `name`, `dayLabel`, `delayDays`, `threading`: `"New thread"` or `"Same thread reply"`, `subject`, `body`). For a one-off, include only step 1.
- **Per person (`people[]`):**
  - `status`: `"Ready"` (eligible verified contact before sending), `"On hold"` (ineligible/unverified/not enrolled), `"In sequence"`, `"OOO"` (rendered as Out of office), `"Replied"`, `"Positive"` (explicit interest), `"Bounced"` (rendered as Delivery failed), or `"Paused"`.
  - **Sends:** Append each confirmed one-based step to `stepsSent` and record its timestamp in `sentAtByStep`.
  - **Scheduled check:** Set `nextDueAt` for active `In sequence` or `OOO` contacts (for `OOO`, use the later of the return date and agreed interval; omit if return date is unknown).
  - **Draft awaiting review:** Only after confirming an eligible open draft in the chosen mailbox, set `pendingDraftStep` to the next unsent step and `lastCheckedAt` to the check time. Clear `pendingDraftStep` if the draft is sent, removed, or invalidated (never recreate removed drafts).
  - **Outcomes & notes:** Set `replySummary` and known `repliedAtStep` on human replies, `oooNote` on out-of-office auto-replies, `bounceReason` on confirmed bounces, `doNotContact: true` on opt-outs, and plain-language `lastActivity` / `nextStep` / `nextSend` in the user's language.
  - **Activity log:** Confirmed sends come from `stepsSent`/`sentAtByStep`. For other confirmed outcomes, append short user-visible entries to `activity`: `{"type": "reply"|"ooo"|"bounce"|"note", "at": "...", "summary": "..."}` (omit `at` if unknown).

### Example after the first send

```json
{
  "schema": "okou.people-sequence-artifact/v1",
  "title": "Developer tutorial invitations",
  "status": "Daily checks on",
  "subtitle": "1 person · User reviews each email",
  "sequence": {
    "version": 1,
    "timeZone": "Asia/Shanghai",
    "approach": "Invite a paid tutorial",
    "cadenceSummary": "Day 1 and Day 4 in one thread",
    "stopRules": "Stop on human reply or bounce. Defer during leave.",
    "steps": [
      {"step": 1, "name": "Invitation", "dayLabel": "Day 1", "delayDays": 0, "threading": "New thread", "subject": "A paid tutorial on {{topic}}", "body": "Would you be open to a paid walkthrough building on your video about {{topic}}?"},
      {"step": 2, "name": "Offer a brief", "dayLabel": "Day 4", "delayDays": 3, "threading": "Same thread reply", "subject": "Re: A paid tutorial on {{topic}}", "body": "Would a short outline of the demo help you decide?"}
    ]
  },
  "people": [{
    "id": "p001",
    "name": "Example author",
    "email": "author@example.org",
    "emailStatus": "verified",
    "variables": {"topic": "release notes"},
    "stepsSent": [1],
    "sentAtByStep": {"1": "2026-12-18T09:00:00+08:00"},
    "nextDueAt": "2026-12-21T09:00:00+08:00",
    "status": "In sequence",
    "lastActivity": "Invitation sent on Dec 18",
    "nextStep": "Check for a reply before drafting",
    "nextSend": "Check Dec 21"
  }]
}
```

## Clone, update, and publish

Set `S` to the `people-outreach` skill or support directory, `D` to a private working folder (outside `$D/site`), and `ALIAS` to the approved People page alias.

1. Clone the live page and read `publicSlug` (`SLUG`) and `deploymentId` (`DEPLOYMENT`):

```bash
okou host clone "$ALIAS" "$D/current" --json
```

2. Read `#okou-artifact-data` from `$D/current/index.html`, apply only the verified outreach changes, and write `$D/people.json`.
3. Validate, embed, and capture a preview cover:

```bash
python3 "$S/scripts/update_sequence_page.py" "$D/people.json" \
  --from "$D/current/index.html" --out "$D/site/index.html"
okou host screenshot "$D/site" --out "$D/cover.png" --json
```

4. Inspect the cover and page to confirm the layout, audience, and states look right. Skip publishing if nothing changed; otherwise publish in-place:

```bash
okou host "$D/site" --site "$SLUG" --base-deployment "$DEPLOYMENT" --preview "$D/cover.png" --json
```

Verify `isActive`, visibility, and `previewImageUrl`, then return the exact `aliasUrl` (fallback `url`). On a deployment conflict, re-clone and reconcile without repeating mailbox writes.
