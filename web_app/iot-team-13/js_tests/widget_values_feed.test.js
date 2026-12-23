// Tests for what a layout needs from the world: its cities, and its pairs of currencies.
// Run with:  node --test   (from the app's folder, web_app/iot-team-13)

import assert from "node:assert/strict";
import { test } from "node:test";

import { whatALayoutNeeds } from "../static/js/common/widget_values_feed.js";

const weather = (city, units = "celsius") => ({ type: "weather", size: "2x1", settings: { city, units } });
const rate = (from, to) => ({ type: "exchange_rate", size: "2x1", settings: { from, to } });
const clock = { type: "clock", size: "4x2", settings: { format: "24h", show_seconds: false } };
const layoutOf = (...screens) => ({ version: 1, screens: screens.map((widgets) => ({ background: "soft-hills", widgets })) });

test("the cities of the weather widgets and the pairs of the exchange rate widgets", () => {
  assert.deepEqual(whatALayoutNeeds(layoutOf([clock, weather("Haifa"), rate("USD", "ILS")])),
    { cities: ["Haifa"], pairs: [["USD", "ILS"]] });
});

test("each thing once, from every screen, in the order they come in", () => {
  const layout = layoutOf(
    [weather("Haifa"), rate("USD", "ILS")],
    [weather("Tel Aviv"), weather("Haifa", "fahrenheit"), rate("EUR", "ILS"), rate("USD", "ILS")],
  );
  assert.deepEqual(whatALayoutNeeds(layout), { cities: ["Haifa", "Tel Aviv"], pairs: [["USD", "ILS"], ["EUR", "ILS"]] });
});

test("the two directions of a pair are two rates", () => {
  assert.deepEqual(whatALayoutNeeds(layoutOf([rate("USD", "EUR"), rate("EUR", "USD")])).pairs, [["USD", "EUR"], ["EUR", "USD"]]);
});

test("a layout with no such widget, or no layout yet, needs nothing", () => {
  assert.deepEqual(whatALayoutNeeds(layoutOf([clock])), { cities: [], pairs: [] });
  assert.deepEqual(whatALayoutNeeds(layoutOf()), { cities: [], pairs: [] });
  assert.deepEqual(whatALayoutNeeds(null), { cities: [], pairs: [] });
});
