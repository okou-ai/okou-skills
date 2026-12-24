"""Validate and update #okou-artifact-data JSON inside a cloned People page. No network access."""
import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

BLOCK = '<script id="okou-artifact-data" type="application/json">'
SCHEMA = "okou.people-sequence-artifact/v1"
VALID_STATUSES = {"On hold", "Ready", "In sequence", "Replied", "Positive", "OOO", "Bounced", "Paused"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and value.strip()


def review_time(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:\d\d)", value
    ):
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def prepare(data, *, source=False):
    require(isinstance(data, dict) and data.get("schema") == SCHEMA, f"Expected schema {SCHEMA}")
    require(text(data.get("title")) and isinstance(data.get("people"), list), "Supply a title and a people array.")
    revision = data.get("pageRevision", 0)
    require(type(revision) is int and revision >= 0, "Invalid page revision.")
    columns = data.get("tableColumns", [])
    require(isinstance(columns, list) and len(columns) <= 3, "Use up to 3 comparison columns.")
    keys = []
    for col in columns:
        require(isinstance(col, dict) and text(col.get("key")) and text(col.get("label")), "Each column needs key and label.")
        keys.append(col["key"].strip())
    require(len(keys) == len(set(keys)), "Duplicate comparison key.")

    sequence = data.get("sequence")
    steps = sequence.get("steps") if isinstance(sequence, dict) else None
    if sequence is not None:
        require(isinstance(steps, list) and steps, "Use sequence=null until there is a draft.")
        if not source and "timeZone" in sequence:
            try:
                ZoneInfo(sequence["timeZone"])
            except (ZoneInfoNotFoundError, TypeError, ValueError):
                raise ValueError("Use an IANA time zone for sequence.timeZone.") from None
        for n, step in enumerate(steps, 1):
            require(isinstance(step, dict) and text(step.get("subject")) and text(step.get("body")),
                    f"Step {n} needs subject and body.")
            require(type(step.get("step", n)) is int and step.get("step", n) == n,
                    "Number steps consecutively from 1.")

    ids, addresses = set(), set()
    for i, row in enumerate(data["people"], 1):
        where = f"Person {i}"
        require(isinstance(row, dict) and text(row.get("name")), f"{where} needs a name.")
        uid = row.setdefault("id", f"p{i:04}")
        require(text(uid) and uid not in ids, f"{where} needs a unique string id.")
        ids.add(uid)
        match = row.get("match")
        require(match is None or (type(match) in (int, float) and 0 <= match <= 100),
                f"{where} has an invalid match percentage.")
        fields = row.get("fields", {})
        require(isinstance(fields, dict) and all(not isinstance(v, (dict, list)) for v in fields.values()),
                f"{where} needs flat fields.")
        links = row.get("links", [])
        require(isinstance(links, list), f"{where} needs an array of links.")
        for link in links:
            url = link.get("url") if isinstance(link, dict) else None
            require(text(url), f"{where} has a link without a URL.")
            parts = urlsplit(url)
            require(parts.scheme in ("http", "https") and parts.hostname and parts.username is None,
                    f"{where} needs public HTTP(S) links without credentials.")

        email = row.get("email") or ""
        require(isinstance(email, str), f"{where} needs a single work email or an empty string.")
        row["email"] = email = email.strip()
        verdict = row.setdefault("emailStatus", "unverified" if email else "missing")
        require(verdict in (("verified", "unverified") if email else ("missing",)),
                f"{where} has inconsistent email and emailStatus.")
        status = row.get("status")
        if status == "Bounced" and email:
            row["emailStatus"] = "unverified"
        require(status is None or (isinstance(status, str) and status in VALID_STATUSES),
                f"{where} has an invalid status.")
        require(status != "Ready" or verdict == "verified", f"{where} needs a verified address for Ready.")

        if row.get("doNotContact"):
            require(status in ("On hold", "Paused", "Bounced", "Replied", "Positive"),
                    f"{where} must remain out of outreach after an opt-out.")
        if not source and email and (verdict == "verified" or status == "Bounced"):
            require(email.casefold() not in addresses, f"{where} repeats a direct email. Check the recipients.")
            addresses.add(email.casefold())

        sent = row.get("stepsSent", [])
        require(isinstance(sent, list) and all(type(n) is int and 1 <= n <= (len(steps) if steps else 1) for n in sent)
                and sent == list(range(1, len(sent) + 1)), f"{where} needs consecutive sent steps from 1.")
        if not source and row.get("nextDueAt") is not None:
            if status in ("Paused", "Bounced", "Positive", "Replied"):
                row.pop("nextDueAt")
            else:
                require(status in ("In sequence", "OOO") and review_time(row["nextDueAt"]),
                        f"{where} needs an active review with a valid ISO time and UTC offset in nextDueAt.")
        if not source and sequence and sequence.get("previewOnly"):
            require(not sent, "A preview-only page cannot contain sent steps.")
            if row.get("personalizedSubject") or row.get("personalizedBody"):
                require(text(row.get("personalizedSubject")) and text(row.get("personalizedBody")),
                        f"{where} needs both personalizedSubject and personalizedBody for preview.")
        activity = row.get("activity", [])
        require(isinstance(activity, list), f"{where} needs an activity array.")
        for event in activity:
            require(isinstance(event, dict) and event.get("type") in ("reply", "ooo", "bounce", "note")
                    and text(event.get("summary")) and ("at" not in event or text(event["at"])),
                    f"{where} has an invalid activity entry.")
            require(event["type"] == "note" or sent, f"{where} has an email outcome without a recorded send.")
        reply = row.get("repliedAtStep")
        require(reply is None or (type(reply) is int and reply in sent and row.get("status") in ("Replied", "Positive")),
                f"{where} needs a human reply tied to a sent step.")
        if row.get("status") in ("In sequence", "Replied", "Positive", "OOO", "Bounced"):
            require(sent, f"{where} has outreach activity without a recorded send.")
        if sent:
            require(row.get("status") in ("In sequence", "Replied", "Positive", "OOO", "Bounced", "Paused"),
                    f"{where} needs its recorded outreach status.")
        require(row.get("currentStep", max(sent, default=0)) == max(sent, default=0),
                f"{where} has inconsistent currentStep.")
    return data


def event_key(event):
    at = event.get("at")
    if at:
        try:
            at = datetime.fromisoformat(at.replace("Z", "+00:00"))
        except ValueError:
            pass  # Keep legacy text distinct. The page groups it under unknown time.
    return event["type"], at, event["summary"].strip()


def reconcile_activity(old, new):
    """Preserve outcomes shown on older pages and ignore retries in the appended tail."""
    history = old.get("activity", [])
    additions = new.get("activity", [])[len(history):]
    outcome = {"OOO": ("ooo", "oooNote"), "Replied": ("reply", "replySummary"),
               "Positive": ("reply", "replySummary"), "Bounced": ("bounce", "bounceReason")}
    past = outcome.get(old.get("status"))
    if past and not any(e["type"] == past[0] for e in history):
        kind, field = past
        summary = old.get(field) or old.get("lastActivity") or old["status"]
        incoming = [e["summary"] for e in additions if e["type"] == kind]
        if (past != outcome.get(new.get("status")) or incoming) and summary not in incoming:
            additions.insert(0, {"type": kind, "summary": summary})
    if additions:
        seen = {event_key(e) for e in history}
        new["activity"] = list(history)
        for event in additions:
            key = event_key(event)
            if key not in seen:
                new["activity"].append(event)
                seen.add(key)


def first_preview(page, row):
    """Resolve only the display copy available at the time of the first send."""
    if not page.get("sequence") or row.get("previewNeedsReview"):
        return None
    step = page["sequence"]["steps"][0]
    variables = {"First name": row["name"].split()[0], "Company": row.get("company", "")}
    if isinstance(row.get("variables"), dict):
        variables.update({k: v for k, v in row["variables"].items() if v not in ("", None)})

    def fill(match):
        value = variables.get(match[1])
        return match[0] if value in (None, "") else str(value)

    return {key: row.get("personalized" + key.title()) or re.sub(r"\{\{([^{}]+)\}\}", fill, step[key])
            for key in ("subject", "body")}


def preserve_preview(current, proposed, old, new):
    if 1 in old.get("stepsSent", []):
        if "firstEmailPreview" in old:
            new["firstEmailPreview"] = old["firstEmailPreview"]
        else:
            # Capture legacy previews only if the edit would actually change the copy.
            prior = first_preview(current, old)
            if prior != first_preview(proposed, new):
                new["firstEmailPreview"] = prior
    elif 1 in new.get("stepsSent", []):
        new["firstEmailPreview"] = first_preview(proposed, new)


def reconcile_review(current, proposed, old, row):
    """Keep a verified draft, a future check and a stopped conversation distinct."""
    sequence = proposed.get("sequence") or {}
    status = row.get("status")
    sent = row.get("stepsSent", [])
    pending = row.get("pendingDraftStep")
    checked = row.get("lastCheckedAt")
    if checked is not None:
        require(review_time(checked), f"{row['id']} needs a valid lastCheckedAt with UTC offset.")

    if pending is not None:
        require(type(pending) is int and pending > 0, f"{row['id']} needs a positive draft step.")
        if pending in sent or status not in ("Ready", "In sequence") or row.get("doNotContact"):
            row.pop("pendingDraftStep")
        else:
            require(checked and row["emailStatus"] == "verified" and not row.get("previewNeedsReview")
                    and not sequence.get("previewOnly") and pending <= len(sequence.get("steps", []))
                    and sent == list(range(1, pending)),
                    f"{row['id']} needs a checked draft for the next unsent step and a verified address.")
            row.pop("nextDueAt", None)
    if row.get("pendingDraftStep") and old.get("lastCheckedAt"):
        require(review_time(old["lastCheckedAt"]), f"{row['id']} has an invalid previous check time.")
        prior = datetime.fromisoformat(old["lastCheckedAt"].replace("Z", "+00:00"))
        latest = datetime.fromisoformat(checked.replace("Z", "+00:00"))
        changed = (pending != old.get("pendingDraftStep") or row["email"] != old.get("email")
                   or sequence.get("version") != (current.get("sequence") or {}).get("version"))
        require(latest > prior if changed else latest >= prior,
                f"{row['id']} needs fresh mailbox readback before review.")
    if (old.get("pendingDraftStep") != row.get("pendingDraftStep")
            or old.get("nextDueAt") and not row.get("nextDueAt")):
        for key in ("nextStep", "nextSend"):
            if old.get(key) == row.get(key):
                row.pop(key, None)


def check_update(current, proposed):
    """Reject stale replacements and reconcile confirmed changes before advancing the revision."""
    revision = current.get("pageRevision", 0)
    retry = "Re-read the latest page and reapply only the confirmed changes."
    require(proposed.get("pageRevision", 0) == revision, f"Stale page revision. {retry}")
    old_rows, new_rows = current["people"], proposed["people"]
    require([p["id"] for p in old_rows] == [p["id"] for p in new_rows],
            f"Shortlist IDs or order changed. {retry}")
    for old, new in zip(old_rows, new_rows):
        conflict = f"Would lose outreach history for {old['id']}. {retry}"
        require(set(old.get("stepsSent", [])) <= set(new.get("stepsSent", [])), conflict)
        if old.get("status") in ("Replied", "Positive", "Bounced", "Paused") or old.get("doNotContact"):
            require(old.get("stepsSent", []) == new.get("stepsSent", []),
                    f"Outreach stopped for {old['id']}. Reconcile any conflicting send separately.")
        if old.get("doNotContact"):
            require(new.get("doNotContact"),
                    f"Preserve the opt-out for {old['id']}.")
        if old.get("previewNeedsReview") and not old.get("stepsSent"):
            require(not new.get("stepsSent"), f"Review updated copy for {old['id']} first.")
            new.setdefault("previewNeedsReview", True)
        history = old.get("activity", [])
        require(new.get("activity", [])[:len(history)] == history, conflict)
        if old.get("sentAtByStep"):
            times = new.get("sentAtByStep")
            require(isinstance(times, dict) and isinstance(old["sentAtByStep"], dict)
                    and all(times.get(k) == v for k, v in old["sentAtByStep"].items()), conflict)
        if old.get("status") in ("Replied", "Positive"):
            require(new.get("status") in ("Replied", "Positive"), conflict)
        if old.get("status") == "Bounced":
            require(new.get("status") == "Bounced", conflict)
        if old.get("repliedAtStep") is not None:
            require(new.get("repliedAtStep") == old["repliedAtStep"], conflict)
        for field in ("replySummary", "bounceReason"):
            require(not old.get(field) or text(new.get(field)), conflict)
        reconcile_review(current, proposed, old, new)
        reconcile_activity(old, new)
        preserve_preview(current, proposed, old, new)
        if new.get("status") in ("Paused", "Bounced", "Positive", "Replied") and old.get("status") != new.get("status"):
            if old.get("nextStep") == new.get("nextStep"):
                new.pop("nextStep", None)
            if old.get("nextSend") == new.get("nextSend"):
                new.pop("nextSend", None)
        elif old.get("nextDueAt") and old["nextDueAt"] != new.get("nextDueAt") and old.get("nextSend") == new.get("nextSend"):
            new.pop("nextSend", None)
    if current != proposed:
        proposed["pageRevision"] = revision + 1


def handoff(data):
    if (data.get("sequence") or {}).get("previewOnly"):
        return "Verify the page preview only. Do not access mail or set up monitoring."
    if data.get("sequence"):
        return ("Verify the original page. For interactive work, reconcile review access and any approved monitoring "
                "with next_step.py. Drafts do not prove sends or authorize checks.")
    return "Verify the original page and continue the active outreach milestone with next_step.py."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, help="Updated UTF-8 people.json")
    parser.add_argument("--from", dest="source", type=Path, required=True, help="Cloned People page index.html")
    parser.add_argument("--out", type=Path, required=True, help="Output HTML file in a dedicated site folder")
    args = parser.parse_args()
    try:
        require(args.out.resolve() not in (args.source.resolve(), args.data.resolve()),
                "Choose a separate output file.")
        request = json.loads(args.data.read_text(encoding="utf-8-sig"))
        html = args.source.read_text(encoding="utf-8")
        require(html.count(BLOCK) == 1, "Expected one People data block.")
        start = html.index(BLOCK) + len(BLOCK)
        end = html.index("</script>", start)
        embedded = json.loads(html[start:end])
        require(isinstance(embedded, dict) and embedded.get("schema") == SCHEMA,
                f"Source page must embed {SCHEMA}.")
        data = prepare(request)
        check_update(prepare(embedded, source=True), data)
        payload = json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2).replace("<", "\\u003c")
        result = html[:start] + "\n" + payload + "\n  " + html[end:]
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(result, encoding="utf-8")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    people = data["people"]
    print(json.dumps({
        "file": str(args.out),
        "people": len(people),
        "verified": sum(p["emailStatus"] == "verified" for p in people),
        "contacted": sum(bool(p.get("stepsSent")) for p in people),
        "replied": sum(p.get("status") in ("Replied", "Positive") for p in people),
        "next": handoff(data),
    }))


if __name__ == "__main__":
    main()
