// The microphone: from speech to text.
//
// The browser does the work (the "Web Speech API"): it records, and has the speech turned into
// text. Chrome sends the audio to Google for it. Nothing is recorded or kept here.
//
// When the person has finished is decided here. The browser would decide it at the first short
// pause, and cut off "remind me to do sport every day... at 5 am" in the middle.
//
// Browsers allow the microphone only on a secure page: an https address, or localhost.

// This long with no new words means that they have finished. Shorter cuts people off while they
// think; longer makes every command wait.
const SILENCE_THAT_MEANS_FINISHED_MS = 1500;
const LONGEST_LISTENING_MS = 20000;

// The stand-in brain knows only English sentences (server/assistant_brain.py).
const LANGUAGE = "en-US";

const TYPE_INSTEAD = "Type your sentence for now.";
const NOTHING_HEARD = "Nothing was heard. Press the microphone and try again.";
// The names of the problems are the browser's.
const PROBLEMS = {
  "not-allowed": "The microphone is blocked. Allow it for this page in the browser, and try again.",
  "service-not-allowed": `This browser does not allow speech recognition. ${TYPE_INSTEAD}`,
  "audio-capture": `No microphone was found. ${TYPE_INSTEAD}`,
  "no-speech": NOTHING_HEARD,
  network: `The browser's speech service could not be reached. ${TYPE_INSTEAD}`,
};

/**
 * onStart():          the browser is listening now (the person has allowed it).
 * onWords(text):      what was understood so far; it can still change while they speak.
 * onSentence(text):   they stopped speaking, and this is what they said.
 * onNothing(problem): it ended with no sentence; problem is a sentence that says why.
 *
 * After onStart, exactly one of the last two is called, unless drop() was.
 *
 * Returns:
 *   press()   the button: start listening, or finish now with what was heard
 *   drop()    stop, and forget what was heard
 */
export function createListening({ onStart, onWords, onSentence, onNothing }) {
  let recognition = null;   // the one that is running
  let silenceTimer = null;
  let longestTimer = null;

  function stopTheTimers() {
    clearTimeout(silenceTimer);
    clearTimeout(longestTimer);
  }

  function press() {
    if (recognition) {
      recognition.stop();   // it still ends in the usual way, with what was heard
      return;
    }
    if (!window.isSecureContext) {
      onNothing(`The microphone works only at an address that starts with https. ${TYPE_INSTEAD}`);
      return;
    }
    const Recognition = window.SpeechRecognition ?? window.webkitSpeechRecognition;
    if (!Recognition) {
      onNothing(`This browser cannot turn speech into text. Try Chrome or Edge. ${TYPE_INSTEAD}`);
      return;
    }

    const mine = new Recognition();
    let heard = "";
    let problem = null;
    mine.lang = LANGUAGE;
    mine.interimResults = true;   // the words as they come, and not only at the end
    mine.continuous = true;       // it goes on after a pause

    // What a recognition that was dropped still says is not listened to.
    const ifStillWanted = (act) => (event) => { if (recognition === mine) act(event); };
    mine.onstart = ifStillWanted(() => {
      longestTimer = setTimeout(() => mine.stop(), LONGEST_LISTENING_MS);
      onStart();
    });
    mine.onresult = ifStillWanted((event) => {
      // One part for every stretch of speech between two pauses.
      heard = [...event.results].map((result) => result[0].transcript.trim()).filter(Boolean).join(" ");
      onWords(heard);
      clearTimeout(silenceTimer);
      silenceTimer = setTimeout(() => mine.stop(), SILENCE_THAT_MEANS_FINISHED_MS);
    });
    mine.onerror = ifStillWanted((event) => {
      problem = PROBLEMS[event.error] ?? `The microphone did not work. ${TYPE_INSTEAD}`;
    });
    mine.onend = ifStillWanted(() => {
      stopTheTimers();
      recognition = null;
      if (problem || !heard) onNothing(problem ?? NOTHING_HEARD);
      else onSentence(heard);
    });
    recognition = mine;
    mine.start();
  }

  function drop() {
    const dropped = recognition;
    recognition = null;
    stopTheTimers();
    dropped?.abort();
  }

  return { press, drop };
}
