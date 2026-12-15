"""The printed guide for the device's team names only what the server really has.

docs/device-team-guide/device_team_guide.tex is the overview that the people who build the
device read. It is for the team, so it is kept outside the folders that go into the team's
public repository. Where it is not there, these tests are skipped. It has no examples to compare, only names: of addresses,
of fields, of widgets, of what can be reported. Every one of them is written with \\code{...}
in the guide's source, and each is checked here against the server, so the guide cannot tell
a person to ask for something that does not exist.
"""
import re

import pytest

from examples_of_the_device_document import real_examples
from server.config import ServerConfig
from server.device_answers import seconds_as_a_number
from server.reminder_catalog import ReminderCatalog
from server.report_validation import WHAT_CAN_BE_REPORTED
from test_document_for_the_device import REPOSITORY, names_in

GUIDE_FOLDER = REPOSITORY / "docs" / "device-team-guide"
SOURCE = GUIDE_FOLDER / "device_team_guide.tex"

pytestmark = pytest.mark.skipif(
    not SOURCE.is_file(), reason="The guide for the device's team is not in this copy of the repository",
)

# What an example value may look like: a time of day, a date, a moment on the device's clock.
EXAMPLE_VALUES = (r"\d\d:\d\d", r"\d{4}-\d\d-\d\d", r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d")


@pytest.fixture(scope="module")
def guide():
    return SOURCE.read_text(encoding="utf-8")


@pytest.fixture
def what_the_server_has(config, catalog):
    """Every name the guide may use: the fields of the real requests and answers, and the
    words that can stand in them."""
    reminder_catalog = ReminderCatalog.load(config.reminder_catalog_path)
    names = names_in(list(real_examples(config).values()))
    names |= {"once", "daily", "weekly"} | set(reminder_catalog.day_ids) | set(reminder_catalog.icon_ids)
    names |= set(WHAT_CAN_BE_REPORTED)
    for widget in catalog.raw["widgets"]:
        names |= {widget["type"], *widget["sizes"]}
    return names


def test_every_name_in_the_guide_is_one_the_server_has(guide, what_the_server_has, client):
    named = set(re.findall(r"\\code\{([^}]*)\}", guide)) - {"..."}   # "\\code{...}" is how the guide's own notes write it
    assert len(named) > 60
    for name in sorted(named):
        if name.startswith("api/device/"):
            if name != "api/device/...":
                assert client.get("/" + name).status_code in (200, 405), name   # 405: it is sent with POST
        elif not any(re.fullmatch(shape, name) for shape in EXAMPLE_VALUES):
            assert name in what_the_server_has, f'The guide names "{name}", which the server does not have.'


def test_the_four_conversations_are_at_the_servers_addresses(guide, client):
    conversations = re.findall(r"\\begin\{conversation\}\{[^}]*\}\{(GET|POST) ([^}]*)\}", guide)
    assert conversations == [
        ("POST", "api/device/heartbeat"), ("GET", "api/device/reminders"),
        ("GET", "api/device/layout"), ("POST", "api/device/reports"),
    ]
    for method, address in conversations:
        body = {"reports": []} if address.endswith("reports") else None
        assert client.open("/" + address, method=method, json=body).status_code == 200, address


def test_every_field_the_device_must_use_is_in_the_guide(guide):
    for name in (
        "layout_revision", "reminders_up_to", "device_date", "device_time", "device_weekday", "revision",
        "complete_up_to", "ask_again_in_seconds", "id", "text", "time", "repeat", "icon", "set_at",
        "cleared_today", "screens", "background", "address", "widgets", "type", "size", "col", "row", "settings",
        "reminder_id", "date", "what", "at", "until", "received", "refused",
    ):
        assert f"\\code{{{name}}}" in guide, name


def test_every_widget_is_in_the_table_with_its_sizes(guide, catalog):
    for widget in catalog.raw["widgets"]:
        row = next(line for line in guide.splitlines()
                   if line.startswith(f"\\code{{{widget['type']}}} & \\code{{") and line.count("&") == 2)
        assert re.findall(r"\\code\{(\dx\d)\}", row.split("&")[1]) == widget["sizes"], widget["type"]
    assert f"\\textbf{{The seven widgets:}}" in guide and len(catalog.raw["widgets"]) == 7


def test_every_icon_and_every_day_is_listed(guide, config):
    reminder_catalog = ReminderCatalog.load(config.reminder_catalog_path)
    for name in (*reminder_catalog.icon_ids, *reminder_catalog.day_ids):
        assert f"\\code{{{name}}}" in guide, name
    assert f"up to {reminder_catalog.longest_text} characters" in guide


def test_the_numbers_are_the_servers(guide, catalog):
    settings = ServerConfig()
    every = seconds_as_a_number(settings.device_heartbeat_seconds)
    gone_after = seconds_as_a_number(settings.device_gone_after_seconds)
    assert f"Every {every} seconds" in guide and f"every {every} seconds" in guide
    assert f"Now it is {every}" in guide
    assert f"no\nheartbeat has come for {gone_after} seconds" in guide
    grid = catalog.raw["grid"]
    assert f"a grid of {grid['columns']} columns and {grid['rows']} rows" in guide
    assert f"A cell is {grid['cell_pixels']} pixels" in guide
    assert f"{grid['columns'] * grid['cell_pixels']} by {grid['rows'] * grid['cell_pixels']}" in guide


def test_what_the_guide_says_the_web_app_shows_is_what_it_shows(guide, config):
    pages = "".join(
        (config.static_dir / "js" / path).read_text(encoding="utf-8")
        for path in ("common/item_status.js", "home/device_card.js", "home/reminders/device_line.js")
    )
    for words in ("Ringing", "Snoozed until", "Done", "Missed", "Unknown", "Device online", "Device offline"):
        assert f"\\screen{{{words}" in guide and words in pages, words
    assert "\\screen{Sending 1 change to the device}" in guide
    assert "Sending ${changes(" in pages and "to the device" in pages


def test_each_report_word_has_its_line_in_the_table(guide):
    rows = re.findall(r"^\\code\{(rang|snoozed|done|missed)\} & .* & \\screen\{", guide, re.MULTILINE)
    assert rows == ["rang", "snoozed", "done", "missed"]


def test_the_guide_points_at_the_exact_reference_and_it_is_there(guide):
    assert guide.count("server\\_api\\_for\\_the\\_device.md") >= 2
    assert (REPOSITORY / "Documentation" / "server_api_for_the_device.md").is_file()


def test_every_step_says_what_gets_built_how_to_check_it_and_what_it_proves(guide):
    steps = re.findall(r"\\begin\{buildstep\}\{\\tick Step (\d)\. ([^}]*)\}(.*?)\\end\{buildstep\}", guide, re.DOTALL)
    assert [(number, name) for number, name, _ in steps] == [
        ("0", "The server from a laptop"), ("1", "The first heartbeat"), ("2", "The heartbeat loop"),
        ("3", "The clock"), ("4", "The reminders"), ("5", "Reports"), ("6", "The layout and its pictures"),
    ]
    for number, name, body in steps:
        for part in ("\\builds{", "\\howtocheck{", "\\proves{"):
            assert body.count(part) == 1, f"Step {number} ({name}): {part}"


def test_the_guide_does_not_put_words_in_anyones_mouth(guide):
    # It is an overview for people who know their work: no ready sentences to recite.
    for words in ("Ask your assistant", "tell your assistant", "Tell your assistant", "Your assistant"):
        assert words not in guide, words


def test_the_address_in_the_guide_ends_with_the_path_the_app_is_served_at(guide):
    # The guide is kept outside the public folders, and it names the real server. This test
    # is in a public folder, so it does not: it checks only the path after the name.
    [address] = re.findall(r"\\newcommand\{\\serveraddress\}\{(https://[^}]+)\}", guide)
    assert address.endswith(ServerConfig().app_path + "/")
    # The server is named, never given as numbers. "0.0.0.0" is no machine's address: it is
    # what a network that blocks a name answers, and the guide says so.
    numbers = set(re.findall(r"\d+\.\d+\.\d+\.\d+", guide))
    assert numbers <= {"0.0.0.0"}, f"An address in numbers: {numbers}"
    assert guide.count("https://") == 1, "Write the address through \\serveraddress, in one place."


def test_the_printed_file_is_there(guide):
    printed = GUIDE_FOLDER / "device_team_guide.pdf"
    assert printed.read_bytes()[:5] == b"%PDF-"
