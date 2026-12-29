"""Makes the device's pictures of the sky from the web app's own drawings.

    static/js/common/icons.js      the eleven drawings (weather_sunny, weather_cloudy, ...)
        -> ESP32/smart_screen/sky_pictures_pixels.h: each as 48 x 48 pixels, inside the
           device's program

The device has no way to draw such shapes, so it gets each picture as its pixels: four bytes
for a pixel, and the fourth says how see-through the pixel is, because a picture sits on a
widget's card with the background showing through around it. That is the form its graphics
library (LVGL) calls ARGB8888.

The pictures are made here from the drawings, by a real browser, so that the device's sky and
the web app's never differ. Run it from the app's folder after a drawing of the sky changes,
or when the server gets a new one (it needs Playwright and its Chromium):

    python3 tools/make_sky_pictures_for_the_device.py

The device's program then has to be put on the device again. The tests notice when the file
is older than the drawings (tests/test_sky_pictures_for_the_device.py).
"""
from __future__ import annotations

import functools
import hashlib
import http.server
import sys
import threading
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP_DIR))

from server.weather_source import SKIES  # noqa: E402
from server.widget_values import LOADING, PICTURES_BY_DAY_AND_NIGHT, UNKNOWN  # noqa: E402

STATIC_DIR = APP_DIR / "static"
THE_DEVICES_FILE = APP_DIR.parent.parent / "ESP32" / "smart_screen" / "sky_pictures_pixels.h"
PIXELS_ACROSS = 48          # the drawings are made on a square of 48, and the large widget shows them so


def every_picture_the_server_can_name() -> list[str]:
    """Every "condition" that a heartbeat's answer can carry, in an order that never changes."""
    names = []
    for kind, _words in SKIES.values():
        for name in PICTURES_BY_DAY_AND_NIGHT.get(kind, (kind,)):
            if name not in names:
                names.append(name)
    return names + [LOADING, UNKNOWN]


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_words) -> None:      # it would print a line for every file it gives
        pass


class _TheStaticFolder:
    """The app's static files, served on this computer only, while the drawings are read:
    a browser imports a program file only from a server."""

    def __enter__(self) -> str:
        handler = functools.partial(_QuietHandler, directory=str(STATIC_DIR))
        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{self._server.server_port}"

    def __exit__(self, *_what_went_wrong) -> None:
        self._server.shutdown()
        self._server.server_close()


def drawings_of_the_sky(browser, names: list[str]) -> dict[str, str]:
    """Each picture's drawing, as the pages get it from icons.js: the text of an <svg>."""
    with _TheStaticFolder() as address:
        page = browser.new_page()
        page.goto(f"{address}/js/common/icons.js")
        drawings = page.evaluate(
            """async names => {
                const { icon } = await import('/js/common/icons.js');
                return Object.fromEntries(names.map(name => [name, icon('weather_' + name).innerHTML]));
            }""", names)
        page.close()
    return drawings


def mark_of(drawings: dict[str, str]) -> str:
    """A short mark that changes when any drawing changes, or a name. It is written into the
    device's file, so that a test can tell whether the file was made from today's drawings."""
    everything = "\n".join(f"{name}:{drawing}" for name, drawing in drawings.items())
    return hashlib.sha256(f"{PIXELS_ACROSS}\n{everything}".encode("utf-8")).hexdigest()[:16]


def pixels_of(page, drawing: str) -> list[int]:
    """The drawing as the browser paints it on a see-through square: for each pixel its red,
    green, blue and how solid it is (0: see-through, 255: solid)."""
    sized = drawing.replace("<svg ", f'<svg width="{PIXELS_ACROSS}" height="{PIXELS_ACROSS}" ', 1)
    return page.evaluate(
        """async ([drawing, across]) => {
            const picture = new Image();
            picture.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(drawing);
            await picture.decode();
            const canvas = document.createElement('canvas');
            canvas.width = canvas.height = across;
            const painter = canvas.getContext('2d');
            painter.drawImage(picture, 0, 0, across, across);
            return Array.from(painter.getImageData(0, 0, across, across).data);
        }""", [sized, PIXELS_ACROSS])


def as_the_device_keeps_it(red_green_blue_solid: list[int]) -> list[int]:
    """The same pixels in the order LVGL's ARGB8888 has them in memory: blue, green, red, solid."""
    in_order = []
    for at in range(0, len(red_green_blue_solid), 4):
        red, green, blue, solid = red_green_blue_solid[at:at + 4]
        in_order += [blue, green, red, solid]
    return in_order


def the_file(pictures: dict[str, list[int]], mark: str) -> str:
    lines = [
        "// sky_pictures_pixels.h",
        "// MADE BY A SCRIPT, NOT BY HAND: web_app/iot-team-13/tools/make_sky_pictures_for_the_device.py",
        "// To change a picture, change its drawing in the web app (static/js/common/icons.js) and run",
        "// the script again.",
        "//",
        "// The pictures of the sky that the weather widget shows, each made from the web app's own",
        f"// drawing: {PIXELS_ACROSS} x {PIXELS_ACROSS} pixels, four bytes for a pixel (blue, green, red, and how solid it is:",
        "// 0 is see-through). LVGL calls this form ARGB8888. sky_pictures.cpp hands them out by name.",
        "//",
        f"// The drawings they were made from: {mark}",
        "",
        "#pragma once",
        "#include <stdint.h>",
        "",
        f"#define SKY_PICTURE_PIXELS_ACROSS {PIXELS_ACROSS}",
        f"#define SKY_PICTURE_COUNT {len(pictures)}",
        "",
    ]
    bytes_in_a_row = PIXELS_ACROSS * 4
    for name, pixels in pictures.items():
        lines.append(f"static const uint8_t SKY_PIXELS_{name.upper()}[] = {{")
        for row_starts_at in range(0, len(pixels), bytes_in_a_row):
            lines.append(",".join(str(byte) for byte in pixels[row_starts_at:row_starts_at + bytes_in_a_row]) + ",")
        lines.append("};")
        lines.append("")
    lines.append("struct SkyPicturePixels { const char *name; const uint8_t *pixels; };")
    lines.append("static const SkyPicturePixels SKY_PICTURE_PIXELS[SKY_PICTURE_COUNT] = {")
    lines += [f'  {{"{name}", SKY_PIXELS_{name.upper()}}},' for name in pictures]
    lines.append("};")
    return "\n".join(lines) + "\n"


def main() -> None:
    from playwright.sync_api import sync_playwright

    names = every_picture_the_server_can_name()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        drawings = drawings_of_the_sky(browser, names)
        page = browser.new_page()
        pictures = {name: as_the_device_keeps_it(pixels_of(page, drawings[name])) for name in names}
        browser.close()
    THE_DEVICES_FILE.write_text(the_file(pictures, mark_of(drawings)), encoding="utf-8", newline="\n")
    print(f"{THE_DEVICES_FILE.name}: {len(pictures)} pictures of {PIXELS_ACROSS} x {PIXELS_ACROSS}, "
          f"{sum(len(pixels) for pixels in pictures.values())} bytes in the device's program")
    print("  " + ", ".join(names))


if __name__ == "__main__":
    main()
