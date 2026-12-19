// Tests for what a page shows at each stage of the conversation.
// Run with:  node --test   (from the app's folder, web_app/iot-team-13)

import assert from "node:assert/strict";
import { test } from "node:test";

import { isOver, secondsInWords, whatToShow } from "../static/js/common/assistant_words.js";

const conversation = (stage, more = {}) => ({
  revision: 3, stage, heard: "remind me to stretch", message: null, show: null, seconds_left: null, ...more,
});
const buttonsAt = (stage) => whatToShow(conversation(stage)).buttons.map((button) => button.name);

test("nothing is shown when nothing is happening", () => {
  assert.equal(whatToShow(conversation("idle", { heard: null })), null);
});

test("the stages with no message of their own say what is happening", () => {
  assert.equal(whatToShow(conversation("listening", { heard: null })).message, "Listening…");
  assert.equal(whatToShow(conversation("thinking")).message, "Thinking…");
});

test("the question that is being answered stays in sight while listening", () => {
  const shown = whatToShow(conversation("listening", { heard: null, message: "At what time?" }));
  assert.deepEqual([shown.heard, shown.message], ["Listening…", "At what time?"]);
});

test("what was heard and the server's message are shown as they are", () => {
  const shown = whatToShow(conversation("confirming", { message: "Add reminder?" }));
  assert.equal(shown.heard, "You said: remind me to stretch");
  assert.equal(shown.message, "Add reminder?");
});

test("only a confirmation has Yes and No, and only a question has Cancel", () => {
  assert.deepEqual(buttonsAt("confirming"), ["yes", "no"]);
  assert.deepEqual(buttonsAt("asking"), ["cancel"]);
  for (const stage of ["listening", "thinking", "done", "cancelled", "failed"]) assert.deepEqual(buttonsAt(stage), []);
});

test("done, cancelled and failed are over", () => {
  const stages = ["idle", "listening", "thinking", "asking", "confirming", "done", "cancelled", "failed"];
  assert.deepEqual(stages.filter((stage) => isOver(conversation(stage))), ["done", "cancelled", "failed"]);
});

test("one second is not seconds", () => {
  assert.equal(secondsInWords(1), "1 second left");
  assert.equal(secondsInWords(30), "30 seconds left");
});
