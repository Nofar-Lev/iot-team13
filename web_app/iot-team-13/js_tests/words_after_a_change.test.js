// Tests for what the card says after a reminder was added, changed or removed
// (home/reminders/words_after_a_change.js).
// Run with:  node --test   (from the app's folder, web_app/iot-team-13)

import assert from "node:assert/strict";
import { test } from "node:test";

import { ADDED, CHANGED, CLEARED, ONLY_TODAY, REMOVED, wordsAfter } from "../static/js/home/reminders/words_after_a_change.js";

const CONNECTED = true;
const AWAY = false;

test("with the device connected, the card says what was done", () => {
  assert.equal(wordsAfter(ADDED, CONNECTED), "Reminder added.");
  assert.equal(wordsAfter(CHANGED, CONNECTED), "Reminder changed.");
  assert.equal(wordsAfter(REMOVED, CONNECTED), "Reminder removed.");
  assert.equal(wordsAfter(ONLY_TODAY, CONNECTED), "Removed from today. It is back tomorrow.");
});

test("clearing a passed item says nothing while the device is connected", () => {
  assert.equal(wordsAfter(CLEARED, CONNECTED), null);
});

test("with the device away, a saved reminder is said to be waiting for it", () => {
  assert.equal(wordsAfter(ADDED, AWAY), "Saved. The device will get it when it reconnects.");
  assert.equal(wordsAfter(CHANGED, AWAY), "Saved. The device will get it when it reconnects.");
});

test("with the device away, a removed reminder is said to be on the device still", () => {
  assert.equal(wordsAfter(REMOVED, AWAY), "Removed. The device still has it until it reconnects.");
});

test("with the device away, what was taken out of today is said to follow later", () => {
  assert.equal(wordsAfter(ONLY_TODAY, AWAY), "Removed from today. The device will follow when it reconnects.");
  assert.equal(wordsAfter(CLEARED, AWAY), "Cleared from today. The device will follow when it reconnects.");
});

test("every sentence about a device that is away names the device", () => {
  for (const what of [ADDED, CHANGED, REMOVED, ONLY_TODAY, CLEARED]) {
    assert.match(wordsAfter(what, AWAY), /the device/i);
  }
});

test("something that is not one of the changes has no words", () => {
  assert.equal(wordsAfter("something else", CONNECTED), null);
  assert.equal(wordsAfter("something else", AWAY), null);
});
