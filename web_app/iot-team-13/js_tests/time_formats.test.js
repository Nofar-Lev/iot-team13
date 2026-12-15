// Tests for the text the clock and the date show, and for the small conversions.
// Run with:  node --test   (from the app's folder, web_app/iot-team-13)

import assert from "node:assert/strict";
import { test } from "node:test";

import { clockFace, dateText } from "../static/js/display/time_formats.js";
import { exchangeRate, temperatureText } from "../static/js/display/units.js";
import { describeSavedTime } from "../static/js/home/saved_time.js";

// Months count from 0 in JavaScript: 10 is November.
const at = (hours, minutes, seconds = 0) => new Date(2026, 10, 15, hours, minutes, seconds);

const settings = (changes = {}) => ({ format: "24h", show_seconds: false, ...changes });

test("a 24 hour clock keeps the leading zero", () => {
  assert.deepEqual(clockFace(at(9, 5), settings()), { time: "09:05", seconds: null, period: null });
  assert.deepEqual(clockFace(at(0, 0), settings()), { time: "00:00", seconds: null, period: null });
  assert.equal(clockFace(at(23, 59), settings()).time, "23:59");
});

test("a 12 hour clock says AM or PM and has no hour zero", () => {
  const twelveHours = settings({ format: "12h" });
  assert.deepEqual(clockFace(at(0, 30), twelveHours), { time: "12:30", seconds: null, period: "AM" });
  assert.deepEqual(clockFace(at(9, 5), twelveHours), { time: "9:05", seconds: null, period: "AM" });
  assert.deepEqual(clockFace(at(12, 0), twelveHours), { time: "12:00", seconds: null, period: "PM" });
  assert.deepEqual(clockFace(at(23, 59), twelveHours), { time: "11:59", seconds: null, period: "PM" });
});

test("seconds are shown only when asked for", () => {
  assert.equal(clockFace(at(9, 5, 7), settings()).seconds, null);
  assert.equal(clockFace(at(9, 5, 7), settings({ show_seconds: true })).seconds, "07");
});

test("the date has a short and a long form", () => {
  assert.deepEqual(dateText(at(9, 5), "short"), { line: "Sun 15 Nov" });
  assert.deepEqual(dateText(at(9, 5), "long"), { weekday: "Sunday", dayAndMonth: "15 November" });
});

test("temperatures are shown in the chosen units", () => {
  assert.equal(temperatureText(23, "celsius"), "23°");
  assert.equal(temperatureText(23, "fahrenheit"), "73°");
  assert.equal(temperatureText(24.5, "celsius", 1), "24.5°");
  assert.equal(temperatureText(24.5, "fahrenheit", 1), "76.1°");
  assert.equal(temperatureText(0, "fahrenheit"), "32°");
});

test("an exchange rate is worked out through the US dollar", () => {
  const valueInUsd = { USD: 1.0, EUR: 1.08, ILS: 0.27 };
  assert.equal(exchangeRate(valueInUsd, "USD", "ILS").toFixed(2), "3.70");
  assert.equal(exchangeRate(valueInUsd, "EUR", "ILS").toFixed(2), "4.00");
  assert.equal(exchangeRate(valueInUsd, "USD", "USD"), 1);
});

test("the saved time is said in words", () => {
  const now = new Date(2026, 10, 15, 18, 0);
  const asServerText = (date) => date.toISOString();
  assert.match(describeSavedTime(null, now), /Nothing was saved yet/);
  assert.equal(describeSavedTime(asServerText(new Date(2026, 10, 15, 14, 32)), now), "Layout saved today at 14:32");
  assert.equal(describeSavedTime(asServerText(new Date(2026, 10, 14, 9, 5)), now), "Layout saved yesterday at 09:05");
  assert.equal(describeSavedTime(asServerText(new Date(2026, 9, 3, 9, 5)), now), "Layout saved on 3 Oct at 09:05");
});
