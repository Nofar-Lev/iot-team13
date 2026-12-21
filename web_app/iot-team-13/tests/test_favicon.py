"""The app's small picture in a browser's tab: every page names it, and the server gives it.

There are two files. favicon.svg is the drawing. favicon.png is the same picture for browsers
that cannot show a drawing in a tab, made from it by tools/make_icon_pictures.py.
"""
import re
import struct
from pathlib import Path

import pytest

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
PAGES = ["home.html", "editor.html", "editor_phone.html", "device.html"]


def icon_links(page_name: str) -> list:
    """The <link rel="icon" ...> tags of a page, each as a dict of its attributes, in order."""
    text = (STATIC_DIR / page_name).read_text(encoding="utf-8")
    tags = re.findall(r"<link\b[^>]*\brel=\"icon\"[^>]*>", text)
    return [dict(re.findall(r'([a-z]+)="([^"]*)"', tag)) for tag in tags]


def test_these_are_all_the_pages():
    assert sorted(PAGES) == sorted(path.name for path in STATIC_DIR.glob("*.html"))


@pytest.mark.parametrize("page_name", PAGES)
def test_every_page_names_the_picture_in_both_forms(page_name):
    links = icon_links(page_name)
    assert [link["href"] for link in links] == ["static/favicon.png", "static/favicon.svg"]
    png, svg = links
    assert png["type"] == "image/png" and svg["type"] == "image/svg+xml"
    # A size on the .png, and none on the .svg, is what makes a browser that can show the
    # drawing choose it. Without the size, Chrome takes the .png.
    assert png["sizes"] == "32x32" and "sizes" not in svg


@pytest.mark.parametrize("page_name", PAGES)
def test_the_addresses_are_relative_so_they_work_under_the_apps_path(page_name):
    for link in icon_links(page_name):
        assert not link["href"].startswith("/") and "://" not in link["href"]


def test_the_server_gives_both_files_with_the_right_type(client):
    drawing = client.get("/static/favicon.svg")
    assert drawing.status_code == 200 and drawing.mimetype == "image/svg+xml"
    picture = client.get("/static/favicon.png")
    assert picture.status_code == 200 and picture.mimetype == "image/png"
    assert picture.data[:8] == b"\x89PNG\r\n\x1a\n"


def test_the_drawing_is_only_a_drawing():
    text = (STATIC_DIR / "favicon.svg").read_text(encoding="utf-8")
    assert 'viewBox="0 0 32 32"' in text                      # square, as a tab wants it
    assert len(text) < 2000                                   # no stamp or other load carried along
    for unwanted in ("<script", "<metadata", "<image", "href=", "url("):
        assert unwanted not in text, unwanted                 # nothing that runs, and nothing fetched from elsewhere


def test_the_screen_is_in_the_middle_of_its_square():
    text = (STATIC_DIR / "favicon.svg").read_text(encoding="utf-8")
    top, height = map(float, re.search(r'<rect y="([\d.]+)" width="32" height="([\d.]+)"', text).groups())
    assert top == 32 - (top + height)                         # as much room above the screen as below it


def test_the_png_is_32_pixels_square():
    data = (STATIC_DIR / "favicon.png").read_bytes()
    width, height = struct.unpack(">II", data[16:24])
    assert (width, height) == (32, 32)


def test_the_home_pages_title_shows_the_same_drawing():
    # One picture for the app everywhere: the tab, and next to the title of the home page.
    styles = (STATIC_DIR / "css" / "home.css").read_text(encoding="utf-8")
    rule = styles[styles.index(".home-header__logo {"):]
    rule = rule[:rule.index("}")]
    assert 'url("../favicon.svg")' in rule          # relative to the style sheet, which is in static/css/

