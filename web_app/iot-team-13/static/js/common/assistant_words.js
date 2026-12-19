// What a page shows at each stage of the assistant's conversation.
//
// The stages are the server's (server/assistant_conversation.py). This file has no page
// elements in it: it says what to show. The home page's box (home/assistant/assistant_card.js)
// and the device's Voice page (device/voice_page.js) show it.

const YES_AND_NO = [
  { name: "yes", label: "Yes", isMain: true },
  { name: "no", label: "No", isMain: false },
];
const CANCEL = [{ name: "cancel", label: "Cancel", isMain: false }];

const OVER = ["done", "cancelled", "failed"];

/** Whether the conversation has ended, and only its result is left to show. */
export const isOver = (conversation) => OVER.includes(conversation.stage);

/** Whether the conversation waits for Yes or No. */
export const waitsForYesOrNo = (conversation) => conversation.stage === "confirming";

/**
 * conversation: as the server gives it: { revision, stage, heard, message, show, changed, seconds_left }.
 * Returns { heard, message, buttons }, or null when there is nothing to show.
 */
export function whatToShow(conversation) {
  const { stage, heard, message } = conversation;
  if (stage === "idle") return null;

  const shown = { heard: heard ? `You said: ${heard}` : "", message: message ?? "", buttons: [] };
  if (stage === "listening") {
    // With a message, it is the question that is being answered, and it stays in sight.
    if (message) shown.heard = "Listening…";
    else shown.message = "Listening…";
  }
  if (stage === "thinking") shown.message = "Thinking…";
  if (stage === "asking") shown.buttons = CANCEL;
  if (stage === "confirming") shown.buttons = YES_AND_NO;
  return shown;
}

/** "24 seconds left", "1 second left". */
export const secondsInWords = (seconds) => `${seconds} ${seconds === 1 ? "second" : "seconds"} left`;
