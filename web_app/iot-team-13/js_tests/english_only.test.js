// Tests for what the device can show of a text that was typed.
// Run with:  node --test   (from the app's folder, web_app/iot-team-13)

import assert from "node:assert/strict";
import { test } from "node:test";

import { ENGLISH_ONLY, onlyWhatCanBeShown } from "../static/js/common/english_only.js";

const shown = (text) => onlyWhatCanBeShown(text).text;
const wasErased = (text) => onlyWhatCanBeShown(text).wasErased;

test("English letters, digits and the signs of a keyboard stay as they are", () => {
  for (const text of ["Take my pills", "CALL MOM", "Pay 50% of bill #3 (now)!", "~`@$^&*_+-=[]{}<>;:,.?/\\|", "0123456789", ""]) {
    assert.equal(shown(text), text);
    assert.equal(wasErased(text), false);
  }
});

test("other letters and pictures are erased, and that is said", () => {
  assert.deepEqual(onlyWhatCanBeShown("\u05db\u05d3\u05d5\u05e8\u05d9\u05dd"), { text: "", wasErased: true });      // Hebrew
  assert.deepEqual(onlyWhatCanBeShown("Call \u05d0\u05de\u05d0 now"), { text: "Call  now", wasErased: true });
  assert.deepEqual(onlyWhatCanBeShown("Caf\u00e9"), { text: "Caf", wasErased: true });
  assert.deepEqual(onlyWhatCanBeShown("Call mom \u{1F4DE}"), { text: "Call mom ", wasErased: true });       // an emoji
  assert.deepEqual(onlyWhatCanBeShown("a\tb"), { text: "ab", wasErased: true });                          // a tab
});

test("the signs a phone puts in by itself become the signs of a keyboard, and nothing counts as erased", () => {
  assert.deepEqual(onlyWhatCanBeShown("Mom\u2019s birthday"), { text: "Mom's birthday", wasErased: false });
  assert.equal(shown("\u2018Quiet\u2019 hour"), "'Quiet' hour");
  assert.equal(shown("Say \u201chi\u201d"), 'Say "hi"');
  assert.equal(shown("Nine \u2013 ten \u2014 eleven"), "Nine - ten - eleven");
  assert.equal(shown("Wait\u2026"), "Wait...");
  assert.equal(shown("Call\u00a0mom"), "Call mom");
});

test("the sentence under a box is the server's sentence", () => {
  assert.equal(ENGLISH_ONLY, "English letters, numbers and signs only.");
});
