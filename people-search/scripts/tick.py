import glob, json, os, re, shutil, subprocess, sys, time
R = os.environ.get("RELAY_DIR", "/home/user/workspace/relay")
SOP = "c2e1e39e-712f-4290-88d5-00eb3663cd8c"
MAX_RUNNING, BATCH, START_AT = 3, 8, 6
CAP, GRACE, DEADLINE = (int(os.environ.get(k, d)) for k, d in (("RELAY_CAP", 1200), ("RELAY_GRACE", 300), ("RELAY_DEADLINE", 4800)))
WRAP_UP = {"finder": "Time is up. Right now, append every person you have confirmed to your candidates file, your leads to your leads file, and your coverage notes to your coverage file, then reply `done`.", "profiler": "Time is up. Right now, append every entry you have finished to your profiles file, then reply `done`."}
FINDER = """You are finder {k} of 2 for this request. The other finder works on the same request at the same time. Your starting route: {route} Follow any lead beyond it, and search in the languages and regions the request names.
Find the people who meet the requirements, using the search and confirmation rules of the People Search SOP (`okou workflow view {sop}`); do not write profiles or a report. Run data calls as `python3 {r}/compact.py call <tool> '<input JSON>'` instead of `okou data call`: it saves the full response the same way and prints one short entry per result (name or title, link, current role, date and a short excerpt; add `--terms 'word|phrase'` to take the excerpts around words from the requirements). Read a result in full only when its entry suggests the person may qualify, with `python3 {r}/compact.py <saved file> --item <n>` (add `--terms` to see only the relevant passages); do not print whole saved responses. Only natural persons count: for a channel, studio, team or company, record the identifiable person behind it, or list it as a lead. Before checking a person, look in `{r}/candidates-*.jsonl` and skip anyone already listed.
Each time you confirm a person, immediately append one JSON line for them to `{r}/candidates-{k}.jsonl` with: name, affiliation (organization, channel, studio or institution), role, links (the person's own identity pages, such as a professional profile, channel or social account, repository account, or faculty, author or personal page), why (one or two sentences on why they meet the requirements, with links), excerpt (the relevant original text from the pages you read, up to about 1,500 characters), sources (a list of {{url, saved_file, item}} for the pages you read, using the saved file path and the result number [n] that `compact.py` prints) and relevance (1-5 for this request). Append people with a requirement not yet shown to `{r}/leads-{k}.jsonl` as {{name, url, missing}}.
Write each line as soon as the person is confirmed, not at the end: anything not in the file when you stop is lost. Do not ask questions. Stop when your route and the leads it opens are covered, or new searches mostly return people already listed. Before stopping, write the directions you covered and did not reach to `{r}/coverage-{k}.md`, then reply `done`."""
PROFILER = """You are profiler {k} for this request. Write a profile for every person in `{r}/batch-{k}.jsonl`, in order. Their qualification is already settled; your job is only to add information.
Start from each person's recorded `why`, `excerpt` and `sources` instead of fetching those pages again: for a source with a `saved_file`, read that person's record with `python3 {r}/compact.py <saved_file> --item <item> --terms 'word|phrase'` (or find them with `--terms '<their name>'` when no item is given); saved search and profile responses often already hold the work history, about text and posts you need. Fetch new pages only for details that are still missing, such as public contacts or specific works, and do not print whole saved files. Append every URL you fetch to `{r}/fetched-{k}.txt`, one per line. Follow the Profiles and Contacts rules of the People Search SOP (`okou workflow view {sop}`). Cover what this request needs to compare and reach each person, for example: creators - representative works with links, format, language, audience, and brand or commission work; investors - firm, stage and sector focus, and specific deals with their role in them; researchers and experts - specific projects, methods, publications and results; candidates for hire - the work they did, skills shown in it, scope and results; customer, partner or account contacts - current role scope, the processes or systems they own, and organization context. For contacts, prefer the channel the request asks for, such as a business email or booking form in a bio, an agency or management contact, a firm contact page, an institutional page or a professional profile.
Append each person's entry to `{r}/profiles-{k}.md` as soon as it is done: start with `### <name> — <affiliation>` and follow it with labeled lines for role and affiliation, why they match (from the record, with links), profile, sources and contact. End each entry with one line in exactly this form: `Fit: preferences met <n> of <m>; evidence <direct|indirect>; relevance <1-5>`, where n counts the request's listed preferences that your sources show for this person (name them in the profile), m is the number of listed preferences, evidence is `direct` when the person's own record or work shows each requirement and `indirect` when it rests on organization or secondary sources, and relevance is your rating for this request after reading everything. Do not ask questions. Reply `done` when every person has an entry."""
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
def merge(people):
    written = {}
    for f in glob.glob(f"{R}/profiles-*.md"):
        for part in re.split(r"(?m)^(?=### )", open(f, encoding="utf-8").read()):
            if part.startswith("### "):
                e = re.split(r"(?m)^#{1,2} ", part)[0].rstrip()
                written.setdefault(norm(re.split(r"\s[—–-]\s", e[4:].splitlines()[0])[0]), e)
    def find(r):
        n, links = norm(r.get("name")), [nu(x) for x in (r.get("links") or []) if isinstance(x, str) and x.strip()]
        for k, e in written.items():
            if k == n or (n and (k.startswith(n + " ") or n.startswith(k + " "))) or any(l and l in nu(e) for l in links): return k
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
        entries.append((fit(e, r.get("relevance") or 0), len(entries), e))
    entries += [(fit(e, 0), len(entries) + i, e) for i, e in enumerate(written.values())]
    entries = [e for _, _, e in sorted(entries)]
    out = ["# Recommended people", "", f"**Recommended: {len(entries)}**", "", "## Main recommendations", ""]
    for i, e in enumerate(entries, 1): out += [re.sub(r"^### ", f"### {i}. ", e, count=1), ""]
    out += ["## Leads requiring verification", ""]
    for f in sorted(glob.glob(f"{R}/leads-*.jsonl")):
        for line in open(f, encoding="utf-8"):
            try: x = json.loads(line); out.append(f"- **{x.get('name', '?')}** — {x.get('url', '')} — {x.get('missing', '')}")
            except Exception: pass
    out += ["", "## Coverage", ""] + [open(f, encoding="utf-8").read().strip() + "\n" for f in sorted(glob.glob(f"{R}/coverage-*.md"))]
    open(f"{R}/people-final.md", "w", encoding="utf-8").write("\n".join(out).rstrip() + "\n")
    read = {nu(x.get("url")) for r in people for x in (r.get("sources") or []) if isinstance(x, dict)}
    fetched = [nu(l) for f in glob.glob(f"{R}/fetched-*.txt") for l in open(f, encoding="utf-8") if l.strip()]
    return f"{len(entries)} people in {R}/people-final.md ({filled} without a written profile, filled from the finder record); profilers fetched {len(fetched)} URLs, {sum(u in read for u in fetched)} already read by finders"
def snapshot(s):
    os.makedirs(f"{R}/logs", exist_ok=True)
    for aid, a in s["agents"].items():
        if a["status"] != "running": continue
        if "stdout" not in a:
            m = re.search(r'"stdout":\s*"([^"]+)"', sh("okou", "subagent", "inspect", aid).stdout); a["stdout"] = m.group(1) if m else ""
        if a["stdout"] and os.path.exists(a["stdout"]): shutil.copyfile(a["stdout"], f"{R}/logs/agent-{aid}.stdout")
def stats(s):
    out, rows = [], []
    files = [f for f in glob.glob(os.path.expanduser("~/.pi/agent/sessions/**/*.jsonl"), recursive=True) if os.path.getmtime(f) >= s["t0"] - 600] + sorted(glob.glob(f"{R}/logs/agent-*.stdout"))
    for f in files:
        if f.endswith(".stdout") and any(r["file"].endswith(".jsonl") for r in rows) and not any(r["file"].endswith(".stdout") for r in rows) and len([r for r in rows if r["label"] != "coordinator"]) >= len(s["agents"]): break
        msgs, seen = [], set()
        for line in open(f, encoding="utf-8", errors="replace"):
            try: e = json.loads(line)
            except Exception: continue
            m = e.get("message") if isinstance(e, dict) and e.get("type") in ("message", "message_end") else None
            if not isinstance(m, dict) or m.get("role") not in ("user", "assistant", "toolResult"): continue
            k = (m.get("role"), m.get("timestamp"), str(m.get("content"))[:300])
            if k not in seen: seen.add(k); msgs.append(m)
        if not msgs: continue
        txt = json.dumps(next((m.get("content") for m in msgs if m["role"] == "user"), ""), ensure_ascii=False)
        lm = re.search(r"You are (finder|profiler) (\d+)", txt); label = f"{lm.group(1)} {lm.group(2)}" if lm else ("coordinator" if "people-search-team" in txt else "other")
        ts = [t / 1000 if t > 1e11 else t for t in (m.get("timestamp") for m in msgs) if isinstance(t, (int, float))]
        reads = [sum(len(c.get("text") or "") for c in (m.get("content") or []) if isinstance(c, dict)) for m in msgs if m["role"] == "toolResult"]
        cmds = [json.dumps(c.get("arguments") or c.get("input") or {}, ensure_ascii=False) for m in msgs if m["role"] == "assistant" for c in (m.get("content") or []) if isinstance(c, dict) and c.get("type") in ("toolCall", "tool_use")]
        u = [m.get("usage") or {} for m in msgs if m["role"] == "assistant"]
        rows.append({"label": label, "file": f, "minutes": round((max(ts) - min(ts)) / 60, 1) if ts else None, "turns": len(u), "output_tokens": sum((x.get("output") or x.get("output_tokens") or 0) for x in u),
                     "read_chars": sum(reads), "big_reads": sum(r >= 15000 for r in reads), "data_calls": sum(c.count("okou data call") for c in cmds), "compact_calls": sum(c.count("compact.py") for c in cmds), "show_calls": sum(c.count("okou data show") for c in cmds)})
    ag = sorted(s["agents"].items(), key=lambda x: x[1]["t"]); ran = lambda a: ((a.get('end') or time.time()) - a['t']) / 60
    for aid, a in ag:
        if a["role"] == "finder": out.append(f"agent {aid} finder {a['k']}: ran {ran(a):.1f} min, {a['status']}{', steered at cap' if a.get('steered') else ''}")
    pr = [a for _, a in ag if a["role"] == "profiler"]
    if pr: out.append(f"agent profilers: {len(pr)}, started +{min(a['t'] for a in pr) / 60 - s['t0'] / 60:.1f} to +{max(a['t'] for a in pr) / 60 - s['t0'] / 60:.1f} min, ran {min(map(ran, pr)):.1f}-{max(map(ran, pr)):.1f} min ({sum(map(ran, pr)):.1f} in total)")
    groups = {}
    for r in rows: groups.setdefault("profilers" if r["label"].startswith("profiler") else r["label"], []).append(r)
    for g in sorted(groups, key=lambda g: (g != "coordinator", g)):
        rs = groups[g]; S = lambda k: sum(r[k] or 0 for r in rs)
        out.append(f"stats {g}{f' (n={len(rs)})' if len(rs) > 1 else ''}: {S('minutes'):.1f} min, {S('turns')} turns, {S('output_tokens') // 1000}k output tokens, read {S('read_chars') // 1000}k chars ({S('big_reads')} reads of 15k+), commands: data call {S('data_calls')}, compact.py {S('compact_calls')}, data show {S('show_calls')}")
    lg = f"{R}/compact-log.tsv"
    if os.path.exists(lg):
        L = [l.rstrip("\n").split("\t") for l in open(lg, encoding="utf-8") if l.count("\t") >= 6]
        out.append(f"compact.py: {len(L)} uses ({sum(x[1].startswith('call') for x in L)} calls, {sum(x[1] == 'item' for x in L)} item views, {sum(x[1] == 'view' for x in L)} list views); raw {sum(int(x[4]) for x in L) // 1000}k chars + receipts {sum(int(x[6]) for x in L) // 1000}k -> printed {sum(int(x[5]) for x in L) // 1000}k")
    json.dump({"sessions": rows, "agents": s["agents"]}, open(f"{R}/stats.json", "w"), indent=1)
    return "\n".join(out) if out else "stats: no session logs found"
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
        p = f"{R}/finder-{k}-prompt.md"; open(p, "w", encoding="utf-8").write(req + "\n\n" + FINDER.format(k=k, route=route, r=R, sop=SOP))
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
    p = f"{R}/profiler-{b}-prompt.md"; open(p, "w", encoding="utf-8").write(req + "\n\n" + PROFILER.format(k=b, r=R, sop=SOP))
    aid = start(p)
    if not aid: os.remove(f"{R}/batch-{b}.jsonl"); s["start_failures"] += 1; break
    s["agents"][aid] = {"role": "profiler", "k": b, "t": now, "status": "running"}
    s["batches"] = b; s["assigned"] += [keys(r)[0] for r in batch]; pending = pending[BATCH:]; running += 1
try: snapshot(s)
except Exception: pass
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
    try: st = stats(s)
    except Exception as e: st = f"stats unavailable: {e}"
    print(merge(people) + ("" if finished else " (stopped at the time limit; people without a written profile were filled from the finder record)")); print(st); print("DONE"); sys.exit(0)
sys.exit(1)
