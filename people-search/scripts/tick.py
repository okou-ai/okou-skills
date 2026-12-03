import csv, glob, hashlib, html, io, json, os, re, subprocess, sys, time
R = os.path.dirname(os.path.abspath(__file__))
# Two finders search while up to 3 profilers write profiles for everyone confirmed. The first list, with contacts, is printed (FIRST)
# at the requested number, or after 10 minutes once 5 people are found; a web page with the table and a CSV updates in place until DONE.
MAX_PROFILERS, BATCH, FIRST_AT, MIN_FIRST = 3, 5, 600, 5
CAP, STOP_GRACE, GRACE, DEADLINE, PUBLISH_EVERY = 1200, 120, 300, 4800, 90
WRAP_UP = {"finder": "Time is up. Right now, record every person you have confirmed and your leads, write your coverage notes to your coverage file, then reply `done`.", "profiler": "Time is up. Right now, append every entry you have finished to your profiles file, then reply `done`."}
STOP = "The requested number of people has been found. Stop searching now: record anyone you have already confirmed, write the directions you covered and the ones you did not reach to `{r}/coverage-{k}.md`, then reply `done`."
FINDER = """You are finder {k} of 2 for this request. The other finder works on the same request at the same time. Your starting route: {route} Follow any lead beyond it, and search in the languages and regions the request names.
Find the people who meet the requirements, using How to work and Tools in `{r}/SKILL.md`; do not write profiles or a report. Run data calls as `python3 {r}/compact.py call <tool> '<input JSON>'` instead of `okou data call`: it saves the full response the same way and prints one short entry per result (name or title, link, current role, date and a short excerpt; add `--terms 'word|phrase'` to take the excerpts around words from the requirements). The list already hides people either finder has recorded and anyone in `exclude.md`, and marks people you opened before. When `{r}/checks.json` exists, each entry shows one line per requirement: ✓ with the passage where that requirement's words appear together, ? when they do not; results whose profile field contradicts a requirement are hidden and named at the end. A ✓ only shows where to look: confirm a person when the passages state what each requirement needs, and read a result in full with `python3 {r}/compact.py <saved file> --item <n> --terms 'word|phrase'` when they do not; do not print whole saved responses. Only natural persons count: for a channel, studio, team or company, record the identifiable person behind it, or record it as a lead.
Each time you confirm a person, record them at once with `python3 {r}/compact.py confirm <saved file> --item <n> --finder {k} --why '<one or two sentences on why they meet the requirements>' --relevance <1-5 for this request>`. The script copies the name, role, organization, profile links, one passage per requirement and the public contacts from that saved result, and refuses anyone already recorded. It also refuses a person when a requirement has no passage about them, or about their organization for a requirement about the organization: add the saved result that shows it with `--also <saved file>:<n>`, or record a lead. When the result is a page about the person rather than their own profile, add `--name '<person>'` and, when known, `--role`, `--affiliation` and `--link <their own profile URL>`. Add `--contact '<email or URL>'` for a public business contact you saw that these results do not contain. Record a person with a requirement not yet shown with `python3 {r}/compact.py lead <saved file> --item <n> --finder {k} --missing '<what is not shown>'` (add `--name` for a page). Do not write or read the candidates and leads files yourself.
Record each person as soon as they are confirmed, not at the end: anyone not recorded when you stop is lost. Do not ask questions. Stop when your route and the leads it opens are covered, or new searches mostly return people already recorded. Before stopping, write the directions you covered and did not reach to `{r}/coverage-{k}.md`, then reply `done`."""
PROFILER = """You are profiler {k} for this request. Write a profile for every person in `{r}/batch-{k}.jsonl`, in order. Their qualification is already settled; your job is only to add information.
Start from each person's recorded `why`, `evidence`, `contacts` and `sources` instead of fetching those pages again: for a source with a `saved_file`, read that person's record with `python3 {r}/compact.py <saved_file> --item <item> --terms 'word|phrase'` (or find them with `--terms '<their name>'` when no item is given); saved search and profile responses often already hold the work history, about text and posts you need. Fetch new pages only for details that are still missing, such as public contacts or specific works, and do not print whole saved files. Follow Profiles and Contacts in `{r}/SKILL.md`. Cover what this request needs to compare and reach each person, for example: creators - representative works with links, format, language, audience, and brand or commission work; investors - firm, stage and sector focus, and specific deals with their role in them; researchers and experts - specific projects, methods, publications and results; candidates for hire - the work they did, skills shown in it, scope and results; customer, partner or account contacts - current role scope, the processes or systems they own, and organization context. For contacts, prefer the channel the request asks for, such as a business email or booking form in a bio, an agency or management contact, a firm contact page, an institutional page or a professional profile.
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
WORDS = {"en": {"title": "People found", "csv": "Download CSV", "n": "#", "person": "Person", "why": "Why they match", "evidence": "Evidence", "contact": "Contact",
                "profile": "Profile", "links": "Links", "role": "Role", "org": "Organization", "none": "No public contact found yet", "first": "{n} people found so far", "final": "{n} people, {p} with profiles", "page": "Live page with the table and a CSV download"},
         "zh": {"title": "找到的人", "csv": "下载 CSV", "n": "#", "person": "人选", "why": "匹配理由", "evidence": "证据", "contact": "联系方式",
                "profile": "画像", "links": "链接", "role": "职位", "org": "机构", "none": "暂未找到公开联系方式", "first": "目前找到 {n} 人", "final": "共 {n} 人，{p} 人已有画像", "page": "实时页面（表格和 CSV 下载）"}}
def profiles():
    written = {}
    for f in glob.glob(f"{R}/profiles-*.md"):
        for part in re.split(r"(?m)^(?=### )", open(f, encoding="utf-8").read()):
            if part.startswith("### "):
                e = re.split(r"(?m)^#{1,2} ", part)[0].rstrip()
                heading = re.split(r"\s[—–-]\s", e[4:].splitlines()[0], maxsplit=1)
                written.setdefault((norm(heading[0]), norm(heading[1]) if len(heading) > 1 else ""), e)
    return written
def entries(people):
    """(profile entry or None, record) per person, best first: profiled people by their fit line, the rest by finder relevance."""
    written = profiles()
    def find(r):
        identity = (norm(r.get("name")), norm(r.get("affiliation") or r.get("organization")))
        if identity in written: return identity
        links = {nu(x) for x in (r.get("links") or []) if isinstance(x, str) and x.strip()}
        for k, e in written.items():
            own = re.search(r"(?im)^Identity:[ \t]*(.+)$", e)
            if own and links & {nu(x) for x in re.findall(r"https?://[^\s)\]>|]+", own.group(1))}: return k
    def fit(e, rel):
        m = re.search(r"Fit:\s*preferences met (\d+) of \d+;\s*evidence (direct|indirect);\s*relevance (\d)", e or "", re.I)
        return (-int(m.group(1)), m.group(2).lower() != "direct", -int(m.group(3)), -rel) if m else (0, True, 0, -rel)
    out = []
    for r in ordered(people):
        k = find(r); e = written.pop(k) if k else None
        out.append((fit(e, r.get("relevance") or 0), len(out), e, r))
    return [(e, r) for _, _, e, r in sorted(out, key=lambda x: x[:2])]
def contact_of(e, r, w):
    c = label(e, "contact") if e else ""
    if c: return c
    if r.get("contacts"): return " · ".join(r["contacts"])
    ls = [x for x in (r.get("links") or []) if isinstance(x, str) and x.startswith("http")]
    return ls[0] if ls else w["none"]
def quotes(r):
    return [f"{x.get('requirement')}: “{x.get('quote')}” {x.get('url') or ''}".strip() for x in (r.get("evidence") or []) if x.get("quote")] or ([r["excerpt"]] if r.get("excerpt") else [])
def table(es, w):
    rows = [f"| {w['n']} | {w['person']} | {w['why']} | {w['contact']} |", "| --- | --- | --- | --- |"]
    for i, (e, r) in enumerate(es, 1):
        ro = " · ".join(x for x in (cell(r.get("role"), 50), cell(r.get("affiliation") or r.get("organization"), 50)) if x)
        ls = links_of(r); why = re.split(r"(?<=[.!?。！？])\s+", cell(r.get("why"), 400))[0]
        rows.append(f"| {i} | {cell(r.get('name'), 60)}{f' ({ro})' if ro else ''} | {cell(why, 160)}{f' [link]({ls[0]})' if ls else ''} | {cell(contact_of(e, r, w), 80)} |")
    return rows
def page(es, w, title):
    """Write page/index.html and a content-named CSV; return the page directory."""
    d = f"{R}/page"; os.makedirs(d, exist_ok=True)
    for f in glob.glob(f"{d}/people-*.csv"): os.remove(f)
    rows = [[i, r.get("name") or "", r.get("role") or "", r.get("affiliation") or r.get("organization") or "", r.get("why") or "", "\n".join(quotes(r)),
             " ".join(links_of(r)), contact_of(e, r, w), label(e, "profile") if e else ""] for i, (e, r) in enumerate(es, 1)]
    buf = io.StringIO(); c = csv.writer(buf)
    c.writerow([w["n"], w["person"], w["role"], w["org"], w["why"], w["evidence"], w["links"], w["contact"], w["profile"]]); c.writerows(rows)
    data = buf.getvalue().encode("utf-8-sig"); name = f"people-{hashlib.sha256(data).hexdigest()[:12]}.csv"
    open(f"{d}/{name}", "wb").write(data)
    esc = lambda x: html.escape(str(x))
    link = lambda u: f'<a href="{esc(u)}">{esc(u)}</a>' if re.match(r"https?://", u) else esc(u)
    body = "".join(f"<tr><td>{x[0]}</td><td><b>{esc(x[1])}</b><br>{esc(' · '.join(v for v in (x[2], x[3]) if v))}</td><td>{esc(x[4])}<br>"
                   + "".join(f"<br><small>{esc(q)}</small>" for q in x[5].splitlines()) + f"</td><td>{' '.join(link(u) for u in x[7].split(' · '))}</td><td>{esc(x[8])}</td></tr>" for x in rows)
    open(f"{d}/index.html", "w", encoding="utf-8").write(
        f'<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)}</title>'
        '<style>body{font:14px/1.5 system-ui,sans-serif;margin:24px;color:#222}table{border-collapse:collapse;width:100%}th,td{border:1px solid #ddd;padding:8px;vertical-align:top;text-align:left}'
        'th{background:#f6f6f6}small{color:#555}a{color:#0b57d0;word-break:break-all}</style></head><body>'
        f'<h1>{esc(w["title"])}</h1><p><a href="{name}" download>{esc(w["csv"])}</a></p><table><tr><th>{w["n"]}</th><th>{esc(w["person"])}</th><th>{esc(w["why"])}</th>'
        f'<th>{esc(w["contact"])}</th><th>{esc(w["profile"])}</th></tr>{body}</table></body></html>')
    return d
def publish(s, es, w, title, now):
    """Redeploy the page to the same link when its content changed; return the link, or None when it is not published."""
    d = page(es, w, title); digest = hashlib.sha256(open(f"{d}/index.html", "rb").read()).hexdigest()
    pg = s.setdefault("page", {})
    if pg.get("digest") == digest: return pg.get("url")
    cover = f"{R}/page-cover.png"; sh("okou", "host", "screenshot", d, "--out", cover)
    args = ["okou", "host", d, "--site", pg.get("slug") or "ps-" + os.path.basename(R).lower(), "--title", title, "--json"] + (["--preview", cover] if os.path.exists(cover) else [])
    out = sh(*args)
    try: j = json.loads(out.stdout); pg.update(slug=j["publicSlug"], url=j.get("aliasUrl") or j.get("url"), digest=digest, t=now)
    except Exception: pg["error"] = (out.stdout + out.stderr)[-300:]; pg["t"] = now
    return pg.get("url")
def merge(es, w, url):
    """people-final.md: table, profiles (or the finder record), leads and coverage; returns the chat summary."""
    filled = 0; out = ["# Recommended people", "", w["final"].format(n=len(es), p=sum(1 for e, _ in es if e)), ""] + table(es, w) + ["", "## Profiles", ""]
    for i, (e, r) in enumerate(es, 1):
        if e is None:
            filled += 1
            e = "\n".join([f"### {r.get('name')} — {r.get('affiliation') or r.get('organization') or ''}", f"- **Role:** {r.get('role', '')}", f"- **Why they match:** {r.get('why', '')}",
                           f"- **Evidence:** {' | '.join(quotes(r))}", f"- **Contact:** {contact_of(None, r, w)}", f"- **Sources:** {' · '.join(links_of(r))}"])
        elif quotes(r): e = e.rstrip() + f"\nEvidence: {' | '.join(quotes(r))}"
        out += [re.sub(r"^### ", f"### {i}. ", e, count=1), ""]
    out += ["## Leads requiring verification", ""] + ([f"- **{x.get('name', '?')}** — {x.get('url', '')} — {x.get('missing', '')}" for x in leads()] or ["None."])
    out += ["", "## Coverage", ""] + (coverage() or ["No coverage notes."])
    open(f"{R}/people-final.md", "w", encoding="utf-8").write("\n".join(out).rstrip() + "\n")
    return "\n".join([w["final"].format(n=len(es), p=len(es) - filled), ""] + table(es, w) + ["", f"{w['page']}: {url or 'not published'}", f"Full profiles, leads and coverage: {R}/people-final.md"])
def stopall(s, now):
    for aid, a in s["agents"].items():
        if a["status"] == "running": sh("okou", "subagent", "kill", aid); a["status"] = "stopped"; a["end"] = now
if __name__ == "__main__":
    sp = f"{R}/state.json"
    s = json.load(open(sp)) if os.path.exists(sp) else {"agents": {}, "assigned": [], "batches": 0}
    now, req = time.time(), open(f"{R}/request.md", encoding="utf-8").read().strip()
    s.setdefault("t0", now); s.setdefault("start_failures", 0)
    w = WORDS["zh" if re.search(r"[一-鿿]", req) else "en"]; title = cell(w["title"] + ": " + req.splitlines()[0], 70)
    late, t, goal = now - s["t0"] > DEADLINE, now - s["t0"], target()
    run = running_ids()
    for aid, a in s["agents"].items():
        if a["status"] != "running": continue
        if aid not in run: a["status"] = "done"; a["end"] = now
        elif a.get("steered") and now - a["steered"] > (STOP_GRACE if a.get("stopped") else GRACE): sh("okou", "subagent", "kill", aid); a["status"] = "stopped"; a["end"] = now
        elif not a.get("steered") and (now - a["t"] > CAP or late): sh("okou", "subagent", "steer", "-p", aid, WRAP_UP[a["role"]]); a["steered"] = now
    people = candidates()
    for k in (1, 2):
        if not any(a["role"] == "finder" and a["k"] == k for a in s["agents"].values()) and not late and not s.get("stop_sent") and t < CAP:
            route = re.search(rf"(?ms)^Finder {k}:\s*(.+?)(?=^Finder \d:|\Z)", open(f"{R}/routes.md", encoding="utf-8").read()).group(1).strip()
            path = f"{R}/finder-{k}-prompt.md"; open(path, "w", encoding="utf-8").write(req + "\n\n" + FINDER.format(k=k, route=route, r=R))
            aid = start(path)
            if aid: s["agents"][aid] = {"role": "finder", "k": k, "t": now, "status": "running"}
            else: s["start_failures"] += 1
    if goal and len(people) >= goal and not s.get("stop_sent"):
        s["stop_sent"] = now
        for aid, a in s["agents"].items():
            if a["status"] == "running" and a["role"] == "finder": sh("okou", "subagent", "steer", "-p", aid, STOP.format(r=R, k=a["k"])); a["steered"] = now; a["stopped"] = True
    finding = [a for a in s["agents"].values() if a["role"] == "finder" and a["status"] == "running"]
    assigned = set(s["assigned"]); pending = [r for r in ordered(people) if keys(r)[0] not in assigned]
    profiling = sum(a["status"] == "running" for a in s["agents"].values() if a["role"] == "profiler")
    while not late and profiling < MAX_PROFILERS and pending and (len(pending) >= BATCH or not finding):
        batch = pending[:BATCH]; b = s["batches"] + 1
        with open(f"{R}/batch-{b}.jsonl", "w", encoding="utf-8") as o:
            for r in batch: o.write(json.dumps(r, ensure_ascii=False) + "\n")
        path = f"{R}/profiler-{b}-prompt.md"; open(path, "w", encoding="utf-8").write(req + "\n\n" + PROFILER.format(k=b, r=R))
        aid = start(path)
        if not aid: os.remove(f"{R}/batch-{b}.jsonl"); s["start_failures"] += 1; break
        s["agents"][aid] = {"role": "profiler", "k": b, "t": now, "status": "running"}
        s["batches"] = b; s["assigned"] += [keys(r)[0] for r in batch]; pending = pending[BATCH:]; profiling += 1
    prof = [a for a in s["agents"].values() if a["role"] == "profiler"]
    line = f"{time.strftime('%H:%M:%S', time.gmtime(now))} finders running {len(finding)}/2 | people {len(people)}, waiting {len(pending)} | profilers running {profiling}, finished {sum(a['status'] != 'running' for a in prof)} | start failures {s['start_failures']}{' | first list posted' if s.get('first') else ''}"
    print(line); open(f"{R}/tick.log", "a", encoding="utf-8").write(line + "\n")
    searched = any(a["role"] == "finder" for a in s["agents"].values())
    running = len(finding) + profiling
    finished = searched and not finding and not pending and profiling == 0
    if finished or (late and running == 0) or t > DEADLINE + GRACE or (s["start_failures"] >= 10 and running == 0):
        stopall(s, now); es = entries(candidates()); url = publish(s, es, w, title, now) if es else None
        s["done"] = now; json.dump(s, open(sp, "w"), indent=1)
        print(merge(es, w, url) + ("" if finished else "\n(Stopped at the time limit.)")); print("DONE"); sys.exit(0)
    if not s.get("first") and people and ((goal and len(people) >= goal) or (t >= FIRST_AT and len(people) >= MIN_FIRST) or t >= CAP or (searched and not finding)):
        es = entries(people); url = publish(s, es, w, title, now); s["first"] = now; json.dump(s, open(sp, "w"), indent=1)
        merge(es, w, url); os.replace(f"{R}/people-final.md", f"{R}/people-first.md")
        print("\n".join([w["first"].format(n=len(people)), ""] + table(es, w) + ["", f"{w['page']}: {url or 'not published'}"])); print("FIRST"); sys.exit(0)
    if s.get("first") and now - s.get("page", {}).get("t", 0) >= PUBLISH_EVERY: publish(s, entries(people), w, title, now)
    json.dump(s, open(sp, "w"), indent=1)
    sys.exit(1)
