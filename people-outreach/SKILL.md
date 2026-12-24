---
name: people-outreach
description: >-
  Turn a People shortlist or People page into outreach recommendations, follow-up cadence choices, first-email strategy options, personalized copy previews, draft-only Gmail or Outlook emails, and reply/send monitoring, including short replies accepting, revising or skipping an outreach proposal.
---

# People Outreach

Turn a vetted shortlist (from `people-search`, a People page, or a user-provided list) into an outreach plan, draft-only emails in Gmail or Outlook, and optional reply/send tracking. Never send emails automatically, and never expand outreach scope without explicit approval.

## Main flow

Follow these four stages in order so the user settles **who & when → strategy → exact copy** before any mailbox step begins. Checking mailbox connections and resolving the sender account belong exclusively to Step 4 (`drafts-approved`).

1. **Recommend & choose cadence (`list-ready`).** Recommend the strongest verified recipients with specific reasons, one concrete ask, and proposed follow-up days (or honor list-only / copy-only / opt-out limits). Ask for the timing decision once (in Web, use the single-field `emailTiming` form).
2. **Choose first-email strategy (`timing-chosen`).** Once timing is settled, present 3–5 distinct first-email approaches (in Web, one inline `okou-options` block; otherwise plain text) and wait for the user's pick.
3. **Preview copy & get explicit approval (`approach-chosen`).** Show the actual personalized subject and body for every agreed step and name the recipients. Ask explicitly to approve copy and create first drafts.
4. **Create first drafts, sync page & activate monitoring (`drafts-approved` → `drafts-ready` → `checks-approved`).** Resolve the sender account, create or reuse first-step drafts only, save or reuse one private workflow for agreed follow-ups or requested tracking (new checks off), update the existing People page if present, return the review link, and ask separately about applicable checks. Skip workflow setup for a one-off without tracking.

- **Describe the next action.** A preview shows proposed copy. A scheduled check is when to look for replies. Only a verified, eligible mailbox draft needs the user's review. Use plain language such as “out of office” and distinguish a failed check from a missing reply.
- **Triggered email checks:** On a scheduled or `gmail-new-message` run, skip interactive setup and execute only [One check](references/followup-workflow.md#one-check) once on enrolled recipients. Never create or enable another workflow from a triggered run.
- **Stay on track:** A side request (such as exporting CSV/Sheets or answering a recurring-search question) changes only its own scope. Deliver or hand off the side request, then **resume the open outreach step in the same reply**. Never infer a new permission from a side request or from “continue”.
- **Read before writing:** Before creating drafts, workflows or triggers (especially on resume or after an uncertain write), make a separate read-only lookup first and wait for its result. Never batch a lookup with a write that depends on it.

### Quick references

| Stage / Need | Reference |
| --- | --- |
| Recommendations, `emailTiming` form, `okou-options` strategy card, copy preview & draft creation | [references/strategy-and-drafting.md](references/strategy-and-drafting.md) |
| Private follow-up workflow, schedule + scoped Gmail listener & `One check` execution | [references/followup-workflow.md](references/followup-workflow.md) |
| Update sequence, sends & replies on an existing People page in-place | [references/page-sequence-sync.md](references/page-sequence-sync.md) |

For page-only copy previews, follow [preview without enrollment](references/page-sequence-sync.md#preview-without-enrollment) with the current page and the `limited` milestone. Leave email lookup, mailbox actions and workflows out of this request.

## Track progress

For interactive multi-turn outreach, create or reuse a private campaign folder `D` outside any published site and set `S` to this skill directory. At the start of each outreach turn, run [scripts/next_step.py](scripts/next_step.py) with **one exact milestone** below (without `--done`) and act on its returned `pending` items **in this turn**, in dependency order:

```bash
python3 "$S/scripts/next_step.py" "$D" list-ready
```

- Use the latest confirmed milestone (for example, `drafts-approved` pre-queues `drafts-ready` so workflow setup, page sync and review link happen in the same turn after verifying drafts). Pass only the listed keys, never contact data.
- After an interruption or side request, omit the milestone (`python3 "$S/scripts/next_step.py" "$D"`) to read `people-progress.json` and reconcile with chat, the live page and mailbox readback. Use a fresh folder `D` for a new batch or unrelated list.
- Current user limits and opt-outs override old tasks. Neither a checkpoint nor “continue” grants permission. If the script is unavailable, follow the table directly.

| Evidence | Milestone and work due |
| --- | --- |
| Shortlist ready for outreach | `list-ready` → recommend specific verified recipients, why, a concrete ask and proposed follow-up days (frame an unstated goal conditionally). |
| Explicit limits, opt-out, copy-only or indirect-only | `limited` → reserved for explicit scope limits (list-only, research-only, copy-only, indirect-only, or opt-out); deliver only that scope and stop. |
| Timing settled, approach still open | `timing-chosen` → show 3–5 distinct first-email strategies with previews (`okou-options` in Web) now. |
| Approach selected or copy supplied | `approach-chosen` → preview personalized subject and body for every agreed step and request explicit copy + first-draft approval. |
| Copy and first drafts confirmed | `drafts-approved` → resolve the sender account and prepare or reuse first drafts only. Never send. Continue to `drafts-ready` in the same turn. |
| Drafts verified (even just one) | `drafts-ready` → save or reuse the private workflow (checks off) if applicable, update the existing People page, ask separately about monitoring, and return the review URL now. |
| Tracking only | `tracking-requested` → save or reuse a tracking-only workflow and ask for activation approval without writing drafts. |
| Checks authorized | `checks-approved` → inspect workflow and triggers first (read-only). Add only missing approved checks via `scripts/check_trigger.py`, verify both states, reconcile mail and sync the page now. |
| Manual refresh or first check | `refresh-requested` → reconcile drafts, sends, replies and bounces via mailbox readback and sync the existing page now. A refresh alone grants no drafting or monitoring permission. Confirmed sends supersede “draft”; human replies stop follow-up. |
| Any uncertain write | `uncertain` takes priority. Hold the uncertain write, read back first, then clear with `uncertain --done readback` before resuming. |

## Finish the turn

**Run `next_step.py` again before replying** on interactive outreach turns, marking only items verified or confirmed out of scope:

```bash
python3 "$S/scripts/next_step.py" "$D" drafts-ready --done workflow page
```

Any remaining `pending` item is still due **in this reply**: include the deliverable, execute the authorized action now, or state the exact blocker. Replace promises to do settled work later with the work itself. Stop only at a genuinely open user decision, a completed delivery, or an unverified blocker without looping.
