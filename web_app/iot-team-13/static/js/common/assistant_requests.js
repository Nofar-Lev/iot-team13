// The assistant's conversation: asking the server about it, moving it on
// (server/assistant_api.py), and following it as it changes. The home page's box and the
// device's Voice page both use this file, so they always agree.
//
// The addresses are relative, like every address in the app (see common/server_api.js).

const COULD_NOT_SEND = "The assistant could not be reached. Check the connection and try again.";

// Each request answers one of:
//   { ok: true, conversation }                 the conversation as it is now
//   { ok: false, problem, conversation }       it was refused; the problem is a sentence, and
//                                              the conversation is there if the server sent it
// Anything else (the server cannot be reached, or fails) is thrown as an error.
async function ask(address, options) {
  const answer = await fetch(address, options);
  if (answer.ok) return { ok: true, conversation: await answer.json() };
  if (answer.status === 400 || answer.status === 409) {
    const refusal = await answer.json();
    return { ok: false, problem: refusal.errors.join(" "), conversation: refusal.conversation ?? null };
  }
  throw new Error(`The server answered ${answer.status} for ${address}`);
}

const send = (address, body) => ask(address, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

const fetchConversation = () => ask("api/assistant", { cache: "no-store" });

/** revision: of the Yes-or-No question that is on the page, if there is one. A typed "yes" is about that one. */
export const sendSentence = (text, revision = null) =>
  send("api/assistant", revision === null ? { text } : { text, revision });

/** The microphone was switched on, or off again with nothing heard. */
export const sendListening = (isOn) => send("api/assistant/listening", { on: isOn });

/** name: the button that was pressed (assistant_words.js). revision: of the question it was drawn for. */
export const sendPressedButton = (name, revision) =>
  (name === "cancel" ? sendSentence("cancel") : send("api/assistant/answer", { yes: name === "yes", revision }));

/**
 * Follow the conversation.
 *
 * onChange(conversation, justOpened): it is another one than before. justOpened: the page did
 *     not see it happen; it was just opened, or was disconnected for a while.
 * onSeconds(seconds): how many seconds are left to answer, once a second. null: no limit, or
 *     none to show: nobody should feel hurried while they speak.
 *
 * Returns:
 *   latest()               the conversation as this page knows it, or null
 *   onNews(name, details)  hand it the live channel's news
 *   send(request)          send something (one of those above, as a function), and take in
 *                          what the conversation has become. Answers { ok, problem }
 */
export function followConversation({ onChange, onSeconds }) {
  let current = null;
  let beforeTheBreak = null;   // what was known when the connection was made again
  let everySecond = null;
  let isSending = false;

  function take(conversation, justOpened = false) {
    // An answer and the news about it arrive in any order. The older of two is dropped.
    if (current && conversation.revision < current.revision) return;
    const before = current ?? beforeTheBreak;
    const isNew = !before || conversation.revision !== before.revision || conversation.stage !== before.stage;
    current = conversation;
    beforeTheBreak = null;
    if (isNew) onChange(conversation, justOpened);
    followTheTime();
  }

  function followTheTime() {
    clearInterval(everySecond);
    if (current.seconds_left === null) {
      onSeconds(null);
      return;
    }
    // At least one second, so that a page never asks the server again and again at the very end.
    const deadline = Date.now() + Math.max(1, current.seconds_left) * 1000;
    const tick = () => {
      const seconds = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
      onSeconds(current.stage === "listening" ? null : seconds);
      if (seconds === 0) {
        clearInterval(everySecond);
        catchUp(false);   // the server says what became of it
      }
    };
    everySecond = setInterval(tick, 1000);
    tick();
  }

  async function catchUp(justOpened) {
    try {
      take((await fetchConversation()).conversation, justOpened);
    } catch (problem) {
      console.error(problem);   // the live channel says hello when the server is back
    }
  }

  return {
    latest: () => current,

    onNews(name, details) {
      if (name === "assistant") take(details);
      if (name === "hello") {
        // Connected, or connected again. The server may have been restarted, and then its
        // revisions begin again from 0, so a lower one is not an older one this time.
        beforeTheBreak = current ?? beforeTheBreak;
        current = null;
        catchUp(true);
      }
    },

    async send(request) {
      if (isSending) return { ok: false, problem: null };   // pressed twice: the first is on its way
      isSending = true;
      try {
        const answer = await request();
        if (answer.conversation) take(answer.conversation);
        return { ok: answer.ok, problem: answer.problem ?? null };
      } catch (problem) {
        console.error(problem);
        return { ok: false, problem: COULD_NOT_SEND };
      } finally {
        isSending = false;
      }
    },
  };
}
