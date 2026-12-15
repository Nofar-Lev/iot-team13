// Tests for the words of the reminders card: the sentence that says when a reminder comes up,
// and the line that sums up today. Also that every icon of the catalog has a picture.
// Run with:  node --test   (from the app's folder, web_app/iot-team-13)

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { hasIcon } from "../static/js/common/icons.js";
import { todaysSummary } from "../static/js/home/reminders/todays_summary.js";
import { whenSentence } from "../static/js/home/reminders/when_sentence.js";

// The real catalog, as the server hands it out.
const catalog = JSON.parse(readFileSync(new URL("../data/reminder_catalog.json", import.meta.url), "utf-8"));

const TODAY = "2026-12-02";
const when = (time, repeat) => whenSentence({ text: "Anything", time, repeat, icon: "bell" }, catalog, TODAY);
const weekly = (...days) => ({ kind: "weekly", days });

// --- When a reminder comes up -----------------------------------------------------------------

test("a daily reminder comes up every day", () => {
  assert.equal(when("08:00", { kind: "daily" }), "Every day at 08:00");
});

test("one day of the week is written in full", () => {
  assert.equal(when("11:00", weekly("fri")), "Every Friday at 11:00");
});

test("two days are written in full, with 'and'", () => {
  assert.equal(when("19:00", weekly("mon", "thu")), "Every Monday and Thursday at 19:00");
});

test("from three days up the names are short", () => {
  assert.equal(when("17:00", weekly("sun", "wed", "thu")), "Every Sun, Wed and Thu at 17:00");
  assert.equal(when("17:00", weekly("sun", "wed", "thu", "sat")), "Every Sun, Wed, Thu and Sat at 17:00");
  assert.equal(when("07:00", weekly("sun", "mon", "tue", "wed", "thu", "fri")), "Every Sun, Mon, Tue, Wed, Thu and Fri at 07:00");
});

test("the days are said in the order of the week, Sunday first, whatever order they came in", () => {
  assert.equal(when("19:00", weekly("thu", "mon")), "Every Monday and Thursday at 19:00");
  assert.equal(when("17:00", weekly("sat", "thu", "sun", "wed")), "Every Sun, Wed, Thu and Sat at 17:00");
});

test("all seven days chosen one by one read as every day", () => {
  assert.equal(when("08:00", weekly("sun", "mon", "tue", "wed", "thu", "fri", "sat")), "Every day at 08:00");
});

test("a one-time reminder says its date", () => {
  assert.equal(when("14:30", { kind: "once", date: "2026-12-09" }), "On 9 December at 14:30");
  assert.equal(when("09:05", { kind: "once", date: "2026-12-31" }), "On 31 December at 09:05");
});

test("a one-time reminder of today says its date too", () => {
  assert.equal(when("18:00", { kind: "once", date: TODAY }), "On 2 December at 18:00");
});

test("the year is said only when it is not this year", () => {
  assert.equal(when("10:00", { kind: "once", date: "2027-01-03" }), "On 3 January 2027 at 10:00");
});

test("every month has its name", () => {
  const months = ["January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"];
  months.forEach((month, index) => {
    const date = `2026-${String(index + 1).padStart(2, "0")}-15`;
    assert.equal(when("12:00", { kind: "once", date }), `On 15 ${month} at 12:00`);
  });
});

test("the longest sentence there can be is still short", () => {
  // Six short names is the most: seven days read "Every day".
  const longest = when("07:00", weekly("sun", "mon", "tue", "wed", "thu", "fri"));
  assert.ok(longest.length <= 48, longest);
});

// --- The line that sums up today ---------------------------------------------------------------

const item = (status) => ({ reminder_id: "r", time: "08:00", text: "Pills", icon: "pill", status });

test("with no reminders at all, the card says so", () => {
  assert.equal(todaysSummary([], 0), "No reminders yet.");
});

test("with reminders, but none of them today", () => {
  assert.equal(todaysSummary([], 3), "Nothing for today.");
});

test("it counts what is still to come", () => {
  assert.equal(todaysSummary([item("missed"), item("waiting"), item("waiting")], 3), "Today: 2 still to come");
  assert.equal(todaysSummary([item("waiting")], 1), "Today: 1 still to come");
});

test("when everything of today has passed", () => {
  assert.equal(todaysSummary([item("missed"), item("missed")], 2), "Today: nothing more to come");
  assert.equal(todaysSummary([item("unknown"), item("done")], 2), "Today: nothing more to come");
});

test("an item that is ringing or snoozed still counts as to come", () => {
  assert.equal(todaysSummary([item("done"), item("snoozed"), item("ringing"), item("waiting")], 4), "Today: 3 still to come");
});

// --- The pictures ------------------------------------------------------------------------------

test("every icon of the catalog has a picture, and so does the usual one", () => {
  assert.equal(catalog.icons.length, 8);
  for (const { id } of catalog.icons) assert.ok(hasIcon(`reminder_icon_${id}`), id);
  assert.ok(hasIcon(`reminder_icon_${catalog.usual_icon}`));
});

test("the marks of the card have pictures", () => {
  for (const name of ["reminder_missed", "reminder_unknown", "reminder_done", "reminder_ringing", "reminder_snoozed", "forward", "down"]) {
    assert.ok(hasIcon(name), name);
  }
});

// --- A date in words nobody can misread, and the second Add button --------------------------------

import { dateInFullWords } from "../static/js/home/reminders/when_sentence.js";
import { MOST_LINES_WITH_ONE_BUTTON, needsSecondAddButton } from "../static/js/home/reminders/second_add_button.js";

test("a date is said with its day of the week, its month in words and its year", () => {
  assert.equal(dateInFullWords("2026-12-02", catalog), "Wednesday, 2 December 2026");
  assert.equal(dateInFullWords("2026-12-09", catalog), "Wednesday, 9 December 2026");
  assert.equal(dateInFullWords("2026-12-06", catalog), "Sunday, 6 December 2026");
  assert.equal(dateInFullWords("2027-01-01", catalog), "Friday, 1 January 2027");
  assert.equal(dateInFullWords("2028-02-29", catalog), "Tuesday, 29 February 2028");
});

test("something that is not a real date has no words", () => {
  for (const notADate of ["", "2026-02-30", "soon", "2026-13-01", undefined]) {
    assert.equal(dateInFullWords(notADate, catalog), "");
  }
});

test("a short list has the Add button of the header alone", () => {
  assert.equal(MOST_LINES_WITH_ONE_BUTTON, 5);
  assert.equal(needsSecondAddButton(0, 0, false), false);
  assert.equal(needsSecondAddButton(5, 0, false), false);
  assert.equal(needsSecondAddButton(2, 3, true), false);
});

test("a long list gets a second Add button under it", () => {
  assert.equal(needsSecondAddButton(6, 0, false), true);
  assert.equal(needsSecondAddButton(2, 4, true), true);
  assert.equal(needsSecondAddButton(0, 6, true), true);
});

test("the other days count only while they are unfolded", () => {
  assert.equal(needsSecondAddButton(5, 7, false), false);
  assert.equal(needsSecondAddButton(5, 7, true), true);
  assert.equal(needsSecondAddButton(0, 20, false), false);
});
