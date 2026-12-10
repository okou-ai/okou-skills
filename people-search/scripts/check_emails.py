#!/usr/bin/env python3
"""Check that every email address in the given files can receive mail.

  python3 check_emails.py people.md [more files] [--fix]

Each domain is looked up once in DNS. It fails when it does not exist (NXDOMAIN), when it
publishes a null MX (RFC 7505), or when it has neither MX nor address records. A DNS
timeout or server failure leaves the address in place as `unchecked`. DNS only shows that
a domain can receive mail, so each address whose domain passed is then checked with Okou's
`email_verify` tool and fails as `no_mailbox` when it reports the mailbox invalid. The tool
is skipped when it is unavailable, and an identical call reuses its saved answer, so a
rerun is not charged again. With --fix, every failing address is replaced in the files by a
short note naming its domain. Prints a JSON summary.
"""
import json, random, re, socket, struct, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

EMAIL = re.compile(r"(?<![\w.+/-])[\w.+-]+@((?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,})(?![\w-])", re.ASCII)
NOTE = {"no_domain": "{} does not exist", "no_mail": "{} does not accept mail", "no_mailbox": "the mailbox at {} cannot receive mail"}
TIMEOUT = 3
TOOL = "email_verify"
# ZeroBounce and Hunter answers; only `invalid` removes an address
STATUSES = {"valid", "invalid", "catch-all", "accept_all", "unknown", "spamtrap", "abuse", "do_not_mail", "webmail", "disposable"}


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


def status_in(data):
    """The mailbox status in a tool answer, which may be JSON text or wrapped in another object."""
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except ValueError:
            found = re.search(r'(?<![\w-])"?status"?\s*[:=]\s*"?([a-z_-]+)', data, re.I)
            data = {"status": found.group(1)} if found else None
    if isinstance(data, dict):
        if str(data.get("status")).lower() in STATUSES: return data["status"].lower()
        data = list(data.values())
    if isinstance(data, list):
        return next(filter(None, map(status_in, data)), None)
    return None


def verify(address):
    """Mailbox status of one address from email_verify, such as valid, invalid, catch-all or unknown; None when the call failed."""
    try:
        saved = json.loads(okou("data", "call", TOOL, "--input", json.dumps({"email": address}), "--json"))
        with open(saved["file"], encoding="utf-8") as f: return status_in(json.load(f))
    except (TypeError, ValueError, KeyError, OSError):
        return None


def mailboxes(checked):
    """Mark each address whose domain passed as no_mailbox when email_verify reports it invalid; return a summary line."""
    todo = sorted({a.lower() for a, (_, v) in checked.items() if v == "ok"})
    if not todo: return "no address to check"
    first = verify(todo[0])
    if first is None: return f"skipped: {TOOL} is unavailable"
    with ThreadPoolExecutor(4) as pool: answers = dict(zip(todo, [first, *pool.map(verify, todo[1:])]))
    for address, (domain, verdict) in checked.items():
        if verdict == "ok" and answers[address.lower()] == "invalid": checked[address] = (domain, "no_mailbox")
    unsure = sum(a in (None, "unknown") for a in answers.values())
    return f"{TOOL}: {len(todo)} checked" + (f", {unsure} unknown or failed and kept" if unsure else "")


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
    failed = {s: sorted(a for a, (_, v) in checked.items() if v == s) for s in ("no_domain", "no_mail", "no_mailbox", "unchecked")}
    print(json.dumps({"addresses": len(checked), "ok": sum(v == "ok" for _, v in checked.values()), **failed, "mailbox_check": mailbox, "fixed": "--fix" in sys.argv}, ensure_ascii=False, indent=1))
