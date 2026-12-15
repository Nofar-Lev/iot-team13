// Tests for what the page that plays the device reports: "missed" for every one of today's
// reminders whose time has passed and about which the server has heard nothing.
// Run with:  node --test   (from the app's folder, web_app/iot-team-13)

import assert from "node:assert/strict";
import { test } from "node:test";

import { reportsOfWhatWasMissed } from "../static/js/device/reports_what_was_missed.js";

const item = (reminderId, time, status, more = {}) => ({ reminder_id: reminderId, time, text: "Anything", icon: "bell", status, ...more });
const answer = (...today) => ({ date: "2026-12-02", time: "12:15", today });

test("an item whose time passed with no word from the device is reported as missed", () => {
  assert.deepEqual(reportsOfWhatWasMissed(answer(item("r1", "08:00", "unknown"))), [
    { id: "r1-2026-12-02-08:00-missed", reminder_id: "r1", date: "2026-12-02", what: "missed", at: "2026-12-02T08:00:00" },
  ]);
});

test("the report says the reminder's own time, so that anything a real device reports later counts over it", () => {
  const [report] = reportsOfWhatWasMissed(answer(item("r1", "08:00", "unknown")));
  assert.ok(report.at < "2026-12-02T08:00:01");
});

test("every unknown item gets a report of its own", () => {
  const reports = reportsOfWhatWasMissed(answer(item("r1", "08:00", "unknown"), item("r2", "10:30", "unknown")));
  assert.deepEqual(reports.map((report) => report.reminder_id), ["r1", "r2"]);
  assert.equal(new Set(reports.map((report) => report.id)).size, 2);
});

test("an item that is still to come is not reported", () => {
  assert.deepEqual(reportsOfWhatWasMissed(answer(item("r1", "21:00", "waiting"))), []);
});

test("an item that already has a report is left alone, whatever it says", () => {
  const today = [
    item("r1", "08:00", "done"), item("r2", "09:00", "missed"), item("r3", "10:00", "ringing"),
    item("r4", "11:00", "snoozed", { until: "11:10" }),
  ];
  assert.deepEqual(reportsOfWhatWasMissed(answer(...today)), []);
});

test("on a day with nothing, there is nothing to report", () => {
  assert.deepEqual(reportsOfWhatWasMissed(answer()), []);
});

test("a reminder that was moved and passed again the same day gets a report with another id", () => {
  const [first] = reportsOfWhatWasMissed(answer(item("r1", "08:00", "unknown")));
  const [second] = reportsOfWhatWasMissed(answer(item("r1", "11:00", "unknown")));
  assert.notEqual(first.id, second.id);
});
