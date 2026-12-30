"""The document for the device's programmers says what the server really does.

Documentation/server_api_for_the_device.md is what the device is programmed from. If it
says one thing and the server does another, the device breaks, and nobody on the server's
side notices. So everything in the document that can be checked is checked here: every
example against the real server, every field, every widget and every number against the
code they come from.
"""
import json
import re
from dataclasses import replace
from datetime import date

import pytest

from examples_of_the_device_document import examples_of_following_by_version, real_examples
from server.app import create_app
from server.config import ServerConfig
from server.device_answers import seconds_as_a_number
from server.device_api import MOST_REPORTS_AT_ONCE
from server.reminder_catalog import ReminderCatalog
from server.report_validation import LONGEST_ID, WHAT_CAN_BE_REPORTED
from server.todays_items import is_due_on

REPOSITORY = __import__("pathlib").Path(__file__).resolve().parents[3]
DOCUMENT = REPOSITORY / "Documentation" / "server_api_for_the_device.md"

AN_EXAMPLE = re.compile(r"<!-- example: ([a-z-]+) -->\n```json\n(.*?)\n```", re.DOTALL)
NUMBERS_IN_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight"}


@pytest.fixture(scope="module")
def document():
    return DOCUMENT.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def examples(document):
    """The document's examples, each by the name written above it."""
    return {name: json.loads(text) for name, text in AN_EXAMPLE.findall(document)}


@pytest.fixture
def real(config):
    return real_examples(config)


@pytest.fixture
def by_version(config, tmp_path):
    """The examples for a device that follows the widgets' values and the pictures by version.
    The story is played on a server of its own, with its own saved data: a test that asks for
    both kinds of example must not have one story played on top of the other."""
    apart = tmp_path / "by_version"
    apart.mkdir()
    return examples_of_following_by_version(replace(config, saved_layout_path=apart / "saved_layout.json"))


def in_code(document, text):
    """Whether the document has the text inside `code marks`, as a word of its own."""
    return re.search(r"`[^`\n]*(?<![\w-])" + re.escape(text) + r"(?![\w-])[^`\n]*`", document) is not None


def names_in(value):
    """Every field name in a piece of JSON, however deep."""
    if isinstance(value, dict):
        return set(value) | {name for inner in value.values() for name in names_in(inner)}
    if isinstance(value, list):
        return {name for inner in value for name in names_in(inner)}
    return set()


# ---- The examples -------------------------------------------------------------------------------

def test_every_example_is_what_the_server_really_sends_or_takes(examples, real):
    for name, real_one in real.items():
        assert name in examples, f'The document has no example called "{name}".'
        assert examples[name] == real_one, f'The example "{name}" is not what the server does.'


def test_every_example_of_following_by_version_is_what_the_server_really_sends_or_takes(examples, by_version):
    for name, real_one in by_version.items():
        assert name in examples, f'The document has no example called "{name}".'
        assert examples[name] == real_one, f'The example "{name}" is not what the server does.'


def test_every_field_of_the_answers_by_version_is_explained(document, by_version):
    for name in sorted(names_in(list(by_version.values()))):
        assert in_code(document, name), f'The document does not explain the field "{name}".'


def test_the_two_new_addresses_are_in_the_document_and_the_server_answers_them(document, client):
    for address in ("api/device/widget-values", "api/device/backgrounds"):
        assert f"GET {address}" in document
        assert client.get("/" + address).status_code == 200


def test_the_document_names_the_header_that_says_a_request_is_the_devices(document):
    from server.device_api import DEVICE_HEADER
    assert in_code(document, DEVICE_HEADER)


def test_the_document_has_no_example_that_is_not_checked(document, examples, real, by_version):
    assert set(examples) == set(real) | set(by_version) | {"due-examples"}
    assert document.count("```json") == len(examples), "A JSON example has no name above it, so nothing checks it."


def test_every_field_of_every_answer_is_explained(document, real):
    # A widget's settings are explained by the table of widgets, which has a test of its own.
    for screen in real["layout"]["screens"]:
        for widget in screen["widgets"]:
            widget["settings"] = {}
    for name in sorted(names_in(list(real.values()))):
        assert in_code(document, name), f'The document does not explain the field "{name}".'


def test_the_examples_that_say_when_a_reminder_is_due_agree_with_the_servers_rule(examples):
    cases = examples["due-examples"]
    assert len(cases) >= 10
    for case in cases:
        reminder = {"time": case["time"], "repeat": case["repeat"], "set_at": case["set_at"]}
        assert is_due_on(reminder, date.fromisoformat(case["day"])) is case["due"], case["why"]
    assert {case["repeat"]["kind"] for case in cases} == {"once", "daily", "weekly"}
    assert {case["due"] for case in cases} == {True, False}


# ---- The addresses ------------------------------------------------------------------------------

def test_every_address_the_document_names_is_one_the_server_answers(document, client):
    named = set(re.findall(r"\b(GET|POST) (api/device/[a-z-]+)", document))
    assert named == {
        ("POST", "api/device/heartbeat"), ("GET", "api/device/layout"),
        ("GET", "api/device/reminders"), ("POST", "api/device/reports"),
        ("GET", "api/device/widget-values"), ("GET", "api/device/backgrounds"),
    }
    for method, address in named:
        answer = client.open("/" + address, method=method, json={"reports": []} if address.endswith("reports") else None)
        assert answer.status_code == 200, f"{method} {address}"


def test_the_picture_the_document_fetches_is_there(document, client, real):
    address = real["layout"]["screens"][0]["background"]["address"]
    assert f"GET {address}" in document
    assert client.get("/" + address).content_type == "image/jpeg"


# ---- The widgets, the icons and the days, against the catalogs they come from ----------------------

def test_every_widget_with_its_sizes_and_settings_is_in_the_document(document, catalog):
    for widget in catalog.raw["widgets"]:
        assert in_code(document, widget["type"]), widget["type"]
        row = next(line for line in document.splitlines() if line.startswith(f"| `{widget['type']}` |"))
        for size in widget["sizes"]:
            assert f"`{size}`" in row, f"{widget['type']} {size}"
        for setting in widget["settings"]:
            assert f"`{setting['key']}`" in row, f"{widget['type']}: {setting['key']}"
            for choice in setting.get("choices", []):
                assert f'`"{choice["value"]}"`' in row, f"{widget['type']}: {setting['key']} = {choice['value']}"
            for limit in ("min", "max", "max_length"):
                if limit in setting:
                    assert str(setting[limit]) in row, f"{widget['type']}: {setting['key']} {limit}"
    widget_rows = [line for line in document.splitlines() if re.match(r"\| `[a-z_]+` \| `\dx\d`", line)]
    assert len(widget_rows) == len(catalog.raw["widgets"]), "The document has a widget the catalog does not."


def test_the_grid_and_the_number_of_screens_are_the_catalogs(document, catalog):
    grid = catalog.raw["grid"]
    assert f"{grid['columns']} columns and {grid['rows']} rows" in document
    assert f"a cell is {grid['cell_pixels']} pixels" in document
    assert f"{grid['columns'] * grid['cell_pixels']} by {grid['rows'] * grid['cell_pixels']}" in document
    assert f"One to {NUMBERS_IN_WORDS[catalog.max_screens]} screens" in document


def test_every_icon_and_every_day_is_named(document, config):
    reminder_catalog = ReminderCatalog.load(config.reminder_catalog_path)
    for icon in reminder_catalog.icon_ids:
        assert in_code(document, icon), icon
    assert f"One of {NUMBERS_IN_WORDS[len(reminder_catalog.icon_ids)]} names" in document
    for day in reminder_catalog.day_ids:
        assert in_code(document, day), day
    assert f"up to {reminder_catalog.longest_text} characters" in document


# ---- The numbers ----------------------------------------------------------------------------------

def test_the_pace_of_the_heartbeat_is_the_servers(document):
    settings = ServerConfig()
    every = seconds_as_a_number(settings.device_heartbeat_seconds)
    gone_after = seconds_as_a_number(settings.device_gone_after_seconds)
    assert f"every {every} seconds" in document
    assert f"No heartbeat has come for {gone_after} seconds".lower() in document.lower()
    assert f'"ask_again_in_seconds": {every}' in document


def test_the_document_of_reasons_gives_the_same_pace():
    """Documentation/web_app_design_decisions/talking_to_the_device.md says why the device
    talks to the server the way it does, and names the same numbers."""
    reasons = (REPOSITORY / "Documentation" / "web_app_design_decisions" / "talking_to_the_device.md").read_text(encoding="utf-8")
    settings = ServerConfig()
    every = seconds_as_a_number(settings.device_heartbeat_seconds)
    gone_after = seconds_as_a_number(settings.device_gone_after_seconds)
    assert f"a heartbeat every {every} seconds" in reasons
    assert f"within {every} seconds" in reasons and f"within {2 * every} seconds" in reasons
    assert f"offline after\n{gone_after} seconds" in reasons or f"offline after {gone_after} seconds" in reasons
    assert f"Why {every} seconds, and offline after {gone_after}" in reasons
    assert "MQTT" in reasons and "server_api_for_the_device.md" in reasons


def test_what_can_be_reported_and_its_limits_are_the_servers(document):
    table = [line for line in document.splitlines() if re.match(r'\| `"[a-z]+"` \| ', line)]
    assert [re.match(r'\| `"([a-z]+)"`', line).group(1) for line in table] == ["rang", "snoozed", "done", "missed"]
    assert set(WHAT_CAN_BE_REPORTED) == {"rang", "snoozed", "done", "missed"}
    assert f"At most {MOST_REPORTS_AT_ONCE} reports" in document
    assert f"up to {LONGEST_ID} characters" in document


def test_the_words_of_the_web_app_are_the_ones_the_pages_show(document, config):
    words_of_the_pages = (config.static_dir / "js" / "common" / "item_status.js").read_text(encoding="utf-8")
    for words in ("Ringing", "Snoozed until", "Done", "Missed", "Unknown"):
        assert f'"{words}' in document and words in words_of_the_pages, words


# ---- What must not be in a public document -----------------------------------------------------------

def test_the_document_names_no_real_server(document):
    assert re.search(r"\d+\.\d+\.\d+\.\d+", document) is None, "An address in numbers."
    # Wherever an address begins, what follows is a place to fill in, never a real name.
    for what_follows in re.findall(r"https?://(.{12})", document):
        assert what_follows.startswith(("<the server>", "<the laptop")), what_follows
