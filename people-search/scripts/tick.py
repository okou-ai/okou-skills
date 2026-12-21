import glob, json, os, re, subprocess, sys, time
import check_emails
R = os.path.dirname(os.path.abspath(__file__))
MAX_RUNNING, BATCH, START_AT = 3, 8, 6
CAP, GRACE, DEADLINE = 1200, 300, 4800
WRAP_UP = {"finder": "Time is up. Right now, append every person you have confirmed to your candidates file, your leads to your leads file, and your coverage notes to your coverage file, then reply `done`.", "profiler": "Time is up. Right now, append every entry you have finished to your profiles file, then reply `done`."}
FINDER = """You are finder {k} of 2 for this request. The other finder works on the same request at the same time. Your starting route: {route} Follow any lead beyond it, and search in the languages and regions the request names.
Find the people who meet the requirements, using How to work and Tools in `{r}/SKILL.md`; do not write profiles or a report. Run data calls as `python3 {r}/compact.py call <tool> '<input JSON>'` instead of `okou data call`: it saves the full response the same way and prints one short entry per result (name or title, link, current role, date and a short excerpt; add `--terms 'word|phrase'` to take the excerpts around words from the requirements). Read a result in full only when its entry suggests the person may qualify, with `python3 {r}/compact.py <saved file> --item <n>` (add `--terms` to see only the relevant passages); do not print whole saved responses. Only natural persons count: for a channel, studio, team or company, record the identifiable person behind it, or list it as a lead. Before checking a person, look in `{r}/candidates-*.jsonl` and, if it exists, `{r}/exclude.md`, and skip anyone already listed.
Each time you confirm a person, immediately append one JSON line for them to `{r}/candidates-{k}.jsonl` with: name, affiliation (organization, channel, studio or institution), role, links (the person's own identity pages, such as a professional profile, channel or social account, repository account, or faculty, author or personal page), why (one or two sentences on why they meet the requirements, with links), excerpt (the relevant original text from the pages you read, up to about 1,500 characters), sources (a list of {{url, saved_file, item}} for the pages you read, using the saved file path and the result number [n] that `compact.py` prints) and relevance (1-5 for this request). Append people with a requirement not yet shown to `{r}/leads-{k}.jsonl` as {{name, url, missing}}.
Write each line as soon as the person is confirmed, not at the end: anything not in the file when you stop is lost. Do not ask questions. Stop when your route and the leads it opens are covered, or new searches mostly return people already listed. Before stopping, write the directions you covered and did not reach to `{r}/coverage-{k}.md`, then reply `done`."""
PROFILER = """You are profiler {k} for this request. Write a profile for every person in `{r}/batch-{k}.jsonl`, in order. Their qualification is already settled; your job is only to add information.
Start from each person's recorded `why`, `excerpt` and `sources` instead of fetching those pages again: for a source with a `saved_file`, read that person's record with `python3 {r}/compact.py <saved_file> --item <item> --terms 'word|phrase'` (or find them with `--terms '<their name>'` when no item is given); saved search and profile responses often already hold the work history, about text and posts you need. Fetch new pages only for details that are still missing, such as public contacts or specific works, and do not print whole saved files. Follow Profiles and gather the public evidence in Contacts from `{r}/SKILL.md`. The coordinator runs the email checks once on the final selection. Cover what this request needs to compare and reach each person, for example: creators - representative works with links, format, language, audience, and brand or commission work; investors - firm, stage and sector focus, and specific deals with their role in them; researchers and experts - specific projects, methods, publications and results; candidates for hire - the work they did, skills shown in it, scope and results; customer, partner or account contacts - current role scope, the processes or systems they own, and organization context. For each person, look for public professional email and other relevant public channels, including those requested, even when an email is available. Record the public full name, confirmed current employer domain and personal LinkedIn URL when available. Lead the Contact line with the best route. Keep alternatives, exact links and sources in the profile. Distinguish the individual, designated representative and team. Cite the evidence for representation and mark unknown recipients or messaging access. Never guess.
Append each person's entry to `{r}/profiles-{k}.md` as soon as it is done: start with `### <name> — <affiliation>` using the batch record's exact name and affiliation, then a literal `Identity: <the record's links, space-separated>` line and labeled lines for role and affiliation, why they match (from the record, with links), profile, sources and contact. End each entry with one line in exactly this form: `Fit: preferences met <n> of <m>; evidence <direct|indirect>; relevance <1-5>`, where n counts the request's listed preferences that your sources show for this person (name them in the profile), m is the number of listed preferences, evidence is `direct` when the person's own record or work shows each requirement and `indirect` when it rests on organization or secondary sources, and relevance is your rating for this request after reading everything. Do not ask questions. When every person has an entry, reply `done`. Leave mailbox verification and work-email lookups to the coordinator."""
def sh(*a): return subprocess.run(list(a), capture_output=True, text=True)
def norm(s): return re.sub(r"[^\w]+", " ", (s or "").lower()).strip()
def nu(u): return re.sub(r"^https?://(www\.)?", "", (u or "").strip()).rstrip("/").lower()
def keys(r):
    ks = [norm(r.get("name")) + "|" + norm(r.get("affiliation") or r.get("organization"))[:24]]
    return ks + [nu(x) for x in (r.get("links") or []) if isinstance(x, str) and x.strip()]
def candidates():
    people, index = [], {}
    for f in sorted(glob.glob(f"{R}/candidates-*.jsonl")):
        for line in open(f, encoding="utf-8"):
            try: r = json.loads(line)
            except Exception: continue
            if not isinstance(r, dict) or not r.get("name"): continue
            ks = keys(r); hit = next((index[k] for k in ks if k in index), None)
            if hit is None: people.append(r); hit = r
            else: hit["sources"] = (hit.get("sources") or []) + [x for x in (r.get("sources") or []) if x not in (hit.get("sources") or [])]
            for k in ks: index[k] = hit
    return people
def running_ids():
    out = sh("okou", "subagent", "list").stdout
    return set() if "No running subagents" in out else {l.split()[0] for l in out.splitlines() if l.split() and l.split()[0].isdigit()}
def start(path):
    m = re.search(r'"id":\s*"?(\d+)', sh("okou", "subagent", "start", "-f", path).stdout)
    return m.group(1) if m else None
def cell(s, n):
    s = re.sub(r"\s+", " ", re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", str(s or ""))).replace("|", "/").strip()
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"
def label(e, name):
    m = re.search(rf"(?im)^[-*\s]*\**{name}[^:\n]*:\**\s*(.+)$", e)
    return m.group(1).strip() if m else ""
def row(i, e, r):
    name, _, org = e.splitlines()[0][4:].partition(" — ")
    role, org = cell((r or {}).get("role") or label(e, "role"), 60), cell(org, 60)
    why = re.split(r"(?<=[.!?。！？])\s+", cell((r or {}).get("why") or label(e, "why"), 400))[0]
    links = [x for x in ((r or {}).get("links") or []) if isinstance(x, str) and x.startswith("http")] + re.findall(r"https?://[^\s)\]>|]+", e)
    m = re.search(r"Fit:\s*preferences met (\d+) of (\d+);\s*evidence (direct|indirect)", e, re.I)
    who = cell(name, 60) + (f" ({' · '.join(x for x in (role, org) if x)})" if role or org else "")
    return f"| {i} | {who} | {cell(why, 160)}{f' [link]({links[0]})' if links else ''} | {f'{m.group(1)}/{m.group(2)} · {m.group(3).lower()}' if m else '—'} | {cell(label(e, 'contact'), 60) or '—'} |"
def merge(people):
    written = {}
    for f in glob.glob(f"{R}/profiles-*.md"):
        for part in re.split(r"(?m)^(?=### )", open(f, encoding="utf-8").read()):
            if part.startswith("### "):
                e = re.split(r"(?m)^#{1,2} ", part)[0].rstrip()
                heading = re.split(r"\s[—–-]\s", e[4:].splitlines()[0], maxsplit=1)
                written.setdefault((norm(heading[0]), norm(heading[1]) if len(heading) > 1 else ""), e)
    def find(r):
        identity = (norm(r.get("name")), norm(r.get("affiliation") or r.get("organization")))
        if identity in written: return identity
        links = {nu(x) for x in (r.get("links") or []) if isinstance(x, str) and x.strip()}
        for k, e in written.items():
            own = re.search(r"(?im)^Identity:[ \t]*(.+)$", e)
            if own and links & {nu(x) for x in re.findall(r"https?://[^\s)\]>|]+", own.group(1))}: return k
    def fit(e, finder_rel):
        m = re.search(r"Fit:\s*preferences met (\d+) of \d+;\s*evidence (direct|indirect);\s*relevance (\d)", e, re.I)
        return (-int(m.group(1)), m.group(2).lower() != "direct", -int(m.group(3)), -finder_rel) if m else (0, True, 0, -finder_rel)
    entries, filled = [], 0
    for r in sorted(people, key=lambda r: -(r.get("relevance") or 0)):
        k = find(r); e = written.pop(k) if k else None
        if e is None:
            filled += 1
            links = " · ".join(dict.fromkeys([x for x in (r.get("links") or []) if isinstance(x, str)] + [x.get("url", "") for x in (r.get("sources") or []) if isinstance(x, dict)]))
            e = "\n".join([f"### {r.get('name')} — {r.get('affiliation') or r.get('organization') or ''}", f"- **Role:** {r.get('role', '')}", f"- **Why they match:** {r.get('why', '')}", f"- **Sources:** {links}"])
        entries.append((fit(e, r.get("relevance") or 0), len(entries), e, r))
    entries = [(e, r) for _, _, e, r in sorted(entries, key=lambda x: x[:2])]
    checked = check_emails.check(e for e, _ in entries); entries = [(check_emails.scrub(e, checked), r) for e, r in entries]
    count = f"**{len(entries)} people recommended**"
    table = ["| # | Person | Why they match | Preferences · evidence | Contact |", "| --- | --- | --- | --- | --- |"] + [row(i, e, r) for i, (e, r) in enumerate(entries, 1)]
    out = ["# Recommended people", "", count, ""] + table + ["", "## Profiles", ""]
    for i, (e, _) in enumerate(entries, 1): out += [re.sub(r"^### ", f"### {i}. ", e, count=1), ""]
    out += ["## Leads requiring verification", ""]
    for f in sorted(glob.glob(f"{R}/leads-*.jsonl")):
        for line in open(f, encoding="utf-8"):
            try: x = json.loads(line); out.append(f"- **{x.get('name', '?')}** — {x.get('url', '')} — {x.get('missing', '')}")
            except Exception: pass
    out += ["", "## Coverage", ""] + [open(f, encoding="utf-8").read().strip() + "\n" for f in sorted(glob.glob(f"{R}/coverage-*.md"))]
    open(f"{R}/people-final.md", "w", encoding="utf-8").write("\n".join(out).rstrip() + "\n")
    return "\n".join([count, ""] + table + ["", f"Full profiles, leads and coverage: {R}/people-final.md ({filled} without a written profile, filled from the finder record)",
        "Before delivery, follow Contacts on the final selection (work_emails.py --shortlist)."])
sp = f"{R}/state.json"
s = json.load(open(sp)) if os.path.exists(sp) else {"agents": {}, "assigned": [], "batches": 0}
now, req = time.time(), open(f"{R}/request.md", encoding="utf-8").read().strip()
s.setdefault("t0", now); s.setdefault("start_failures", 0)
late = now - s["t0"] > DEADLINE
run = running_ids()
for aid, a in s["agents"].items():
    if a["status"] != "running": continue
    if aid not in run: a["status"] = "done"; a["end"] = now
    elif a.get("steered") and now - a["steered"] > (GRACE if not late else min(GRACE, 180)): sh("okou", "subagent", "kill", aid); a["status"] = "stopped"; a["end"] = now
    elif not a.get("steered") and (now - a["t"] > CAP or late): sh("okou", "subagent", "steer", "-p", aid, WRAP_UP[a["role"]]); a["steered"] = now
for k in (1, 2):
    if not any(a["role"] == "finder" and a["k"] == k for a in s["agents"].values()):
        route = re.search(rf"(?ms)^Finder {k}:\s*(.+?)(?=^Finder \d:|\Z)", open(f"{R}/routes.md", encoding="utf-8").read()).group(1).strip()
        p = f"{R}/finder-{k}-prompt.md"; open(p, "w", encoding="utf-8").write(req + "\n\n" + FINDER.format(k=k, route=route, r=R))
        aid = start(p) if not late else None
        if aid: s["agents"][aid] = {"role": "finder", "k": k, "t": now, "status": "running"}
        else: s["start_failures"] += 1
running = sum(a["status"] == "running" for a in s["agents"].values())
finding = sum(a["status"] == "running" for a in s["agents"].values() if a["role"] == "finder")
people = candidates(); assigned = set(s["assigned"])
pending = sorted([r for r in people if keys(r)[0] not in assigned], key=lambda r: -(r.get("relevance") or 0))
while not late and running < MAX_RUNNING and pending and (len(pending) >= START_AT or not finding):
    batch = pending[:BATCH]; b = s["batches"] + 1
    with open(f"{R}/batch-{b}.jsonl", "w", encoding="utf-8") as o:
        for r in batch: o.write(json.dumps(r, ensure_ascii=False) + "\n")
    p = f"{R}/profiler-{b}-prompt.md"; open(p, "w", encoding="utf-8").write(req + "\n\n" + PROFILER.format(k=b, r=R))
    aid = start(p)
    if not aid: os.remove(f"{R}/batch-{b}.jsonl"); s["start_failures"] += 1; break
    s["agents"][aid] = {"role": "profiler", "k": b, "t": now, "status": "running"}
    s["batches"] = b; s["assigned"] += [keys(r)[0] for r in batch]; pending = pending[BATCH:]; running += 1
json.dump(s, open(sp, "w"), indent=1)
prof = [a for a in s["agents"].values() if a["role"] == "profiler"]
line = f"{time.strftime('%H:%M:%S', time.gmtime(now))} finders running {finding}/2 | people {len(people)}, waiting {len(pending)} | profilers running {sum(a['status'] == 'running' for a in prof)}, finished {sum(a['status'] != 'running' for a in prof)} | start failures {s['start_failures']}{' | past deadline' if late else ''}"
print(line); open(f"{R}/tick.log", "a", encoding="utf-8").write(line + "\n")
finished = not finding and not pending and running == 0 and any(a["role"] == "finder" for a in s["agents"].values())
hard_stop = late and running == 0 or now - s["t0"] > DEADLINE + GRACE or (s["start_failures"] >= 10 and running == 0)
if finished or hard_stop:
    for aid, a in s["agents"].items():
        if a["status"] == "running": sh("okou", "subagent", "kill", aid); a["status"] = "stopped"; a["end"] = now
    json.dump(s, open(sp, "w"), indent=1)
    print(merge(people) + ("" if finished else "\n(Stopped at the time limit.)")); print("DONE"); sys.exit(0)
sys.exit(1)
