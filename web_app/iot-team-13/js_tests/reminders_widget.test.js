// Tests for the reminders widget of the display: which of today's items get its rows, the
// words in its corner, and the picture at the start of a row.
// Run with:  node --test   (from the app's folder, web_app/iot-team-13)

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { hasIcon } from "../static/js/common/icons.js";
import { countWords, pictureOfRow, rowsToShow } from "../static/js/display/widgets/reminders_rows.js";

/**
 * Today's items from a short description, one letter for each: "w" still to come, "u" its
 * time passed with no word from the device, and what the device reported: "r" ringing,
 * "s" snoozed, "d" done, "m" missed.
 */
const STATUS_OF_LETTER = { w: "waiting", u: "unknown", r: "ringing", s: "snoozed", d: "done", m: "missed" };
function items(description) {
  return [...description].map((letter, index) => ({
    reminder_id: `r${index}`,
    time: `${String(8 + index).padStart(2, "0")}:00`,
    text: `Item ${index}`,
    icon: "bell",
    status: STATUS_OF_LETTER[letter],
  }));
}
const times = (rows) => rows.map((row) => row.time);

// --- Which items get the rows -------------------------------------------------------------------

test("a day with no more items than rows shows them all", () => {
  assert.deepEqual(rowsToShow(items("mmwww"), 5), items("mmwww"));
  assert.deepEqual(rowsToShow(items("w"), 5), items("w"));
  assert.deepEqual(rowsToShow([], 5), []);
});

test("with more items than rows, the ones still to come get the rows first", () => {
  // Eight items: two passed, six to come. The first five to come are shown.
  assert.deepEqual(times(rowsToShow(items("mmwwwwww"), 5)), ["10:00", "11:00", "12:00", "13:00", "14:00"]);
});

test("the rows that are left go to what passed most recently", () => {
  // Five passed, three to come: the three, and before them the last two that passed.
  assert.deepEqual(times(rowsToShow(items("mmmmmwww"), 5)), ["11:00", "12:00", "13:00", "14:00", "15:00"]);
});

test("when everything has passed, the latest items are shown", () => {
  assert.deepEqual(times(rowsToShow(items("mmmmmmm"), 5)), ["10:00", "11:00", "12:00", "13:00", "14:00"]);
});

test("when nothing has passed yet, the earliest items are shown", () => {
  assert.deepEqual(times(rowsToShow(items("wwwwwww"), 5)), ["08:00", "09:00", "10:00", "11:00", "12:00"]);
});

test("the rows are always in order of time, and never more than there is room for", () => {
  for (const day of ["mwmwmwmw", "wwmmwwmm", "mmmmwwww", "wmwmwmwmwm"]) {
    const rows = rowsToShow(items(day), 5);
    assert.equal(rows.length, 5);
    assert.deepEqual(times(rows), [...times(rows)].sort());
  }
});

test("every kind of item that is over is treated alike", () => {
  assert.deepEqual(times(rowsToShow(items("udmudwww"), 5)), ["11:00", "12:00", "13:00", "14:00", "15:00"]);
});

test("an item that is ringing or snoozed keeps its row, though later ones are over", () => {
  // 08:00 was snoozed and is still ahead. Six later ones are over, and one is to come.
  const rows = rowsToShow(items("suuuuuuw"), 5);
  assert.deepEqual(times(rows), ["08:00", "12:00", "13:00", "14:00", "15:00"]);
  assert.deepEqual(times(rowsToShow(items("ruuuuuu"), 5)), ["08:00", "11:00", "12:00", "13:00", "14:00"]);
});

// --- The words in the corner ----------------------------------------------------------------------

test("the corner says how many are still to come", () => {
  assert.equal(countWords(items("mmwww")), "3 to come");
  assert.equal(countWords(items("w")), "1 to come");
});

test("it counts all of them, also the ones that got no row", () => {
  assert.equal(countWords(items("mmwwwwww")), "6 to come");
});

test("ringing and snoozed items are still to come", () => {
  assert.equal(countWords(items("dsrw")), "3 to come");
  assert.equal(countWords(items("udm")), "nothing more");
});

test("when everything has passed it says so, and on an empty day it says nothing", () => {
  assert.equal(countWords(items("mmm")), "nothing more");
  assert.equal(countWords([]), "");
});

// --- The picture at the start of a row --------------------------------------------------------------

test("an item still to come shows the picture of its reminder", () => {
  assert.equal(pictureOfRow({ status: "waiting", icon: "pill" }), "reminder_icon_pill");
});

test("an item that is not simply to come shows the mark of what became of it", () => {
  assert.equal(pictureOfRow({ status: "unknown", icon: "pill" }), "reminder_unknown");
  assert.equal(pictureOfRow({ status: "ringing", icon: "pill" }), "reminder_ringing");
  assert.equal(pictureOfRow({ status: "snoozed", icon: "pill" }), "reminder_snoozed");
  assert.equal(pictureOfRow({ status: "missed", icon: "pill" }), "reminder_missed");
  assert.equal(pictureOfRow({ status: "done", icon: "pill" }), "reminder_done");
});

test("every picture a row can ask for exists, for the example items too", () => {
  const catalog = JSON.parse(readFileSync(new URL("../data/reminder_catalog.json", import.meta.url), "utf-8"));
  const example = JSON.parse(readFileSync(new URL("../data/demo_data.json", import.meta.url), "utf-8")).reminders;
  for (const { id } of catalog.icons) assert.ok(hasIcon(pictureOfRow({ status: "waiting", icon: id })), id);
  for (const status of ["unknown", "ringing", "snoozed", "missed", "done"]) {
    assert.ok(hasIcon(pictureOfRow({ status, icon: "bell" })), status);
  }
  for (const item of example) {
    assert.ok(catalog.icons.some(({ id }) => id === item.icon), item.text);
    assert.ok(hasIcon(pictureOfRow(item)), item.text);
  }
});
