"""Short views of Data Router responses.
  python3 compact.py call <tool> '<input JSON>' [--terms 'a|b']   call a tool, save the full response, print one short entry per result
  python3 compact.py <saved file or ref> [--terms 'a|b']             short entries for a saved response
  python3 compact.py <saved file or ref> --item <n> [--terms 'a|b']  result n: the first 3,000 characters, or with --terms only the passages around those words
  python3 compact.py <saved file or ref> --item <n> --full           result n with all its text (up to 12,000 characters)
"""
import hashlib, json, os, re, subprocess, sys, tempfile
import urllib.error, urllib.parse, urllib.request
NAME = ("fullName", "full_name", "name", "nickname", "title", "job_title", "channelName", "author_name", "author_username", "username", "handle", "author")
HANDLE = ("handle", "author_username", "username", "screen_name", "uniqueId", "unique_id")
LINK = ("url", "profileUrl", "profile_url", "linkedinUrl", "linkedin_url", "link", "channelUrl", "source_url", "apply_url", "website", "external_url", "share_url", "post_url", "permalink", "author_url")
META = ("title", "headline", "position", "jobTitle", "currentTitle", "company", "companyName", "company_name", "organization", "employer", "location", "date_posted", "country", "author", "channelName",
        "publishedDate", "published_date", "publishedTime", "publishedTimeText", "posted_at", "date", "last_updated", "followerCount", "followers", "followers_count", "edge_followed_by",
        "subscriberCount", "subscriberCountText", "viewCountText", "business_email", "duration", "lengthText", "create_time_utc", "created_at")
TEXT = ("summary", "highlights", "snippet", "excerpt", "description", "text", "content", "about", "bio", "biography", "signature", "abstract", "comment")
ACCOUNT = ("biography", "signature", "followers_count", "edge_followed_by", "subscriberCount")  # marks the account in a single-profile read
OWNER = ("channel", "author", "owner", "user")  # the account behind a video or post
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
    elif isinstance(x, str) and (len(x) >= 40 or (key in ("text", "comment", "excerpt") and x.strip())) and not re.match(r"https?://\S+$", x.strip()):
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

def named(r, names=NAME, handles=HANDLE):
    n, h = first(r, names), first(r, handles).lstrip("@")
    return " ".join(x for x in (n, "@" + h if h and h != n else "") if x)
def head(i, r):
    label, link = first(r, NAME), first(r, LINK) or (str(r.get("id")) if str(r.get("id", "")).startswith("http") else "")
    owner = next((r[k] for k in OWNER if isinstance(r.get(k), dict) and first(r[k], NAME)), None)
    meta = [named(owner)] if owner else []
    # A publication or article and its author can have different names and handles.
    byline = named(r, ("author_name",), ("author_username",)) if first(r, ("name", "title")) else ""
    heading = named(r, handles=("handle", "username")) if byline else named(r)
    for name, url_key in ((byline, "author_url"), (first(r, ("publication_name",)), "publication_url")):
        url = first(r, (url_key,))
        credit = short(name, 120) if name not in (label, heading) else ""
        if url and url != link: credit = f"{credit} {url}".strip()
        if credit: meta.append(credit)
    subscribers = first(r, ("subscriber_count", "subscriber_count_display"))
    if subscribers: meta.append(f"{subscribers} subscribers")
    for k in META:
        v = r.get(k)
        if isinstance(v, dict): v = v.get("count")  # Instagram counts, such as edge_followed_by: {count: n}
        # k + "Text" is the provider's display text, e.g. "5 years ago" rather than a date derived from it
        if k + "Text" not in r and isinstance(v, (str, int, float)) and str(v).strip() and str(v) != label and not any(str(v) in m for m in meta):
            meta.append(str(v)[:10] if re.search(r"date|updated|created_at|create_time_utc", k, re.I) else f"{v} followers" if re.search(r"follow|subscriber", k, re.I) and re.fullmatch(r"[\d.,]+[KMB]?", str(v)) else short(v, 80))
    lines = [f"[{i}] {short(heading, 120)} — {link}" + (" | " + " | ".join(meta[:4]) if meta else "")]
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

def post(r):
    r = dict(r)
    if isinstance(r.get("desc"), str): r["text"] = r["desc"]
    if isinstance(r.get("caption"), dict): r["text"] = r["caption"].get("text")
    stats = r.get("statistics") if isinstance(r.get("statistics"), dict) else r
    if isinstance(stats.get("play_count"), (int, float)): r["viewCountText"] = f"{stats['play_count']} views"
    for k in OWNER:
        if isinstance(r.get(k), dict): r[k] = {key: v for key, v in r[k].items() if key in NAME + HANDLE + LINK + TEXT + ACCOUNT}
    # Transport blobs and media encodings must not crowd captions out of detail views; the saved JSON keeps them.
    return {k: v for k, v in r.items() if k in NAME + LINK + META + TEXT + OWNER}

def provider_output(d):
    body = d["result"].get("body", d) if isinstance(d, dict) and isinstance(d.get("result"), dict) else d
    return body.get("output") if isinstance(body, dict) else None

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
    # Prefer explicit result rows over nested competitors, top posts or job sources.
    # Linked downloads contain the payload directly, without the saved job envelope.
    output = provider_output(d)
    payload = output if isinstance(output, dict) else d
    if isinstance(payload, dict) and "results" not in payload and isinstance(payload.get("data"), dict):
        payload = payload["data"]
    if isinstance(payload, dict):
        hits = payload.get("results")
        if isinstance(hits, dict) and first(hits, ("name",)):
            return [hits]
        if isinstance(hits, list) and hits and all(isinstance(row, dict) and first(row, NAME + LINK) for row in hits):
            return hits
        jobs = payload.get("data")
        if isinstance(jobs, list) and jobs and all(isinstance(row, dict) and "job_title" in row for row in jobs):
            return jobs
    best = [0, None]
    def visit(x, depth):
        if depth > 5: return
        if isinstance(x, dict):
            if isinstance(x.get("aweme_list"), list):
                best[:] = [1000, [post(v) for v in x["aweme_list"] if isinstance(v, dict)]]
                return
            if isinstance(x.get("items"), list) and x["items"] and all(isinstance(v, dict) and isinstance(v.get("media"), dict) for v in x["items"]):
                best[:] = [1000, [post(v["media"]) for v in x["items"]]]
                return
            if (x.get("fullName") or x.get("firstName")) and (x.get("headline") or x.get("positions") or x.get("profileUrl")):
                if best[0] < 100: best[:] = [100, [x]]
                return
            if is_account(x): return  # an account's own lists (posts, bio links, related profiles) are not results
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
    recs = best[1] or []
    if not any(first(r, NAME) or first(r, LINK) or texts(r) for r in recs):  # nothing to list: read the one account instead
        acct = account(d)
        if acct: return [acct]
    return recs
def is_account(x): return isinstance(x, dict) and bool(first(x, NAME)) and any(k in x for k in ACCOUNT)
def account(x, parent=None, depth=0):
    """The account of a single-profile read, outside result lists, with its sibling stats."""
    if is_account(x): return {**x, **(parent["stats"] if isinstance(parent, dict) and isinstance(parent.get("stats"), dict) else {})}
    for v in (x.values() if isinstance(x, dict) and depth < 5 else ()):
        found = account(v, x, depth + 1)
        if found: return found
    return None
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

class HTTPSRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme != "https": raise ValueError("download redirects must use HTTPS")
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def download(path, d):
    output = provider_output(d)
    data = output.get("data") if isinstance(output, dict) else None
    if not isinstance(data, dict) or "download_link" not in data: return d, None
    url = data["download_link"]
    if not isinstance(url, str) or urllib.parse.urlsplit(url).scheme != "https": raise ValueError("download link must use HTTPS")
    if data.get("content_type", "").split(";")[0] != "application/json": raise ValueError("download must contain JSON")
    cache = path + ".download-" + hashlib.sha256(url.encode()).hexdigest()[:16] + ".json"
    if os.path.exists(cache):
        with open(cache, encoding="utf-8") as f: return json.load(f), cache
    with urllib.request.build_opener(HTTPSRedirect()).open(url, timeout=30) as response:
        raw = response.read(10 * 1024 * 1024 + 1)
    if len(raw) > 10 * 1024 * 1024: raise ValueError("download exceeds 10 MiB")
    content = json.loads(raw)
    if not isinstance(content, (dict, list)): raise ValueError("download must contain a JSON object or list")
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)), prefix=".download-")
    try:
        with os.fdopen(fd, "wb") as f: f.write(raw)
        os.replace(tmp, cache)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
    return content, cache

def view(path, tool, rx, item, full=False):
    with open(path, encoding="utf-8", errors="replace") as f: raw = f.read()
    try: d = json.loads(raw)
    except Exception: return raw[:3000], len(raw)
    social = isinstance(d, dict) and all(d.get(k) for k in ("jobId", "platform", "operation"))
    if social:
        job = d["jobId"]
        if d.get("status") == "submitted":
            return f"job {job} is still running. Read with social_data_get --refresh", len(raw)
        result = d.get("result")
        http = result.get("status") if isinstance(result, dict) else None
        body = result.get("body") if isinstance(result, dict) else None
        state = body.get("status") if isinstance(body, dict) else None
        if d.get("status") != "done" or http not in range(200, 300) or state != "COMPLETED":
            return f"job {job} · HTTP {http} · {state or 'unknown outcome'} · inspect saved response {path}", len(raw)
    try: content, cache = download(path, d)
    except (OSError, ValueError, urllib.error.URLError) as e:
        reason = f"HTTP {e.code}" if isinstance(e, urllib.error.HTTPError) else "invalid JSON" if isinstance(e, json.JSONDecodeError) else str(e) if type(e) is ValueError else type(e).__name__
        return f"{tool or 'response'}: download failed ({reason}); full response {path}; no paid query was retried", len(raw)
    # An inspected post can include a list of replies. The post itself is the result.
    record = None
    if social and d["operation"] == "inspect":
        record = content if cache else body.get("output")
        if isinstance(record, dict) and isinstance(record.get("data"), dict):
            record = record["data"]
    recs = [record] if isinstance(record, dict) and (first(record, NAME + LINK) or texts(record)) else records(content)
    if item:
        if not 1 <= item <= len(recs): return f"no result {item}; this response has {len(recs)}", len(raw)
        return detail(item, recs[item - 1], rx, full), len(raw)
    c, status = cost(d), find(d, re.compile(r"^status$"))
    top = [f"{tool or 'response'}: {len(recs)} results" + (f" · ${c:g}" if isinstance(c, (int, float)) else "") + f" · full response {path}"]
    if cache: top.append(f"downloaded response {cache}")
    if social:
        # The router's job ID is the only supported way to request another page.
        collection = d.get("collection")
        if isinstance(collection, dict) and collection.get("continuationAvailable") is True:
            top.append(f"next page available: social_data_quote_continuation with jobId {job}")
    else:
        job, reader = find(d, re.compile(r"^jobId$")), find(d, re.compile(r"^readWith$"))
        nxt = find(content, re.compile(r"scroll_?token|next_?(page_?)?(token|cursor)|^cursor$|continuation_?token|pagination_?token|^max_?(cursor|id)$", re.I))
        if type(nxt) in (str, int) and nxt not in ("", 0): top.append(f"next page token: {nxt}")
        if not recs and job and not cache and status != "done": top.append(f"status {status}; job {job} is not finished; read it with {reader or 'the matching *_get tool'}")
    err = find(content, re.compile(r"^error$"))
    if err: top.append("error: " + short(json.dumps(err, ensure_ascii=False) if not isinstance(err, str) else err, 400))
    body = [entry(i, r, rx) for i, r in enumerate(recs, 1)]
    return "\n".join(top + body + [f"One result in more detail: python3 {os.path.abspath(__file__)} {path} --item <n> [--terms 'a|b']"]), len(raw)

def main(a):
    opt = lambda k: a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else None
    terms, item = opt("--terms"), opt("--item")
    rx = re.compile("|".join(re.escape(t.strip()) for t in terms.split("|") if t.strip()), re.I) if terms else None
    pos = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] not in ("--terms", "--item"))]
    if not pos: print(__doc__); return
    if pos[0] == "call" and len(pos) >= 3:
        refresh = ["--refresh"] if pos[1].endswith("_get") else []  # a job read fetches the job's current state, not the last saved read
        p = subprocess.run(["okou", "data", "call", pos[1], "--input", pos[2]] + refresh, capture_output=True, text=True)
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
