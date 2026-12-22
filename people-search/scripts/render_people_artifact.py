"""Render a local, read-only People page. No network access or source edits."""
import argparse
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "people-artifact-empty.html"
BLOCK = '<script id="okou-artifact-data" type="application/json">'
SCHEMA = "okou.people-sequence-artifact/v1"
VALID_STATUSES = {"On hold", "Ready", "In sequence", "Replied", "Positive", "OOO", "Bounced", "Paused"}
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
            require(isinstance(step, dict) and text(step.get("subject")) and text(step.get("body")), f"Step {n} needs subject and body.")
            require(type(step.get("step", n)) is int and step.get("step", n) == n, "Number steps consecutively from 1.")

    ids = set()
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
        require(row.get("currentStep", max(sent, default=0)) == max(sent, default=0), f"{where} has inconsistent currentStep.")
    return data


def identity_keys(row):
    """Shared articles and company links are evidence, not personal identifiers."""
    yield ("id", row["id"])
    if row.get("emailStatus") == "verified":
        yield ("email", row["email"].casefold())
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
    research = {"evidence", "links", "fields"}
    profile = research | {"id", "name", "role", "company", "location", "email", "emailStatus", "nextStep"}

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
        if patch.get("fields"):
            changed["fields"] = {**row.get("fields", {}), **patch["fields"]}
        if changed != row:
            row.update(changed)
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


def check_contacts(people, reports):
    """Check this delivery against local lookup results without embedding the reports."""
    require(isinstance(people, list) and isinstance(reports, list) and len(people) == len(reports),
            "Supply one email outcome per selected person.")
    for row, report in zip(people, reports):
        require(isinstance(row, dict) and isinstance(report, dict) and text(report.get("outcome"))
                and text(row.get("id")) and row["id"] == report.get("id"),
                "Email report IDs must match the selection in order.")
        indirect_map = report.get("indirect", {})
        direct_map = report.get("direct", {})
        require(isinstance(row.get("email", ""), str) and isinstance(report.get("email", ""), str)
                and isinstance(indirect_map, dict) and isinstance(direct_map, dict)
                and all(isinstance(k, str) for k in indirect_map)
                and all(isinstance(k, str) for k in direct_map),
                "Invalid email or lookup report.")
        indirect = {k.strip().casefold() for k in indirect_map}
        direct = {k.strip().casefold(): v for k, v in direct_map.items()}
        email = row.get("email", "").strip().casefold()
        require(not email or email not in indirect,
                f"{row['id']} has an indirect address. Put it in fields.")
        require(direct.get(email) not in ("invalid", "no_domain", "no_mail", "mismatch"),
                f"{row['id']} has an invalid or mismatched address.")
        if row.get("emailStatus") == "verified":
            require(email and email == report.get("email", "").strip().casefold(),
                    f"{row['id']} needs a matching direct email result.")


def handoff(data, refresh):
    if refresh:
        return "Verify changes and return to the current search. Do not enroll additions."
    if data.get("sequence"):
        return ("Verify the original page. For interactive work, reconcile review access and any approved monitoring "
                "with next_step.py. Drafts do not prove sends or authorize checks.")
    if not data["people"]:
        return "Report the gap and a specific search adjustment."
    if any(p["emailStatus"] == "verified" and p.get("status", "Ready") == "Ready" for p in data["people"]):
        return ("Interactive shortlist: after page verification, include recipients, reasons, an ask and specific "
                "follow-up days now (unless limited). If timing is settled, show first-email previews. Track multi-turn "
                "outreach handoffs with next_step.py once outreach begins.")
    return ("Interactive shortlist: check scope and holds. For indirect contacts only, name the intermediary "
            "and include a specific forwarding request now unless limited. No direct enrollment.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, help="UTF-8 people.json or changes.json for a refresh")
    parser.add_argument("--refresh-from", type=Path, help="Apply research changes to a cloned People page")
    parser.add_argument("--email-report", type=Path, help="Check new rows against a local contact report without making network requests")
    parser.add_argument("--out", type=Path, required=True, help="Output HTML file in a dedicated site folder")
    args = parser.parse_args()
    try:
        source = args.refresh_from or TEMPLATE
        require(args.out.resolve() not in (TEMPLATE.resolve(), source.resolve(), args.data.resolve())
                and (not args.email_report or args.out.resolve() != args.email_report.resolve()), "Choose a separate output file.")
        request = json.loads(args.data.read_text(encoding="utf-8-sig"))
        if args.email_report:
            require(isinstance(request, dict), "Expected a People page or changes.")
            check_contacts(request.get("add" if args.refresh_from else "people", []),
                           json.loads(args.email_report.read_text(encoding="utf-8-sig")))
        html = source.read_text(encoding="utf-8")
        require(html.count(BLOCK) == 1, "Expected one People data block.")
        start = html.index(BLOCK) + len(BLOCK)
        end = html.index("</script>", start)
        embedded = json.loads(html[start:end])
        report = {}
        if args.refresh_from:
            data = prepare(embedded)
            report = refresh(data, request)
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
