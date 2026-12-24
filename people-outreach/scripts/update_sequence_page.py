"""Validate and update #okou-artifact-data JSON inside a cloned People page. No network access."""
import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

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


def prepare(data):
    require(isinstance(data, dict) and data.get("schema") == SCHEMA, f"Expected schema {SCHEMA}")
    require(text(data.get("title")) and isinstance(data.get("people"), list), "Supply a title and a people array.")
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
        for n, step in enumerate(steps, 1):
            require(isinstance(step, dict) and text(step.get("subject")) and text(step.get("body")),
                    f"Step {n} needs subject and body.")
            require(type(step.get("step", n)) is int and step.get("step", n) == n,
                    "Number steps consecutively from 1.")

    ids = set()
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
        require(status is None or (isinstance(status, str) and status in VALID_STATUSES),
                f"{where} has an invalid status.")
        require(status != "Ready" or verdict == "verified", f"{where} needs a verified address for Ready.")

        sent = row.get("stepsSent", [])
        require(isinstance(sent, list) and all(type(n) is int and 1 <= n <= (len(steps) if steps else 1) for n in sent)
                and len(sent) == len(set(sent)), f"{where} has invalid or repeated sent steps.")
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


def reconcile_reviews(current, proposed):
    """Keep a verified draft, a future check and a stopped conversation distinct."""
    previous = {p["id"]: p for p in current.get("people", []) if isinstance(p, dict) and text(p.get("id"))}
    sequence = proposed.get("sequence") or {}
    for row in proposed["people"]:
        old = previous.get(row["id"], {})
        status = row.get("status")
        sent = row.get("stepsSent", [])
        pending = row.get("pendingDraftStep")
        checked = row.get("lastCheckedAt")
        if checked is not None:
            require(review_time(checked), f"{row['id']} needs a valid lastCheckedAt with UTC offset.")

        if status not in ("In sequence", "OOO") or row.get("doNotContact"):
            row.pop("nextDueAt", None)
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


def handoff(data):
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
        reconcile_reviews(embedded, data)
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
