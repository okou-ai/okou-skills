"""Standard-library-only, offline contracts for the public people export helper.

Run: python3 -B -m unittest discover -s tests -p 'test_*.py' -v
No service is contacted, and temporary outputs are removed after each test.
"""

import codecs
import copy
import csv
import importlib.util
import io
import json
import os
import subprocess
from contextlib import ExitStack
from datetime import date, datetime, timedelta
from pathlib import Path
import sys
import tempfile
import unicodedata
import unittest
from unittest import mock
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

# Prevent bytecode writes even when the caller omits -B.
sys.dont_write_bytecode = True
TESTS_DIR = Path(__file__).resolve().parent
ROOT = TESTS_DIR.parent
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "people-example.json"
TEMPLATE_PATH = ROOT / "templates" / "people-template.json"
SKILL_PATH = ROOT / "SKILL.md"
MODULE_PATH = ROOT / "scripts" / "people_export.py"
TODAY = date(2025, 2, 15)
_MODULE = None


def fixture():
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def template():
    return json.loads(TEMPLATE_PATH.read_text(encoding="utf-8"))


def non_latin_letters(text):
    """Allow English typography, but detect letters from non-Latin scripts."""
    return sorted({
        char for char in text
        if unicodedata.category(char).startswith("L")
        and "LATIN" not in unicodedata.name(char, "")
    })


def dataset(people=None, interactions=None, scenario="general"):
    data = fixture()
    data["scenario"] = scenario
    if people is not None:
        data["people"] = copy.deepcopy(people)
    data["interactions"] = copy.deepcopy(interactions or [])
    # Derived examples must not retain inaccurate fixture coverage counts.
    data["coverage"] = []
    return data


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


def exporter():
    global _MODULE
    if _MODULE is not None:
        return _MODULE
    if not MODULE_PATH.is_file():
        raise unittest.SkipTest("scripts/people_export.py is not present; API not verified")
    spec = importlib.util.spec_from_file_location("_people_export_contract_test", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    with ExitStack() as stack:
        block_network(stack)
        # The source loader can read the module, but its top level must not do I/O.
        for target in (
            "builtins.open",
            "pathlib.Path.open",
            "pathlib.Path.read_text",
            "pathlib.Path.read_bytes",
            "pathlib.Path.write_text",
            "pathlib.Path.write_bytes",
            "pathlib.Path.mkdir",
        ):
            stack.enter_context(
                mock.patch(target, side_effect=AssertionError("Module import must not perform file I/O"))
            )
        spec.loader.exec_module(module)
    _MODULE = module
    return module


def read_csv(path):
    raw = path.read_bytes()
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    return raw, reader.fieldnames, list(reader)


class FictionalFixtureTests(unittest.TestCase):
    def test_exactly_four_confirmed_one_unverified_and_two_interactions(self):
        data = fixture()
        self.assertEqual(data["schema_version"], "1.0")
        self.assertEqual(data["time_zone"], "UTC")
        self.assertEqual(len(data["people"]), 5)
        self.assertEqual(sum(p["verification"] == "confirmed" for p in data["people"]), 4)
        self.assertEqual(sum(p["verification"] == "unverified" for p in data["people"]), 1)
        self.assertEqual(len(data["interactions"]), 2)

    def test_all_identities_and_provenance_are_explicitly_fictional(self):
        data = fixture()
        self.assertIn("Fictional", data["title"])
        self.assertIn("no real identities", data["request"])
        self.assertEqual(non_latin_letters(FIXTURE_PATH.read_text(encoding="utf-8")), [])
        for person in data["people"]:
            with self.subTest(person_id=person["person_id"]):
                self.assertTrue(person["person_id"].startswith("fictional-"))
                self.assertTrue(person["name"].startswith("Fictional Person "))
                self.assertTrue(person["organization"].startswith("Fictional Organization "))
                if person["role"]:
                    self.assertTrue(person["role"].startswith("Fictional "))
                if person["followup"]["owner"]:
                    self.assertTrue(person["followup"]["owner"].startswith("Fictional Owner "))
                urls = [person["profile_url"]]
                urls.extend(s if isinstance(s, str) else s["url"] for s in person["sources"])
                for contact in person["contacts"]:
                    urls.append(contact["source_url"])
                    if contact["channel"] == "email":
                        self.assertTrue(contact["value"].startswith("fictional."))
                        self.assertEqual(contact["value"].split("@")[-1], "example.invalid")
                    elif contact["value"].startswith("https://"):
                        urls.append(contact["value"])
                for url in urls:
                    self.assertEqual(urlparse(url).hostname, "example.invalid")
        ids = {p["person_id"] for p in data["people"]}
        self.assertEqual(len(ids), len(data["people"]))
        for interaction in data["interactions"]:
            self.assertIn(interaction["person_id"], ids)
            self.assertIn("Fictional occurred interaction", interaction["summary"])
            self.assertTrue(interaction["recorded_by"].startswith("Fictional Recorder "))
            self.assertEqual(urlparse(interaction["source_url"]).hostname, "example.invalid")
            self.assertLessEqual(date.fromisoformat(interaction["date"]), date.today())

    def test_fixture_contains_required_distinct_cases(self):
        people = fixture()["people"]
        self.assertEqual(people[0]["name"], people[1]["name"])
        self.assertNotEqual(people[0]["organization"], people[1]["organization"])
        self.assertEqual(people[1]["contacts"], [])
        self.assertIsNone(people[1]["followup"]["do_not_contact"])
        self.assertTrue(people[2]["followup"]["do_not_contact"])
        self.assertEqual(people[3]["followup"]["stage"], "Completed")
        self.assertTrue(people[3]["followup"]["closed_on"])
        self.assertEqual(people[3]["followup"]["plan"], "continue")
        self.assertTrue(people[4]["missing"])
        stages = template()["scenarios"]["general"]["stages"]
        for person in people:
            self.assertIn(person["followup"]["stage"], [""] + stages)


class PublicResourceTests(unittest.TestCase):
    def test_template_defaults_to_english_locale_and_utc(self):
        self.assertEqual(template()["locale"], "en_US")
        self.assertEqual(template()["time_zone"], "UTC")

    def test_canonical_people_headers_are_english(self):
        self.assertEqual([c["title"] for c in template()["columns"]], [
            "Person ID", "Name", "Organization", "Role", "Match evidence", "Profile",
            "Sources", "Professional contact", "Contact sources", "Verification",
            "Relationship stage", "Owner", "Next follow-up", "Next action", "Do not contact",
            "Created on", "Closed on", "Last contact (calculated)",
            "Interaction count (calculated)", "Follow-up status (calculated)",
            "Follow-up plan", "Notes",
        ])

    def test_empty_csv_has_only_canonical_english_headers(self):
        path = ROOT / "templates" / "people-empty.csv"
        rows = list(csv.reader(io.StringIO(path.read_text(encoding="utf-8-sig"), newline="")))
        self.assertEqual(rows, [[column["title"] for column in template()["columns"]]])

    def test_static_template_skill_and_save_guides_contain_no_non_latin_prose(self):
        # Real user data may be multilingual; published static resources are English.
        resources = (
            TEMPLATE_PATH, SKILL_PATH,
            ROOT / "references" / "people-data.md",
            ROOT / "references" / "save-results.md",
        )
        for path in resources:
            with self.subTest(resource=path.relative_to(ROOT)):
                self.assertEqual(non_latin_letters(path.read_text(encoding="utf-8")), [])


class ExporterTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.api = exporter()

    def setUp(self):
        self.network_guard = ExitStack()
        block_network(self.network_guard)
        self.addCleanup(self.network_guard.close)
        self.temp = tempfile.TemporaryDirectory(prefix="people-export-offline-")
        self.addCleanup(self.temp.cleanup)
        self.out = Path(self.temp.name)

    def one(self):
        return dataset([fixture()["people"][0]])

    def row_by_id(self, rows):
        return {row["Person ID"]: row for row in rows}


class NormalizationTests(ExporterTestCase):
    def test_no_input_mutation_no_silent_record_loss(self):
        data = fixture()
        before = copy.deepcopy(data)
        result = self.api.normalize_dataset(data)
        self.assertEqual(data, before)
        self.assertIsNot(result, data)
        self.assertEqual(len(result["people"]), 5)
        self.assertEqual(result["interactions"], before["interactions"])
        for actual, original in zip(result["people"], before["people"]):
            self.assertEqual(actual["profile"], original["profile"])
            actual_urls = [s if isinstance(s, str) else s["url"] for s in actual["sources"]]
            original_urls = [s if isinstance(s, str) else s["url"] for s in original["sources"]]
            self.assertEqual(actual_urls, original_urls)
            for source in original["sources"]:
                if isinstance(source, dict) and source.get("label"):
                    self.assertIn(source["label"], [
                        s.get("label") for s in actual["sources"] if isinstance(s, dict)
                    ])
            self.assertEqual(actual["contacts"], original["contacts"])

    def test_full_profile_keeps_leading_and_trailing_newlines_through_export(self):
        data = self.one()
        full_profile = "\n\n" + data["people"][0]["profile"] + "\n"
        data["people"][0]["profile"] = full_profile
        normalized = self.api.normalize_dataset(data)
        self.assertEqual(normalized["people"][0]["profile"], full_profile)
        self.api.export_csv(data, self.out, today=TODAY)
        _, _, rows = read_csv(self.out / "people.csv")
        # Ordinary multiline prose is not a formula or a leading-control payload.
        self.assertEqual(rows[0]["Profile"], full_profile)

    def test_same_name_different_organizations_not_merged(self):
        for use_profiles in (True, False):
            with self.subTest(use_profiles=use_profiles):
                data = dataset(fixture()["people"][:2])
                for person in data["people"]:
                    person.pop("person_id")
                    if not use_profiles:
                        person["profile_url"] = ""
                result = self.api.normalize_dataset(data)
                self.assertEqual(len(result["people"]), 2)
                self.assertEqual(len({p["person_id"] for p in result["people"]}), 2)
                self.assertEqual(
                    {p["organization"] for p in result["people"]},
                    {p["organization"] for p in data["people"]},
                )

    def test_generated_ids_stable_across_order_and_export_metadata(self):
        for use_profiles in (True, False):
            with self.subTest(use_profiles=use_profiles):
                data = dataset()
                for person in data["people"]:
                    person.pop("person_id")
                    if not use_profiles:
                        person["profile_url"] = ""
                changed = copy.deepcopy(data)
                changed["people"].reverse()
                changed["title"] = "Another entirely fictional export"
                changed["generated_at"] = "2025-02-16T12:00:00+00:00"
                first = self.api.normalize_dataset(data)
                second = self.api.normalize_dataset(changed)
                key = lambda p: (p["name"], p["organization"], p["role"])
                a = {key(p): p["person_id"] for p in first["people"]}
                b = {key(p): p["person_id"] for p in second["people"]}
                self.assertEqual(a, b)
                self.assertEqual(len(set(a.values())), len(data["people"]))
                self.assertTrue(all(isinstance(value, str) and value for value in a.values()))

    def test_generated_ids_stable_across_separate_python_processes(self):
        data = dataset()
        for person in data["people"]:
            person.pop("person_id")
        code = (
            "import json, sys; from contextlib import ExitStack; "
            "sys.path.insert(0, sys.argv[1]); import test_people_export as t; "
            "guard=ExitStack(); t.block_network(guard); "
            "api=t.exporter(); data=json.load(sys.stdin); "
            "print(json.dumps([p['person_id'] for p in api.normalize_dataset(data)['people']])); "
            "guard.close()"
        )
        outputs = []
        for seed in ("11", "29"):
            result = subprocess.run(
                [sys.executable, "-B", "-c", code, str(TESTS_DIR)],
                input=json.dumps(data, ensure_ascii=False),
                text=True, capture_output=True, check=True, cwd=TESTS_DIR,
                env=dict(os.environ, PYTHONHASHSEED=seed), timeout=20,
            )
            outputs.append(json.loads(result.stdout))
        self.assertEqual(outputs[0], outputs[1])

    def test_profile_based_identity_survives_descriptive_edits(self):
        data = self.one()
        data["people"][0].pop("person_id")
        first = self.api.normalize_dataset(data)["people"][0]["person_id"]
        changed = copy.deepcopy(data)
        changed["people"][0]["role"] = "Fictional research lead"
        changed["people"][0]["profile"] += "\nAdditional fictional details."
        second = self.api.normalize_dataset(changed)["people"][0]["person_id"]
        self.assertEqual(first, second)

    def test_provided_ids_preserved(self):
        data = fixture()
        result = self.api.normalize_dataset(data)
        self.assertEqual(
            [p["person_id"] for p in result["people"]],
            [p["person_id"] for p in data["people"]],
        )

    def test_duplicate_provided_ids_raise_instead_of_deduplicating(self):
        data = dataset(fixture()["people"][:2])
        data["people"][1]["person_id"] = data["people"][0]["person_id"]
        with self.assertRaises(ValueError):
            self.api.normalize_dataset(data)

    def test_duplicate_profile_urls_raise_instead_of_deduplicating(self):
        for uppercase_origin in (False, True):
            with self.subTest(uppercase_origin=uppercase_origin):
                data = dataset(fixture()["people"][:2])
                url = data["people"][0]["profile_url"]
                if uppercase_origin:
                    url = url.replace("https://example.invalid", "HTTPS://EXAMPLE.INVALID")
                data["people"][1]["profile_url"] = url
                with self.assertRaises(ValueError):
                    self.api.normalize_dataset(data)

    def test_confirmed_without_contact_kept_and_unknowns_not_invented(self):
        person = fixture()["people"][1]
        actual = self.api.normalize_dataset(dataset([person]))["people"][0]
        self.assertEqual(actual["verification"], "confirmed")
        self.assertEqual(actual["contacts"], [])
        self.assertEqual(actual["profile"], person["profile"])
        self.assertIsNone(actual["followup"]["do_not_contact"])
        for field in ("owner", "created_on", "closed_on", "next_followup_on"):
            self.assertIn(actual["followup"][field], ("", None))
        other = self.api.normalize_dataset(self.one())["people"][0]
        self.assertIs(other["followup"]["do_not_contact"], False)

    def test_confirmed_needs_name_match_reason_and_sources(self):
        for field, value in (("name", ""), ("match_reason", ""), ("sources", []), ("sources", [""])):
            with self.subTest(field=field, value=value):
                data = self.one()
                data["people"][0][field] = value
                with self.assertRaises(ValueError):
                    self.api.normalize_dataset(data)

    def test_unverified_requires_missing_array(self):
        person = fixture()["people"][4]
        actual = self.api.normalize_dataset(dataset([person]))["people"][0]
        self.assertEqual(actual["missing"], person["missing"])
        for value in (None, "The role is unverified"):
            with self.subTest(value=value):
                data = dataset([person])
                data["people"][0]["missing"] = value
                with self.assertRaises(ValueError):
                    self.api.normalize_dataset(data)
        data = dataset([person])
        data["people"][0].pop("missing")
        with self.assertRaises(ValueError):
            self.api.normalize_dataset(data)

    def test_contact_provenance_is_required_not_guessed_from_profile(self):
        for kind in ("public_professional", "verified_work", "indirect"):
            for bad_source in ("", "user_provided", "ftp://example.invalid/source", "javascript:alert(1)"):
                with self.subTest(kind=kind, source=bad_source):
                    data = self.one()
                    data["people"][0]["contacts"][0].update(kind=kind, source_url=bad_source)
                    with self.assertRaises(ValueError):
                        self.api.normalize_dataset(data)
        data = self.one()
        data["people"][0]["contacts"][0].pop("source_url")
        with self.assertRaises(ValueError):
            self.api.normalize_dataset(data)

    def test_user_provided_contact_keeps_explicit_provenance(self):
        data = self.one()
        contact = data["people"][0]["contacts"][0]
        contact.update(kind="user_provided", source_url="user_provided")
        result = self.api.normalize_dataset(data)
        self.assertEqual(result["people"][0]["contacts"][0], contact)

    def test_interaction_channels_use_the_documented_english_labels(self):
        channels = ("Email", "Phone", "Instant message", "Video meeting", "In-person meeting", "Other")
        for channel in channels:
            with self.subTest(channel=channel):
                data = fixture()
                data["interactions"][0]["channel"] = channel
                normalized = self.api.normalize_dataset(data)
                self.assertEqual(normalized["interactions"][0]["channel"], channel)
        data = fixture()
        data["interactions"][0]["channel"] = ""
        self.assertEqual(self.api.normalize_dataset(data)["interactions"][0]["channel"], "Other")
        data["interactions"][0]["channel"] = "Unsupported channel"
        with self.assertRaises(ValueError):
            self.api.normalize_dataset(data)

    def test_default_title_and_unknown_name_are_english(self):
        empty = self.api.normalize_dataset({"people": [], "interactions": []})
        self.assertTrue(empty["title"])
        self.assertEqual(non_latin_letters(empty["title"]), [])
        data = dataset([fixture()["people"][4]])
        data["people"][0]["name"] = ""
        person = self.api.normalize_dataset(data)["people"][0]
        self.assertTrue(person["name"])
        self.assertEqual(non_latin_letters(person["name"]), [])


class TimeZoneTests(ExporterTestCase):
    def test_missing_time_zone_defaults_to_utc_without_mutating_input(self):
        data = self.one()
        data.pop("time_zone")
        before = copy.deepcopy(data)
        normalized = self.api.normalize_dataset(data)
        self.assertEqual(normalized["time_zone"], "UTC")
        self.assertEqual(data, before)

    def test_explicit_iana_time_zone_is_preserved(self):
        for zone in ("UTC", "America/New_York", "Asia/Tokyo", "Pacific/Kiritimati"):
            with self.subTest(time_zone=zone):
                data = self.one()
                data["time_zone"] = zone
                before = copy.deepcopy(data)
                normalized = self.api.normalize_dataset(data)
                self.assertEqual(normalized["time_zone"], zone)
                self.assertEqual(normalized["generated_at"], data["generated_at"])
                self.assertEqual(data, before)

    def test_invalid_or_non_iana_time_zone_is_rejected(self):
        for zone in ("Not/A_Time_Zone", "UTC+08:00", "+08:00", 8, True, [], {}):
            with self.subTest(time_zone=zone):
                data = self.one()
                data["time_zone"] = zone
                with self.assertRaises(ValueError):
                    self.api.normalize_dataset(data)

    def test_generated_timestamp_uses_explicit_dataset_time_zone(self):
        for zone in ("UTC", "America/New_York", "Pacific/Kiritimati"):
            with self.subTest(time_zone=zone):
                data = self.one()
                data["time_zone"] = zone
                data.pop("generated_at")
                normalized = self.api.normalize_dataset(data)
                generated = datetime.fromisoformat(normalized["generated_at"].replace("Z", "+00:00"))
                self.assertIsNotNone(generated.tzinfo)
                self.assertEqual(generated.utcoffset(), generated.astimezone(ZoneInfo(zone)).utcoffset())

    def test_historical_date_validation_uses_dataset_time_zone(self):
        zone = "Pacific/Kiritimati"
        data = dataset([fixture()["people"][0]], [fixture()["interactions"][0]])
        data["time_zone"] = zone
        data["people"][0]["followup"].update(created_on=TODAY.isoformat(), closed_on=TODAY.isoformat())
        data["interactions"][0]["date"] = TODAY.isoformat()

        def local_day(time_zone="UTC"):
            return TODAY if time_zone == zone else TODAY - timedelta(days=1)

        with mock.patch.object(self.api, "today_local", side_effect=local_day) as clock:
            normalized = self.api.normalize_dataset(data)
        self.assertEqual(normalized["interactions"][0]["date"], TODAY.isoformat())
        self.assertTrue(clock.call_args_list)
        self.assertTrue(all(call == mock.call(zone) for call in clock.call_args_list))

        tomorrow = (TODAY + timedelta(days=1)).isoformat()
        for field in ("created_on", "closed_on", "interaction_date"):
            with self.subTest(field=field):
                invalid = copy.deepcopy(data)
                if field == "interaction_date":
                    invalid["interactions"][0]["date"] = tomorrow
                else:
                    invalid["people"][0]["followup"][field] = tomorrow
                with mock.patch.object(self.api, "today_local", side_effect=local_day):
                    with self.assertRaises(ValueError):
                        self.api.normalize_dataset(invalid)

    def test_csv_default_evaluation_day_uses_dataset_time_zone(self):
        data = self.one()
        zone = "America/New_York"
        data["time_zone"] = zone
        with mock.patch.object(self.api, "today_local", return_value=TODAY) as clock:
            result = self.api.export_csv(data, self.out)
        self.assertTrue(clock.call_args_list)
        self.assertTrue(all(call == mock.call(zone) for call in clock.call_args_list))
        self.assertEqual(result["evaluated_on"], TODAY.isoformat())
        _, _, rows = read_csv(self.out / "people.csv")
        self.assertEqual(rows[0]["Follow-up status (calculated)"], "Due today")


class ScenarioAndFollowupTests(ExporterTestCase):
    def test_every_scenario_accepts_own_stages_and_blank_unknown(self):
        for scenario, definition in template()["scenarios"].items():
            for stage in [""] + definition["stages"]:
                with self.subTest(scenario=scenario, stage=stage):
                    data = self.one()
                    data["scenario"] = scenario
                    data["people"][0]["followup"]["stage"] = stage
                    result = self.api.normalize_dataset(data)
                    self.assertEqual(result["scenario"], scenario)
                    self.assertEqual(result["people"][0]["followup"]["stage"], stage)

    def test_unknown_scenario_and_foreign_stage_rejected(self):
        for scenario, stage in (("not-a-scenario", ""), ("general", "Won"), ("sales", "Interviewing")):
            with self.subTest(scenario=scenario, stage=stage):
                data = self.one()
                data["scenario"] = scenario
                data["people"][0]["followup"]["stage"] = stage
                with self.assertRaises(ValueError):
                    self.api.normalize_dataset(data)

    def test_reminder_uses_date(self):
        for when, expected in (
            ("", "Needs scheduling"),
            ("2025-02-14", "Overdue"),
            ("2025-02-15", "Due today"),
            ("2025-02-16", "Scheduled"),
        ):
            with self.subTest(when=when):
                person = fixture()["people"][0]
                person["followup"]["next_followup_on"] = when
                self.assertEqual(self.api.followup_status(person, TODAY), expected)

    def test_do_not_contact_has_highest_priority(self):
        for verification in ("confirmed", "unverified"):
            for plan in ("continue", "pause", "none"):
                with self.subTest(verification=verification, plan=plan):
                    person = fixture()["people"][0]
                    person["verification"] = verification
                    person["followup"].update(do_not_contact=True, plan=plan)
                    self.assertEqual(self.api.followup_status(person, TODAY), "Do not contact")

    def test_unverified_then_pause_then_none_precede_dates(self):
        for verification, plan, expected in (
            ("unverified", "continue", "Unverified"),
            ("unverified", "pause", "Unverified"),
            ("unverified", "none", "Unverified"),
            ("confirmed", "pause", "Paused"),
            ("confirmed", "none", "No follow-up"),
        ):
            with self.subTest(verification=verification, plan=plan):
                person = fixture()["people"][0]
                person["verification"] = verification
                person["followup"].update(plan=plan, next_followup_on="2025-02-14")
                self.assertEqual(self.api.followup_status(person, TODAY), expected)

    def test_closed_or_terminal_stage_does_not_cancel_continuing_followup(self):
        for stage in ("Completed", "Not pursuing", "Won", "Lost", "Hired", "Not a fit", "Not proceeding"):
            with self.subTest(stage=stage):
                person = fixture()["people"][3]
                person["followup"].update(stage=stage, next_followup_on="2025-02-15")
                self.assertEqual(self.api.followup_status(person, TODAY), "Due today")
        person = fixture()["people"][3]
        person["followup"]["plan"] = "pause"
        self.assertEqual(self.api.followup_status(person, TODAY), "Paused")

    def test_null_and_false_do_not_mean_forbidden(self):
        for value in (None, False):
            with self.subTest(value=value):
                person = fixture()["people"][0]
                person["followup"]["do_not_contact"] = value
                self.assertEqual(self.api.followup_status(person, TODAY), "Due today")


class DateValidationTests(ExporterTestCase):
    def test_calendar_dates_and_exact_format_are_validated(self):
        invalid = ("2025-02-29", "2025-04-31", "2025-13-01", "2025-2-03", "2025-02-03T00:00:00Z", "not-a-date")
        for field in ("created_on", "closed_on", "next_followup_on"):
            for value in invalid:
                with self.subTest(field=field, value=value):
                    data = self.one()
                    data["people"][0]["followup"][field] = value
                    with self.assertRaises(ValueError):
                        self.api.normalize_dataset(data)

    def test_future_created_or_closed_dates_rejected(self):
        tomorrow = (date.today() + timedelta(days=2)).isoformat()
        for field in ("created_on", "closed_on"):
            with self.subTest(field=field):
                data = self.one()
                data["people"][0]["followup"][field] = tomorrow
                with self.assertRaises(ValueError):
                    self.api.normalize_dataset(data)

    def test_closed_cannot_precede_known_created(self):
        data = self.one()
        data["people"][0]["followup"].update(created_on="2025-02-05", closed_on="2025-02-04")
        with self.assertRaises(ValueError):
            self.api.normalize_dataset(data)

    def test_real_leap_day_and_future_next_followup_are_allowed(self):
        data = self.one()
        future = (date.today() + timedelta(days=30)).isoformat()
        data["people"][0]["followup"].update(
            created_on="2024-02-29", closed_on="2024-03-01", next_followup_on=future
        )
        result = self.api.normalize_dataset(data)["people"][0]["followup"]
        self.assertEqual(result["created_on"], "2024-02-29")
        self.assertEqual(result["next_followup_on"], future)

    def test_unknown_followup_dates_stay_unknown(self):
        for blank in ("", None):
            with self.subTest(blank=blank):
                data = self.one()
                for field in ("created_on", "closed_on", "next_followup_on"):
                    data["people"][0]["followup"][field] = blank
                normalized = self.api.normalize_dataset(data)["people"][0]["followup"]
                for field in ("created_on", "closed_on", "next_followup_on"):
                    self.assertIn(normalized[field], ("", None))

    def test_interaction_requires_real_nonfuture_occurrence_date(self):
        invalid = ("", None, "2025-02-29", (date.today() + timedelta(days=2)).isoformat())
        for value in invalid:
            with self.subTest(value=value):
                data = fixture()
                data["interactions"][0]["date"] = value
                with self.assertRaises(ValueError):
                    self.api.normalize_dataset(data)
        data = fixture()
        data["interactions"][0].pop("date")
        with self.assertRaises(ValueError):
            self.api.normalize_dataset(data)

    def test_interaction_evidence_source_cannot_be_missing(self):
        for remove_field in (False, True):
            with self.subTest(remove_field=remove_field):
                data = fixture()
                if remove_field:
                    data["interactions"][0].pop("source_url")
                else:
                    data["interactions"][0]["source_url"] = ""
                with self.assertRaises(ValueError):
                    self.api.normalize_dataset(data)

    def test_generated_at_requires_valid_iso_datetime_with_timezone(self):
        for value in ("2025-02-15T10:00:00", "2025-02-30T10:00:00+00:00", "not-a-datetime"):
            with self.subTest(value=value):
                data = self.one()
                data["generated_at"] = value
                with self.assertRaises(ValueError):
                    self.api.normalize_dataset(data)


class CsvSafetyTests(ExporterTestCase):
    def test_non_latin_quotes_commas_and_embedded_newline_not_lost(self):
        # Dedicated Unicode inputs; the shared public fixture itself stays English.
        for value in ("中文", '中文, "双引号"\n第二行', "日本語 / 한국어 / العربية", "https://example.invalid/source", ""):
            with self.subTest(value=value):
                self.assertEqual(self.api.csv_safe(value), value)
        self.assertEqual(self.api.csv_safe(None), "")

    def test_formula_and_leading_control_payloads_neutralized_without_data_loss(self):
        payloads = (
            "=1+1", "+1+1", "-1+1", "@SUM(1,2)",
            "\t=1+1", "\r=1+1", "\n=1+1", "\v=1+1", "\f=1+1", "\x00=1+1", "\x1f=1+1",
            " \t=1+1", "\tLiteral text",
        )
        for value in payloads:
            with self.subTest(value=repr(value)):
                actual = self.api.csv_safe(value)
                self.assertIsInstance(actual, str)
                self.assertIn(value, actual)
                # Use a text prefix, not a formula wrapper such as ="...".
                self.assertTrue(actual.startswith("'"), repr(actual))
                self.assertNotIn(actual.lstrip(" \t\r\n\v\f\x00\x1f")[:1], "=+-@")

    def test_digit_only_phone_values_remain_text(self):
        # Impossible all-zero test numbers, not real contact records.
        for phone in ("0000000000000", "0000000000", "+000000000000"):
            with self.subTest(phone=phone):
                safe = self.api.csv_safe(phone)
                self.assertTrue(safe.startswith("'"), repr(safe))
                self.assertIn(phone, safe)

    def test_actual_csv_cells_neutralize_formula_and_preserve_phone(self):
        data = self.one()
        person = data["people"][0]
        person["followup"]["notes"] = '=HYPERLINK("https://example.invalid/fictional","offline test only")'
        person["contacts"] = [{
            "kind": "user_provided", "channel": "work_phone", "value": "0000000000000",
            "source_url": "user_provided",
        }]
        self.api.export_csv(data, self.out, today=TODAY)
        _, _, rows = read_csv(self.out / "people.csv")
        self.assertTrue(rows[0]["Notes"].startswith("'="))
        contact_cell = rows[0]["Professional contact"]
        self.assertIn("0000000000000", contact_cell)
        self.assertFalse(contact_cell[0].isdigit(), "Phone text must not rely on CSV quoting")
        self.assertIn("User provided · work_phone: 0000000000000", rows[0]["Contact sources"])
        self.assertIn("Source: User provided", rows[0]["Contact sources"])


class CsvExportTests(ExporterTestCase):
    def test_counts_bom_column_order_and_partition_without_leakage(self):
        data = fixture()
        before = copy.deepcopy(data)
        result = self.api.export_csv(data, self.out, today=TODAY)
        self.assertEqual(data, before)
        self.assertIn("files", result)
        self.assertEqual(result["confirmed_count"], 4)
        self.assertEqual(result["unverified_count"], 1)
        self.assertEqual(result["interaction_count"], 2)
        self.assertEqual(non_latin_letters(result["csv_note"]), [])
        expected_header = [column["title"] for column in template()["columns"]]
        partitions = (("people.csv", "confirmed", 4), ("leads-to-verify.csv", "unverified", 1))
        exported_ids = []
        for filename, verification, expected_count in partitions:
            with self.subTest(filename=filename):
                raw, header, rows = read_csv(self.out / filename)
                self.assertTrue(raw.startswith(codecs.BOM_UTF8))
                self.assertEqual(header, expected_header)
                self.assertEqual(len(rows), expected_count)
                expected_ids = {p["person_id"] for p in data["people"] if p["verification"] == verification}
                actual_ids = {row["Person ID"] for row in rows}
                self.assertEqual(actual_ids, expected_ids)
                self.assertTrue(all(None not in row for row in rows), "Quoted multiline cells must preserve columns")
                exported_ids.extend(actual_ids)
        self.assertEqual(len(exported_ids), len(set(exported_ids)))
        self.assertEqual(set(exported_ids), {p["person_id"] for p in data["people"]})
        raw, headers, interactions = read_csv(self.out / "interactions.csv")
        self.assertTrue(raw.startswith(codecs.BOM_UTF8))
        self.assertEqual(non_latin_letters(" ".join(headers)), [])
        self.assertEqual(len(interactions), 2)

    def test_quotes_multiline_and_full_profiles_roundtrip(self):
        data = fixture()
        self.api.export_csv(data, self.out, today=TODAY)
        _, _, rows = read_csv(self.out / "people.csv")
        by_id = self.row_by_id(rows)
        for person in data["people"][:4]:
            row = by_id[person["person_id"]]
            self.assertEqual(row["Name"], person["name"])
            self.assertEqual(row["Profile"], person["profile"])
            self.assertEqual(row["Notes"], person["followup"]["notes"])
        _, _, interactions = read_csv(self.out / "interactions.csv")
        for interaction in data["interactions"]:
            matches = [row for row in interactions if interaction["summary"] in row.values()]
            self.assertEqual(len(matches), 1)
            self.assertIn(interaction["source_url"], matches[0].values())
            self.assertIn(interaction["date"], matches[0].values())

    def test_non_latin_user_input_survives_normalization_and_csv_roundtrip(self):
        data = dataset([fixture()["people"][0]], [fixture()["interactions"][0]])
        person = data["people"][0]
        person["name"] = "虚构示例人物"
        person["organization"] = "架空组织"
        person["role"] = "架空研究员"
        person["match_reason"] = "这是一个虚构的 Unicode 测试。"
        person["profile"] = '虚构资料：中文、日本語、한국어، العربية، हिन्दी.\n"保留引号", comma and newline.'
        person["followup"]["notes"] = "架空备注：保留多语言文本。"
        data["interactions"][0]["summary"] = 'Fictional interaction: 仅用于测试, "架空记录".\n日本語 / 한국어.'
        before = copy.deepcopy(data)
        normalized = self.api.normalize_dataset(data)
        for field in ("name", "organization", "role", "match_reason", "profile"):
            self.assertEqual(normalized["people"][0][field], person[field])
        self.api.export_csv(data, self.out, today=TODAY)
        self.assertEqual(data, before)
        _, _, rows = read_csv(self.out / "people.csv")
        for key, title in (("name", "Name"), ("organization", "Organization"), ("role", "Role"),
                           ("match_reason", "Match evidence"), ("profile", "Profile")):
            self.assertEqual(rows[0][title], person[key])
        self.assertEqual(rows[0]["Notes"], person["followup"]["notes"])
        _, _, interactions = read_csv(self.out / "interactions.csv")
        self.assertIn(data["interactions"][0]["summary"], interactions[0].values())

    def test_evidence_contacts_and_contact_sources_survive_export(self):
        data = fixture()
        self.api.export_csv(data, self.out, today=TODAY)
        _, _, rows = read_csv(self.out / "people.csv")
        by_id = self.row_by_id(rows)
        for person in data["people"][:4]:
            row = by_id[person["person_id"]]
            for source in person["sources"]:
                self.assertIn(source if isinstance(source, str) else source["url"], row["Sources"])
            for contact in person["contacts"]:
                self.assertIn(contact["value"], row["Professional contact"])
                self.assertIn(contact["source_url"], row["Contact sources"])
        no_contact = by_id[data["people"][1]["person_id"]]
        self.assertEqual(no_contact["Professional contact"], "")
        self.assertEqual(no_contact["Contact sources"], "")

    def test_display_verification_plans_and_flags_use_english_labels(self):
        for verification in ("confirmed", "unverified"):
            for plan, display in (("continue", "Continue"), ("pause", "Pause"), ("none", "No follow-up")):
                for flag, flag_display in ((True, "Yes"), (False, "No"), (None, "")):
                    with self.subTest(verification=verification, plan=plan, flag=flag):
                        person = fixture()["people"][0 if verification == "confirmed" else 4]
                        person["followup"].update(plan=plan, do_not_contact=flag)
                        self.api.export_csv(dataset([person]), self.out, today=TODAY)
                        filename = "people.csv" if verification == "confirmed" else "leads-to-verify.csv"
                        _, _, rows = read_csv(self.out / filename)
                        self.assertEqual(rows[0]["Verification"], verification.capitalize())
                        self.assertEqual(rows[0]["Follow-up plan"], display)
                        self.assertEqual(rows[0]["Do not contact"], flag_display)

    def test_automatic_columns_are_values_from_occurred_interactions(self):
        data = fixture()
        self.api.export_csv(data, self.out, today=TODAY)
        _, _, rows = read_csv(self.out / "people.csv")
        by_id = self.row_by_id(rows)
        for person in data["people"][:4]:
            row = by_id[person["person_id"]]
            dates = [i["date"] for i in data["interactions"] if i["person_id"] == person["person_id"]]
            self.assertEqual(row["Last contact (calculated)"], max(dates) if dates else "")
            self.assertEqual(int(row["Interaction count (calculated)"].lstrip("'")), len(dates))
            self.assertEqual(row["Follow-up status (calculated)"], self.api.followup_status(person, TODAY))
            for column in template()["columns"]:
                if column.get("automatic"):
                    self.assertFalse(row[column["title"]].startswith("="))
        self.assertEqual(by_id[data["people"][2]["person_id"]]["Follow-up status (calculated)"], "Do not contact")
        self.assertEqual(by_id[data["people"][3]["person_id"]]["Follow-up status (calculated)"], "Scheduled")
        _, _, leads = read_csv(self.out / "leads-to-verify.csv")
        self.assertEqual(leads[0]["Follow-up status (calculated)"], "Unverified")
        self.assertEqual(leads[0]["Last contact (calculated)"], "")
        self.assertEqual(int(leads[0]["Interaction count (calculated)"].lstrip("'")), 0)

    def test_unknown_fields_blank_and_null_is_not_false(self):
        data = fixture()
        self.api.export_csv(data, self.out, today=TODAY)
        _, _, rows = read_csv(self.out / "people.csv")
        by_id = self.row_by_id(rows)
        unknown = by_id[data["people"][1]["person_id"]]
        for column in ("Owner", "Next follow-up", "Created on", "Closed on", "Do not contact"):
            self.assertEqual(unknown[column], "")
        self.assertEqual(by_id[data["people"][0]["person_id"]]["Do not contact"], "No")
        self.assertEqual(by_id[data["people"][2]["person_id"]]["Do not contact"], "Yes")

    def test_no_unverified_or_interaction_files_when_absent(self):
        result = self.api.export_csv(dataset(fixture()["people"][:4]), self.out, today=TODAY)
        self.assertTrue((self.out / "people.csv").is_file())
        self.assertFalse((self.out / "leads-to-verify.csv").exists())
        self.assertFalse((self.out / "interactions.csv").exists())
        self.assertEqual(result["unverified_count"], 0)
        self.assertEqual(result["interaction_count"], 0)

    def test_unverified_only_never_enters_confirmed_file(self):
        result = self.api.export_csv(dataset([fixture()["people"][4]]), self.out, today=TODAY)
        _, _, confirmed = read_csv(self.out / "people.csv")
        _, _, unverified = read_csv(self.out / "leads-to-verify.csv")
        self.assertEqual(confirmed, [])
        self.assertEqual(len(unverified), 1)
        self.assertEqual(result["confirmed_count"], 0)
        self.assertEqual(result["unverified_count"], 1)

    def test_export_validates_before_writing_any_csv(self):
        data = self.one()
        data["people"][0]["sources"] = []
        with self.assertRaises(ValueError):
            self.api.export_csv(data, self.out, today=TODAY)
        self.assertEqual(list(self.out.glob("*.csv")), [])


class SaveSuggestionTests(ExporterTestCase):
    def test_only_once_with_two_confirmed_not_empty_or_already_requested(self):
        people = fixture()["people"]
        cases = (
            ([], False),
            ([people[0]], False),
            ([people[4]], False),
            ([people[0], people[4]], False),
            (people[:2], True),
            (people, True),
        )
        for selected, expected in cases:
            with self.subTest(count=len(selected), expected=expected):
                data = dataset(selected)
                self.assertIs(self.api.should_offer_save(data), expected)
                for requested, offered in ((True, False), (False, True), (True, True)):
                    self.assertIs(
                        self.api.should_offer_save(
                            data, explicitly_requested=requested, already_offered=offered
                        ),
                        False,
                    )
        data = dataset(people[:2])
        first_offer = self.api.should_offer_save(data, already_offered=False)
        self.assertIs(first_offer, True)
        self.assertIs(self.api.should_offer_save(data, already_offered=first_offer), False)


if __name__ == "__main__":
    unittest.main()
