// The box "Tell it what to remember": a sentence goes to the assistant, and the conversation
// that follows is shown under it.
//
// The conversation is the server's. This file only shows it, and sends what the person types
// or presses. So every open page shows the same conversation, and any of them can answer it.

import { followConversation, sendPressedButton, sendSentence } from "../../common/assistant_requests.js";
import { isOver, secondsInWords, waitsForYesOrNo, whatToShow } from "../../common/assistant_words.js";
import { el } from "../../common/dom.js";
import { icon } from "../../common/icons.js";
import { showToast } from "../../common/toast.js";

const RESULT_STAYS_FOR_MS = 15000;

/**
 * elements: { input, sendButton, microphoneButton, conversation }. The last one is the empty
 *           part of the box in which the conversation is shown.
 * Returns { onNews(name, details) }: hand it the live channel's news.
 */
export function setUpAssistantCard({ elements }) {
  const { input, sendButton, microphoneButton } = elements;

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

  const following = followConversation({
    onChange(conversation, justOpened) {
      clearTimeout(hideTimer);
      // A page that was just opened does not show the result of an hour ago.
      const shown = justOpened && isOver(conversation) ? null : whatToShow(conversation);
      elements.conversation.hidden = shown === null;
      elements.conversation.dataset.stage = conversation.stage;
      if (shown === null) return;

      // textContent, never HTML: what was said is shown as it was said, whatever is in it.
      heardLine.textContent = shown.heard;
      messageLine.textContent = shown.message;
      buttonsRow.replaceChildren(...shown.buttons.map((button) => makeButton(button, conversation.revision)));
      if (isOver(conversation)) {
        hideTimer = setTimeout(() => { elements.conversation.hidden = true; }, RESULT_STAYS_FOR_MS);
      }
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
    button.addEventListener("click", () => exchange(() => sendPressedButton(name, revision)));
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

  async function sendWhatIsTyped() {
    const typed = input.value;
    input.focus();
    if (typed.trim() === "") return;
    const current = following.latest();
    const question = current && waitsForYesOrNo(current) ? current.revision : null;
    const wasTaken = await exchange(() => sendSentence(typed, question));
    // What could not be sent stays in the box, and so does what was typed in the meantime.
    if (wasTaken && input.value === typed) input.value = "";
  }

  sendButton.addEventListener("click", sendWhatIsTyped);
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.isComposing) sendWhatIsTyped();
  });
  microphoneButton.append(icon("microphone"));
  microphoneButton.addEventListener("click", () => {
    showToast("The microphone is not built yet. Type your sentence for now.");
  });

  return { onNews: following.onNews };
}
