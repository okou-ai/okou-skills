#!/usr/bin/env python3
"""Resolve work email for selected public identities. No outreach or paid retries.

  python3 work_emails.py selected.json [checks.json]

selected.json is an array of {name, domain, emails?}. Include only confirmed
current employers. Optional published addresses stay local and must have been
checked by check_emails.py. Pass its JSON output as checks.json.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import re
import sys
import time

from check_emails import EMAIL, READER, WAIT, call, okou, running

BATCH, FALLBACK = "work_email_batch", "contact_enrich"
WATERFALL_WAIT = 300  # A multi-source batch can take several minutes.
DOMAIN = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")
UNRESOLVED = {"miss", "unknown", "catch_all", "invalid", "mismatch"}
REJECTED = {"invalid", "no_domain", "no_mail"}


def selected(rows):
    """Validate all inputs before spending. Merge duplicate public identities."""
    if not isinstance(rows, list):
        raise ValueError("Expected an array of selected people")
    people = {}
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or set(row) - {"name", "domain", "emails"}:
            raise ValueError(f"Unexpected fields at index {i}")
        name, domain, emails = row.get("name"), row.get("domain"), row.get("emails", [])
        if not isinstance(name, str) or not isinstance(domain, str) or not isinstance(emails, list):
            raise ValueError(f"Expected name, domain and optional list of emails at index {i}")
        name, domain = " ".join(name.split()), domain.strip().lower()
        if not name or len(name) > 400 or "@" in name or len(domain) > 253 or not DOMAIN.fullmatch(domain):
            raise ValueError(f"Invalid identity at index {i}")
        person = people.setdefault((name.casefold(), domain), {"name": name, "domain": domain, "emails": []})
        for email in emails:
            if not isinstance(email, str) or not EMAIL.fullmatch(email):
                raise ValueError(f"Invalid published address at index {i}")
            person["emails"].append(email.lower())
    return list(people.values())


def supports_waterfall(description):
    """An older catalog only supports the initial paid batch."""
    try:
        return json.loads(description)["inputSchema"]["properties"]["fallbackFrom"]["const"] == FALLBACK
    except (KeyError, TypeError, ValueError):
        return False


def lookup(tool, payload, size, wait=WAIT):
    """Only refresh a saved job. Preserve its ID if the wait or a read fails."""
    answer = call(tool, payload)
    deadline = time.monotonic() + wait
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


def apply(person, stage, row, statuses):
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
    description = okou("data", "describe", BATCH)
    if description is None:
        for person in todo: person["batch"] = "unavailable"
        return people

    def identity(p):
        return {"name": p["name"], "domain": p["domain"]}

    def run_batch(group, stage):
        payload = {"people": [identity(p) for p in group]}
        wait = WAIT
        if stage == "waterfall":
            if not supports_waterfall(description):
                for p in group: p[stage] = "unavailable"
                return
            payload["fallbackFrom"] = FALLBACK
            wait = WATERFALL_WAIT
        results = lookup(BATCH, payload, len(group), wait)
        for p, row in zip(group, results):
            apply(p, stage, row, statuses)

    def fallback(p):
        payload = {**identity(p), "fields": ["work-email"], "fallbackFrom": BATCH}
        apply(p, "fallback", lookup(FALLBACK, payload, 1)[0], statuses)

    for start in range(0, len(todo), 100):
        batch = todo[start:start + 100]
        run_batch(batch, "batch")
        remaining = [p for p in batch if p["batch"] in UNRESOLVED]
        if not remaining: continue
        if okou("data", "describe", FALLBACK) is None:
            for person in remaining: person["fallback"] = "unavailable"
            continue
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(fallback, remaining))
        unresolved = [p for p in remaining if p["fallback"] in UNRESOLVED]
        if unresolved: run_batch(unresolved, "waterfall")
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
