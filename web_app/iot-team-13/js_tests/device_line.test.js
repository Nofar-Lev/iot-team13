// Tests for the line that says what the device does not have yet (home/reminders/device_line.js).
// Run with:  node --test   (from the app's folder, web_app/iot-team-13)

import assert from "node:assert/strict";
import { test } from "node:test";

import { SENDING, WAITING, deviceLine } from "../static/js/home/reminders/device_line.js";

const device = (connected, changesWaiting) => ({
  connected, has_up_to: null, changes_waiting: changesWaiting, waiting_reminder_ids: [],
});

test("when the device has everything there is no line, connected or not", () => {
  assert.equal(deviceLine(device(true, 0)), null);
  assert.equal(deviceLine(device(false, 0)), null);
});

test("changes for a device that is away wait for it to reconnect", () => {
  assert.deepEqual(deviceLine(device(false, 2)), { kind: WAITING, words: "2 changes waiting for the device to reconnect" });
  assert.deepEqual(deviceLine(device(false, 17)), { kind: WAITING, words: "17 changes waiting for the device to reconnect" });
});

test("one change is said as one", () => {
  assert.equal(deviceLine(device(false, 1)).words, "1 change waiting for the device to reconnect");
  assert.equal(deviceLine(device(true, 1)).words, "Sending 1 change to the device");
});

test("changes for a device that is connected are on their way", () => {
  assert.deepEqual(deviceLine(device(true, 3)), { kind: SENDING, words: "Sending 3 changes to the device" });
});
