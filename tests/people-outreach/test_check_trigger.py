"""Exercise the actual shell preflight with a fake, read-only CLI."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[2] / "people-outreach/scripts/check_trigger.py"
TIMER = "10000000-0000-0000-0000-000000000000"
INBOUND = "20000000-0000-0000-0000-000000000000"
HEADER = "ID    STATUS    AUTOMATION    NEXT RUN\n"


class CheckTriggerTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.d = Path(work.name)
        cli = self.d / "okou"
        cli.write_text(f"""#!/bin/sh
[ "$1 $2" = "workflow automation" ] || exit 3
case "$3 $4" in
  "list demo") printf '%s\\n' "$LIST" ;;
  "show {TIMER}") printf 'Kind: schedule\\nID: %s\\n' "$4" ;;
  "show {INBOUND}") printf 'Kind: event\\nID: %s\\nAutomation: Gmail new message\\n' "$4" ;;
  *) exit 4 ;;
esac
""")
        cli.chmod(0o700)

    def check(self, listing, kind):
        # The second command represents an add. It must never run when state is uncertain.
        result = subprocess.run(["/bin/sh", "-c", '"$1" "$2" demo "$3" && echo would-add',
                                 "guard", sys.executable, SCRIPT, kind], capture_output=True, text=True,
                                env={**os.environ, "LIST": listing, "PATH": str(self.d)})
        self.assertEqual("would-add" in result.stdout, result.returncode == 0)
        return result.returncode == 0

    def test_schedule_already_exists_and_only_listener_is_missing(self):
        one = HEADER + f"{TIMER}  enabled  every 5m\n\nTime display guidance:\n  local"
        self.assertFalse(self.check(one, "schedule"))
        self.assertTrue(self.check(one, "gmail-new-message"))

    def test_disabled_and_existing_triggers_are_reused(self):
        both = HEADER + f"{TIMER}  disabled  daily\n{INBOUND}  enabled  Gmail new message"
        for kind in ("schedule", "gmail-new-message"):
            self.assertFalse(self.check(both, kind))
            self.assertTrue(self.check("No automations\n  Add one with: example", kind))

    def test_unknown_or_failed_inspection_cannot_lead_to_add(self):
        for output in ("", "unexpected", HEADER, HEADER + "invalid row",
                       HEADER + "30000000-0000-0000-0000-000000000000 enabled other"):
            self.assertFalse(self.check(output, "schedule"))
