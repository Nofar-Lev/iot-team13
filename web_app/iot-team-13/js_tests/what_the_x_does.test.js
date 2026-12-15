// Tests for the small X of the reminders card: what it does where, and what it asks first.
// Run with:  node --test   (from the app's folder, web_app/iot-team-13)

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import {
  ASK_ABOUT_OTHER_DAYS, ASK_ABOUT_TODAY, HIDE_TODAY, REMOVE_AT_ONCE,
  questionAboutOtherDays, questionAboutToday, whatTheXDoesOnOtherDays, whatTheXDoesToday,
} from "../static/js/home/reminders/what_the_x_does.js";

const catalog = JSON.parse(readFileSync(new URL("../data/reminder_catalog.json", import.meta.url), "utf-8"));
const TODAY = "2026-12-02";

const daily = { id: "r1", text: "Evening pills", time: "21:00", repeat: { kind: "daily" }, icon: "pill" };
const weekly = { id: "r2", text: "Call grandma", time: "11:00", repeat: { kind: "weekly", days: ["fri"] }, icon: "heart" };
const once = { id: "r3", text: "Call the clinic", time: "10:30", repeat: { kind: "once", date: TODAY }, icon: "phone" };
const item = (status) => ({ reminder_id: "r", time: "08:00", text: "Anything", icon: "bell", status });

// --- What the X does ----------------------------------------------------------------------------

test("on an item of today whose time has passed, it hides the item, whatever the reminder", () => {
  for (const reminder of [daily, weekly, once]) {
    assert.equal(whatTheXDoesToday(item("unknown"), reminder), HIDE_TODAY);
  }
});

test("on an item that the device reported as done or missed, it hides the item too", () => {
  for (const status of ["done", "missed"]) {
    for (const reminder of [daily, weekly, once]) {
      assert.equal(whatTheXDoesToday(item(status), reminder), HIDE_TODAY, status);
    }
  }
});

test("an item that is ringing or snoozed is not over: the X treats it like one still to come", () => {
  for (const status of ["ringing", "snoozed"]) {
    assert.equal(whatTheXDoesToday(item(status), daily), ASK_ABOUT_TODAY, status);
    assert.equal(whatTheXDoesToday(item(status), once), REMOVE_AT_ONCE, status);
  }
});

test("on an item still to come of a reminder that repeats, it asks", () => {
  assert.equal(whatTheXDoesToday(item("waiting"), daily), ASK_ABOUT_TODAY);
  assert.equal(whatTheXDoesToday(item("waiting"), weekly), ASK_ABOUT_TODAY);
});

test("on an item still to come of a one-time reminder, it removes the reminder at once", () => {
  assert.equal(whatTheXDoesToday(item("waiting"), once), REMOVE_AT_ONCE);
});

test("in the list of the other days, it asks about a reminder that repeats", () => {
  assert.equal(whatTheXDoesOnOtherDays(daily), ASK_ABOUT_OTHER_DAYS);
  assert.equal(whatTheXDoesOnOtherDays(weekly), ASK_ABOUT_OTHER_DAYS);
});

test("in the list of the other days, it removes a one-time reminder at once", () => {
  assert.equal(whatTheXDoesOnOtherDays({ ...once, repeat: { kind: "once", date: "2026-12-09" } }), REMOVE_AT_ONCE);
});

// --- The question about today's item ---------------------------------------------------------------

test("the question about today names the reminder and says when it repeats", () => {
  const question = questionAboutToday(daily, catalog, TODAY, { onOnlyToday() {}, onRemoveCompletely() {} });
  assert.equal(question.name, "remove_from_today");
  assert.equal(question.title, 'Remove "Evening pills"?');
  assert.equal(question.text, "It repeats every day at 21:00. With Only today, it stays under On other days.");
});

test("the sentence about when is fitted into the question for every kind of repeat", () => {
  const question = questionAboutToday(weekly, catalog, TODAY, { onOnlyToday() {}, onRemoveCompletely() {} });
  assert.equal(question.text, "It repeats every Friday at 11:00. With Only today, it stays under On other days.");
});

test("it offers only today, then removing completely, and a Cancel", () => {
  const pressed = [];
  const question = questionAboutToday(daily, catalog, TODAY, {
    onOnlyToday: () => pressed.push("only today"),
    onRemoveCompletely: () => pressed.push("completely"),
  });
  assert.deepEqual(question.buttons.map((button) => [button.name, button.label, button.look]), [
    ["only_today", "Only today", "soft"],
    ["remove_completely", "Remove completely", "discards"],
  ]);
  assert.deepEqual(question.cancel, { label: "Cancel" });
  assert.equal(question.stacked, true);

  question.buttons[0].onClick();
  question.buttons[1].onClick();
  assert.deepEqual(pressed, ["only today", "completely"]);
});

// --- The question from the list of the other days ----------------------------------------------------

test("the question from the other days names the reminder and says it will not come up again", () => {
  let deleted = false;
  const question = questionAboutOtherDays(weekly, catalog, TODAY, { onDelete: () => { deleted = true; } });
  assert.equal(question.name, "delete_reminder");
  assert.equal(question.title, 'Delete "Call grandma"?');
  assert.equal(question.text, "Every Friday at 11:00. It will not come up again.");
  assert.deepEqual(question.buttons.map((button) => [button.name, button.label, button.look]), [["delete", "Delete", "discards"]]);
  assert.deepEqual(question.cancel, { label: "Cancel" });

  question.buttons[0].onClick();
  assert.equal(deleted, true);
});

test("neither question can be left by a quiet line or an X: only by its Cancel", () => {
  const today = questionAboutToday(daily, catalog, TODAY, { onOnlyToday() {}, onRemoveCompletely() {} });
  const otherDays = questionAboutOtherDays(weekly, catalog, TODAY, { onDelete() {} });
  assert.equal(today.dismiss, undefined);
  assert.equal(otherDays.dismiss, undefined);
});
