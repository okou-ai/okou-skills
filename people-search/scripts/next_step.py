"""Track unfinished interactive People work locally. This helper never grants permission."""
import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile


# One observed milestone -> evidence to check before handing off or replying.
TASKS = {
    "brief": {"matches": "Verify people against the brief. Continue to selected or no-matches."},
    "selected": {"contacts": "Reconcile public contact results or gaps for every selected person. Continue to contacts-checked."},
    "contacts-checked": {"delivery": "Prepare the list and private page when applicable.",
                         "decision": "With the list, include who to approach, why, the ask and concrete follow-up days. "
                                     "Give forwarding text for indirect routes. If timing is set, show first-email options. "
                                     "If the approach is chosen, include every email preview now. Honor limits."},
    "no-matches": {"gap": "Explain the gap and suggest one concrete adjustment."},
    "limited": {"result": "Deliver just the requested result. Honor limits and opt-outs."},
    "indirect-only": {"list": "Give the shortlist and name the intermediary.",
                      "intro": "Include a ready-to-forward request now. No direct enrollment."},
    "list-ready": {"list": "Deliver the shortlist and recommend specific people with reasons.",
                   "plan": "Include a concrete ask and proposed follow-up days. Offer accept, change or skip."},
    "timing-chosen": {"options": "When the angle is known, use approach-chosen. Otherwise show distinct first-email strategies with samples now."},
    "approach-chosen": {"preview": "Show personalized subject and body for each agreed step, including follow-ups.",
                        "approval": "Name recipients and request outstanding copy and first-draft approval."},
    "copy-approved": {"permission": "Check for a draft request. Ask only if missing and in scope. No write on copy approval alone."},
    "drafts-approved": {"sender": "Resolve the sender. If multiple accounts and none selected, ask and wait.",
                        "drafts": "Check scope and existing drafts. Prepare or reuse authorized first drafts. Never send. Complete drafts-ready in this same turn."},
    "drafts-ready": {"workflow": "After draft verification, save or reuse one private workflow for agreed follow-ups or tracking before review. Keep new checks off.",
                     "page": "After draft verification, update and verify the same People page if applicable.",
                     "activation": "Ask separately for outstanding monitoring approval if applicable. Never withhold review while waiting.",
                     "link": "Use okou mail link or batch-send for an actual review URL from existing drafts. Include it now even if monitoring is off."},
    "tracking-requested": {"workflow": "Save or reuse a tracking-only workflow. No drafts.",
                           "activation": "Propose specific checks and request activation approval."},
    "checks-approved": {"schedule": "Recheck approval. Reuse or enable only the authorized schedule and verify it.",
                        "listener": "Verify scoped Gmail replies independently on the same workflow. Add only if authorized, applicable and missing.",
                        "sync": "Reconcile actual sends and replies now. Update and verify the original page. Report both states."},
    "refresh-requested": {"mail": "Reconcile actual sends, replies and bounces. Apply stops first. No new automation.",
                          "page": "Sync and verify the original page now. Replace stale draft status for confirmed sends and replies."},
    "uncertain": {"readback": "Hold the uncertain write. Make a read-only call first. If unresolved, report the blocker. "
                               "After verification, run uncertain --done readback. Reuse every confirmed result. "
                               "For example, with an active timer and both checks approved, run checks-approved "
                               "--done schedule and add only the missing scoped listener."},
}


# Queue the whole stretch to the next decision before the first tool can interrupt it.
RUNS = (("brief", "selected", "contacts-checked"), ("drafts-approved", "drafts-ready"))
CHOICES = ("list-ready", "timing-chosen", "approach-chosen", "copy-approved", "drafts-approved")


def open_milestone(work, event):
    if event in ("limited", "no-matches"):
        # A later refresh must not bring back tasks the user closed.
        for key in list(work):
            if key not in (event, "uncertain"):
                del work[key]
    for run in RUNS:
        if event in run:
            i = run.index(event)
            for earlier in run[:i]:
                work.pop(earlier, None)
            for step in run[i:]:
                work.setdefault(step, list(TASKS[step]))
    # A prepared page still needs a decision until an actual delivery path takes over.
    if event in CHOICES or event in ("indirect-only", "drafts-ready", "tracking-requested"):
        for key in RUNS[0]:
            work.pop(key, None)
    # Suppress superseded questions, never infer a send, a trigger or a page update.
    if event in CHOICES or event == "drafts-ready":
        for earlier in CHOICES:
            if earlier == event:
                break
            work.pop(earlier, None)
    if event == "checks-approved":
        for key in ("drafts-ready", "tracking-requested"):
            if "activation" in work.get(key, []):
                work[key].remove("activation")


# Reaching a milestone is not a signal to end the turn.
HANDOFF = {
    "brief": "Continue to selected or no-matches.",
    "selected": "Continue to contacts-checked.",
    "contacts-checked": "Continue now to list-ready, indirect-only, limited or the next agreed decision.",
    "copy-approved": "If drafts were requested, continue to drafts-approved now.",
    "drafts-approved": "Continue to drafts-ready in this turn.",
    "uncertain": "Resume from the verified result only.",
}


def checkpoint(folder, event=None, done=(), site=None):
    path = folder / "people-progress.json"
    site_file = site or (folder / "site/index.html")
    state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"current": None, "work": {}}
    work = state["work"]
    if not isinstance(work, dict) or (work and state["current"] not in work) or any(
        key not in TASKS or not isinstance(items, list) or set(items) - TASKS[key].keys()
        for key, items in work.items()
    ):
        raise ValueError("Invalid checkpoint. Reconstruct from chat and verified results.")

    if event:
        if event == "contacts-checked":
            # Use the same page key as the other stages. It never resolves the decision.
            done = {"delivery" if key == "page" else key for key in done}
            if not site_file.is_file():
                done.discard("delivery")
        if set(done) - TASKS[event].keys():
            raise ValueError(f"Nothing changed. Run {event} without flags first. Available tasks: {json.dumps(TASKS[event])}")
        open_milestone(work, event)
        work[event] = [key for key in work.get(event, TASKS[event]) if key not in done]
        folder.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(mode="w", dir=folder, delete=False) as f:
            json.dump({"current": event, "work": work}, f)
        Path(f.name).replace(path)
    elif done:
        raise ValueError("Specify the milestone before checking off items.")

    current = event or state["current"]
    pending = {key: {item: TASKS[key][item] for item in items} for key, items in work.items() if items}
    result = {"pending": pending, "scope": "Verify evidence and permission independently."}
    if pending and (current not in ("limited", "no-matches") or current in pending):
        result["finish"] = ("Complete applicable work now. Run next_step.py again with the milestone and --done "
                            "plus verified keys. Include remaining previews, links and questions in this reply.")
    if not work:
        result["choose_confirmed_milestone"] = list(TASKS)
    elif current in ("limited", "no-matches"):
        result["pending"] = {current: pending[current]} if current in pending else {}
        if current in pending:
            result["next"] = next(iter(TASKS[current].values()))
    elif "uncertain" in pending:
        result["pending"] = {"uncertain": pending["uncertain"]}
        result["next"] = TASKS["uncertain"]["readback"]
    elif "checks-approved" in pending and (not event or event == "checks-approved" and not done):
        result["next"] = ("Read-only first. Inspect the workflow, existing triggers and approved mailbox. "
                          "Wait for results. Reuse existing drafts, workflow and triggers without recreating them. "
                          "Add only missing approved checks, then read back both states before syncing the page.")
    elif current == "contacts-checked" and "delivery" in work[current] and not site_file.is_file():
        result["next"] = (f"No local People page yet at {site_file}. Render and verify it (or pass --site <path> "
                          "if rendered elsewhere), then include its link with the list now. "
                          "For an existing verified page, an unavailable renderer or a format limit, continue directly "
                          "to list-ready, indirect-only or limited as appropriate.")
    elif current == "contacts-checked" and "decision" in work[current] and "delivery" not in work[current]:
        result["next"] = HANDOFF[current]
    elif not work[current]:
        result["next"] = HANDOFF.get(current, "Reconcile outstanding work before delivering the result.")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Private campaign folder outside the site")
    parser.add_argument("event", nargs="?", choices=TASKS)
    parser.add_argument("--done", nargs="*", help="Verified task keys. Omit keys to inspect without checking off work.")
    parser.add_argument("--site", type=Path, help="Rendered People page HTML path when outside <folder>/site/index.html")
    args = parser.parse_args()
    try:
        if args.done == []:
            # A missing key cannot certify the milestone or change the stored plan.
            result = checkpoint(args.folder, site=args.site)
            if args.event:
                result["choose_verified_keys"] = list(TASKS[args.event])
        else:
            result = checkpoint(args.folder, args.event, args.done or (), site=args.site)
        print(json.dumps(result))
    except (KeyError, TypeError, OSError, ValueError) as exc:
        parser.error(str(exc))
