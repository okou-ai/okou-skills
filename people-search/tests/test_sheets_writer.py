"""Offline contracts for English Sheets plans and safe creation-state handling."""

from contextlib import ExitStack
import json
from pathlib import Path
import sys
import tempfile
import unicodedata
import unittest
from unittest import mock

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "people-example.json"
TEMPLATE_PATH = ROOT / "templates" / "people-template.json"
sys.path.insert(0, str(ROOT / "scripts"))


def block_network(stack):
    for target in (
        "socket.create_connection",
        "socket.socket.connect",
        "socket.socket.connect_ex",
        "urllib.request.urlopen",
    ):
        stack.enter_context(
            mock.patch(target, side_effect=AssertionError("Offline tests prohibit network calls"))
        )


with ExitStack() as import_guard:
    block_network(import_guard)
    import people_export as core
    import sheets_writer as sheets


FICTIONAL_SHEET_ID = "FICTIONAL_SHEET_FOR_OFFLINE_TESTS_ONLY"
FICTIONAL_SHEET_URL = "https://example.invalid/fictional/offline-sheet"


def created_receipt():
    return {"spreadsheetId": FICTIONAL_SHEET_ID, "spreadsheetUrl": FICTIONAL_SHEET_URL}


def entered_cells(plan, title):
    """Collect literal/formula cell values without executing spreadsheet formulas."""
    sheet_id = next(
        sheet["properties"]["sheetId"] for sheet in plan["create"]["sheets"]
        if sheet["properties"]["title"] == title
    )
    cells = {}
    for request in plan["requests"]:
        update = request.get("updateCells", {})
        start = update.get("start", {})
        if start.get("sheetId") != sheet_id:
            continue
        for row_offset, row in enumerate(update.get("rows", [])):
            for col_offset, value in enumerate(row.get("values", [])):
                cells[(start.get("rowIndex", 0) + row_offset,
                       start.get("columnIndex", 0) + col_offset)] = value.get("userEnteredValue", {})
    return cells


class SheetsWriterTests(unittest.TestCase):
    def setUp(self):
        self.network_guard = ExitStack()
        block_network(self.network_guard)
        self.addCleanup(self.network_guard.close)
        self.temp = tempfile.TemporaryDirectory(prefix="people-sheets-offline-")
        self.addCleanup(self.temp.cleanup)
        self.state = Path(self.temp.name)

    def fixture(self):
        return core.normalize_dataset(json.loads(FIXTURE_PATH.read_text(encoding="utf-8")))

    def test_approval_is_required_before_any_io(self):
        data = self.fixture()
        state = self.state / "not-created"
        with mock.patch.object(sheets, "_http", side_effect=AssertionError("No HTTP before approval")), \
             mock.patch.object(sheets, "normalize_dataset", side_effect=AssertionError("No template I/O before approval")):
            with self.assertRaises(RuntimeError):
                sheets.create_sheet(data, state, approved=False)
        self.assertFalse(state.exists())

    def test_template_is_private_and_has_separate_verification_tabs(self):
        plan = sheets.build_plan(self.fixture(), capacity=10)
        self.assertEqual(plan["confirmed_count"], 4)
        self.assertEqual(plan["unverified_count"], 1)
        self.assertEqual(plan["interaction_count"], 2)
        names = [sheet["properties"]["title"] for sheet in plan["create"]["sheets"]]
        self.assertEqual(names, ["Overview", "People", "Unverified leads", "Interactions", "Instructions", "Options"])
        self.assertNotIn("permissions", plan["create"])
        hidden = [sheet["properties"]["title"] for sheet in plan["create"]["sheets"]
                  if sheet["properties"].get("hidden")]
        self.assertEqual(hidden, ["Options"])

    def test_default_timezone_and_explicit_dataset_timezone_propagate(self):
        for zone in (None, "UTC", "America/New_York", "Asia/Tokyo", "Pacific/Kiritimati"):
            with self.subTest(time_zone=zone):
                data = self.fixture()
                if zone is None:
                    data.pop("time_zone")
                else:
                    data["time_zone"] = zone
                plan = sheets.build_plan(data, capacity=10)
                self.assertEqual(plan["create"]["properties"]["timeZone"], zone or "UTC")
                self.assertEqual(plan["create"]["properties"]["locale"], "en_US")

    def test_people_headers_and_scenario_stages_follow_canonical_template(self):
        cfg = json.loads(TEMPLATE_PATH.read_text(encoding="utf-8"))
        headers = [column["title"] for column in cfg["columns"]]
        for scenario, definition in cfg["scenarios"].items():
            with self.subTest(scenario=scenario):
                data = self.fixture()
                data["scenario"] = scenario
                for person in data["people"]:
                    person["followup"]["stage"] = ""
                plan = sheets.build_plan(data, capacity=10)
                for title in ("People", "Unverified leads"):
                    cells = entered_cells(plan, title)
                    self.assertEqual([cells[(3, col)]["stringValue"] for col in range(len(headers))], headers)
                options = entered_cells(plan, "Options")
                stages = [options[(4 + i, 0)]["stringValue"] for i in range(len(definition["stages"]))]
                self.assertEqual(stages, definition["stages"])

    def test_options_use_english_verification_plans_flags_and_channels(self):
        plan = sheets.build_plan(self.fixture(), capacity=10)
        cells = entered_cells(plan, "Options")
        self.assertEqual([cells[(4 + i, 1)]["stringValue"] for i in range(3)],
                         ["Continue", "Pause", "No follow-up"])
        self.assertCountEqual([cells[(4 + i, 2)]["stringValue"] for i in range(2)], ["Yes", "No"])
        self.assertEqual([cells[(4 + i, 4)]["stringValue"] for i in range(2)], ["Confirmed", "Unverified"])
        self.assertEqual([cells[(4 + i, 3)]["stringValue"] for i in range(6)],
                         ["Email", "Phone", "Instant message", "Video meeting", "In-person meeting", "Other"])

    def test_reminder_formulas_use_all_eight_english_statuses(self):
        plan = sheets.build_plan(self.fixture(), capacity=10)
        for title in ("People", "Unverified leads"):
            formula = entered_cells(plan, title)[(4, 19)]["formulaValue"]
            for status in ("Do not contact", "Unverified", "Paused", "No follow-up",
                           "Needs scheduling", "Overdue", "Due today", "Scheduled"):
                with self.subTest(title=title, status=status):
                    self.assertIn('"' + status + '"', formula)
            self.assertIn('"Yes"', formula)
            self.assertIn('"Pause"', formula)

    def test_generated_static_labels_instructions_and_formulas_are_english(self):
        plan = sheets.build_plan(self.fixture(), capacity=10)
        text = json.dumps(plan, ensure_ascii=False)
        non_latin = sorted({char for char in text
                            if unicodedata.category(char).startswith("L")
                            and "LATIN" not in unicodedata.name(char, "")})
        self.assertEqual(non_latin, [])

    def test_capacity_never_truncates_people(self):
        for capacity in (2, 10001):
            with self.subTest(capacity=capacity), self.assertRaises(ValueError):
                sheets.build_plan(self.fixture(), capacity=capacity)

    def test_formula_like_profile_is_literal(self):
        data = self.fixture()
        data["people"][0]["profile"] = '=HYPERLINK("https://example.invalid", "not executed")'
        plan = sheets.build_plan(data, capacity=10)
        actual = entered_cells(plan, "People")[(4, 5)]
        self.assertEqual(actual, {"stringValue": data["people"][0]["profile"]})

    def test_non_latin_user_input_is_literal_and_not_translated(self):
        # Dedicated multilingual user inputs, not part of the public English fixture.
        data = self.fixture()
        person = data["people"][0]
        person["name"] = "虚构示例人物"
        person["organization"] = "架空组织"
        person["profile"] = '虚构资料：中文、日本語、한국어، العربية.\n"保留引号", comma and newline.'
        plan = sheets.build_plan(data, capacity=10)
        cells = entered_cells(plan, "People")
        for column, key in ((1, "name"), (2, "organization"), (5, "profile")):
            self.assertEqual(cells[(4, column)], {"stringValue": person[key]})

    def test_full_profiles_and_both_verification_groups_survive_in_sheet_cells(self):
        data = self.fixture()
        plan = sheets.build_plan(data, capacity=10)
        for title, verification in (("People", "confirmed"), ("Unverified leads", "unverified")):
            cells = entered_cells(plan, title)
            expected = [person for person in data["people"] if person["verification"] == verification]
            actual_ids = [cells[(4 + row, 0)].get("stringValue") for row in range(10)
                          if cells[(4 + row, 0)]]
            self.assertEqual(actual_ids, [person["person_id"] for person in expected])
            for row, person in enumerate(expected, 4):
                self.assertEqual(cells[(row, 5)], {"stringValue": person["profile"]})
                self.assertEqual(cells[(row, 9)], {"stringValue": verification.capitalize()})
                for source in person["sources"]:
                    self.assertIn(source["url"], cells[(row, 6)]["stringValue"])
                for contact in person["contacts"]:
                    self.assertIn(contact["value"], cells[(row, 7)]["stringValue"])
                    self.assertIn(contact["source_url"], cells[(row, 8)]["stringValue"])
        interactions = entered_cells(plan, "Interactions")
        for row, interaction in enumerate(data["interactions"], 4):
            self.assertEqual(interactions[(row, 4)], {"stringValue": interaction["summary"]})
            self.assertEqual(interactions[(row, 8)], {"stringValue": interaction["source_url"]})

    def test_no_merge_crosses_frozen_column_boundary(self):
        plan = sheets.build_plan(self.fixture(), capacity=10)
        frozen_ids = {
            sheet["properties"]["sheetId"] for sheet in plan["create"]["sheets"]
            if sheet["properties"]["title"] in ("People", "Unverified leads", "Interactions")
        }
        for request in plan["requests"]:
            if "mergeCells" not in request:
                continue
            cell_range = request["mergeCells"]["range"]
            if cell_range["sheetId"] in frozen_ids:
                self.assertFalse(cell_range["startColumnIndex"] < 2 < cell_range["endColumnIndex"])

    def test_same_completed_state_reuses_link_without_rewriting(self):
        calls = []

        def http(method, suffix, state, payload=None, params=None, name=""):
            calls.append((method, suffix))
            if method == "POST" and suffix == "":
                return created_receipt()
            return {"replies": []}

        with mock.patch.object(sheets, "_http", side_effect=http):
            first = sheets.create_sheet(self.fixture(), self.state, approved=True, capacity=10)
            before = list(calls)
            second = sheets.create_sheet(self.fixture(), self.state, approved=True, capacity=10)
        self.assertEqual(first["spreadsheetId"], FICTIONAL_SHEET_ID)
        self.assertEqual(first["spreadsheetUrl"], FICTIONAL_SHEET_URL)
        self.assertEqual(first["spreadsheetId"], second["spreadsheetId"])
        self.assertEqual(first["spreadsheetUrl"], second["spreadsheetUrl"])
        self.assertTrue(second["reused_existing"])
        self.assertEqual(sum(method == "POST" and path == "" for method, path in calls), 1)
        self.assertEqual(calls[len(before):], [("GET", first["spreadsheetId"])])

    def test_uncertain_create_intent_is_not_replayed(self):
        with mock.patch.object(sheets, "_http", side_effect=RuntimeError("Uncertain fictional create")) as request:
            with self.assertRaises(RuntimeError):
                sheets.create_sheet(self.fixture(), self.state, approved=True, capacity=10)
            self.assertTrue((self.state / "intent.json").exists())
            with self.assertRaises(RuntimeError):
                sheets.create_sheet(self.fixture(), self.state, approved=True, capacity=10)
            self.assertEqual(request.call_count, 1)

    def test_uncertain_configuration_is_not_replayed(self):
        def http(method, suffix, state, payload=None, params=None, name=""):
            if not suffix:
                return created_receipt()
            raise RuntimeError("Uncertain fictional batch")

        with mock.patch.object(sheets, "_http", side_effect=http) as request:
            with self.assertRaises(RuntimeError):
                sheets.create_sheet(self.fixture(), self.state, approved=True, capacity=10)
            self.assertTrue((self.state / "created.json").exists())
            count = request.call_count
            with self.assertRaises(RuntimeError):
                sheets.create_sheet(self.fixture(), self.state, approved=True, capacity=10)
            self.assertEqual(request.call_count, count)

    def test_state_cannot_be_reused_for_different_input(self):
        def http(method, suffix, state, payload=None, params=None, name=""):
            return created_receipt() if not suffix else {"replies": []}

        with mock.patch.object(sheets, "_http", side_effect=http) as request:
            sheets.create_sheet(self.fixture(), self.state, approved=True, capacity=10)
            other = self.fixture()
            other["title"] = "A different fictional dataset"
            count = request.call_count
            with self.assertRaises(RuntimeError):
                sheets.create_sheet(other, self.state, approved=True, capacity=10)
            self.assertEqual(request.call_count, count)

    def test_state_cannot_be_reused_for_different_time_zone(self):
        def http(method, suffix, state, payload=None, params=None, name=""):
            return created_receipt() if not suffix else {"replies": []}

        with mock.patch.object(sheets, "_http", side_effect=http) as request:
            sheets.create_sheet(self.fixture(), self.state, approved=True, capacity=10)
            other = self.fixture()
            other["time_zone"] = "America/New_York"
            count = request.call_count
            with self.assertRaises(RuntimeError):
                sheets.create_sheet(other, self.state, approved=True, capacity=10)
            self.assertEqual(request.call_count, count)


if __name__ == "__main__":
    unittest.main()
