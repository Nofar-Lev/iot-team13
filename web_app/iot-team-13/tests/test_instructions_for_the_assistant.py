"""The instructions for an AI assistant that writes the device's program say what the server
really does.

docs/device-team-guide/instructions_for_the_assistant.md is handed to an assistant by the
people who build the device. An assistant believes what it reads, so a wrong example in that
file becomes a wrong program. Everything in it that can be checked is checked here: every
JSON example against the real server, the code that decides which reminders are due (it is
compiled and run), the widgets and the numbers against the code they come from, and the
names of the steps against the printed guide.

The file is for the team, so it is kept outside the folders that go into the team's public
repository. Where it is not there, these tests are skipped.
"""
import json
import re
import shutil
import subprocess
from datetime import date

import pytest

from examples_of_the_device_document import real_examples
from server.config import ServerConfig
from server.device_answers import seconds_as_a_number
from server.reminder_catalog import ReminderCatalog
from server.todays_items import is_due_on
from test_document_for_the_device import AN_EXAMPLE, REPOSITORY, in_code, names_in

GUIDE_FOLDER = REPOSITORY / "docs" / "device-team-guide"
INSTRUCTIONS = GUIDE_FOLDER / "instructions_for_the_assistant.md"
PRINTED_GUIDE = GUIDE_FOLDER / "device_team_guide.tex"

pytestmark = pytest.mark.skipif(
    not INSTRUCTIONS.is_file(), reason="The instructions for the assistant are not in this copy of the repository",
)


@pytest.fixture(scope="module")
def instructions():
    return INSTRUCTIONS.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def examples(instructions):
    return {name: json.loads(text) for name, text in AN_EXAMPLE.findall(instructions)}


@pytest.fixture
def real(config):
    return real_examples(config)


# ---- The examples -------------------------------------------------------------------------------

def test_every_example_is_what_the_server_really_sends_or_takes(examples, real):
    for name, real_one in real.items():
        assert name in examples, f'The instructions have no example called "{name}".'
        assert examples[name] == real_one, f'The example "{name}" is not what the server does.'


def test_no_json_example_goes_unchecked(instructions, examples, real):
    assert set(examples) == set(real) | {"due-examples"}
    assert instructions.count("```json") == len(examples), "A JSON example has no name above it, so nothing checks it."


def test_every_field_of_every_answer_is_explained(instructions, real):
    for screen in real["layout"]["screens"]:
        for widget in screen["widgets"]:
            widget["settings"] = {}   # the table of widgets explains these, and has its own test
    for name in sorted(names_in(list(real.values()))):
        assert in_code(instructions, name), f'The instructions do not explain the field "{name}".'


# ---- Which reminders are due --------------------------------------------------------------------

def test_the_cases_agree_with_the_servers_rule(examples):
    cases = examples["due-examples"]
    assert len(cases) == 13 and "thirteen cases" in INSTRUCTIONS.read_text(encoding="utf-8")
    for case in cases:
        reminder = {"time": case["time"], "repeat": case["repeat"], "set_at": case["set_at"]}
        assert is_due_on(reminder, date.fromisoformat(case["day"])) is case["due"], case["why"]


def as_c(text):
    return json.dumps(text)   # a JSON text is also a C text, quotes and all


@pytest.mark.skipif(shutil.which("g++") is None, reason="There is no C++ compiler here")
def test_the_code_that_decides_what_is_due_compiles_and_gives_the_right_answers(instructions, examples, tmp_path):
    [code] = re.findall(r"<!-- code: due-rule -->\n```cpp\n(.*?)\n```", instructions, re.DOTALL)
    cases = examples["due-examples"]
    lines = [code, "", "int main() {"]
    for number, case in enumerate(cases):
        repeat = case["repeat"]
        days = repeat.get("days", [])
        lines.append(f"  const char *const days{number}[] = {{{', '.join(as_c(day) for day in days) or as_c('')}}};")
        lines.append(
            f"  printf(\"%d\\n\", isDueOn({as_c(repeat['kind'])}, {as_c(repeat.get('date', ''))}, days{number}, {len(days)}, "
            f"{as_c(case['time'])}, {as_c(case['set_at'])}, {as_c(case['day'])}) ? 1 : 0);"
        )
    # And the weekday of each day of one week, which the weekly rule stands on.
    lines += [f"  printf(\"%s\\n\", weekdayOf(\"2026-12-{day:02d}\"));" for day in range(6, 13)]
    lines += ["  printf(\"%s\\n\", weekdayOf(\"2028-02-29\"));", "  return 0;", "}"]
    source = tmp_path / "due_rule.cpp"
    source.write_text("\n".join(lines), encoding="utf-8")

    program = tmp_path / "due_rule"
    built = subprocess.run(["g++", "-std=c++17", "-Wall", "-Werror", str(source), "-o", str(program)], capture_output=True, text=True)
    assert built.returncode == 0, built.stderr
    printed = subprocess.run([str(program)], capture_output=True, text=True, timeout=10).stdout.split()

    assert printed[:13] == ["1" if case["due"] else "0" for case in cases]
    assert printed[13:20] == ["sun", "mon", "tue", "wed", "thu", "fri", "sat"]
    assert printed[20] == "tue"   # 29 February 2028, a leap day


# ---- The addresses, and what the server says to a mistake ------------------------------------------

def test_the_five_things_are_at_the_servers_addresses(instructions, client):
    named = set(re.findall(r"`(GET|POST) (api/device/[a-z-]+)`", instructions))
    assert named == {
        ("POST", "api/device/heartbeat"), ("GET", "api/device/reminders"),
        ("GET", "api/device/layout"), ("POST", "api/device/reports"),
    }
    for method, address in named:
        body = {"reports": []} if address.endswith("reports") else None
        assert client.open("/" + address, method=method, json=body).status_code == 200, address


def test_the_statuses_the_instructions_promise_are_the_ones_the_server_gives(instructions, config):
    from werkzeug.test import Client
    from server.app import create_app
    app_path = config.app_path
    plain = Client(create_app(config))   # addresses as they are, with nothing put in front
    assert plain.post(f"{app_path}//api/device/heartbeat").status_code == 308           # two slashes in a row
    assert plain.post(f"{app_path}/api/device/heartbeat/").status_code == 404           # a slash at the end
    assert plain.post("/api/device/heartbeat").status_code == 404                       # the app's part is missing
    assert plain.get(f"{app_path}/api/device/heartbeat").status_code == 405             # GET in place of POST
    assert plain.post(f"{app_path}/api/device/reminders").status_code == 405            # POST in place of GET
    assert plain.post(f"{app_path}/api/device/heartbeat", json={"has": {}}).status_code == 200   # a device with nothing
    for status in ("`301` or `308`", "`404`", "`405`", "`400`"):
        assert f"| {status} |" in instructions, status


def test_the_sentences_of_a_refusal_are_the_servers(instructions, client):
    def refusal(address, body):
        answer = client.post(address, data=body, content_type="application/json")
        assert answer.status_code == 400
        return answer.get_json()["errors"][0]

    assert '"layout_revision"' in refusal("/api/device/heartbeat", '{"has": {"layout_revision": "1"}}')
    assert '"reminders_up_to"' in refusal("/api/device/heartbeat", '{"has": {"reminders_up_to": "2026-12-03T13:40:02Z"}}')
    assert '"has"' in refusal("/api/device/heartbeat", '{"has": 5}')
    for address, body, beginning in (
        ("/api/device/heartbeat", "not json", "A heartbeat is empty, or JSON like"),
        ("/api/device/reports", '[{"id": "a1"}]', "Send the reports as a list"),
    ):
        assert refusal(address, body).startswith(beginning)
        assert beginning in instructions


# ---- The widgets, the icons and the numbers ---------------------------------------------------------

def test_every_widget_is_in_the_table_with_its_sizes_and_settings(instructions, catalog):
    for widget in catalog.raw["widgets"]:
        row = next(line for line in instructions.splitlines() if line.startswith(f"| `{widget['type']}` | `"))
        sizes = row.split("|")[2]
        assert re.findall(r"`(\dx\d)`", sizes) == widget["sizes"], widget["type"]
        for setting in widget["settings"]:
            assert f"`{setting['key']}`" in row, f"{widget['type']}: {setting['key']}"
            for choice in setting.get("choices", []):
                assert f'`"{choice["value"]}"`' in row, f"{widget['type']}: {setting['key']} = {choice['value']}"
    rows = [line for line in instructions.splitlines() if re.match(r"\| `[a-z_]+` \| `\dx\d`", line)]
    assert len(rows) == len(catalog.raw["widgets"])


def test_every_icon_and_every_day_is_named(instructions, config):
    reminder_catalog = ReminderCatalog.load(config.reminder_catalog_path)
    for name in (*reminder_catalog.icon_ids, *reminder_catalog.day_ids):
        assert in_code(instructions, name), name
    assert f"Up to {reminder_catalog.longest_text} characters" in instructions


def test_the_numbers_are_the_servers(instructions, catalog):
    settings = ServerConfig()
    every = seconds_as_a_number(settings.device_heartbeat_seconds)
    gone_after = seconds_as_a_number(settings.device_gone_after_seconds)
    assert f"every {every} seconds" in instructions
    assert f"no heartbeat has come for {gone_after} seconds" in instructions.replace("\n", " ")
    assert f"when {gone_after} seconds pass with no heartbeat" in instructions.replace("\n", " ")
    grid = catalog.raw["grid"]
    assert f"Always {grid['columns']} columns, {grid['rows']} rows, and cells of {grid['cell_pixels']} pixels" in instructions
    assert f"1 to {catalog.max_screens} screens" in instructions
    assert "At most 100 reports" in instructions or "at most 100 reports" in instructions


# ---- The steps, the address, and who is named ---------------------------------------------------------

def test_the_steps_have_the_same_names_as_in_the_printed_guide(instructions):
    steps = re.findall(r"^### Step (\d)\. (.+)$", instructions, re.MULTILINE)
    assert [number for number, _ in steps] == ["0", "1", "2", "3", "4", "5", "6"]
    if PRINTED_GUIDE.is_file():
        in_the_guide = re.findall(r"\\begin\{buildstep\}\{\\tick Step (\d)\. ([^}]*)\}", PRINTED_GUIDE.read_text(encoding="utf-8"))
        assert steps == in_the_guide


def test_the_address_ends_with_the_path_the_app_is_served_at(instructions):
    [address] = set(re.findall(r'#define SERVER_ADDRESS "(https://[^"]+)"', instructions))
    assert address.endswith(ServerConfig().app_path + "/")
    # Every address written in full begins with that one: there is one server.
    for written in re.findall(r"https://[^\s`\")]+", instructions):
        assert written.startswith(address), written


def test_the_instructions_name_no_person(instructions):
    # The server's name holds a person's name. Outside the address, that name is nowhere.
    [address] = set(re.findall(r'#define SERVER_ADDRESS "https://([^/"]+)', instructions))
    a_name_in_it = re.split(r"[-.]", address)[0]
    assert a_name_in_it.lower() not in instructions.replace(address, "").lower()
