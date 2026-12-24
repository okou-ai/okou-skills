"""Render a local, read-only People page. No network access or source edits."""
import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "people-artifact-empty.html"
BLOCK = '<script id="okou-artifact-data" type="application/json">'
SCHEMA = "okou.people-sequence-artifact/v1"
VALID_STATUSES = {"On hold", "Ready", "In sequence", "Replied", "Positive", "OOO", "Bounced", "Paused"}
PERSONAL_PROFILE_LABELS = {
    "personal site", "personal website", "personal homepage", "personal profile", "research profile",
    "professional profile", "professional bio", "bio", "homepage", "website", "个人主页", "个人网站",
}
GITHUB_RESERVED = {
    "about", "apps", "blog", "collections", "contact", "enterprise", "events",
    "explore", "features", "issues", "join", "login", "marketplace", "new",
    "notifications", "orgs", "pricing", "pulls", "search", "security",
    "settings", "signup", "site", "sponsors", "topics", "trending",
}
X_RESERVED = {
    "compose", "explore", "hashtag", "home", "i", "intent", "login",
    "messages", "notifications", "privacy", "search", "settings", "share",
    "signup", "tos",
}
INSTAGRAM_RESERVED = {
    "about", "accounts", "developer", "direct", "explore", "legal", "p",
    "reel", "reels", "stories", "tags", "tv",
}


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
            require(isinstance(step, dict) and text(step.get("subject")) and text(step.get("body")), f"Step {n} needs subject and body.")
            require(type(step.get("step", n)) is int and step.get("step", n) == n, "Number steps consecutively from 1.")

    ids, addresses = set(), set()
    for i, row in enumerate(data["people"], 1):
        where = f"Person {i}"
        require(isinstance(row, dict) and text(row.get("name")), f"{where} needs a name.")
        uid = row.setdefault("id", f"p{i:04}")
        require(text(uid) and uid not in ids, f"{where} needs a unique string id.")
        ids.add(uid)
        match = row.get("match")
        require(match is None or (type(match) in (int, float) and 0 <= match <= 100), f"{where} has an invalid match percentage.")
        fields = row.get("fields", {})
        require(isinstance(fields, dict) and all(not isinstance(v, (dict, list)) for v in fields.values()), f"{where} needs flat fields.")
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
        require(verdict in (("verified", "unverified") if email else ("missing",)), f"{where} has inconsistent email and emailStatus.")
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
        require(row.get("currentStep", max(sent, default=0)) == max(sent, default=0), f"{where} has inconsistent currentStep.")
    return data


def identity_keys(row):
    """Shared articles and company links are evidence, not personal identifiers."""
    yield ("id", row["id"])
    if row.get("emailStatus") == "verified" or (row.get("status") == "Bounced" and row.get("email")):
        yield ("email", row["email"].casefold())
    # An initial and surname alone cannot identify a person. Limit this
    # extra check to the same explicitly personal profile, never a shared paper.
    parts = row["name"].casefold().split()
    for link in row.get("links", []):
        label = str(link.get("label") or link.get("title") or "").strip().casefold()
        if len(parts) >= 2 and (link.get("kind") == "personal" or label in PERSONAL_PROFILE_LABELS):
            url = urlsplit(link["url"])
            yield ("profile", (url.hostname or "").removeprefix("www."), url.path.rstrip("/"),
                   url.query, parts[0][0], parts[-1])
    urls = [link["url"] for link in row.get("links", [])]
    for url in [row.get("linkedin"), *urls]:
        if not text(url):
            continue
        parts = urlsplit(url.strip())
        host = (parts.hostname or "").lower().removeprefix("www.")
        path = parts.path.rstrip("/")
        if (host == "linkedin.com" or host.endswith(".linkedin.com")) and re.fullmatch(r"/in/[^/]+", path):
            yield ("linkedin.com", path.casefold())
        elif host in ("youtube.com", "tiktok.com") and re.fullmatch(r"/@[^/]+", path):
            yield (host, path.casefold())
        elif host == "youtube.com" and re.fullmatch(r"/channel/[^/]+", path):
            yield (host, path)
        elif host == "github.com" and re.fullmatch(r"/[^/]+", path) and path[1:].casefold() not in GITHUB_RESERVED:
            yield ("github.com", path.casefold())
        elif host in ("x.com", "twitter.com") and re.fullmatch(r"/@?[^/]+", path):
            handle = path[1:].lstrip("@").casefold()
            if handle and handle not in X_RESERVED:
                yield ("x.com", f"/{handle}")
        elif host == "instagram.com" and re.fullmatch(r"/[^/]+", path) and path[1:].casefold() not in INSTAGRAM_RESERVED:
            yield ("instagram.com", path.casefold())


def refresh(data, changes):
    """Apply reviewed research to the latest page without enrolling recipients."""
    require(isinstance(changes, dict) and changes.keys() <= {"add", "update"}, "Expected add and/or update.")
    additions, updates = changes.get("add", []), changes.get("update", {})
    require(isinstance(additions, list) and isinstance(updates, dict), "Use an add array and updates keyed by ID.")
    by_id = {row["id"]: row for row in data["people"]}
    report = {"added": [], "updated": [], "skipped": []}
    research = {"evidence", "links", "fields", "role", "company", "location"}
    profile = research | {"id", "name", "email", "emailStatus", "nextStep"}

    for item in [*updates.values(), *additions]:
        require(isinstance(item, dict) and text(item.get("evidence")) and isinstance(item.get("links"), list)
                and item["links"], "Every change needs evidence and a source link.")
        require(isinstance(item.get("fields", {}), dict), "Use a fields object.")

    for uid, patch in updates.items():
        require(uid in by_id and patch.keys() <= research, "Update only research on a known person.")
        row = by_id[uid]
        links = list(row.get("links", []))
        for link in patch["links"]:
            require(isinstance(link, dict) and text(link.get("url")), "Supply a source URL.")
            if not any(old["url"] == link["url"] for old in links):
                links.append(link)
        changed = {**row, "evidence": patch["evidence"], "links": links}
        for key in ("role", "company", "location"):
            if key in patch:
                require(text(patch[key]), f"Supply a confirmed {key}.")
                changed[key] = patch[key]
        if patch.get("fields"):
            changed["fields"] = {**row.get("fields", {}), **patch["fields"]}
        if changed != row:
            # A new source alone leaves the copy valid. Changed facts require a fresh review.
            facts_changed = any(row.get(k) != changed.get(k) for k in research - {"links"})
            if changed.get("company") != row.get("company") and row.get("emailStatus") == "verified":
                changed["emailStatus"] = "unverified"
                if row.get("status", "Ready") == "Ready":
                    changed["status"] = "On hold"
            if facts_changed and data.get("sequence") and not row.get("stepsSent"):
                changed["previewNeedsReview"] = True
            row.update(changed)
            if facts_changed and row.get("pendingDraftStep"):
                # The original draft stays in the mailbox until it can be checked against the new facts.
                for key in ("pendingDraftStep", "nextStep", "nextSend"):
                    row.pop(key, None)
                row["previewNeedsReview"] = True
            report["updated"].append(uid)

    seen = {key for row in data["people"] for key in identity_keys(row)}
    for row in additions:
        require(row.keys() <= profile and text(row.get("id")), "Add a profile with a stable ID and no outreach state.")
        row["status"] = "On hold"
        prepare({"schema": SCHEMA, "title": data["title"], "people": [row]})
        keys = set(identity_keys(row))
        if seen.intersection(keys):
            report["skipped"].append(row["id"])
            continue
        seen.update(keys)
        data["people"].append(row)
        report["added"].append(row["id"])
    return report


def handoff(data, refresh):
    if refresh:
        return "Verify changes and return to the current search. Do not enroll additions."
    if data.get("sequence"):
        return ("Verify the original page. Manage outreach updates, review links and monitoring "
                "through people-outreach. Drafts do not prove sends or authorize checks.")
    if not data["people"]:
        return "Report the gap and a specific search adjustment."
    if any(p["emailStatus"] == "verified" and p.get("status", "Ready") == "Ready" for p in data["people"]):
        return ("Interactive shortlist: verify the page, deliver the exact URL with coverage notes, "
                "and continue into people-outreach Step 1 (recipient recommendation and timing choice) "
                "unless the user opted out of outreach.")
    return ("Interactive shortlist: verify the page and note holds or indirect channels. "
            "No direct email enrollment.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, help="UTF-8 people.json or changes.json for a refresh")
    parser.add_argument("--refresh-from", type=Path, help="Apply research changes to a cloned People page")
    parser.add_argument("--out", type=Path, required=True, help="Output HTML file in a dedicated site folder")
    args = parser.parse_args()
    try:
        source = args.refresh_from or TEMPLATE
        require(args.out.resolve() not in (TEMPLATE.resolve(), source.resolve(), args.data.resolve()),
                "Choose a separate output file.")
        request = json.loads(args.data.read_text(encoding="utf-8-sig"))
        html = source.read_text(encoding="utf-8")
        require(html.count(BLOCK) == 1, "Expected one People data block.")
        start = html.index(BLOCK) + len(BLOCK)
        end = html.index("</script>", start)
        embedded = json.loads(html[start:end])
        report = {}
        if args.refresh_from:
            data = prepare(embedded, source=True)
            report = refresh(data, request)
            if report["added"] or report["updated"]:
                data["pageRevision"] = data.get("pageRevision", 0) + 1
            prepare(data)
        else:
            require(embedded.get("people") == [], "Use the empty template.")
            data = prepare(request)
        payload = json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2).replace("<", "\\u003c")
        result = html[:start] + "\n" + payload + "\n  " + html[end:]
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(result, encoding="utf-8")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    people = data["people"]
    print(json.dumps({"file": str(args.out), "people": len(people), **report,
                      "next": handoff(data, args.refresh_from),
                      "verified": sum(p["emailStatus"] == "verified" for p in people),
                      "contacted": sum(bool(p.get("stepsSent")) for p in people)}))


if __name__ == "__main__":
    main()
