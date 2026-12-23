// The weather. Sizes: 2x1 (icon, temperature, city) and 2x2 (adds the description and the
// day's high and low). Settings: city, Celsius or Fahrenheit.
//
// On a display, the numbers are the real ones: the page's feed of values has them from the
// server (common/widget_values_feed.js). Where a widget is only a picture of its kind (the
// lists an editor adds widgets from), they are example values.

import { el } from "../../common/dom.js";
import { hasIcon, icon } from "../../common/icons.js";
import { temperatureText } from "../units.js";

const NOT_KNOWN = "--";

function weatherIcon(condition) {
  const name = `weather_${condition}`;
  return icon(hasIcon(name) ? name : "weather_cloudy", "weather__icon");
}

/** weather: its values, or null when they are not known: then the numbers are "--". */
function draw(body, { size, settings }, weather, words) {
  const degrees = (celsius) => (weather ? temperatureText(celsius, settings.units) : NOT_KNOWN);
  const temperature = degrees(weather?.temperature_celsius);
  const city = settings.city.trim() || "—";

  const card = el("div", `weather weather--${size}`);
  if (!weather) card.classList.add("weather--not-known");

  if (size === "2x2") {
    const now = el("div", "weather__now");
    now.append(weatherIcon(weather?.condition), el("span", "weather__temperature", temperature));
    card.append(
      el("div", "weather__city", city),
      now,
      el("div", "weather__description", weather ? weather.condition_label : words),
      el("div", "weather__range", weather ? `High ${degrees(weather.high_celsius)}  ·  Low ${degrees(weather.low_celsius)}` : ""),
    );
  } else {
    const text = el("div", "weather__text");
    text.append(el("span", "weather__temperature", temperature), el("span", "weather__city", city));
    card.append(weatherIcon(weather?.condition), text);
  }

  body.replaceChildren(card);
}

/**
 * widgetValues: the page's feed of values. Left out, the widget shows example values.
 * Returns the function that looks at the values again, or nothing for a picture.
 */
export function buildWeather(body, { size, settings, demoData, widgetValues }) {
  if (!widgetValues) {
    draw(body, { size, settings }, demoData.weather, "");
    return null;
  }

  let drawn = null;    // what is drawn now, to draw again only when it changed
  return () => {
    const entry = widgetValues.weatherIn(settings.city);
    const asText = JSON.stringify(entry);
    if (asText === drawn) return;
    drawn = asText;
    // found === false: the weather service knows no city of this name.
    draw(body, { size, settings }, entry?.found ? entry : null, entry?.found === false ? "City not found" : "");
  };
}
