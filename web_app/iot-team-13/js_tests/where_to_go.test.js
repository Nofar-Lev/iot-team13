// Tests for which of the device's pages comes next as the assistant's conversation moves on.
// Run with:  node --test   (from the app's folder, web_app/iot-team-13)

import assert from "node:assert/strict";
import { test } from "node:test";

import {
  A_GLANCE_MS, READING_MS, howLongItStays, opensTheVoicePage, whereItShows,
} from "../static/js/device/where_to_go.js";

const at = (stage, more = {}) => ({ revision: 3, stage, show: null, changed: null, ...more });
const added = (more = {}) => at("done", {
  show: "reminders", changed: { reminder_id: "new", removed: false, is_today: true, ...more },
});
const screenWith = (...types) => ({ widgets: types.map((type) => ({ type })) });
const item = (id, status = "waiting") => ({ reminder_id: id, time: "21:00", text: id, icon: "bell", status });

const CLOCK = screenWith("clock");
const LIST = screenWith("date", "reminders");
const TODAY = [item("old"), item("new")];

test("the Voice page opens by itself for everything but idle and cancelled", () => {
  const stages = ["idle", "listening", "thinking", "asking", "confirming", "done", "cancelled", "failed"];
  assert.deepEqual(stages.filter((stage) => opensTheVoicePage(at(stage), false)),
    ["listening", "thinking", "asking", "confirming", "done", "failed"]);
});

test("a device that was just switched on opens it for a question that waits, not for an old result", () => {
  assert.equal(opensTheVoicePage(at("confirming"), true), true);
  assert.equal(opensTheVoicePage(at("done"), true), false);
  assert.equal(opensTheVoicePage(at("failed"), true), false);
});

test("an answer and a problem stay until the person leaves", () => {
  assert.equal(howLongItStays(at("done")), null);
  assert.equal(howLongItStays(at("failed")), null);
});

test("what another page will show, and Cancelled, stay for a glance; what none will show stays longer", () => {
  assert.equal(howLongItStays(added()), A_GLANCE_MS);
  assert.equal(howLongItStays(at("cancelled")), A_GLANCE_MS);
  assert.equal(howLongItStays(added({ is_today: false })), READING_MS);
});

test("it goes to the first screen that has the widget", () => {
  assert.deepEqual(whereItShows(added(), [CLOCK, LIST, LIST], TODAY), { screen: 1 });
});

test("with no such screen, a temporary page", () => {
  assert.deepEqual(whereItShows(added(), [CLOCK], TODAY), { screen: null });
});

test("one that is not for today shows nowhere", () => {
  assert.equal(whereItShows(added({ is_today: false }), [LIST], TODAY), null);
});

test("one that has no row in the widget shows nowhere", () => {
  const five = ["a", "b", "c", "d", "e"].map((id) => item(id));
  assert.equal(whereItShows(added(), [LIST], [...five, item("new")]), null);
  // Items that are over make room for the ones still to come.
  assert.deepEqual(whereItShows(added(), [LIST], [...five.map((one) => ({ ...one, status: "done" })), item("new")]), { screen: 0 });
});

test("a device that has not heard of the new reminder yet does not go to look for it", () => {
  assert.equal(whereItShows(added(), [LIST], [item("old")]), null);
  assert.equal(whereItShows(added(), [LIST], null), null);
});

test("after a removal the list is shown without it", () => {
  assert.deepEqual(whereItShows(added({ removed: true }), [CLOCK, LIST], [item("old")]), { screen: 1 });
});

test("an answer changed nothing, so it leads nowhere", () => {
  assert.equal(whereItShows(at("done"), [LIST], TODAY), null);
});
