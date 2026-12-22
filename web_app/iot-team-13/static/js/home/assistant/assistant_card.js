// The box "Tell it what to remember": a sentence, typed or spoken, goes to the assistant, and the conversation
// that follows is shown under it.
//
// The conversation is the server's. This file only shows it, and sends what the person types
// or presses. So every open page shows the same conversation, and any of them can answer it.

import { followConversation, sendListening, sendPressedButton, sendSentence } from "../../common/assistant_requests.js";
import { isOver, secondsInWords, waitsForYesOrNo, whatToShow } from "../../common/assistant_words.js";
import { el } from "../../common/dom.js";
import { keepToEnglish } from "../../common/english_only.js";
import { icon } from "../../common/icons.js";
import { showToast } from "../../common/toast.js";
import { createListening } from "./listening.js";

const RESULT_STAYS_FOR_MS = 15000;
const DONE = { name: "done", label: "Done", isMain: false };

/**
 * elements: { input, problem, sendButton, microphoneButton, conversation }. "problem" is the
 *           line under the box. "conversation" is the empty part in which the conversation
 *           is shown.
 * Returns { onNews(name, details) }: hand it the live channel's news.
 */
export function setUpAssistantCard({ elements }) {
  const { input, sendButton, microphoneButton } = elements;

  // The device shows what was said, so what it cannot show is erased as it is typed, and the
  // line under the box says why.
  keepToEnglish(input, (sentence) => {
    elements.problem.textContent = sentence ?? "";
    elements.problem.hidden = !sentence;
  });

  const heardLine = el("p", "assistant-conversation__heard");
  const messageLine = el("p", "assistant-conversation__message");
  const buttonsRow = el("div", "assistant-conversation__buttons");
  const secondsLeft = el("span", "assistant-conversation__seconds");
  // A screen reader says a new message by itself. The seconds are outside that part, or it
  // would read them out every second.
  const words = el("div");
  words.setAttribute("role", "status");
  words.append(heardLine, messageLine);
  const answerRow = el("div", "assistant-conversation__answer");
  answerRow.append(buttonsRow, secondsLeft);
  elements.conversation.append(words, answerRow);

  let hideTimer = null;
  const hide = () => {
    elements.conversation.hidden = true;
    isTakingPart = false;
  };

  // ---- Keeping the conversation in sight ---------------------------------------------------------
  //
  // The conversation opens under the box and grows: what was heard, then the question, then its
  // buttons. On a phone that is below the edge of the screen, and the person would have to
  // scroll after every step to see what was answered.
  //
  // So for the person who is taking part here (who typed, spoke or pressed a button on this
  // page), the page follows the conversation and stays with it: at each step, and whenever
  // something else on the page changes size, as the list of reminders does after a Yes. A page
  // that is only looking on is never moved.
  let isTakingPart = false;

  function keepInSight() {
    if (!isTakingPart || elements.conversation.hidden) return;
    // "nearest": the least movement that shows all of it, and none when it is in sight already.
    const calmly = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    elements.conversation.scrollIntoView({ block: "nearest", behavior: calmly ? "auto" : "smooth" });
  }
  new ResizeObserver(keepInSight).observe(document.body);

  const following = followConversation({
    onChange(conversation, justOpened) {
      clearTimeout(hideTimer);
      // A page that was just opened does not show the result of an hour ago.
      const shown = justOpened && isOver(conversation) ? null : whatToShow(conversation);
      elements.conversation.hidden = shown === null;
      elements.conversation.dataset.stage = conversation.stage;
      if (shown === null) {
        isTakingPart = false;
        return;
      }

      // textContent, never HTML: what was said is shown as it was said, whatever is in it.
      heardLine.textContent = shown.heard;
      messageLine.textContent = shown.message;
      // An answer, or a problem, stays until the person has read it, as on the device. What
      // became of a command is seen in the list, so it goes away by itself.
      const isToBeRead = isOver(conversation) && conversation.stage !== "cancelled" && !conversation.changed;
      const buttons = isToBeRead ? [DONE] : shown.buttons;
      buttonsRow.replaceChildren(...buttons.map((button) => makeButton(button, conversation.revision)));
      if (isOver(conversation) && !isToBeRead) hideTimer = setTimeout(hide, RESULT_STAYS_FOR_MS);
      // Once the browser has laid the new lines out.
      requestAnimationFrame(keepInSight);
    },
    onSeconds(seconds) {
      secondsLeft.hidden = seconds === null;
      if (seconds !== null) secondsLeft.textContent = secondsInWords(seconds);
    },
  });

  /** revision: of the question the button is drawn for, not of whatever is there later. */
  function makeButton({ name, label, isMain }, revision) {
    const button = el("button", isMain ? "button button--primary" : "button", label);
    button.type = "button";
    button.dataset.answer = name;
    button.addEventListener("click", () => {
      if (name === DONE.name) hide();   // on this page only: someone may still be reading on another
      else {
        isTakingPart = true;
        exchange(() => sendPressedButton(name, revision));
      }
    });
    return button;
  }

  /** Send one thing. Answers whether it was taken. */
  async function exchange(request) {
    sendButton.disabled = true;
    const { ok, problem } = await following.send(request);
    sendButton.disabled = false;
    if (problem) showToast(problem, "problem");
    return ok;
  }

  async function sendWhatIsInTheBox() {
    const typed = input.value;
    if (typed.trim() === "") return;
    isTakingPart = true;
    const current = following.latest();
    const question = current && waitsForYesOrNo(current) ? current.revision : null;
    const wasTaken = await exchange(() => sendSentence(typed, question));
    // What could not be sent stays in the box, and so does what was typed in the meantime.
    if (wasTaken && input.value === typed) input.value = "";
  }

  async function sendWhatIsTyped() {
    input.focus();
    listening.drop();   // typed and sent while the microphone was on
    showListening(false);
    await toldTheServer;
    await sendWhatIsInTheBox();
  }

  // ---- The microphone ----------------------------------------------------------------------------

  let typedBefore = "";
  // The server is told that the microphone is on, so that the device says "Listening…" too.
  // What was said is sent only after that has arrived: the other way round, the news of the
  // microphone would wipe out the sentence.
  let toldTheServer = Promise.resolve();

  function showListening(isOn) {
    microphoneButton.classList.toggle("icon-button--listening", isOn);
    microphoneButton.setAttribute("aria-label", isOn ? "Stop listening" : "Say it");
  }

  const listening = createListening({
    onStart() {
      isTakingPart = true;
      typedBefore = input.value;
      showListening(true);
      toldTheServer = following.send(() => sendListening(true));
    },
    onWords(text) {
      input.value = text;
    },
    async onSentence(text) {
      showListening(false);
      input.value = text;
      await toldTheServer;
      await sendWhatIsInTheBox();   // no focus: on a phone it would open the keyboard
    },
    async onNothing(problem) {
      const wasOn = microphoneButton.classList.contains("icon-button--listening");
      showListening(false);
      showToast(problem, "problem");
      if (!wasOn) return;
      input.value = typedBefore;
      await toldTheServer;
      await following.send(() => sendListening(false));
    },
  });

  sendButton.addEventListener("click", sendWhatIsTyped);
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.isComposing) sendWhatIsTyped();
  });
  microphoneButton.append(icon("microphone"));
  microphoneButton.addEventListener("click", listening.press);

  return { onNews: following.onNews };
}
