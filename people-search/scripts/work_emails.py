#!/usr/bin/env python3
"""Resolve work email for selected public identities. No outreach or paid retries.

  python3 work_emails.py selected.json [checks.json]

selected.json is an array of {name, domain, companyName?, emails?}. Use a
confirmed current employer. Only the final lookup needs the company name.
Optional published addresses stay local and must have been checked by
check_emails.py. Pass its JSON output as checks.json.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import re
import sys
import time

from check_emails import EMAIL, READER, WAIT, call, okou, running

BATCH, FALLBACK, FINAL = "work_email_batch", "contact_enrich", "work_email_final"
DOMAIN = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")
UNRESOLVED = {"miss", "unknown", "catch_all", "invalid", "mismatch"}
REJECTED = {"invalid", "no_domain", "no_mail"}


def selected(rows):
    """Validate all inputs before spending. Merge duplicate public identities."""
    if not isinstance(rows, list):
        raise ValueError("Expected an array of selected people")
    people = {}
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or set(row) - {"name", "domain", "companyName", "emails"}:
            raise ValueError(f"Unexpected fields at index {i}")
        name, domain, emails = row.get("name"), row.get("domain"), row.get("emails", [])
        if not isinstance(name, str) or not isinstance(domain, str) or not isinstance(emails, list):
            raise ValueError(f"Expected name, domain and optional list of emails at index {i}")
        name, domain = " ".join(name.split()), domain.strip().lower()
        if not name or len(name) > 400 or "@" in name or len(domain) > 253 or not DOMAIN.fullmatch(domain):
            raise ValueError(f"Invalid identity at index {i}")
        person = people.setdefault((name.casefold(), domain), {"name": name, "domain": domain, "emails": []})
        if "companyName" in row:
            company = row["companyName"]
            if (not isinstance(company, str) or not 0 < len(company.strip()) <= 400
                    or re.search(r"[@\n\r]", company)):
                raise ValueError(f"Invalid company name at index {i}")
            company = " ".join(company.split())
            previous = person.setdefault("companyName", company)
            if previous and previous.casefold() != company.casefold():
                person["companyName"] = None  # Conflicting names must not be sent to the final lookup.
        for email in emails:
            if not isinstance(email, str) or not EMAIL.fullmatch(email):
                raise ValueError(f"Invalid published address at index {i}")
            person["emails"].append(email.lower())
    return list(people.values())


def lookup(tool, payloads, size=1):
    """Submit each payload once. Poll unfinished jobs together, keeping input order."""
    interval = {BATCH: 15, FALLBACK: 3, FINAL: 10}[tool]
    with ThreadPoolExecutor(4) as pool:
        answers = list(pool.map(lambda payload: call(tool, payload), payloads))
        # The last lookup can take three minutes to exhaust its sources.
        deadline = time.monotonic() + (210 if tool == FINAL else WAIT)
        while (slow := [i for i, answer in enumerate(answers) if running(answer)]):
            if time.monotonic() >= deadline: break
            time.sleep(interval)
            jobs = [answers[i]["jobId"] for i in slow]
            reads = pool.map(lambda job: call(READER, {"jobId": job}, "--refresh"), jobs)
            for i, job, answer in zip(slow, jobs, reads):
                if not isinstance(answer, dict) or answer.get("jobId") != job:
                    answers[i] = {"status": "read_failed", "jobId": job}
                else:
                    answers[i] = answer
    return [row for answer in answers for row in verdicts(answer, size)]


def verdicts(answer, size):
    if running(answer):
        return [{"status": "pending", "jobId": answer["jobId"]}] * size
    if isinstance(answer, dict) and answer.get("status") == "read_failed":
        return [answer] * size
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

    def follow_up(group, stage, tool, payload):
        if not group: return
        if okou("data", "describe", tool) is None:
            for p in group: p[stage] = "unavailable"
            return
        results = lookup(tool, [payload(p) for p in group])
        for p, row in zip(group, results):
            apply(p, stage, row, statuses)

    for start in range(0, len(todo), 100):
        batch = todo[start:start + 100]
        results = lookup(BATCH, [{"people": [identity(p) for p in batch]}], len(batch))
        for person, row in zip(batch, results):
            apply(person, "batch", row, statuses)
        remaining = [p for p in batch if p["batch"] in UNRESOLVED]
        follow_up(remaining, "fallback", FALLBACK,
                  lambda p: {**identity(p), "fields": ["work-email"], "fallbackFrom": BATCH})
        final = []
        for p in remaining:
            if p["fallback"] not in UNRESOLVED: continue
            if p.get("companyName"): final.append(p)
            else: p["final"] = "missing_company"
        follow_up(final, "final", FINAL, lambda p: {**identity(p), "companyName": p["companyName"]})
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
