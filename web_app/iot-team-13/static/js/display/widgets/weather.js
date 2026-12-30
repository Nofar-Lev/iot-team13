// The weather. Sizes: 2x1 (icon, temperature, city) and 2x2 (adds the description and the
// day's high and low). Settings: city, Celsius or Fahrenheit.
//
// On a display, the widget shows what the server says of the city (the server's
// widget_values.py): which picture, which words, and the temperatures, each of which may be
// "not known". The server decides all of it: day or night, "Uncertain" for a weather of
// hours ago, "Unknown" when nobody knows. This file only draws.
//
// Where a widget is only a picture of its kind (the lists an editor adds widgets from), it
// shows example values.

import { el } from "../../common/dom.js";
import { hasIcon, icon } from "../../common/icons.js";
import { temperatureText } from "../units.js";

const NOT_KNOWN = "--";

// What is shown until the page has heard from the server at all.
const THE_PAGE_IS_STILL_ASKING = {
  condition: "loading", condition_label: "Loading...", temperature_celsius: null, high_celsius: null, low_celsius: null,
};

/** A sky that this page has no picture for is drawn as a cloud. */
function weatherIcon(condition) {
  const name = `weather_${condition}`;
  return icon(hasIcon(name) ? name : "weather_cloudy", "weather__icon");
}

/** weather: { condition, condition_label, temperature_celsius, high_celsius, low_celsius }.
 *  A temperature that is null is not known, and shows as "--". */
function draw(body, { size, settings }, weather) {
  const degrees = (celsius) => (celsius === null ? NOT_KNOWN : temperatureText(celsius, settings.units));
  const temperature = degrees(weather.temperature_celsius);
  const city = settings.city.trim() || "—";

  const card = el("div", `weather weather--${size}`);
  card.dataset.condition = weather.condition;

  if (size === "2x2") {
    const now = el("div", "weather__now");
    now.append(weatherIcon(weather.condition), el("span", "weather__temperature", temperature));
    const isRangeKnown = weather.high_celsius !== null && weather.low_celsius !== null;
    card.append(
      el("div", "weather__city", city),
      now,
      el("div", "weather__description", weather.condition_label),
      el("div", "weather__range", isRangeKnown ? `High ${degrees(weather.high_celsius)}  ·  Low ${degrees(weather.low_celsius)}` : ""),
    );
  } else {
    const text = el("div", "weather__text");
    text.append(el("span", "weather__temperature", temperature), el("span", "weather__city", city));
    card.append(weatherIcon(weather.condition), text);
  }

  body.replaceChildren(card);
}

/**
 * widgetValues: the page's feed of values. Left out, the widget shows example values.
 * Returns the function that looks at the values again, or nothing for a picture.
 */
export function buildWeather(body, { size, settings, demoData, widgetValues }) {
  if (!widgetValues) {
    draw(body, { size, settings }, demoData.weather);
    return null;
  }

  let drawn = null;    // what is drawn now, to draw again only when it changed
  return () => {
    const entry = widgetValues.weatherIn(settings.city) ?? THE_PAGE_IS_STILL_ASKING;
    const asText = JSON.stringify(entry);
    if (asText === drawn) return;
    drawn = asText;
    draw(body, { size, settings }, entry);
  };
}
