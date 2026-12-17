"""Adding the app to a phone's home screen: what the phone is told, and the icon it gets.

A phone reads static/app.webmanifest, which every page names: the app's name, its icons,
where it opens, and that it opens without the browser's bars. The icon's drawing is
static/app_icon.svg; the .png files are made from it by tools/make_icon_pictures.py.

What these tests cannot show is a phone doing it. That is tried by hand.
"""
import json
import math
import re
import struct
from pathlib import Path
from urllib.parse import urljoin

import pytest

from server.config import ServerConfig

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
PAGES = sorted(path.name for path in STATIC_DIR.glob("*.html"))
MANIFEST = json.loads((STATIC_DIR / "app.webmanifest").read_text(encoding="utf-8"))


def pixels_of(picture: str) -> tuple:
    data = (STATIC_DIR / picture).read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", picture
    return struct.unpack(">II", data[16:24])


def link_of(page_name: str, rel: str) -> str:
    text = (STATIC_DIR / page_name).read_text(encoding="utf-8")
    [address] = re.findall(rf'<link rel="{rel}" href="([^"]*)">', text)
    return address


# ---- What the phone is told ------------------------------------------------------------------

def test_the_app_has_a_name_and_opens_like_an_app():
    assert MANIFEST["name"] == "Smart Screen"
    assert len(MANIFEST["short_name"]) <= 12        # longer names are cut under the icon
    assert MANIFEST["display"] == "standalone"      # without the browser's address bar


def test_it_opens_at_the_home_page_wherever_the_app_is_served():
    # The addresses in the file are relative to the file. From where the server gives it,
    # ".." is the app's own top, under whatever path the app is served.
    app_path = ServerConfig().app_path
    where_the_file_is = f"{app_path}/static/app.webmanifest"
    for member in ("start_url", "scope"):
        assert not MANIFEST[member].startswith("/") and "://" not in MANIFEST[member]
        assert urljoin(where_the_file_is, MANIFEST[member]) == f"{app_path}/"


def test_the_icons_are_there_in_the_sizes_android_asks_for():
    listed = {(icon["sizes"], icon["purpose"]) for icon in MANIFEST["icons"]}
    # "maskable": the phone may cut it to its own shape. "any": shown as it is.
    assert listed == {("192x192", "any"), ("512x512", "any"), ("192x192", "maskable"), ("512x512", "maskable")}
    for icon in MANIFEST["icons"]:
        assert not icon["src"].startswith("/") and "://" not in icon["src"]
        assert icon["type"] == "image/png"
        width, height = pixels_of(icon["src"])
        assert f"{width}x{height}" == icon["sizes"]


def test_the_server_gives_the_file_and_the_icons(client):
    answer = client.get("/static/app.webmanifest")
    assert answer.status_code == 200 and answer.mimetype == "application/manifest+json"
    assert json.loads(answer.data) == MANIFEST
    for picture in ("app_icon_192.png", "app_icon_512.png", "app_icon_180.png"):
        answer = client.get(f"/static/{picture}")
        assert answer.status_code == 200 and answer.mimetype == "image/png"


# ---- The pages ----------------------------------------------------------------------------------

@pytest.mark.parametrize("page_name", PAGES)
def test_every_page_names_the_file_and_the_iphones_icon(page_name):
    assert link_of(page_name, "manifest") == "static/app.webmanifest"
    assert link_of(page_name, "apple-touch-icon") == "static/app_icon_180.png"


def test_the_iphones_icon_is_the_size_an_iphone_asks_for():
    assert pixels_of("app_icon_180.png") == (180, 180)


# ---- The drawing ---------------------------------------------------------------------------------

DRAWING = (STATIC_DIR / "app_icon.svg").read_text(encoding="utf-8")
SIDE = 64


def test_the_icons_colour_reaches_every_edge():
    # A phone cuts the square to its own shape. Anything see-through at the edges would show
    # as a white plate behind the icon.
    assert f'viewBox="0 0 {SIDE} {SIDE}"' in DRAWING
    assert f'<rect width="{SIDE}" height="{SIDE}" fill="#4F5BD5"/>' in DRAWING


def test_everything_that_matters_survives_the_cut_to_a_circle():
    # The harshest cut is a circle whose width is four fifths of the icon's. The panels are
    # placed by: move to the middle, grow, and take the drawing's own middle (16, 15) back.
    scale = float(re.search(r'<g transform="translate\(32 32\) scale\(([\d.]+)\) translate\(-16 -15\)">', DRAWING).group(1))
    inside = DRAWING[DRAWING.index("<g "):]
    panels = re.findall(r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"', inside)
    assert len(panels) == 3
    farthest = 0.0
    for x, y, width, height in (map(float, panel) for panel in panels):
        for corner_x, corner_y in ((x, y), (x + width, y), (x, y + height), (x + width, y + height)):
            farthest = max(farthest, math.hypot(scale * (corner_x - 16), scale * (corner_y - 15)))
    assert farthest <= 0.4 * SIDE, f"A panel's corner is {farthest:.1f} from the middle; the circle reaches {0.4 * SIDE}"


def test_the_drawing_is_only_a_drawing():
    assert len(DRAWING) < 2500
    for unwanted in ("<script", "<metadata", "<image", "href=", "url("):
        assert unwanted not in DRAWING, unwanted
