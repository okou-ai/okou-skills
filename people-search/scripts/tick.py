import glob, json, os, re, subprocess, sys, time
R = os.path.dirname(os.path.abspath(__file__))
# Stage 1 finds people and delivers the list; stage 2 (`tick.py profile <selection>`) profiles only the people the user picks.
MAX_RUNNING, FIRST_WAVE, MIN_FIRST = 3, 600, 5
CAP, STOP_GRACE, GRACE, DEADLINE = 1200, 120, 300, 4800
WRAP_UP = {"finder": "Time is up. Right now, record every person you have confirmed and your leads, write your coverage notes to your coverage file, then reply `done`.", "profiler": "Time is up. Right now, append every entry you have finished to your profiles file, then reply `done`."}
STOP = "Enough people have been found for the first delivery. Stop searching now: record anyone you have already confirmed, write the directions you covered and the ones you did not reach to `{r}/coverage-{k}.md`, then reply `done`."
FINDER = """You are finder {k} of 2 for this request. The other finder works on the same request at the same time. Your starting route: {route} Follow any lead beyond it, and search in the languages and regions the request names.
Find the people who meet the requirements, using How to work and Tools in `{r}/SKILL.md`; do not write profiles or a report. Run data calls as `python3 {r}/compact.py call <tool> '<input JSON>'` instead of `okou data call`: it saves the full response the same way and prints one short entry per result (name or title, link, current role, date and a short excerpt; add `--terms 'word|phrase'` to take the excerpts around words from the requirements). The list already hides people either finder has recorded and anyone in `exclude.md`, and marks people you opened before. When `{r}/checks.json` exists, each entry shows one line per requirement: ✓ with the field or passage that shows it, ? when the result does not show it; results whose profile field contradicts a requirement are hidden and named at the end. Confirm a person straight from the list when every requirement shows ✓ with a passage or field that establishes it. Read a result in full only when a requirement is still unclear, with `python3 {r}/compact.py <saved file> --item <n> --terms 'word|phrase'`; do not print whole saved responses. Only natural persons count: for a channel, studio, team or company, record the identifiable person behind it, or record it as a lead.
Each time you confirm a person, record them at once with `python3 {r}/compact.py confirm <saved file> --item <n> --finder {k} --why '<one or two sentences on why they meet the requirements>' --relevance <1-5 for this request> --terms '<words from the requirements>'`. The script copies the name, role, organization, profile links, the matching passages and the source from that saved result, and refuses anyone already recorded. When the result is a page about the person rather than their own profile, add `--name '<person>'` and, when known, `--role`, `--affiliation` and `--link <their own profile URL>`; add `--also <saved file>:<n>` for another saved result that supports them. Record a person with a requirement not yet shown with `python3 {r}/compact.py lead <saved file> --item <n> --finder {k} --missing '<what is not shown>'` (add `--name` for a page). Do not write or read the candidates and leads files yourself.
Record each person as soon as they are confirmed, not at the end: anyone not recorded when you stop is lost. Do not ask questions. Stop when your route and the leads it opens are covered, or new searches mostly return people already recorded. Before stopping, write the directions you covered and did not reach to `{r}/coverage-{k}.md`, then reply `done`."""
PROFILER = """You are profiler {k} for this request. Write a profile for every person in `{r}/batch-{k}.jsonl`, in order. Their qualification is already settled; your job is only to add information.
Start from each person's recorded `why`, `excerpt` and `sources` instead of fetching those pages again: for a source with a `saved_file`, read that person's record with `python3 {r}/compact.py <saved_file> --item <item> --terms 'word|phrase'` (or find them with `--terms '<their name>'` when no item is given); saved search and profile responses often already hold the work history, about text and posts you need. Fetch new pages only for details that are still missing, such as public contacts or specific works, and do not print whole saved files. Follow Profiles and Contacts in `{r}/SKILL.md`. Cover what this request needs to compare and reach each person, for example: creators - representative works with links, format, language, audience, and brand or commission work; investors - firm, stage and sector focus, and specific deals with their role in them; researchers and experts - specific projects, methods, publications and results; candidates for hire - the work they did, skills shown in it, scope and results; customer, partner or account contacts - current role scope, the processes or systems they own, and organization context. For contacts, prefer the channel the request asks for, such as a business email or booking form in a bio, an agency or management contact, a firm contact page, an institutional page or a professional profile.
Append each person's entry to `{r}/profiles-{k}.md` as soon as it is done: start with `### <name> — <affiliation>` using the batch record's exact name and affiliation, then a literal `Identity: <the record's links, space-separated>` line and labeled lines for role and affiliation, why they match (from the record, with links), profile, sources and contact. End each entry with one line in exactly this form: `Fit: preferences met <n> of <m>; evidence <direct|indirect>; relevance <1-5>`, where n counts the request's listed preferences that your sources show for this person (name them in the profile), m is the number of listed preferences, evidence is `direct` when the person's own record or work shows each requirement and `indirect` when it rests on organization or secondary sources, and relevance is your rating for this request after reading everything. Do not ask questions. Reply `done` when every person has an entry."""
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
    return "\n".join([count, ""] + table + ["", f"Full profiles, leads and coverage: {R}/people-final.md ({filled} without a written profile, filled from the finder record)"])
def target():
    try: v = open(f"{R}/target.txt", encoding="utf-8").read().strip()
    except Exception: return None
    return int(v) if v.isdigit() and int(v) > 0 else None
def ordered(people): return sorted(people, key=lambda r: -(r.get("relevance") or 0))
def links_of(r): return list(dict.fromkeys([x for x in (r.get("links") or []) if isinstance(x, str) and x.startswith("http")] + [x.get("url", "") for x in (r.get("sources") or []) if isinstance(x, dict) and str(x.get("url", "")).startswith("http")]))
def coverage():
    return [open(f, encoding="utf-8").read().strip() for f in sorted(glob.glob(f"{R}/coverage-*.md"))]
def leads():
    out = []
    for f in sorted(glob.glob(f"{R}/leads-*.jsonl")):
        for line in open(f, encoding="utf-8"):
            try: out.append(json.loads(line))
            except Exception: pass
    return out
def listing(people, note):
    """The list without profiles: table, details, leads and coverage. Saves people-list.md and the order used for later selections."""
    people = ordered(people)
    json.dump([keys(r)[0] for r in people], open(f"{R}/order.json", "w"))
    count = f"**{len(people)} people found** ({note})"
    table = ["| # | Person | Why they match | Relevance |", "| --- | --- | --- | --- |"]
    details = []
    for i, r in enumerate(people, 1):
        who = cell(r.get("name"), 60); ro = " · ".join(x for x in (cell(r.get("role"), 50), cell(r.get("affiliation") or r.get("organization"), 50)) if x)
        ls = links_of(r); why = re.split(r"(?<=[.!?。！？])\s+", cell(r.get("why"), 400))[0]
        table.append(f"| {i} | {who}{f' ({ro})' if ro else ''} | {cell(why, 160)}{f' [link]({ls[0]})' if ls else ''} | {r.get('relevance') or '—'} |")
        details += [f"### {i}. {r.get('name')} — {r.get('affiliation') or r.get('organization') or ''}", f"- **Role:** {r.get('role') or ''}", f"- **Why they match:** {r.get('why') or ''}",
                    f"- **Evidence:** {cell(r.get('excerpt'), 600)}", f"- **Links:** {' · '.join(ls)}", ""]
    ld = leads(); cv = coverage()
    out = ["# People found", "", count, ""] + table + ["", "## Details", ""] + details + ["## Leads requiring verification", ""]
    out += [f"- **{x.get('name', '?')}** — {x.get('url', '')} — {x.get('missing', '')}" for x in ld] or ["None."]
    out += ["", "## Coverage", ""] + (cv or ["No coverage notes."])
    open(f"{R}/people-list.md", "w", encoding="utf-8").write("\n".join(out).rstrip() + "\n")
    notes = "\n".join(cell(c, 700) for c in cv) or "none written"
    return "\n".join([count, ""] + table + ["", f"Leads with a requirement not yet shown: {len(ld)}", f"Finder coverage notes: {notes}", f"Full list with evidence, leads and coverage: {R}/people-list.md"])
def select(arg, people):
    order = json.load(open(f"{R}/order.json")) if os.path.exists(f"{R}/order.json") else [keys(r)[0] for r in ordered(people)]
    by = {keys(r)[0]: r for r in people}; seq = [by[k] for k in order if k in by]
    a = (arg or "all").strip().lower(); picked = []
    if a in ("all", "everyone", "全部"): return seq
    m = re.fullmatch(r"(?:top|前)\s*(\d+)", a)
    if m: return seq[:int(m.group(1))]
    numeric = re.fullmatch(r"[\d\s,，;；\-–~]+", arg or "")
    for part in re.split(r"[,，;；\s]+" if numeric else r"[,，;；]+", arg):
        part = part.strip()
        r = re.fullmatch(r"(\d+)\s*[-–~]\s*(\d+)", part)
        if r: picked += seq[int(r.group(1)) - 1:int(r.group(2))]
        elif part.isdigit() and 1 <= int(part) <= len(seq): picked.append(seq[int(part) - 1])
        elif part.strip():
            picked += [x for x in seq if norm(part) and norm(part) in norm(x.get("name"))]
    return list({keys(x)[0]: x for x in picked}.values())
def stopall(s, now):
    for aid, a in s["agents"].items():
        if a["status"] == "running": sh("okou", "subagent", "kill", aid); a["status"] = "stopped"; a["end"] = now
sp = f"{R}/state.json"
s = json.load(open(sp)) if os.path.exists(sp) else {"agents": {}, "assigned": [], "batches": 0}
now, req = time.time(), open(f"{R}/request.md", encoding="utf-8").read().strip()
s.setdefault("t0", now); s.setdefault("start_failures", 0)
run = running_ids()
for aid, a in s["agents"].items():
    if a["status"] != "running": continue
    if aid not in run: a["status"] = "done"; a["end"] = now
    elif a.get("steered") and now - a["steered"] > GRACE: sh("okou", "subagent", "kill", aid); a["status"] = "stopped"; a["end"] = now
    elif not a.get("steered") and now - a["t"] > CAP: sh("okou", "subagent", "steer", "-p", aid, WRAP_UP[a["role"]]); a["steered"] = now
people = candidates()
if len(sys.argv) > 2 and sys.argv[1] == "profile":
    # Stage 2: profile only the people the user picked, split across up to 3 profilers at once.
    p = s.get("profile")
    if not p or p.get("selection") != sys.argv[2] and p.get("done"):
        chosen = select(sys.argv[2], people)
        if not chosen: print(f"No one in the list matches '{sys.argv[2]}'. Use all, top 5, numbers such as 1,3,5-7, or names."); print("DONE"); sys.exit(0)
        n = min(MAX_RUNNING, len(chosen)); size = -(-len(chosen) // n)
        p = s["profile"] = {"selection": sys.argv[2], "t": now, "people": [keys(r)[0] for r in chosen], "pending": [chosen[i:i + size] for i in range(0, len(chosen), size)], "done": False}
    while p["pending"] and sum(a["status"] == "running" for a in s["agents"].values()) < MAX_RUNNING:
        batch = p["pending"].pop(0); b = s["batches"] + 1
        with open(f"{R}/batch-{b}.jsonl", "w", encoding="utf-8") as o:
            for r in batch: o.write(json.dumps(r, ensure_ascii=False) + "\n")
        path = f"{R}/profiler-{b}-prompt.md"; open(path, "w", encoding="utf-8").write(req + "\n\n" + PROFILER.format(k=b, r=R))
        aid = start(path)
        if not aid: os.remove(f"{R}/batch-{b}.jsonl"); s["start_failures"] += 1; p["pending"].insert(0, batch); break
        s["agents"][aid] = {"role": "profiler", "k": b, "t": now, "status": "running"}; s["batches"] = b
    prof = [a for a in s["agents"].values() if a["role"] == "profiler" and a["t"] >= p["t"]]
    line = f"{time.strftime('%H:%M:%S', time.gmtime(now))} profiling {len(p['people'])} people | profilers running {sum(a['status'] == 'running' for a in prof)}, finished {sum(a['status'] != 'running' for a in prof)} | start failures {s['start_failures']}"
    print(line); open(f"{R}/tick.log", "a", encoding="utf-8").write(line + "\n")
    if (not p["pending"] and prof and all(a["status"] != "running" for a in prof)) or s["start_failures"] >= 10 or now - p["t"] > CAP + GRACE:
        stopall(s, now); p["done"] = True; json.dump(s, open(sp, "w"), indent=1)
        picked = set(p["people"]); print(merge([r for r in people if keys(r)[0] in picked])); print("DONE"); sys.exit(0)
    json.dump(s, open(sp, "w"), indent=1); sys.exit(1)
# Stage 1: two finders search; deliver the list without profiles.
if s.get("delivered"):
    print(listing(people, s["delivered"])); print("DONE"); sys.exit(0)
late = now - s["t0"] > CAP
for k in (1, 2):
    if not any(a["role"] == "finder" and a["k"] == k for a in s["agents"].values()) and not late:
        route = re.search(rf"(?ms)^Finder {k}:\s*(.+?)(?=^Finder \d:|\Z)", open(f"{R}/routes.md", encoding="utf-8").read()).group(1).strip()
        path = f"{R}/finder-{k}-prompt.md"; open(path, "w", encoding="utf-8").write(req + "\n\n" + FINDER.format(k=k, route=route, r=R))
        aid = start(path)
        if aid: s["agents"][aid] = {"role": "finder", "k": k, "t": now, "status": "running"}
        else: s["start_failures"] += 1
finding = [a for a in s["agents"].values() if a["role"] == "finder" and a["status"] == "running"]
n, goal, t = len(people), target(), now - s["t0"]
reason = None
if goal and n >= goal: reason = f"reached the requested {goal}"
elif not goal and t >= FIRST_WAVE and n >= MIN_FIRST: reason = "first delivery after 10 minutes of searching"
elif t >= CAP: reason = "20-minute search limit"
elif any(a["role"] == "finder" for a in s["agents"].values()) and not finding and s["start_failures"] < 10: reason = "both finders covered their routes"
elif s["start_failures"] >= 10: reason = "finders could not start"
line = f"{time.strftime('%H:%M:%S', time.gmtime(now))} finders running {len(finding)}/2 | people {n}, waiting 0 | profilers running 0, finished 0 | start failures {s['start_failures']}" + (f" | stopping: {reason}" if reason else "")
print(line); open(f"{R}/tick.log", "a", encoding="utf-8").write(line + "\n")
if reason:
    if not s.get("stopping"):
        s["stopping"] = now; s["reason"] = reason
        for aid, a in s["agents"].items():
            if a["status"] == "running" and a["role"] == "finder": sh("okou", "subagent", "steer", "-p", aid, STOP.format(r=R, k=a["k"])); a["steered"] = now
    if not finding or now - s["stopping"] > STOP_GRACE:
        stopall(s, now); people = candidates(); s["delivered"] = s["reason"]; json.dump(s, open(sp, "w"), indent=1)
        print(listing(people, s["reason"])); print("DONE"); sys.exit(0)
elif goal and t >= FIRST_WAVE and n and not s.get("waved"):
    s["waved"] = now; json.dump(s, open(sp, "w"), indent=1)
    print(listing(people, f"{n} of the requested {goal} so far; still searching")); print("WAVE"); sys.exit(0)
json.dump(s, open(sp, "w"), indent=1)
sys.exit(1)
