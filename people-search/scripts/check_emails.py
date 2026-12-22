#!/usr/bin/env python3
"""Check that every email address in the given files can receive mail.

  python3 check_emails.py people.md [more files] [--fix]

Each domain is looked up once in DNS. It fails when it does not exist (NXDOMAIN), when it
publishes a null MX (RFC 7505), or when it has neither MX nor address records. A DNS
timeout or server failure leaves the address in place as `unchecked`. DNS only shows that
a domain can receive mail, so each address whose domain passed is then checked with Okou's
`email_verify` tool. A completed accept_all or unknown can use one paid `email_recheck`
when available. Only a conclusive valid or invalid result replaces it. A check that a
slow mail server keeps running is read again for up to WAIT seconds, then kept, as is an
address whose call fails. The mailbox check is skipped when the tool is not enabled for
this run, and an identical call in the same run reuses its saved answer, so a rerun is not
charged again. Only a valid mailbox counts towards `ok`. See `statuses` for each verdict.
The `invalid` map gives each failing address and reason. With --fix, a note giving
the reason replaces each invalid address in the files.
"""
import json, random, re, socket, struct, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

EMAIL = re.compile(r"(?<![\w.+/-])[\w.+-]+@((?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,})(?![\w-])", re.ASCII)
NOTE = {"no_domain": "{} does not exist", "no_mail": "{} does not accept mail", "no_mailbox": "the mailbox at {} cannot receive mail"}
TIMEOUT = 3
TOOL, RECHECK, READER = "email_verify", "email_recheck", "company_contact_get"
STATUSES = {"valid", "invalid", "accept_all", "webmail", "disposable", "unknown"}  # only `invalid` removes an address
WAIT = 90


def servers():
    try:
        with open("/etc/resolv.conf") as f:
            found = [l.split()[1] for l in f if l.startswith("nameserver") and len(l.split()) > 1]
    except OSError:
        found = []
    return found or ["8.8.8.8", "1.1.1.1"]


def records(reply, qtype):
    def skip(i):
        while reply[i]:
            if reply[i] >= 192: return i + 2
            i += reply[i] + 1
        return i + 1
    count, answers = struct.unpack(">HH", reply[4:8])
    i, found = 12, []
    for _ in range(count): i = skip(i) + 4
    for _ in range(answers):
        i = skip(i); rtype, _, _, size = struct.unpack(">HHIH", reply[i:i + 10]); i += 10
        if rtype == qtype: found.append(reply[i:i + size])
        i += size
    return found


def ask(domain, qtype):
    """(nxdomain, truncated, answers) from the first server that answers, or None."""
    question = b"".join(bytes([len(l)]) + l for l in domain.encode("idna").split(b".")) + b"\0" + struct.pack(">HH", qtype, 1)
    for _ in range(2):
        for server in SERVERS:
            packet = struct.pack(">HHHHHH", random.getrandbits(16), 0x0100, 1, 0, 0, 0) + question
            try:
                with socket.socket(socket.AF_INET6 if ":" in server else socket.AF_INET, socket.SOCK_DGRAM) as s:
                    s.settimeout(TIMEOUT); s.sendto(packet, (server, 53))
                    reply = s.recv(4096)
                    while reply[:2] != packet[:2]: reply = s.recv(4096)
                if reply[3] & 15 in (0, 3):  # NOERROR or NXDOMAIN; try the next server on SERVFAIL or REFUSED
                    return reply[3] & 15 == 3, bool(reply[2] & 2), records(reply, qtype)
            except (OSError, IndexError, struct.error):
                continue
    return None


def verdict(domain):
    try:
        mx = ask(domain, 15)
    except UnicodeError:  # not a valid hostname
        return "no_domain"
    if mx is None: return "unchecked"
    if mx[0]: return "no_domain"
    if mx[1]: return "ok"
    if mx[2]: return "ok" if any(r[2:] != b"\0" for r in mx[2]) else "no_mail"
    for qtype in (1, 28):  # without MX, mail goes to the domain's own address (RFC 5321)
        a = ask(domain, qtype)
        if a is None: return "unchecked"
        if a[0]: return "no_domain"
        if a[1] or a[2]: return "ok"
    return "no_mail"


def check(texts):
    """{address: (domain, verdict)} for every address found in the texts."""
    found = {m.group(0): m.group(1).lower() for t in texts for m in EMAIL.finditer(t)}
    domains = sorted(set(found.values()))
    with ThreadPoolExecutor(16) as pool: result = dict(zip(domains, pool.map(verdict, domains)))
    return {address: (domain, result[domain]) for address, domain in found.items()}


def scrub(text, checked):
    """Replace each address whose domain cannot receive mail, including its mailto link."""
    for address, (domain, status) in checked.items():
        if status in NOTE:
            note = "(email removed: " + NOTE[status].format(domain) + ")"
            a = re.escape(address)
            text = re.sub(rf"\[[^\]]*\]\(mailto:{a}[^)]*\)|<?(mailto:)?(?<![\w.+-]){a}(?![\w-])>?", note, text, flags=re.ASCII)
    return text


def okou(*args):
    """Output of a successful `okou` CLI call, or None."""
    try:
        done = subprocess.run(["okou", *args], capture_output=True, text=True, timeout=90)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout if done.returncode == 0 else None


def call(tool, payload, *flags):
    """The saved response of a successful `okou data call`, or None."""
    try:
        saved = json.loads(okou("data", "call", tool, "--input", json.dumps(payload), "--json", *flags))
        with open(saved["file"], encoding="utf-8") as f: return json.load(f)
    except (TypeError, ValueError, KeyError, OSError):
        return None


def status_in(answer, address=None, *, recheck=False):
    """Read the mailbox verdict only from a successful verification job."""
    if not isinstance(answer, dict) or answer.get("status") != "done": return None
    try:
        result = answer["result"]
        body = result["body"]
        if not 200 <= result["status"] < 300 or body["status"] != "COMPLETED": return None
        if not 200 <= body.get("providerResponse", {}).get("httpStatus", 200) < 300: return None
        if recheck:
            output = body["output"]
            # A verification result may omit the original input.
            if output.get("input", {}).get("email", address).lower() != address.lower(): return None
            status = output["email_status"]
            return status if status in ("valid", "invalid") else None
        data = body["output"]["data"]
        if address and data.get("email", address).lower() != address.lower(): return None
        status = (data.get("status") or data["verification"]["status"]).lower()
        return status if status in STATUSES else None
    except (AttributeError, KeyError, TypeError):
        return None


def running(answer):
    return isinstance(answer, dict) and answer.get("status") == "submitted" and "jobId" in answer


def verify(tool, payloads):
    """Submit once per address and poll only the corresponding saved job."""
    ends = time.monotonic() + WAIT
    with ThreadPoolExecutor(4) as pool:
        answers = dict(zip(payloads, pool.map(lambda payload: call(tool, payload), payloads.values())))
        while (slow := [a for a in payloads if running(answers[a])]) and time.monotonic() < ends:
            time.sleep(10)
            jobs = [answers[a]["jobId"] for a in slow]
            reads = pool.map(lambda job: call(READER, {"jobId": job}, "--refresh"), jobs)
            for address, job, answer in zip(slow, jobs, reads):
                answers[address] = answer if isinstance(answer, dict) and answer.get("jobId") == job else None
    return {a: status_in(v, a, recheck=tool == RECHECK) for a, v in answers.items()}


def mailboxes(checked):
    """Keep the first verdict unless a single follow-up settles an uncertain mailbox."""
    todo = sorted({a.lower() for a, (_, v) in checked.items() if v == "ok"})
    if not todo: return "no address to check"
    if okou("data", "describe", TOOL) is None: return f"skipped: {TOOL} is unavailable"
    found = verify(TOOL, {a: {"email": a} for a in todo})
    unsure = {a: {"email": a, "previousStatus": status} for a, status in found.items()
              if status in ("accept_all", "unknown")}
    summary = f"{TOOL}: {len(todo)} checked"
    if unsure and okou("data", "describe", RECHECK) is not None:
        second = verify(RECHECK, unsure)
        found.update({a: status for a, status in second.items() if status})
        summary += f", {len(second)} rechecked"
    for address, (domain, verdict) in checked.items():
        if verdict == "ok":
            status = found[address.lower()]
            checked[address] = (domain, "no_mailbox" if status == "invalid" else status or "unchecked")
    missing = sum(s in (None, "unknown") for s in found.values())
    return summary + (f", {missing} without a verdict and kept" if missing else "")


def report(checked, mailbox, fixed):
    """The printed summary: `invalid` maps each failing address to its reason, the text of its note."""
    statuses = {a: {"ok": "unchecked", "no_mailbox": "invalid"}.get(v, v)
                for a, (_, v) in sorted(checked.items())}
    return {"addresses": len(checked), "ok": sum(v == "valid" for v in statuses.values()),
            "statuses": statuses,
            "invalid": {a: NOTE[v].format(d) for a, (d, v) in sorted(checked.items()) if v in NOTE},
            "unchecked": [a for a, v in statuses.items() if v == "unchecked"],
            "mailbox_check": mailbox, "fixed": fixed}


SERVERS = servers()

if __name__ == "__main__":
    files = [a for a in sys.argv[1:] if a != "--fix"]
    if not files: sys.exit(__doc__)
    texts = {f: open(f, encoding="utf-8").read() for f in files}
    checked = check(texts.values())
    mailbox = mailboxes(checked)
    if "--fix" in sys.argv:
        for f, text in texts.items():
            fixed = scrub(text, checked)
            if fixed != text: open(f, "w", encoding="utf-8").write(fixed)
    print(json.dumps(report(checked, mailbox, "--fix" in sys.argv), ensure_ascii=False, indent=1))
