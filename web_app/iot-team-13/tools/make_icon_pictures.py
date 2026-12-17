"""Makes the app's picture files (.png) from its two drawings (.svg).

    static/favicon.svg    the small picture in a browser's tab
        -> favicon.png, 32 pixels: for browsers that cannot show a drawing in a tab
           (Safari before version 26)

    static/app_icon.svg   the icon on a phone's home screen, when the app is added to it
        -> app_icon_192.png and app_icon_512.png: the two sizes Android asks for
        -> app_icon_180.png: the size an iPhone asks for

The pictures are made here from the drawings, by a real browser, so that a picture and its
drawing never differ. Run it from the app's folder after a drawing changes (it needs
Playwright and its Chromium):

    python3 tools/make_icon_pictures.py
"""
from __future__ import annotations

from pathlib import Path

from playwright.sync_api import sync_playwright

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

# The drawing, the picture made from it, and the picture's size in pixels.
PICTURES = [
    ("favicon.svg", "favicon.png", 32),
    ("app_icon.svg", "app_icon_192.png", 192),
    ("app_icon.svg", "app_icon_512.png", 512),
    ("app_icon.svg", "app_icon_180.png", 180),
]


def main() -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for drawing, picture, pixels in PICTURES:
            # A page as large as the picture, showing the drawing itself: a drawing with no
            # size of its own fills the page.
            page = browser.new_page(viewport={"width": pixels, "height": pixels}, device_scale_factor=1)
            page.goto((STATIC_DIR / drawing).as_uri())
            # omit_background: where the drawing has nothing, the picture stays see-through.
            page.screenshot(path=str(STATIC_DIR / picture), omit_background=True)
            page.close()
            print(f"{picture}: {pixels}x{pixels}, {(STATIC_DIR / picture).stat().st_size} bytes")
        browser.close()


if __name__ == "__main__":
    main()
