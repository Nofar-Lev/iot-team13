"""Every picture of the sky that the server can name is one that the pages can draw."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from server.weather_source import SKIES
from server.widget_values import LOADING, PICTURES_BY_DAY_AND_NIGHT, UNKNOWN

WEB_APP_DIR = Path(__file__).resolve().parent.parent


def every_picture_the_server_can_name():
    names = {LOADING, UNKNOWN}
    for kind, _ in SKIES.values():
        names.update(PICTURES_BY_DAY_AND_NIGHT.get(kind, (kind, kind)))
    return sorted(names)


def test_there_are_eleven_of_them():
    assert every_picture_the_server_can_name() == [
        "clear_night", "cloudy", "foggy", "loading", "partly_cloudy", "partly_cloudy_night",
        "rainy", "snowy", "stormy", "sunny", "unknown"]


def test_the_pages_have_a_drawing_for_each():
    """Without one, a page would draw a plain cloud in its place: the wrong picture, and no error."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is not installed")
    script = (
        'import { hasIcon } from "./static/js/common/icons.js";'
        "const names = JSON.parse(process.argv[1]);"
        "console.log(JSON.stringify(names.filter((name) => !hasIcon(`weather_${name}`))));"
    )
    result = subprocess.run([node, "--input-type=module", "-e", script, json.dumps(every_picture_the_server_can_name())],
                            cwd=WEB_APP_DIR, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == [], "The pages have no drawing for these"


def test_the_example_weather_of_the_small_pictures_names_a_picture_that_exists():
    example = json.loads((WEB_APP_DIR / "data" / "demo_data.json").read_text(encoding="utf-8"))["weather"]
    assert example["condition"] in every_picture_the_server_can_name()
