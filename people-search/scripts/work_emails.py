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


def lookup(tool, payload, size):
    """Only refresh a saved job. Preserve its ID if the wait or a read fails."""
    answer = call(tool, payload)
    deadline = time.monotonic() + WAIT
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
    if okou("data", "describe", BATCH) is None:
        for person in todo: person["batch"] = "unavailable"
        return people

    def identity(p):
        return {"name": p["name"], "domain": p["domain"]}

    def fallback(p):
        payload = {**identity(p), "fields": ["work-email"], "fallbackFrom": BATCH}
        apply(p, "fallback", lookup(FALLBACK, payload, 1)[0], statuses)

    for start in range(0, len(todo), 100):
        batch = todo[start:start + 100]
        results = lookup(BATCH, {"people": [identity(p) for p in batch]}, len(batch))
        for person, row in zip(batch, results):
            apply(person, "batch", row, statuses)
        remaining = [p for p in batch if p["batch"] in UNRESOLVED]
        if not remaining: continue
        if okou("data", "describe", FALLBACK) is None:
            for person in remaining: person["fallback"] = "unavailable"
            continue
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(fallback, remaining))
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
