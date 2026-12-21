#!/usr/bin/env python3
"""Resolve work email for selected public identities. No outreach or paid retries.

  python3 work_emails.py --shortlist COUNT [--direct-only] contacts.json [checks.json]
  python3 work_emails.py selected.json [checks.json]

For a shortlist, check published contacts and resolve missing individual emails
in one pass. Use the public identity fields described in references/tool-evidence.md.

selected.json is an array of {name, domain, emails?, linkedinUrl?}. Include only
confirmed current employers and optional public linkedin.com/in/ profile URLs.
Optional published addresses stay local and must have been checked by
check_emails.py. Pass its JSON output as checks.json.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import re
import time
from urllib.parse import urlparse

import check_emails
from check_emails import EMAIL, READER, WAIT, call, okou, running

BATCH, FALLBACK = "work_email_batch", "contact_enrich"
BATCH_WAIT = 600  # Even the initial batch can take over six minutes.
DOMAIN = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")
LINKEDIN_PATH = re.compile(r"^/in/[^/]+/?$")
UNRESOLVED = {"miss", "unknown", "catch_all", "invalid", "mismatch"}
REJECTED = {"invalid", "no_domain", "no_mail"}
SHARED = re.compile(
    r"^(?:info|contact|hello|team|office|support|press|media|pr|admin|sales|help|"
    r"business|inquiries|enquiries|partnerships?|bookings?|collabs?|management|"
    r"mgmt|agency|agent|marketing|sponsorships?|general)(?:[+._-]|@)", re.I
)


def valid_linkedin_url(value):
    if not isinstance(value, str) or len(value) > 500:
        return None
    cleaned = value.strip()
    parsed = urlparse(cleaned)
    if (
        parsed.scheme != "https"
        or parsed.netloc.lower() not in ("linkedin.com", "www.linkedin.com")
        or not LINKEDIN_PATH.fullmatch(parsed.path)
        or parsed.params
        or parsed.query
        or parsed.fragment
    ):
        return None
    return cleaned


def selected(rows):
    """Validate all inputs before spending. Merge duplicate public identities."""
    if not isinstance(rows, list):
        raise ValueError("Expected an array of selected people")
    people = {}
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or set(row) - {"name", "domain", "emails", "linkedinUrl"}:
            raise ValueError(f"Unexpected fields at index {i}")
        name, domain, emails = row.get("name"), row.get("domain"), row.get("emails", [])
        raw_linkedin = row.get("linkedinUrl")
        if not isinstance(name, str) or not isinstance(domain, str) or not isinstance(emails, list):
            raise ValueError(f"Expected name, domain and optional list of emails at index {i}")
        name, domain = " ".join(name.split()), domain.strip().lower()
        if not name or len(name) > 400 or "@" in name or len(domain) > 253 or not DOMAIN.fullmatch(domain):
            raise ValueError(f"Invalid identity at index {i}")
        linkedin = None
        if raw_linkedin is not None:
            linkedin = valid_linkedin_url(raw_linkedin)
            if linkedin is None:
                raise ValueError(f"Invalid linkedinUrl at index {i}")
        person = people.setdefault((name.casefold(), domain), {"name": name, "domain": domain, "emails": []})
        if linkedin is not None:
            existing = person.get("linkedinUrl")
            if existing is not None and existing.rstrip("/").lower() != linkedin.rstrip("/").lower():
                raise ValueError(f"Conflicting linkedinUrl at index {i}")
            person["linkedinUrl"] = existing or linkedin
        for email in emails:
            if not isinstance(email, str) or not EMAIL.fullmatch(email):
                raise ValueError(f"Invalid published address at index {i}")
            person["emails"].append(email.lower())
    return list(people.values())


def supports_final_followup(description):
    """An older catalog only supports the first individual follow-up."""
    try:
        prop = json.loads(description)["inputSchema"]["properties"]["fallbackFrom"]
        return FALLBACK in prop.get("enum", [])
    except (KeyError, TypeError, ValueError):
        return False


def supports_linkedin_url(description):
    """Older catalogs exposed linkedinUrl only for profile lookups, not work-email follow-ups."""
    if not supports_final_followup(description):
        return False
    try:
        return "linkedinUrl" in json.loads(description)["inputSchema"]["properties"]
    except (KeyError, TypeError, ValueError):
        return False


def lookup(tool, payload, size):
    """Only refresh a saved job. Preserve its ID if the wait or a read fails."""
    answer = call(tool, payload)
    deadline = time.monotonic() + (BATCH_WAIT if tool == BATCH else WAIT)
    while running(answer):
        job = answer["jobId"]
        if time.monotonic() >= deadline:
            return [{"status": "pending", "jobId": job}] * size
        time.sleep(3 if tool == FALLBACK else 15)
        answer = call(READER, {"jobId": job}, "--refresh")
        if not isinstance(answer, dict) or answer.get("jobId") != job:
            return [{"status": "read_failed", "jobId": job}] * size
    failed = [{"status": "error"}] * size
    if not isinstance(answer, dict) or answer.get("status") != "done":
        return failed
    try:
        result = answer["result"]
        if not 200 <= result["status"] < 300:
            return failed
        rows = result["body"]["results"]
    except (KeyError, TypeError):
        return failed
    if not isinstance(rows, list):
        return failed
    by_index = {}
    for row in rows:
        if not isinstance(row, dict): continue
        index = row.get("index")
        if type(index) is int and 0 <= index < size:
            by_index[index] = row if index not in by_index else {"status": "error"}
    return [by_index.get(i, failed[i]) for i in range(size)]


def apply(person, stage, row, statuses, indirect, used):
    status = row.get("status")
    if not isinstance(status, str) or status not in UNRESOLVED | {"valid", "pending", "read_failed"}:
        status = "error"
    if status == "valid":
        address = row.get("email")
        if not isinstance(address, str) or not EMAIL.fullmatch(address):
            status = "error"
        elif address.lower().split("@")[1] != person["domain"]:
            status = "mismatch"
        elif statuses.get(address.lower()) in REJECTED:
            status = "invalid"
        elif address.lower() in used:
            status = "mismatch"
        elif address.lower() in indirect or SHARED.match(address):
            person.setdefault("indirect", {})[address.lower()] = "valid"
            status = "mismatch"
        else:
            person.update(email=address, source=stage)
    if row.get("jobId"): person["jobId"] = row["jobId"]
    person[stage] = status


def resolve(rows, checks, indirect=(), used=()):
    people = selected(rows)
    statuses = {a.lower(): v for a, v in checks.items()}
    used = set(used)
    todo = []
    for person in people:
        for address in person.pop("emails"):
            if address not in statuses:
                raise ValueError("Check all published emails before paid lookup")
            if statuses[address] == "valid" and address.split("@")[1] == person["domain"]:
                if address in indirect or SHARED.match(address):
                    person.setdefault("indirect", {})[address] = "valid"
                    continue
                person.update(email=address, source="published")
                used.add(address)
                break
        if "email" not in person:
            todo.append(person)
    if not todo: return people
    if okou("data", "describe", BATCH) is None:
        for person in todo: person["batch"] = "unavailable"
        return people

    enrich_description = None
    enrich_checked = False

    def describe_enrich():
        nonlocal enrich_description, enrich_checked
        if not enrich_checked:
            enrich_description = okou("data", "describe", FALLBACK)
            enrich_checked = True
        return enrich_description

    def batch_identity(p):
        return {"name": p["name"], "domain": p["domain"]}

    def enrich_identity(p, allow_linkedin):
        payload = {"name": p["name"], "domain": p["domain"]}
        if allow_linkedin and "linkedinUrl" in p:
            payload["linkedinUrl"] = p["linkedinUrl"]
        return payload

    def check_owners(group, stage):
        """A provider returning one address for several people cannot verify ownership."""
        hits = Counter(p["email"].lower() for p in group if p.get("source") == stage)
        for person in group:
            if stage == person.get("source") and hits[person["email"].lower()] > 1:
                person.setdefault("indirect", {})[person.pop("email").lower()] = "valid"
                person.pop("source")
                person[stage] = "mismatch"
        used.update(hits)

    def run_batch(group):
        payload = {"people": [batch_identity(p) for p in group]}
        results = lookup(BATCH, payload, len(group))
        for p, row in zip(group, results):
            apply(p, "batch", row, statuses, indirect, used)
        check_owners(group, "batch")

    def run_followup(group, stage, fallback_from, allow_linkedin):
        def call_one(p):
            payload = {
                **enrich_identity(p, allow_linkedin),
                "fields": ["work-email"],
                "fallbackFrom": fallback_from,
            }
            apply(p, stage, lookup(FALLBACK, payload, 1)[0], statuses, indirect, used)

        with ThreadPoolExecutor(4) as pool:
            list(pool.map(call_one, group))
        check_owners(group, stage)

    for start in range(0, len(todo), 100):
        batch = todo[start:start + 100]
        run_batch(batch)
        remaining = [p for p in batch if p["batch"] in UNRESOLVED]
        if not remaining: continue
        description = describe_enrich()
        if description is None:
            for person in remaining: person["fallback"] = "unavailable"
            continue
        allow_linkedin = supports_linkedin_url(description)
        run_followup(remaining, "fallback", BATCH, allow_linkedin)
        unresolved = [p for p in remaining if p["fallback"] in UNRESOLVED]
        final_candidates = [p for p in unresolved if "linkedinUrl" in p]
        if not final_candidates: continue
        if not supports_final_followup(description) or not allow_linkedin:
            for person in final_candidates: person["final"] = "unavailable"
            continue
        run_followup(final_candidates, "final", FALLBACK, True)
    return people


def prepare_shortlist(rows, count):
    """Validate the entire selection before any paid verification or enrichment."""
    if not isinstance(rows, list) or len(rows) != count:
        raise ValueError("Supply one contact record per shortlisted person")
    ids, owners, indirect, identities = set(), {}, set(), {}
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or set(row) - {"id", "name", "domain", "linkedinUrl", "direct", "agency", "indirect", "skip"}:
            raise ValueError(f"Unexpected contact fields at index {i}")
        uid = row.get("id")
        if not isinstance(uid, str) or not uid.strip() or uid in ids:
            raise ValueError(f"Missing or duplicate contact ID at index {i}")
        ids.add(uid)
        if "skip" in row:
            if row["skip"] not in ("excluded", "budget"):
                raise ValueError(f"Invalid contact exception at index {i}")
            continue
        if "domain" in row and (not isinstance(row["domain"], str) or not DOMAIN.fullmatch(row["domain"].strip().lower())):
            raise ValueError(f"Invalid employer domain at index {i}")
        for field in ("direct", "agency", "indirect"):
            values = row.get(field, [])
            if not isinstance(values, list):
                raise ValueError(f"Expected an address list at index {i}")
            for address in values:
                if not isinstance(address, str) or not EMAIL.fullmatch(address):
                    raise ValueError(f"Invalid published address at index {i}")
                address = address.lower()
                if owners.setdefault(address, uid) != uid or field != "direct" or SHARED.match(address):
                    indirect.add(address)
        if row.get("name") and row.get("domain"):
            identity = {k: row[k] for k in ("name", "domain", "linkedinUrl") if k in row}
            identities[uid] = identity
    if len(selected(list(identities.values()))) != len(identities):
        raise ValueError("Resolve duplicates or namesakes before looking up work email")
    return identities, owners, indirect


def shortlist(rows, count, checks, *, direct_only=False):
    """Accept a verified designated representative unless the request requires direct contact."""
    identities, owners, indirect = prepare_shortlist(rows, count)
    statuses = {a.lower(): v for a, v in checks.items()}
    missing = owners.keys() - statuses.keys()
    if missing:
        checked = check_emails.check(sorted(missing))
        mailbox = check_emails.mailboxes(checked)
        statuses.update(check_emails.report(checked, mailbox, False)["statuses"])

    reports, todo = [], {}
    for row in rows:
        uid = row["id"]
        item = {"id": uid}
        reports.append(item)
        if "skip" in row:
            item["outcome"] = row["skip"]
            continue
        for value in row.get("direct", []) + row.get("agency", []) + row.get("indirect", []):
            address = value.lower()
            kind = "indirect" if address in indirect else "direct"
            item.setdefault(kind, {})[address] = statuses[address]
            if kind == "direct" and statuses[address] == "valid" and "email" not in item:
                if row.get("domain") and address.split("@")[1] != row["domain"].strip().lower():
                    item[kind][address] = "mismatch"
                    continue
                item.update(email=address, source="published", outcome="published")
        # Representation is specific to this person, even when an agent handles several people.
        for value in row.get("agency", []):
            if statuses[value.lower()] == "valid":
                item["agencyEmail"] = value.lower()
                break
        if "email" in item: continue
        if "agencyEmail" in item and not direct_only:
            item["outcome"] = "agency"
            continue
        if uid in identities:
            todo[uid] = item
        else:
            item["outcome"] = "missing_domain" if row.get("name") else "missing_name"

    # A known direct address cannot also settle someone else's lookup.
    used = {item["email"] for item in reports if "email" in item}
    results = resolve([identities[uid] for uid in todo], statuses, indirect, used)
    for item, result in zip(todo.values(), results, strict=True):
        if result.get("indirect"):
            item.setdefault("indirect", {}).update(result["indirect"])
        item.update({k: v for k, v in result.items() if k not in ("name", "domain", "linkedinUrl", "indirect")})
        last = result.get("final", result.get("fallback", result["batch"]))
        if last in UNRESOLVED:
            last = "exhausted" if "final" in result else "no_linkedin"
        item["outcome"] = result.get("source", last)
    return reports


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shortlist", type=int, metavar="COUNT", help="Check this many selected people in delivery order")
    parser.add_argument("--direct-only", action="store_true", help="Keep looking when the user requires the person's own email")
    parser.add_argument("contacts")
    parser.add_argument("checks", nargs="?")
    args = parser.parse_args()
    if args.direct_only and args.shortlist is None:
        parser.error("--direct-only requires --shortlist")
    with open(args.contacts, encoding="utf-8") as f:
        rows = json.load(f)
    checks = {}
    if args.checks:
        with open(args.checks, encoding="utf-8") as f:
            checks = json.load(f)["statuses"]
    if args.shortlist is None:
        people = resolve(rows, checks)
    else:
        people = shortlist(rows, args.shortlist, checks, direct_only=args.direct_only)
    print(json.dumps(people, ensure_ascii=False, indent=1))
