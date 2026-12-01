import glob, hashlib, json, os, re, subprocess, sys, tempfile, time
R = os.path.dirname(os.path.abspath(__file__))
MAX_RUNNING, BATCH, START_AT = 3, 8, 6
CAP, GRACE, DEADLINE = 1200, 300, 4800
WRAP_UP = {"finder": "Time is up. Right now, append every person you have confirmed to your candidates file, your leads to your leads file, and your coverage notes to your coverage file, then reply `done`.", "profiler": "Time is up. Right now, append every entry you have finished to your profiles file, then reply `done`."}
FINDER = """You are finder {k} of 2 for this request. The other finder works on the same request at the same time. Your starting route: {route} Follow any lead beyond it, and search in the languages and regions the request names.
Find the people who meet the requirements, using How to work and Tools in `{r}/SKILL.md`; do not write profiles or a report. Run data calls as `python3 {r}/compact.py call <tool> '<input JSON>'` instead of `okou data call`: it saves the full response the same way and prints one short entry per result (name or title, link, current role, date and a short excerpt; add `--terms 'word|phrase'` to take the excerpts around words from the requirements). Read a result in full only when its entry suggests the person may qualify, with `python3 {r}/compact.py <saved file> --item <n>` (add `--terms` to see only the relevant passages); do not print whole saved responses. Only natural persons count: for a channel, studio, team or company, record the identifiable person behind it, or list it as a lead. Before checking a person, look in `{r}/candidates-*.jsonl` and, if it exists, `{r}/exclude.md`, and skip anyone already listed.
Each time you confirm a person, immediately append one JSON line for them to `{r}/candidates-{k}.jsonl` with: name, affiliation (organization, channel, studio or institution), role, links (the person's own identity pages, such as a professional profile, channel or social account, repository account, or faculty, author or personal page), why (one or two sentences on why they meet the requirements, with links), excerpt (the relevant original text from the pages you read, up to about 1,500 characters), sources (a list of {{url, saved_file, item}} for the pages you read, using the saved file path and the result number [n] that `compact.py` prints) and relevance (1-5 for this request). Append people with a requirement not yet shown to `{r}/leads-{k}.jsonl` as {{name, url, missing}}.
Write each line as soon as the person is confirmed, not at the end: anything not in the file when you stop is lost. Do not ask questions. Stop when your route and the leads it opens are covered, or new searches mostly return people already listed. Before stopping, write the directions you covered and did not reach to `{r}/coverage-{k}.md`, then reply `done`."""
PROFILER = """You are profiler {k} for this request. Write a profile for every person in `{r}/batch-{k}.jsonl`, in order. Their qualification is already settled; your job is only to add information.
Start from each person's recorded `why`, `excerpt` and `sources` instead of fetching those pages again: for a source with a `saved_file`, read that person's record with `python3 {r}/compact.py <saved_file> --item <item> --terms 'word|phrase'` (or find them with `--terms '<their name>'` when no item is given); saved search and profile responses often already hold the work history, about text and posts you need. Fetch new pages only for details that are still missing, such as public contacts or specific works, and do not print whole saved files. Follow Profiles and Contacts in `{r}/SKILL.md`. Cover what this request needs to compare and reach each person, for example: creators - representative works with links, format, language, audience, and brand or commission work; investors - firm, stage and sector focus, and specific deals with their role in them; researchers and experts - specific projects, methods, publications and results; candidates for hire - the work they did, skills shown in it, scope and results; customer, partner or account contacts - current role scope, the processes or systems they own, and organization context. For contacts, prefer the channel the request asks for, such as a business email or booking form in a bio, an agency or management contact, a firm contact page, an institutional page or a professional profile.
Append one JSON line per completed person to `{r}/profiles-{k}.jsonl` immediately, with name and affiliation (the batch record's exact values), links (the batch record's exact own identity links), entry (the complete Markdown entry as one string), and contacts (an array of {{kind, channel, value, source_url}} for sourced professional contacts, or [] when missing). For kind use public_professional, verified_work, indirect or user_provided; for channel use email, work_phone, profile, website or other. Preserve each contact's source URL; do not invent contacts or provenance. If an explicit sourced restriction prohibits outreach for this task, also include crm: {{"Do not contact": true}} and explain the restriction with its source in entry; otherwise omit crm, never infer consent. Do not also write a duplicate Markdown file. For entry, start with `### <name> — <affiliation>` using the batch record's exact name and affiliation, then a literal `Identity: <the record's links, space-separated>` line and labeled lines for role and affiliation, why they match (from the record, with links), profile, sources and contact. End each entry with one line in exactly this form: `Fit: preferences met <n> of <m>; evidence <direct|indirect>; relevance <1-5>`, where n counts the request's listed preferences that your sources show for this person (name them in the profile), m is the number of listed preferences, evidence is `direct` when the person's own record or work shows each requirement and `indirect` when it rests on organization or secondary sources, and relevance is your rating for this request after reading everything. Do not ask questions. Reply `done` when every person has an entry."""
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
    written, contacts, restrictions = {}, {}, {}
    for f in glob.glob(f"{R}/profiles-*.jsonl"):
        with open(f, encoding="utf-8") as source:
            for line in source:
                try: p = json.loads(line)
                except ValueError: continue
                if not isinstance(p, dict) or not isinstance(p.get("entry"), str): continue
                own = tuple(nu(x) for x in (p.get("links") or []) if isinstance(x, str) and x.strip())
                # Keep separate records even when their name/affiliation is ambiguous.
                k = (norm(p.get("name")), norm(p.get("affiliation")), own, len(written))
                written[k] = p["entry"]
                contacts[k] = p.get("contacts") if isinstance(p.get("contacts"), list) else []
                restrictions[k] = isinstance(p.get("crm"), dict) and p["crm"].get("Do not contact") in (True, "Yes")
    for f in glob.glob(f"{R}/profiles-*.md"):
        with open(f, encoding="utf-8") as source:
            parts = re.split(r"(?m)^(?=### )", source.read())
        for part in parts:
            if part.startswith("### "):
                e = re.split(r"(?m)^#{1,2} ", part)[0].rstrip()
                heading = re.split(r"\s[—–-]\s", e[4:].splitlines()[0], maxsplit=1)
                written.setdefault((norm(heading[0]), norm(heading[1]) if len(heading) > 1 else ""), e)
    def find(r):
        identity = (norm(r.get("name")), norm(r.get("affiliation") or r.get("organization")))
        links = {nu(x) for x in (r.get("links") or []) if isinstance(x, str) and x.strip()}
        # JSONL identity comes from the batch links, not citations in the entry.
        for k in written:
            if len(k) > 2 and k[:2] == identity and links & set(k[2]): return k
        for k in written:
            if len(k) > 2 and links & set(k[2]): return k
        for k in written:
            if len(k) > 2 and k[:2] == identity and (not links or not k[2]): return k
        if identity in written: return identity
        for k, e in written.items():
            if len(k) > 2: continue
            own = re.search(r"(?im)^Identity:[ \t]*(.+)$", e)
            if own and links & {nu(x) for x in re.findall(r"https?://[^\s)\]>|]+", own.group(1))}: return k
    def fit(e, finder_rel):
        m = re.search(r"Fit:\s*preferences met (\d+) of \d+;\s*evidence (direct|indirect);\s*relevance (\d)", e, re.I)
        return (-int(m.group(1)), m.group(2).lower() != "direct", -int(m.group(3)), -finder_rel) if m else (0, True, 0, -finder_rel)
    # Assign before display sorting so ranking cannot change collision suffixes.
    identified, used = [], set()
    for r in people:
        seed = next((x for x in (r.get("links") or []) if isinstance(x, str) and x.strip()), None)
        seed = seed or json.dumps([r.get("name") or "", r.get("affiliation") or r.get("organization") or "", r.get("role") or ""], ensure_ascii=False)
        base = r.get("person_id") or hashlib.sha256(seed.encode("utf-8")).hexdigest()
        person_id, suffix = base, 2
        if r.get("person_id") and str(person_id).casefold() in used:
            raise ValueError("Conflicting provided person_id; resolve it without merging or dropping a person.")
        while str(person_id).casefold() in used: person_id = f"{base}-{suffix}"; suffix += 1
        used.add(str(person_id).casefold())
        identified.append(dict(r, person_id=person_id))
    entries, filled = [], 0
    for r in sorted(identified, key=lambda r: -(r.get("relevance") or 0)):
        k = find(r); e = written.pop(k) if k else None
        if e is None:
            filled += 1
            links = " · ".join(dict.fromkeys([x for x in (r.get("links") or []) if isinstance(x, str)] + [x.get("url", "") for x in (r.get("sources") or []) if isinstance(x, dict)]))
            e = "\n".join([f"### {r.get('name')} — {r.get('affiliation') or r.get('organization') or ''}", f"- **Role:** {r.get('role', '')}", f"- **Why they match:** {r.get('why', '')}", f"- **Sources:** {links}"])
        known_contacts = list(r.get("contacts") or [])
        for contact in contacts.get(k, []):
            if contact not in known_contacts: known_contacts.append(contact)
        saved = dict(r, profile=e, contacts=known_contacts)
        if restrictions.get(k): saved["crm"] = dict(r.get("crm") or {}, **{"Do not contact": True})
        entries.append((fit(e, r.get("relevance") or 0), len(entries), e, saved))
    entries = [(e, r) for _, _, e, r in sorted(entries, key=lambda x: x[:2])]
    count = f"**{len(entries)} people recommended**"
    table = ["| # | Person | Why they match | Preferences · evidence | Contact |", "| --- | --- | --- | --- | --- |"] + [row(i, e, r) for i, (e, r) in enumerate(entries, 1)]
    out = ["# Recommended people", "", count, ""] + table + ["", "## Profiles", ""]
    for i, (e, _) in enumerate(entries, 1): out += [re.sub(r"^### ", f"### {i}. ", e.rstrip(), count=1), ""]
    out += ["## Leads requiring verification", ""]
    leads, coverage = [], []
    for f in sorted(glob.glob(f"{R}/leads-*.jsonl")):
        with open(f, encoding="utf-8") as source:
            for line in source:
                try:
                    x = json.loads(line); out.append(f"- **{x.get('name', '?')}** — {x.get('url', '')} — {x.get('missing', '')}")
                    leads.append(x)
                except Exception: pass
    for f in sorted(glob.glob(f"{R}/coverage-*.md")):
        with open(f, encoding="utf-8") as source: coverage.append(source.read())
    out += ["", "## Coverage", ""] + [text.strip() + "\n" for text in coverage]
    with open(f"{R}/people-final.md", "w", encoding="utf-8") as target: target.write("\n".join(out).rstrip() + "\n")
    request = ""
    if os.path.exists(f"{R}/request.md"):
        with open(f"{R}/request.md", encoding="utf-8") as source: request = source.read()
    metadata = {}
    if os.path.exists(f"{R}/people.json"):
        with open(f"{R}/people.json", encoding="utf-8") as source: previous = json.load(source)
        metadata = {k: previous[k] for k in ("title", "scenario", "time_zone") if k in previous}
    fd, path = tempfile.mkstemp(prefix=".people-", suffix=".tmp", dir=R)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as target:
            json.dump(dict(metadata, request=request, people=[r for _, r in entries], leads=leads, coverage=coverage), target, ensure_ascii=False, indent=2)
            target.write("\n")
        os.replace(path, f"{R}/people.json")
    finally:
        if os.path.exists(path): os.remove(path)
    return "\n".join([count, ""] + table + ["", f"Full profiles, leads and coverage: {R}/people-final.md ({filled} without a written profile, filled from the finder record)"])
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
