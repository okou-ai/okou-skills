#!/usr/bin/env python3
"""Resolve work email for selected public identities. No outreach or paid retries.

  python3 work_emails.py selected.json [checks.json]

selected.json is an array of {name, domain, emails?, linkedinUrl?}. Include only
confirmed current employers and optional public linkedin.com/in/ profile URLs.
Optional published addresses stay local and must have been checked by
check_emails.py. Pass its JSON output as checks.json. A reviewEmail requires
independent confirmation of the person, current employer and mail domain.
"""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import json
import re
import sys
import time
from urllib.parse import urlparse

from check_emails import EMAIL, READER, WAIT, call, okou, running

BATCH, LOOKUP, FALLBACK = "work_email_batch", "work_email_lookup", "contact_enrich"
BATCH_WAIT = 600  # Even the initial batch can take over six minutes.
DOMAIN = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")
LINKEDIN_PATH = re.compile(r"^/in/[^/]+/?$")
UNRESOLVED = {"miss", "unknown", "catch_all", "invalid", "mismatch"}
REJECTED = {"invalid", "no_domain", "no_mail"}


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
        time.sleep(15 if tool == BATCH else 3)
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


def apply(person, stage, row, statuses, *, profile_only=False):
    status = row.get("status")
    if not isinstance(status, str) or status not in UNRESOLVED | {"valid", "blocked", "pending", "read_failed"}:
        status = "error"
    if status == "valid":
        address = row.get("email")
        if not isinstance(address, str) or not EMAIL.fullmatch(address):
            status = "error"
        elif statuses.get(address.lower()) in REJECTED:
            status = "invalid"
        elif profile_only:
            # Deliverability alone cannot tie a profile lookup to the current employer.
            person["reviewEmail"] = address
            status = "needs_review"
        elif address.lower().split("@")[1] != person["domain"]:
            status = "mismatch"
        else:
            person.update(email=address, source=stage)
    if row.get("jobId"): person["jobId"] = row["jobId"]
    person[stage] = status


def resolve(rows, checks):
    people = selected(rows)
    statuses = {a.lower(): v for a, v in checks.items()}
    todo = []
    for person in people:
        for address in person.pop("emails"):
            if address not in statuses:
                raise ValueError("Check all published emails before paid lookup")
            if statuses[address] == "valid" and address.split("@")[1] == person["domain"]:
                person.update(email=address, source="published")
                break
        if "email" not in person:
            todo.append(person)
    if not todo: return people
    if okou("data", "describe", BATCH) is None:
        for person in todo: person["batch"] = "unavailable"
        return people

    @lru_cache(maxsize=None)
    def describe(tool):
        return okou("data", "describe", tool)

    def batch_identity(p):
        return {"name": p["name"], "domain": p["domain"]}

    def enrich_identity(p, allow_linkedin):
        payload = {"name": p["name"], "domain": p["domain"]}
        if allow_linkedin and "linkedinUrl" in p:
            payload["linkedinUrl"] = p["linkedinUrl"]
        return payload

    def run_batch(group):
        payload = {"people": [batch_identity(p) for p in group]}
        results = lookup(BATCH, payload, len(group))
        for p, row in zip(group, results):
            apply(p, "batch", row, statuses)

    def run_followup(group, stage, tool, allow_linkedin=True, fallback_from=None):
        def call_one(p):
            # Change the input of the existing lookup only after a completed mismatch.
            profile_only = tool == LOOKUP and p["batch"] == "mismatch" and "linkedinUrl" in p
            payload = {"linkedinUrl": p["linkedinUrl"]} if profile_only else enrich_identity(p, allow_linkedin)
            if fallback_from:
                payload.update(fields=["work-email"], fallbackFrom=fallback_from)
            apply(p, stage, lookup(tool, payload, 1)[0], statuses, profile_only=profile_only)

        with ThreadPoolExecutor(4) as pool:
            list(pool.map(call_one, group))

    for start in range(0, len(todo), 100):
        batch = todo[start:start + 100]
        run_batch(batch)
        remaining = [p for p in batch if p["batch"] in UNRESOLVED]
        if not remaining: continue
        # Older catalogs go directly from the batch to contact_enrich.
        if describe(LOOKUP) is not None:
            run_followup(remaining, "lookup", LOOKUP)
            remaining = [p for p in remaining if p["lookup"] in UNRESOLVED]
            if not remaining: continue
        description = describe(FALLBACK)
        if description is None:
            for person in remaining: person["fallback"] = "unavailable"
            continue
        allow_linkedin = supports_linkedin_url(description)
        run_followup(remaining, "fallback", FALLBACK, allow_linkedin, fallback_from=BATCH)
        unresolved = [p for p in remaining if p["fallback"] in UNRESOLVED]
        final_candidates = [p for p in unresolved if "linkedinUrl" in p]
        if not final_candidates: continue
        if not supports_final_followup(description) or not allow_linkedin:
            for person in final_candidates: person["final"] = "unavailable"
            continue
        run_followup(final_candidates, "final", FALLBACK, fallback_from=FALLBACK)
    return people


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3): sys.exit(__doc__)
    with open(sys.argv[1], encoding="utf-8") as f:
        rows = json.load(f)
    checks = {}
    if len(sys.argv) == 3:
        with open(sys.argv[2], encoding="utf-8") as f:
            checks = json.load(f)["statuses"]
    print(json.dumps(resolve(rows, checks), ensure_ascii=False, indent=1))
