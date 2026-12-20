"""Render a local, read-only People page. No network access or source edits."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit

TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "people-artifact-empty.html"
BLOCK = '<script id="okou-artifact-data" type="application/json">'
SCHEMA = "okou.people-sequence-artifact/v1"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and value.strip()


def prepare(data):
    require(isinstance(data, dict) and data.get("schema") == SCHEMA, f"Expected schema {SCHEMA}")
    require(text(data.get("title")) and isinstance(data.get("people"), list), "Supply a title and a people array.")
    columns = data.get("tableColumns", [])
    require(isinstance(columns, list) and len(columns) <= 3, "Use up to 3 comparison columns.")
    keys = []
    for col in columns:
        require(isinstance(col, dict) and text(col.get("key")) and text(col.get("label")), "Each column needs key and label.")
        keys.append(col["key"].strip())
    require(len(keys) == len(set(keys)), "Duplicate comparison key.")

    sequence = data.get("sequence")
    steps = sequence.get("steps") if isinstance(sequence, dict) else None
    if sequence is not None:
        require(isinstance(steps, list) and steps, "Use sequence=null until there is a draft.")
        for n, step in enumerate(steps, 1):
            require(isinstance(step, dict) and text(step.get("subject")) and text(step.get("body")), f"Step {n} needs subject and body.")
            require(type(step.get("step", n)) is int and step.get("step", n) == n, "Number steps consecutively from 1.")

    ids = set()
    for i, row in enumerate(data["people"], 1):
        where = f"Person {i}"
        require(isinstance(row, dict) and text(row.get("name")), f"{where} needs a name.")
        uid = row.setdefault("id", f"p{i:04}")
        require(text(uid) and uid not in ids, f"{where} needs a unique string id.")
        ids.add(uid)
        match = row.get("match")
        require(match is None or (type(match) in (int, float) and 0 <= match <= 100), f"{where} has an invalid match percentage.")
        fields = row.get("fields", {})
        require(isinstance(fields, dict) and all(not isinstance(v, (dict, list)) for v in fields.values()), f"{where} needs flat fields.")
        links = row.get("links", [])
        require(isinstance(links, list), f"{where} needs an array of links.")
        for link in links:
            url = link.get("url") if isinstance(link, dict) else None
            require(text(url), f"{where} has a link without a URL.")
            parts = urlsplit(url)
            require(parts.scheme in ("http", "https") and parts.hostname and parts.username is None,
                    f"{where} needs public HTTP(S) links without credentials.")

        email = row.get("email") or ""
        require(isinstance(email, str), f"{where} needs a single work email or an empty string.")
        row["email"] = email = email.strip()
        verdict = row.setdefault("emailStatus", "unverified" if email else "missing")
        require(verdict in (("verified", "unverified") if email else ("missing",)), f"{where} has inconsistent email and emailStatus.")
        require(row.get("status") != "Ready" or verdict == "verified", f"{where} needs a verified address for Ready.")

        sent = row.get("stepsSent", [])
        require(isinstance(sent, list) and all(type(n) is int and 1 <= n <= (len(steps) if steps else 1) for n in sent)
                and len(sent) == len(set(sent)), f"{where} has invalid or repeated sent steps.")
        reply = row.get("repliedAtStep")
        require(reply is None or (type(reply) is int and reply in sent and row.get("status") in ("Replied", "Positive")),
                f"{where} needs a human reply tied to a sent step.")
        if row.get("status") in ("In sequence", "Replied", "Positive", "OOO", "Bounced"):
            require(sent, f"{where} has outreach activity without a recorded send.")
        if sent:
            require(row.get("status") in ("In sequence", "Replied", "Positive", "OOO", "Bounced", "Paused"),
                    f"{where} needs its recorded outreach status.")
        require(row.get("currentStep", max(sent, default=0)) == max(sent, default=0), f"{where} has inconsistent currentStep.")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, help="UTF-8 people.json")
    parser.add_argument("--out", type=Path, required=True, help="Output HTML file in a dedicated site folder")
    args = parser.parse_args()
    try:
        require(args.out.resolve() not in (TEMPLATE.resolve(), args.data.resolve()), "Choose a separate output file.")
        data = prepare(json.loads(args.data.read_text(encoding="utf-8-sig")))
        html = TEMPLATE.read_text(encoding="utf-8")
        require(html.count(BLOCK) == 1, "Expected one data block in the empty template.")
        start = html.index(BLOCK) + len(BLOCK)
        end = html.index("</script>", start)
        require(json.loads(html[start:end]).get("people") == [], "Use the empty template.")
        payload = json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2).replace("<", "\\u003c")
        result = html[:start] + "\n" + payload + "\n  " + html[end:]
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(result, encoding="utf-8")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    people = data["people"]
    print(json.dumps({"file": str(args.out), "people": len(people),
                      "verified": sum(p["emailStatus"] == "verified" for p in people),
                      "contacted": sum(bool(p.get("stepsSent")) for p in people)}))


if __name__ == "__main__":
    main()
