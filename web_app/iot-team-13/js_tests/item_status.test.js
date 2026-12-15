// Tests for what became of one of today's items: the words for it, its mark, and whether
// it still has something ahead of it.
// Run with:  node --test   (from the app's folder, web_app/iot-team-13)

import assert from "node:assert/strict";
import { test } from "node:test";

import { hasIcon } from "../static/js/common/icons.js";
import {
  DONE, MISSED, RINGING, SNOOZED, UNKNOWN, WAITING, isStillAhead, pictureOfItem, statusWords,
} from "../static/js/common/item_status.js";

const EVERY_STATUS = [WAITING, UNKNOWN, RINGING, SNOOZED, DONE, MISSED];
const item = (status, more = {}) => ({ reminder_id: "r1", time: "08:00", text: "Morning pills", icon: "pill", status, ...more });

test("an item that is simply still to come has no words", () => {
  assert.equal(statusWords(item(WAITING)), "");
});

test("an item whose time has passed with no word from the device says Unknown", () => {
  assert.equal(statusWords(item(UNKNOWN)), "Unknown");
});

test("what the device reported is said in a word or two", () => {
  assert.equal(statusWords(item(RINGING)), "Ringing");
  assert.equal(statusWords(item(DONE)), "Done");
  assert.equal(statusWords(item(MISSED)), "Missed");
});

test("a snoozed item says until when", () => {
  assert.equal(statusWords(item(SNOOZED, { until: "08:10" })), "Snoozed until 08:10");
  assert.equal(statusWords(item(SNOOZED)), "Snoozed");
});

test("a status this page does not know yet has no words, and breaks nothing", () => {
  assert.equal(statusWords(item("something_newer")), "");
});

test("to come, ringing and snoozed still have something ahead; the others are over", () => {
  assert.deepEqual(EVERY_STATUS.filter((status) => isStillAhead(item(status))), [WAITING, RINGING, SNOOZED]);
});

test("an item still to come shows its reminder's picture, any other the mark of its status", () => {
  assert.equal(pictureOfItem(item(WAITING)), "reminder_icon_pill");
  for (const status of [UNKNOWN, RINGING, SNOOZED, DONE, MISSED]) {
    assert.equal(pictureOfItem(item(status)), `reminder_${status}`);
  }
});

test("every status has a picture", () => {
  for (const status of EVERY_STATUS) assert.ok(hasIcon(pictureOfItem(item(status))), status);
});
