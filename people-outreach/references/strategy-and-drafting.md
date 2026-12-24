# Strategy, copy, and draft creation

Use this guide alongside [SKILL.md](../SKILL.md). Keep all outreach strictly draft-only—the user always reviews and sends every email.

## 1. Recommend recipients and settle timing

- **Who to recommend:** Highlight the strongest verified matches with specific reasons grounded in their work, a concrete ask, and a proposed schedule. If the user's goal isn't stated, frame a conditional suggestion without inventing commitments, budget, or credentials.
- **Verified emails:** Enroll contacts with validated professional emails (run `people-search` contact checks first if unverified). When an address is an agency, booking, or shared inbox, note who may read it and tailor the ask accordingly (e.g., a booking or forwarding request). Keep unverified addresses out of email batches until checked.
- **Timing decision:** Skip straight to [Offer first-email approaches](#2-offer-first-email-approaches) if the user already specified a one-off send or a complete schedule. Otherwise recommend one schedule (Day 1 = first send) and let the user accept, customize, choose first-email-only, or skip:

| Outreach goal | Example timing |
| --- | --- |
| Speaker invitation or expert question | Days 1 and 5 |
| Partnership or creator collaboration | Days 1, 4 and 9 |
| Sales prospecting or recruiting | Days 1, 4, 8 and 14 |
| Long decision cycle | Days 1, 7, 14 and 30 |

In Web, read `okou chat form --help` and use a single-field form (no default) so the user can decide in one click. Adapt the wording to the user's language and recommendation, save the schema in `$D/follow-up.json`, run `okou chat form --message "$QUESTION" --schema-file "$D/follow-up.json" --json`, and return the exact `actionUrl` on its own line (outside Web, ask in plain text):

```json
{
  "type": "object",
  "properties": {
    "emailTiming": {
      "type": "string",
      "title": "Which invitation plan should I preview?",
      "enum": ["Recommended plan (one follow-up on Day 5)", "First email only", "Customize timing", "Skip outreach"]
    }
  },
  "required": ["emailTiming"]
}
```

## 2. Offer first-email approaches

Once timing is settled, skip this step if the user already supplied copy or chose an angle. Otherwise propose distinct first-email approaches that genuinely fit the goal and evidence—don't pad weak options or invent triggers/offers just to hit a number. Keep the card focused on the first email (no timing or automation settings).

In Web (when `okou-options` is supported; check with `okou chat options --json` if unsure), include one inline `okou-options` fenced JSON block directly in the reply (outside Web, present the options in plain text). Keep previews concise (~60–100 words), localize labels/prefill text, highlight only verified personalization slots in `{{...}}`, omit `requestId`/`threadId`/`version`, and include one `confirm` action:

```okou-options
{
  "title": "First email",
  "options": [
    {"id": "rate-reel", "label": "Ask for rates", "description": "A short request for a quote.", "preview": "**Subject** Partnership with {{creator}}\n\nHi {{name}},\n\nCould you share your rate for one sponsored Reel?"}
  ],
  "actions": [
    {"type": "prefill", "label": "Suggest changes", "text": "For {{option}}, please adjust "},
    {"type": "confirm", "label": "Use this approach"}
  ]
}
```

## 3. Preview full copy and get approval

After an approach is chosen, show the actual personalized subject and body for every agreed step (same-thread replies for follow-ups, each adding a useful detail) and name the recipients. Preserve user-supplied copy, tone, and language.

- Ask explicitly to approve the copy and create first-step drafts. Copy approval alone does not authorize mailbox writes.
- If revising after sending has started, leave past sends intact, keep step numbers stable, and apply changes only to future steps.

## 4. Create first-step drafts

1. **Resolve the mailbox.** Read `okou mail --help` and check available Gmail/Outlook connections (`okou mail list`). If already selected, reuse it; if only one exists, use it and state the account; if multiple or none exist, ask the user before proceeding. Never guess a default. Read the chosen provider's skill before inspecting mail.
2. **Check scope & duplicates.** Use verified, in-scope addresses only; deduplicate and exclude opt-outs, bounces, and paused rows; inspect existing drafts/threads first. For >5 recipients needing custom research or attachments, prepare a 3–5 person sample first.
3. **Write quality copy.** Resolve all placeholders. Keep first emails brief (~60–120 English words or equivalent), grounded in a verifiable observation with a clear, easy ask. Avoid generic flattery, fabricated claims, artificial urgency, or filler. Include an opt-out where appropriate and verify any promised links.
4. **Create or reuse first drafts only.** Read `okou mail link --help` (and any batch review command in `okou mail --help`). Create one draft per recipient on the exact selected connection, reuse matching drafts, preserve user edits, and never send. Record provider draft/thread references privately.
5. **Sync and hand off.**
   - If follow-ups or tracking apply, save or reuse the private workflow ([references/followup-workflow.md](followup-workflow.md)) with triggers off before handing off.
   - Read back the verified open drafts and update the existing People page if present ([references/page-sequence-sync.md](page-sequence-sync.md)).
   - Generate the review URL via `okou mail link` (or the batch review command when available) and return it on its own line, along with drafted/skipped counts and a separate question on whether to enable monitoring if applicable.
