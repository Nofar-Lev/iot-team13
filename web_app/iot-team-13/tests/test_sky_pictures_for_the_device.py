"""The device's pictures of the sky (ESP32/smart_screen/sky_pictures_pixels.h), which
tools/make_sky_pictures_for_the_device.py makes from the web app's drawings.

The device draws what the server names. So the file has to hold a picture for every name the
server can send, and it has to be made from the drawings as they are today: a drawing that
changed on the web and not on the device is two different skies.
"""
import re
import sys
from pathlib import Path

import pytest

WEB_APP_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WEB_APP_DIR / "tools"))

import make_sky_pictures_for_the_device as the_tool  # noqa: E402
from browser_fixtures import browser  # noqa: E402,F401

if not the_tool.THE_DEVICES_FILE.exists():
    pytest.skip("The device's program is not here (only the web app is)", allow_module_level=True)

THE_FILE = the_tool.THE_DEVICES_FILE.read_text(encoding="utf-8")
ACROSS = the_tool.PIXELS_ACROSS


def pictures_in_the_file() -> dict[str, list[int]]:
    """Each picture's bytes, by the name the device's program finds it under."""
    bytes_of = {array: [int(number) for number in numbers.replace("\n", "").strip(",").split(",")]
                for array, numbers in re.findall(r"static const uint8_t (\w+)\[\] = \{\n(.*?)\n\};", THE_FILE, re.S)}
    return {name: bytes_of[array] for name, array in re.findall(r'\{"(\w+)", (\w+)\},', THE_FILE)}


def test_the_server_can_name_eleven_pictures():
    assert the_tool.every_picture_the_server_can_name() == [
        "sunny", "clear_night", "partly_cloudy", "partly_cloudy_night", "cloudy", "foggy", "rainy", "snowy",
        "stormy", "loading", "unknown"]


def test_the_device_has_a_picture_for_every_name_the_server_can_send():
    assert list(pictures_in_the_file()) == the_tool.every_picture_the_server_can_name()
    assert f"#define SKY_PICTURE_COUNT {len(pictures_in_the_file())}\n" in THE_FILE


def test_the_picture_for_a_name_nobody_knows_is_there():
    """The device shows the cloud for a name it has no picture of (sky_pictures.cpp)."""
    program = (the_tool.THE_DEVICES_FILE.parent / "sky_pictures.cpp").read_text(encoding="utf-8")
    its_name = re.search(r'WHEN_THERE_IS_NONE = "(\w+)"', program).group(1)
    assert its_name == "cloudy" and its_name in pictures_in_the_file()


@pytest.mark.parametrize("name", the_tool.every_picture_the_server_can_name())
def test_every_picture_is_whole_and_has_something_in_it(name):
    pixels = pictures_in_the_file()[name]
    assert len(pixels) == ACROSS * ACROSS * 4
    assert all(0 <= byte <= 255 for byte in pixels)
    how_solid = pixels[3::4]
    assert how_solid.count(255) > 100, "a drawing has solid pixels"
    assert how_solid.count(0) > ACROSS * ACROSS // 4, "and the background shows through around it"
    corners = [0, ACROSS - 1, ACROSS * (ACROSS - 1), ACROSS * ACROSS - 1]
    assert all(how_solid[corner] == 0 for corner in corners), "no square around the drawing"


def test_the_sun_is_yellow_and_the_cloud_is_white():
    """The bytes are in the order the device's graphics library reads them: blue, green, red."""
    def solid_colours(name):
        pixels = pictures_in_the_file()[name]
        return {tuple(pixels[at:at + 3]) for at in range(0, len(pixels), 4) if pixels[at + 3] == 255}

    assert solid_colours("cloudy") == {(255, 255, 255)}
    blue, green, red = max(solid_colours("sunny"), key=lambda colour: colour[2])
    assert red > 200 and green > 150 and blue < 150, "yellow has much red and little blue"


def test_the_file_was_made_from_the_drawings_as_they_are_now(browser):  # noqa: F811
    drawings = the_tool.drawings_of_the_sky(browser, the_tool.every_picture_the_server_can_name())
    mark_in_the_file = re.search(r"The drawings they were made from: (\w+)", THE_FILE).group(1)
    assert mark_in_the_file == the_tool.mark_of(drawings), (
        "A drawing of the sky changed in the web app (static/js/common/icons.js), and the device's "
        "pictures were not made again. Run: python3 tools/make_sky_pictures_for_the_device.py")


def test_the_mark_changes_with_a_drawing_and_with_a_name():
    drawings = {"sunny": "<svg>a sun</svg>", "cloudy": "<svg>a cloud</svg>"}
    assert the_tool.mark_of(drawings) == the_tool.mark_of(dict(drawings))
    assert the_tool.mark_of({**drawings, "sunny": "<svg>another sun</svg>"}) != the_tool.mark_of(drawings)
    assert the_tool.mark_of({"sunny": drawings["sunny"], "foggy": drawings["cloudy"]}) != the_tool.mark_of(drawings)


def test_making_the_file_again_gives_the_same_file(browser):  # noqa: F811
    """So that the file in the repository is the one the script makes, and not one changed by hand."""
    names = the_tool.every_picture_the_server_can_name()
    drawings = the_tool.drawings_of_the_sky(browser, names)
    page = browser.new_page()
    pictures = {name: the_tool.as_the_device_keeps_it(the_tool.pixels_of(page, drawings[name])) for name in names}
    page.close()
    assert the_tool.the_file(pictures, the_tool.mark_of(drawings)) == THE_FILE
