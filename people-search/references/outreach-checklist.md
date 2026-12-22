# Outreach progress checklist

Use `scripts/next_step.py` only for multi-turn interactive outreach, draft review, or follow-up monitoring after a shortlist is ready (including resuming across interruptions or side requests such as CSV export or recurring-search questions). Skip it on plain initial searches, triggered runs, quick individual lookups, and standalone questions.

## Check pending outreach work

When entering or resuming interactive outreach, run `scripts/next_step.py` first and use its returned `pending` tasks as the completion check. A successful page update, CSV export, or draft completes only its own step. Act on the returned `pending` items **in this turn**, following dependencies in order. Stop only after delivering the requested result, presenting a genuinely unresolved choice, or reporting a blocker.

Create or reuse a private campaign folder `D` outside the published site. Set `S` to this skill directory. Call [next_step.py](../scripts/next_step.py) with **one exact milestone** below, without flags. Read the task keys it returns before marking anything complete. For example, once both the copy and the request to create first drafts are confirmed:

```bash
python3 "$S/scripts/next_step.py" "$D" drafts-approved
```

- Use the latest confirmed milestone. For example, `drafts-approved` queues `drafts-ready` so workflow setup, page sync and review happen in this turn after verifying the drafts. Skip settled choices. Use `approach-chosen` when both timing and angle are known. Pass only the listed keys, never contact data.
- After interruption, omit the milestone to read `people-progress.json`. Reconcile with chat, the current page and live results. If missing, reconstruct from that evidence and run the current milestone. Use a fresh folder for each new batch, changed plan or separate refresh.
- Current limits and pauses override old tasks. Neither a checkpoint nor “continue” grants permission. If the helper is unavailable, follow the table directly.
- **Read before writing.** On setup or recovery, make a separate read-only call for the relevant drafts, workflow and triggers. Wait for its result. Never batch a lookup with a write that depends on it. If a prior write is uncertain, hold that operation until verified.

| Evidence | Milestone and work due |
| --- | --- |
| List ready for outreach | `list-ready` → [propose](../scenarios/outreach-drafting.md#what-to-do-with-the-list) specific recipients, why, an ask and concrete follow-up days alongside the list. Frame an unstated goal conditionally. |
| Explicit limits, opt-out, copy-only or indirect-only | `limited` → deliver only what was requested (list, research, copy preview, or ready-to-forward indirect text). No direct enrollment or mailbox writes. |
| Timing settled, approach still open | `timing-chosen` → [show first-email strategies with previews](../scenarios/outreach-drafting.md#offer-a-strategy-in-chat) now. |
| Approach selected or copy supplied | `approach-chosen` → [preview personalized copy](../scenarios/outreach-drafting.md#turn-the-chosen-approach-into-a-plan) for every agreed step and request explicit copy and first-draft approval. |
| Copy and first drafts confirmed | `drafts-approved` → resolve the sender and [prepare only first drafts](../scenarios/outreach-drafting.md#prepare-only-the-requested-drafts). Never send. |
| Drafts verified, even just one | `drafts-ready` → keep agreed follow-ups. [Save or reuse the workflow](outreach-workflow.md#save-the-workflow) if applicable, update the page and include the separate activation question with the review link. |
| Tracking only | `tracking-requested` → prepare tracking and ask for activation without writing drafts. |
| Checks authorized | `checks-approved` → [inspect each trigger](outreach-workflow.md#enable-checks) first. After readback, complete missing approved checks, verify and sync now. Reuse an active timer. |
| Manual refresh or first check | `refresh-requested` → [check actual sends and replies](outreach-workflow.md#one-check) and update the same page. Report verified state. A confirmed send supersedes “draft”. A confirmed human reply ends follow-up for that person. |
| Any uncertain write | `uncertain` takes priority. Read back before retrying. If unresolved, hold that write and explain the gap. |

A side request changes only its own scope. Deliver the export or acknowledge the search preference, then **include the outstanding result in the same reply**. Declining recurring search leaves the invitation open. With timing settled, show first-email options. With the approach selected, include every agreed email preview. With checks approved, recover missing checks and update the page. Never infer a new authorization from a side request.

## Finish the turn

**Run the progress check again before replying** on turns using `next_step.py`. Mark only the items verified or confirmed out of scope. For example, after saving the workflow and verifying the page:

```bash
python3 "$S/scripts/next_step.py" "$D" drafts-ready --done workflow page
```

This leaves the activation question and review link due **in the same reply**. For each remaining item, include the deliverable, perform the authorized action now or name the actual blocker. Replace offers to do settled work later with the work itself. Stop at the first open decision. Leave failed operations pending without looping.
