"""The screenshots of Documentation/web_app_design_decisions/widget_values.md: the weather and
the exchange rate on a display, the City box of a weather widget in each of its states, and
every picture of the sky.

The studio's server does not ask a real weather service. Its stand-in (tests/stand_in_values.py)
gives the same weather for every city, and has three cities that behave in a way of their
own, which is what makes each state of the box something that can be photographed:

    Slowville       the service takes a second and a half to answer
    Nowhereville    the service knows no such city
    Unreachable     the service does not answer at all
"""
from __future__ import annotations

PICTURES_FOLDER = "Documentation/web_app_design_decisions/screenshots/widget_values"

CITY_BOX = "#setting-city"
UNDER_THE_BOX = '[data-setting-key="city"] .field__problem'
# Where the weather widget of the starting layout is, as a part of the display's width and height.
THE_WEATHER = (1 / 6, 3.5 / 4)


def choose_the_weather(editor):
    display = editor.locator(".editor__stage .display").bounding_box()
    editor.mouse.click(display["x"] + display["width"] * THE_WEATHER[0], display["y"] + display["height"] * THE_WEATHER[1])
    return editor.locator(CITY_BOX)


def type_a_city_and_wait_for(editor, city: str, words: str) -> None:
    editor.locator(CITY_BOX).fill(city)
    editor.wait_for_function(
        "([place, words]) => document.querySelector(place)?.textContent.includes(words)", arg=[UNDER_THE_BOX, words])


# Every picture the server can name, with the words and the temperature that go with it in the
# picture. null: not known, shown as "--".
THE_PICTURES_OF_THE_SKY = [
    ("sunny", "Sunny", 24), ("clear_night", "Clear", 16), ("partly_cloudy", "Partly cloudy", 22),
    ("partly_cloudy_night", "Partly cloudy", 15), ("cloudy", "Cloudy", 19), ("foggy", "Fog", 12),
    ("rainy", "Light rain", 14), ("snowy", "Snow", -1), ("stormy", "Thunderstorm", 17),
    ("loading", "Loading...", None), ("unknown", "Unknown", None),
    ("rainy", "Uncertain", None),      # a weather of hours ago: its picture, and no number
]

# Draws them with the app's own code for the weather widget, on a sheet that covers the page.
DRAW_THE_SHEET = """async (skies) => {
  const { buildWeather } = await import("./static/js/display/widgets/weather.js");
  const el = (tag, style, text) => { const made = document.createElement(tag); made.style.cssText = style; if (text) made.textContent = text; return made; };
  const sheet = el("div", "position:fixed;inset:0;z-index:9999;background:#eef0f6;padding:18px 22px;display:grid;grid-template-columns:repeat(6,1fr);gap:12px 14px;align-content:start");
  for (const [condition, words, celsius] of skies) {
    const entry = { condition, condition_label: words, temperature_celsius: celsius,
                    high_celsius: celsius === null ? null : celsius + 3, low_celsius: celsius === null ? null : celsius - 5 };
    const cell = el("div", "display:flex;flex-direction:column;gap:7px;min-width:0");
    for (const size of ["2x1", "2x2"]) {
      // "display" brings the app's own styles for a widget. Its place and size are the sheet's.
      const card = el("div", "");
      card.className = "display";
      card.style.cssText = `position:relative;width:auto;height:${size === "2x1" ? 76 : 164}px;background:#1f2540;border-radius:13px;color:#fff;display:flex;align-items:center;justify-content:center;overflow:hidden;font-size:16px`;
      const body = document.createElement("div");
      body.className = "widget__body";
      body.style.transform = "scale(0.8)";
      card.append(body);
      buildWeather(body, { size, settings: { city: "Haifa", units: "celsius" }, widgetValues: { weatherIn: () => entry } })();
      cell.append(card);
    }
    sheet.append(cell);
  }
  document.body.append(sheet);
}"""


def take(studio) -> None:
    home = studio.laptop("/")
    home.wait_for_selector("body[data-ready]")
    home.wait_for_function('() => document.querySelector(".display .weather__temperature")?.textContent.includes("°")')
    studio.shot(home, "desktop_the_home_page_with_the_weather")

    home.evaluate(DRAW_THE_SHEET, [list(sky) for sky in THE_PICTURES_OF_THE_SKY])
    studio.shot(home, "the_pictures_of_the_sky")

    editor = studio.laptop("/editor")
    editor.wait_for_selector("body[data-ready]")
    choose_the_weather(editor)

    # The two refusals first, and the slow city last: in all three pictures the widget still
    # has the city it started with, which is what a city that is not accepted leaves it with.
    type_a_city_and_wait_for(editor, "Nowhereville", "City not found")
    studio.shot(editor, "desktop_a_city_is_not_found")

    type_a_city_and_wait_for(editor, "Unreachable", "could not be checked")
    studio.shot(editor, "desktop_a_city_could_not_be_checked")

    type_a_city_and_wait_for(editor, "Slowville", "Checking the city")
    studio.shot(editor, "desktop_a_city_is_being_checked")
