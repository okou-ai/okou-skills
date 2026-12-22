"""Read-only preflight for a single People email workflow. Exit 0 only for a missing trigger."""
import argparse
import re
import subprocess
import sys
from uuid import UUID


def inspect(*args):
    return subprocess.check_output(["okou", "workflow", "automation", *args], text=True, timeout=30).strip()


def existing(workflow):
    listing = inspect("list", workflow).splitlines()
    if listing and listing[0].strip() == "No automations":
        return {}
    if not listing or listing[0].split()[:3] != ["ID", "STATUS", "AUTOMATION"]:
        raise ValueError("Unexpected automation list.")
    found = {}
    for line in listing[1:]:
        if line.strip() == "Time display guidance:":
            break
        if not line.strip():
            continue
        ident = str(UUID(line.split()[0]))
        info = inspect("show", ident)
        if not re.search(rf"(?m)^ID:[ \t]+{ident}[ \t]*$", info):
            raise ValueError("Mismatched automation ID.")
        if re.search(r"(?m)^Kind:[ \t]+schedule[ \t]*$", info):
            key = "schedule"
        elif re.search(r"(?m)^Kind:[ \t]+event[ \t]*$", info) and re.search(
                r"(?m)^Automation:[ \t]+Gmail new message(?:$|:)", info):
            key = "gmail-new-message"
        else:
            raise ValueError("Check the unfamiliar automation manually.")
        found.setdefault(key, []).append(ident)
    if not found:
        raise ValueError("No inspectable rows.")
    return found


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workflow")
    parser.add_argument("kind", choices=["schedule", "gmail-new-message"])
    args = parser.parse_args()
    try:
        matches = existing(args.workflow).get(args.kind)
    except (OSError, ValueError, subprocess.SubprocessError):
        parser.error("Unverified automation state. Hold this change and inspect list and show. Do not retry a write.")
    if matches:
        sys.exit(f"Already present. Skip add and verify scope and enabled state with show for {', '.join(matches)}.")
    print(f"No {args.kind} found. Existing approval and account checks still apply.")
