// The Voice page of the device: what was heard, the question or the result, and the buttons.
//
// It is always the last page, and is not part of the saved layout. This file draws it;
// where_to_go.js says when it opens and when it is left, and device_main.js does that.
//
// A long text is scrolled with a finger, up and down. Sideways is a swipe to another page, here
// as everywhere on the device.

import { secondsInWords, whatToShow } from "../common/assistant_words.js";
import { el } from "../common/dom.js";

const NOTHING_HAPPENING = {
  heard: "", message: "Type what to remember on the website, and it shows here.", buttons: [],
};
const DONE = { name: "done", label: "Done", isMain: true };

/**
 * onAnswer(name, revision): Yes, No or Cancel was pressed, for the question with this revision.
 * onDone():                 the person has finished reading.
 * Returns { element, show(conversation, { hasDone }), showSeconds(seconds), showProblem(text) }.
 * show(null) says what the page is for.
 */
export function createVoicePage({ onAnswer, onDone }) {
  const page = el("section", "voice-page");
  const text = el("div", "voice-page__text");
  const heardLine = el("p", "voice-page__heard");
  const messageLine = el("p", "voice-page__message");
  const problemLine = el("p", "voice-page__problem");
  const buttonsRow = el("div", "voice-page__buttons");
  const secondsLeft = el("p", "voice-page__seconds");
  text.append(heardLine, messageLine);
  text.setAttribute("role", "status");
  text.tabIndex = 0;   // so that the arrow keys can scroll it too
  page.append(text, problemLine, buttonsRow, secondsLeft);

  // The text fades out at the bottom while there is more of it below.
  function markWhetherThereIsMore() {
    text.classList.toggle("voice-page__text--has-more", text.scrollHeight - text.scrollTop - text.clientHeight > 4);
  }
  text.addEventListener("scroll", markWhetherThereIsMore);
  // Also called when the page comes into sight: a hidden page has no heights to compare.
  new ResizeObserver(markWhetherThereIsMore).observe(text);

  // A press on a button is not the beginning of a swipe, nor a tap on the edge of the display.
  buttonsRow.addEventListener("pointerdown", (event) => event.stopPropagation());

  function makeButton({ name, label, isMain }, revision) {
    const button = el("button", `voice-page__button${isMain ? " voice-page__button--main" : ""}`, label);
    button.type = "button";
    button.dataset.answer = name;
    button.addEventListener("click", () => (name === DONE.name ? onDone() : onAnswer(name, revision)));
    return button;
  }

  function show(conversation, { hasDone = false } = {}) {
    const shown = (conversation && whatToShow(conversation)) ?? NOTHING_HAPPENING;
    page.dataset.stage = conversation?.stage ?? "idle";
    heardLine.textContent = shown.heard;
    messageLine.textContent = shown.message;
    buttonsRow.replaceChildren(
      ...[...shown.buttons, ...(hasDone ? [DONE] : [])].map((button) => makeButton(button, conversation?.revision)));
    showProblem(null);
    text.scrollTop = 0;
    markWhetherThereIsMore();
  }

  function showProblem(problem) {
    problemLine.hidden = !problem;
    problemLine.textContent = problem ?? "";
  }

  function showSeconds(seconds) {
    secondsLeft.hidden = seconds === null;
    secondsLeft.textContent = seconds === null ? "" : secondsInWords(seconds);
  }

  show(null);
  showSeconds(null);
  return { element: page, show, showSeconds, showProblem };
}
