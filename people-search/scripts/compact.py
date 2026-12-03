"""Short views of Data Router responses.
  python3 compact.py call <tool> '<input JSON>' [--terms 'a|b']   call a tool, save the full response, print one short entry per result
  python3 compact.py <saved file or ref> [--terms 'a|b']             short entries for a saved response
  python3 compact.py <saved file or ref> --item <n> [--terms 'a|b']  result n: the first 3,000 characters, or with --terms only the passages around those words
  python3 compact.py <saved file or ref> --item <n> --full           result n with all its text (up to 12,000 characters)
  python3 compact.py confirm <saved file> --item <n> --finder <k> --why '<why>' --relevance <1-5> [--terms 'a|b'] [--name ..] [--role ..] [--affiliation ..] [--link <url>] [--also <file>:<n>] [--contact <email or URL>]
                                                                    record a confirmed person; the script copies name, role, links, one passage per requirement, public contacts and sources
  python3 compact.py lead <saved file> --item <n> --finder <k> --missing '<what is not shown yet>' [--name ..]
Lists hide people already in candidates-*.jsonl, leads-*.jsonl or exclude.md, and, when checks.json exists, show for each result which requirement it meets.
"""
import json, os, re, subprocess, sys
NAME = ("fullName", "full_name", "name", "title", "channelName", "username", "handle")
LINK = ("url", "profileUrl", "profile_url", "linkedinUrl", "linkedin_url", "link", "channelUrl", "website")
META = ("title", "headline", "position", "jobTitle", "currentTitle", "company", "companyName", "organization", "employer", "location", "country", "author", "channelName",
        "publishedDate", "published_date", "publishedTime", "date", "last_updated", "viewsFormatted", "followerCount", "followers", "subscriberCount", "duration")
TEXT = ("summary", "highlights", "snippet", "description", "text", "content", "about", "bio", "abstract")
NOISE = ("price", "billing", "hints", "warnings", "statuses", "tools", "queries", "usage", "reasoning", "text_format")
SKIP = re.compile(r"image|thumbnail|picture|avatar|logo|Id$|Urn$", re.I)

def clean(s):
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    return re.sub(r"\s+", " ", re.sub(r"[#*_>|`]+", " ", s)).strip()
def short(s, n): s = str(s); return s if len(s) <= n else s[:n - 1].rstrip() + "…"
def first(r, keys): return next((str(r[k]) for k in keys if isinstance(r.get(k), (str, int)) and str(r.get(k)).strip()), "")

def strings(x, key="", out=None, depth=0):
    out = [] if out is None else out
    if depth > 6: return out
    if isinstance(x, dict):
        for k, v in x.items():
            if k not in NOISE and not SKIP.search(k): strings(v, k, out, depth + 1)
    elif isinstance(x, list):
        for v in x: strings(v, key, out, depth + 1)
    elif isinstance(x, str) and len(x) >= 40 and not re.match(r"https?://\S+$", x.strip()):
        out.append(clean(x))
    return out
def texts(r):
    out = []
    for k in TEXT:
        v = r.get(k)
        if isinstance(v, list): v = " … ".join(x for x in v if isinstance(x, str))
        if isinstance(v, str) and v.strip(): out.append(clean(v))
    return out
def windows(s, rx, pad, most):
    spans = []
    for m in rx.finditer(s):
        a, b = max(0, m.start() - pad), min(len(s), m.end() + pad)
        if spans and a <= spans[-1][1]:
            if b - spans[-1][0] <= 3 * pad: spans[-1][1] = b
            continue
        spans.append([a, b])
        if len(spans) > most: break
    return " … ".join(("…" if a else "") + s[a:b] + ("…" if b < len(s) else "") for a, b in spans[:most])

def ym(v): v = str(v or ""); return v[:7] if re.match(r"\d{4}-\d{2}", v) else v
def roles(r, current_only):
    out, cp = [], r.get("currentPosition")
    if isinstance(cp, dict) and cp.get("title"):
        out.append(f"{cp.get('title')} @ {cp.get('companyName') or ''} ({ym(cp.get('startsAt'))}–{ym(cp.get('endsAt')) or 'now'})")
    for w in (r.get("positions") or r.get("workHistory") or r.get("experience") or r.get("experiences") or []):
        if not isinstance(w, dict): continue
        d = w.get("dates") if isinstance(w.get("dates"), dict) else {}
        end = d.get("to") or w.get("endsAt") or w.get("end_date") or w.get("endDate")
        cur = w.get("current") is True or not end or str(end).lower() == "present"
        if current_only and not cur: continue
        co = w.get("company") if isinstance(w.get("company"), dict) else {}
        line = f"{w.get('title') or ''} @ {co.get('name') or w.get('companyName') or w.get('company') or ''} ({ym(d.get('from') or w.get('startsAt') or w.get('start_date'))}–{ym(end) or 'now'})"
        if not any(x.split(" (")[0] == line.split(" (")[0] for x in out): out.append(line)
    return out[:2] if current_only else out
def people_in(r):
    out = []
    for e in r.get("entities") or []:
        p = e.get("properties") if isinstance(e, dict) and isinstance(e.get("properties"), dict) else {}
        if p.get("name"): out.append(", ".join(x for x in [p["name"], "; ".join(roles(p, True)), p.get("location")] if x))
    return out

def head(i, r):
    label, link = first(r, NAME), first(r, LINK) or (str(r.get("id")) if str(r.get("id", "")).startswith("http") else "")
    meta = []
    for k in META:
        v = r.get(k)
        if isinstance(v, (str, int, float)) and str(v).strip() and str(v) != label and not any(str(v) in m for m in meta):
            meta.append(str(v)[:10] if re.search(r"date|updated", k, re.I) else f"{v} followers" if re.search(r"follower|subscriber", k, re.I) else short(v, 80))
    lines = [f"[{i}] {short(label, 120)} — {link}" + (" | " + " | ".join(meta[:4]) if meta else "")]
    lines += ["    now: " + short(x, 160) for x in roles(r, True)]
    lines += ["    person: " + short(x, 220) for x in people_in(r)]
    return lines
def entry(i, r, rx):
    lines = head(i, r)
    if rx:
        w = windows(" … ".join(strings(r)), rx, 120, 2)
        lines.append("    " + (w if w else "(no match) " + short((texts(r) or [""])[0], 120)))
    elif texts(r): lines.append("    " + short(texts(r)[0], 300))
    return "\n".join(lines)
def detail(i, r, rx, full):
    lines = head(i, r) + ["    role: " + x for x in roles(r, False)[1:]]
    body = strings(r)
    if rx: lines.append(windows(" … ".join(body), rx, 300, 8) or "(no match for the terms)")
    else: lines += body
    out, cap = "\n".join(lines), 12000 if full else 3000
    return out if len(out) <= cap else out[:cap] + f"\n(first {cap:,} characters; " + ("add --terms 'a|b' for the passages you need)" if full else "add --terms 'a|b' for the relevant passages, or --full for all text)")

def records(d):
    if isinstance(d, dict) and d.get("object") == "response" and isinstance(d.get("output"), list):
        res = {x.get("id"): x for o in d["output"] if isinstance(o, dict) for x in (o.get("results") or []) if isinstance(x, dict)}
        for o in d["output"]:
            for c in (o.get("content") or []) if isinstance(o, dict) else []:
                try: profiles = json.loads(c.get("text") or "").get("profiles")
                except Exception: continue
                if isinstance(profiles, list):
                    for p in profiles:
                        src = [res.get(s) for s in p.get("sourceIds") or [] if res.get(s)]
                        p.setdefault("url", " ".join(s.get("url", "") for s in src)); p.setdefault("snippet", " … ".join(s.get("snippet", "") for s in src))
                    return profiles
        return list(res.values())
    best = [0, None]
    def visit(x, depth):
        if depth > 5: return
        if isinstance(x, dict):
            if (x.get("fullName") or x.get("firstName")) and (x.get("headline") or x.get("positions") or x.get("profileUrl")):
                if best[0] < 100: best[:] = [100, [x]]
                return
            for k, v in x.items():
                if k not in NOISE: visit(v, depth + 1)
        elif isinstance(x, list):
            items = [v for v in x if isinstance(v, dict)]
            if items and len(items) == len(x):
                ks = set().union(*(set(v) for v in items[:5]))
                score = 3 * len(ks & set(NAME + LINK + TEXT)) + min(len(items), 20)
                if any((v.get("fullName") or v.get("firstName")) and (v.get("headline") or v.get("positions") or v.get("profileUrl")) for v in items): score += 100
                if score > best[0]: best[:] = [score, x]
            for v in x[:3]: visit(v, depth + 1)
    visit(d, 0)
    return best[1] or []
def find(d, rx, depth=0):
    if depth > 4: return None
    if isinstance(d, dict):
        for k, v in d.items():
            if k in ("hints",): continue
            if rx.search(k) and isinstance(v, (str, int, float, dict)): return v
            r = find(v, rx, depth + 1)
            if r is not None: return r
    return None
def cost(d):
    c = find(d, re.compile(r"^reportedCost$"))
    if isinstance(c, dict) and isinstance(c.get("value"), (int, float)): return c["value"] / 1e6 if c.get("unit") == "MICRO_DOLLAR" else c["value"]
    p = find(d, re.compile(r"^price$"))
    a = p.get("amount") if isinstance(p, dict) else None
    return a.get("value") if isinstance(a, dict) else None

R = os.path.dirname(os.path.abspath(__file__))
PERSON = ("fullName", "full_name", "name", "channelName", "username", "handle")
def nkey(s): return re.sub(r"[^\w]+", " ", (s or "").lower()).strip()
def nurl(u): return re.sub(r"^https?://(www\.)?", "", (u or "").strip()).rstrip("/").lower()
def is_person(r): return bool(r.get("fullName") or r.get("full_name") or r.get("firstName") or r.get("headline") or r.get("positions") or r.get("profileUrl") or r.get("linkedinUrl") or r.get("username") or r.get("handle") or r.get("channelName"))
def person_name(r):
    if r.get("firstName") and not first(r, PERSON): return f"{r.get('firstName')} {r.get('lastName') or ''}".strip()
    return first(r, PERSON) if is_person(r) else ""
def person_links(r):
    return list(dict.fromkeys(str(r[k]) for k in LINK if isinstance(r.get(k), str) and r[k].startswith("http"))) if is_person(r) else []
def listed():
    """People already recorded or excluded: name -> (tag, affiliation words) and link -> tag."""
    names, links = {}, {}
    files = sorted(__import__("glob").glob(f"{R}/candidates-*.jsonl")) + sorted(__import__("glob").glob(f"{R}/leads-*.jsonl"))
    for f in files:
        tag = "listed" if "candidates-" in f else "lead"
        for line in open(f, encoding="utf-8", errors="replace"):
            try: x = json.loads(line)
            except Exception: continue
            if not isinstance(x, dict) or not x.get("name"): continue
            names.setdefault(nkey(x["name"]), (tag, set(nkey(x.get("affiliation")).split())))
            for u in (x.get("links") or []) + ([x.get("url")] if x.get("url") else []):
                if isinstance(u, str) and u.strip(): links.setdefault(nurl(u), tag)
    if os.path.exists(f"{R}/exclude.md"):
        for line in open(f"{R}/exclude.md", encoding="utf-8", errors="replace"):
            for u in re.findall(r"https?://[^\s)\]>|,]+", line): links.setdefault(nurl(u), "excluded")
            nm = re.sub(r"https?://\S+", " ", line); nm = re.split(r"\s[—–|-]\s|[,(|]", re.sub(r"^[\s*#\-\d.]+", "", nm))[0].strip(" *")
            if 2 < len(nm) < 60: names.setdefault(nkey(nm), ("excluded", set()))
    return names, links
def seen(r, names, links):
    """'listed', 'excluded' or 'lead' when this result is a person already handled: same profile link, or same name and organization."""
    hit = next((links[nurl(u)] for u in person_links(r) if nurl(u) in links), None)
    if hit: return hit
    nm = nkey(person_name(r))
    if nm and nm in names:
        tag, aff = names[nm]
        org = set(nkey(" ".join(values(r, {"companyName", "company", "organization", "employer", "channelName"}) + roles(r, True))).split())
        if tag == "excluded" or not aff or not org or aff & org: return tag
    return None
FIELDS = {"location": ("location", "country", "city", "region", "geo", "locality", "addressCountry", "countryCode", "state"),
          "title": ("title", "headline", "position", "jobTitle", "currentTitle", "occupation"),
          "company": ("company", "companyName", "organization", "employer"),
          "language": ("language", "languages", "lang")}
def checks():
    try: return json.load(open(f"{R}/checks.json", encoding="utf-8"))
    except Exception: return {}
def values(x, keys, depth=0):
    out = []
    if depth > 4: return out
    if isinstance(x, dict):
        for k, v in x.items():
            if k in keys and isinstance(v, (str, int, float)) and str(v).strip(): out.append(str(v))
            elif isinstance(v, (dict, list)) and k not in NOISE: out += values(v, keys, depth + 1)
    elif isinstance(x, list):
        for v in x[:5]: out += values(v, keys, depth + 1)
    return out
def alltext(x, out=None, depth=0):
    """Every text value of a result, including short bios and headlines, without links."""
    out = [] if out is None else out
    if depth > 6: return out
    if isinstance(x, dict):
        for k, v in x.items():
            if k not in NOISE and not SKIP.search(k): alltext(v, out, depth + 1)
    elif isinstance(x, list):
        for v in x: alltext(v, out, depth + 1)
    elif isinstance(x, str) and len(x.strip()) >= 3 and not re.match(r"https?://\S+$", x.strip()):
        out.append(clean(x))
    return out
def marks(r, ck):
    """One line per requirement in checks.json: ✓ with the field or passage, ✗ when a field contradicts it, ? when nothing shows it."""
    lines, fails = [], []
    for c in (ck.get("fields") or []) if is_person(r) else []:
        vals = values(r, set(c.get("keys") or FIELDS.get(c.get("field"), ())))
        ok = [v for v in vals if any(t.lower() in v.lower() for t in c.get("any") or [])]
        if ok: lines.append(f"    {c.get('label')}: ✓ {short(ok[0], 80)}")
        elif vals: lines.append(f"    {c.get('label')}: ✗ {short(vals[0], 80)}"); fails.append(f"{c.get('label')}: {short(vals[0], 40)}")
        else: lines.append(f"    {c.get('label')}: ? not shown")
    body = None
    for c in ck.get("requirements") or []:
        gs = groups(c)
        if not gs: continue
        body = body if body is not None else " … ".join(dict.fromkeys(alltext(r)))
        w = passage(body, gs, 110)
        lines.append(f"    {c.get('label')}: " + (f"✓ {w}" if w else "? not shown"))
    return lines, fails
def groups(c):
    """A requirement's word groups: `terms` as one 'a|b' string matches any word; a list of them needs every group in the same passage."""
    t = c.get("terms") or ""
    return [re.compile("|".join(re.escape(w.strip()) for w in str(g).split("|") if w.strip()), re.I) for g in (t if isinstance(t, list) else [t]) if str(g).strip(" |")]
def passage(text, gs, pad):
    """The first passage where every word group appears, or ''."""
    for m in gs[0].finditer(text) if gs else []:
        a, b = max(0, m.start() - pad), min(len(text), m.end() + pad)
        if all(g.search(text, a, b) for g in gs[1:]): return ("…" if a else "") + text[a:b] + ("…" if b < len(text) else "")
    return ""
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}")
CONTACT = re.compile(r"contact|booking|collab|partner|enquir|inquir|media-?kit|work-with|hire-me", re.I)
def urls(x, out=None, depth=0):
    out = [] if out is None else out
    if depth > 6: return out
    if isinstance(x, dict):
        for k, v in x.items():
            if k not in NOISE and not SKIP.search(k): urls(v, out, depth + 1)
    elif isinstance(x, list):
        for v in x: urls(v, out, depth + 1)
    elif isinstance(x, str) and re.match(r"https?://\S+$", x.strip()): out.append(x.strip())
    return out
def about(r, name):
    """The text of a result that concerns this person: all of their own record, or the passages that name them on a page."""
    text = " … ".join(dict.fromkeys(alltext(r)))
    if not words(name) or set(words(person_name(r))) & set(words(name)): return text, True
    nrx = re.compile(re.escape(name) if re.search(re.escape(name), text, re.I) else "|".join(re.escape(t) for t in sorted(words(name), key=len, reverse=True)), re.I)
    return windows(text, nrx, 600, 3), False
GENERIC = {"the", "and", "independent", "self", "freelance", "group", "ltd", "limited", "inc", "llc", "plc", "company", "corp", "holdings", "international", "global", "services", "solutions"}
def org_rx(org):
    """The first distinctive word of the person's organization, to find passages about it on pages that do not name the person."""
    w = [t for t in re.findall(r"\w[\w&'.-]*", (org or "").split(" (")[0]) if len(t) >= 3 and t.lower() not in GENERIC]
    return re.compile(rf"(?<!\w){re.escape(w[0])}(?!\w)", re.I) if w else None
def evidence(recs, name, org=""):
    """For each requirement in checks.json, the first passage in these results that shows its words: about this person, or, for a requirement marked "about": "organization", about their organization."""
    out, orx = [], org_rx(org)
    for c in checks().get("requirements") or []:
        gs = groups(c)
        if not gs: continue
        texts = [(about(r, name)[0], u) for r, u in recs]
        if orx and c.get("about") == "organization": texts += [(windows(" … ".join(dict.fromkeys(alltext(r))), orx, 600, 3), u) for r, u in recs]
        hit = next(((p, u) for t, u in texts for p in [passage(t, gs, 200)] if p), ("", ""))
        out.append({"requirement": c.get("label") or "", "quote": short(hit[0], 450), "url": hit[1]})
    return out
def contacts(recs, name, given):
    """Public contacts in these results: emails about this person, and contact or booking pages in their own records."""
    out = list(given)
    for r, _ in recs:
        text, own = about(r, name)
        out += [e for e in EMAIL.findall(text) if not re.search(r"\.(png|jpe?g|gif|webp|svg)$", e, re.I)]
        if own and is_person(r): out += [u for u in urls(r) if CONTACT.search(u.split("?")[0])]
    return list(dict.fromkeys(out))[:4]
def remember(path, item, r):
    with open(f"{R}/viewed.tsv", "a", encoding="utf-8") as o: o.write(f"{path}\t{item}\t{person_name(r)}\n")
def viewed():
    out = set()
    if os.path.exists(f"{R}/viewed.tsv"):
        for line in open(f"{R}/viewed.tsv", encoding="utf-8", errors="replace"):
            p = line.rstrip("\n").split("\t")
            if len(p) >= 3 and p[2]: out.add(nkey(p[2]))
    return out
def load(path):
    try: return records(json.loads(open(path, encoding="utf-8", errors="replace").read()))
    except Exception: return []
def words(name): return [t for t in nkey(name).split() if (len(t) >= 3 or not t.isascii()) and t not in ("mrs", "prof")]
def mentions(r, name):
    """Whether result r names this person: one of the name's words appears in its text."""
    blob = nkey(" ".join(alltext(r)) + " " + person_name(r))
    return any(re.search(rf"(?<!\w){re.escape(t)}(?!\w)", blob) if t.isascii() else t in blob for t in words(name)) or not words(name)
def excerpt(r, rx, name=""):
    text = " … ".join(dict.fromkeys(alltext(r)))
    if words(name) and not set(words(person_name(r))) & set(words(name)):
        # A page or someone else's record: quote the passages that name this person, not the top of the page.
        nrx = re.compile(re.escape(name) if re.search(re.escape(name), text, re.I) else "|".join(re.escape(t) for t in sorted(words(name), key=len, reverse=True)), re.I)
        w = windows(text, nrx, 450, 2)
        if w: return short(w, 1500)
    if rx:
        w = windows(text, rx, 300, 4)
        if w: return short(w, 1500)
    return short(" … ".join(texts(r) or list(dict.fromkeys(alltext(r)))), 1500)
def record(a, opt, opts, kind):
    path, item, k = a[1] if len(a) > 1 else "", opt("--item"), opt("--finder") or "1"
    if not os.path.exists(path) or not (item or "").isdigit(): return f"usage: compact.py {kind} <saved file> --item <n> --finder <k> ..."
    recs = load(path); n = int(item)
    if not 1 <= n <= len(recs): return f"no result {n}; this response has {len(recs)}"
    r = recs[n - 1]
    name = opt("--name") or person_name(r)
    if not name: return "this result names no person (it is a page or an organization): add --name '<the person>' and, if known, --role and --affiliation"
    if kind == "confirm" and not mentions(r, name):
        return f"result {n} does not mention {name}" + (f" (it is about {person_name(r)})" if person_name(r) else "") + ": check the item number, or confirm from a result that names them"
    url = first(r, LINK) or (str(r.get("id")) if str(r.get("id", "")).startswith("http") else "")
    if kind == "lead":
        with open(f"{R}/leads-{k}.jsonl", "a", encoding="utf-8") as o: o.write(json.dumps({"name": name, "url": url, "missing": opt("--missing") or ""}, ensure_ascii=False) + "\n")
        return f"lead recorded: {name}"
    names, links = listed()
    links_own = list(dict.fromkeys(opts("--link") + person_links(r)))
    hit = next((links[nurl(u)] for u in links_own if nurl(u) in links), None) or (seen(r, names, links) if person_name(r) else None)
    if not hit and nkey(name) in names and names[nkey(name)][0] != "lead" and (not names[nkey(name)][1] or set(nkey(opt("--affiliation") or "").split()) & names[nkey(name)][1] or not opt("--affiliation")): hit = names[nkey(name)][0]
    if hit in ("listed", "excluded"): return f"already {hit}: {name}; not recorded again"
    cur = roles(r, True)
    role = opt("--role") or (cur[0].split(" @ ")[0] if cur else "") or (first(r, ("headline", "jobTitle", "position", "currentTitle")) if is_person(r) else "")
    aff = opt("--affiliation") or (cur[0].split(" @ ")[1].split(" (")[0] if cur and " @ " in cur[0] else "") or first(r, ("companyName", "company", "organization", "employer", "channelName"))
    terms = opt("--terms"); rx = re.compile("|".join(re.escape(t.strip()) for t in terms.split("|") if t.strip()), re.I) if terms else None
    sources, recs = [{"url": url, "saved_file": os.path.abspath(path), "item": n}], [(r, url)]
    for x in opts("--also"):
        f, _, i = x.rpartition(":")
        rs = load(f) if os.path.exists(f) else []
        if i.isdigit() and 1 <= int(i) <= len(rs):
            u = first(rs[int(i) - 1], LINK); sources.append({"url": u, "saved_file": os.path.abspath(f), "item": int(i)}); recs.append((rs[int(i) - 1], u))
    ev = evidence(recs, name, aff); missing = [x["requirement"] for x in ev if not x["quote"]]
    if missing: return f"not recorded: no passage about {name} in these results shows: {'; '.join(missing)}. Add the saved result that shows it with --also <saved file>:<n>, or record a lead with --missing."
    rel = opt("--relevance")
    row = {"name": name, "affiliation": aff, "role": role, "links": links_own, "why": opt("--why") or "", "evidence": ev, "excerpt": "" if ev else excerpt(r, rx, name),
           "contacts": contacts(recs, name, opts("--contact")), "sources": sources, "relevance": int(rel) if (rel or "").isdigit() else None}
    with open(f"{R}/candidates-{k}.jsonl", "a", encoding="utf-8") as o: o.write(json.dumps(row, ensure_ascii=False) + "\n")
    total = sum(1 for t, _ in listed()[0].values() if t == "listed")
    return f"confirmed: {name}" + (f" — {role}" if role else "") + (f" @ {aff}" if aff else "") + f" ({total} people recorded so far)"

def view(path, tool, rx, item, full=False):
    raw = open(path, encoding="utf-8", errors="replace").read()
    try: d = json.loads(raw)
    except Exception: return raw[:3000], len(raw)
    recs = records(d)
    if item:
        if not 1 <= item <= len(recs): return f"no result {item}; this response has {len(recs)}", len(raw)
        remember(path, item, recs[item - 1])
        ck = checks(); extra = marks(recs[item - 1], ck)[0] if ck else []
        return detail(item, recs[item - 1], rx, full) + ("\n" + "\n".join(extra) if extra else ""), len(raw)
    c, status = cost(d), find(d, re.compile(r"^status$"))
    top = [f"{tool or 'response'}: {len(recs)} results" + (f" · ${c:g}" if isinstance(c, (int, float)) else "") + f" · full response {path}"]
    nxt = find(d, re.compile(r"scroll_?token|next_?(page_?)?(token|cursor)|^cursor$", re.I))
    if isinstance(nxt, str) and nxt: top.append(f"next page token: {nxt}")
    job = find(d, re.compile(r"^jobId$"))
    if not recs and job: top.append(f"status {status}; job {job} is not finished; read it with the matching *_get tool")
    err = find(d, re.compile(r"^error$"))
    if err: top.append("error: " + short(json.dumps(err, ensure_ascii=False) if not isinstance(err, str) else err, 400))
    names, links = listed(); seen_before, ck = viewed(), checks()
    body, hidden, failed = [], [], []
    for i, r in enumerate(recs, 1):
        tag = seen(r, names, links)
        if tag in ("listed", "excluded"): hidden.append(f"[{i}] {short(person_name(r), 40)} ({tag})"); continue
        lines, fails = marks(r, ck) if ck else ([], [])
        if fails: failed.append(f"[{i}] {short(person_name(r) or first(r, NAME), 40)} ({'; '.join(fails)})"); continue
        e = entry(i, r, None if ck else rx) if not lines else "\n".join(head(i, r) + lines)
        note = " [already a lead]" if tag == "lead" else " [opened before]" if nkey(person_name(r)) in seen_before else ""
        if note: e = e.replace("\n", note + "\n", 1) if "\n" in e else e + note
        body.append(e)
    if hidden: body.append("Already recorded, hidden: " + ", ".join(hidden))
    if failed: body.append("Fail a field requirement, hidden: " + ", ".join(failed))
    return "\n".join(top + body + [f"One result in more detail: python3 {os.path.abspath(__file__)} {path} --item <n> [--terms 'a|b']"]), len(raw)

def main(a):
    opt = lambda k: a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else None
    opts = lambda k: [a[i + 1] for i, x in enumerate(a[:-1]) if x == k]
    if a and a[0] in ("confirm", "lead"): print(record(a, opt, opts, a[0])); return
    terms, item = opt("--terms"), opt("--item")
    rx = re.compile("|".join(re.escape(t.strip()) for t in terms.split("|") if t.strip()), re.I) if terms else None
    pos = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] not in ("--terms", "--item"))]
    if not pos: print(__doc__); return
    if pos[0] == "call" and len(pos) >= 3:
        p = subprocess.run(["okou", "data", "call", pos[1], "--input", pos[2]], capture_output=True, text=True)
        try: rec = json.loads(p.stdout)
        except Exception: rec = {}
        path = rec.get("file")
        if not path or not os.path.exists(path):
            print((p.stdout + p.stderr).strip()[:3000]); return
        if rec.get("status") not in (200, None): print(f"status {rec.get('status')}")
        print(view(path, pos[1], rx, None)[0]); return
    path = pos[0]
    if re.fullmatch(r"\d+", path) and not os.path.exists(path):
        try: path = json.loads(subprocess.run(["okou", "data", "show", path, "--json"], capture_output=True, text=True).stdout).get("file") or path
        except Exception: pass
    if not os.path.exists(path): print(f"not found: {path}"); return
    print(view(path, "", rx, int(item) if item and item.isdigit() else None, "--full" in a)[0])
if __name__ == "__main__": main(sys.argv[1:])
