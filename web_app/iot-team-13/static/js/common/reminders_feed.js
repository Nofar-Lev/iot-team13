// A page's copy of the reminders, kept up to date.
//
// Every page that shows reminders has one feed: the home page's card reads all of it, and the
// display's widget (on the device page, in the home page's picture of the display, in the
// editors) reads today's items from it. So a page asks the server once, however many of its
// parts show reminders, and all of them change together.
//
// The feed asks the server:
//   - when it is made;
//   - when the server's answer stops being true by itself: the server says how long that is
//     (until the next item's time passes, or the day ends), so an item turns to "missed" and
//     the list starts fresh at midnight with nobody touching the page;
//   - when the live channel says the reminders changed, or connects again after a break;
//   - when the live channel says that the device connected or went away, or that the device
//     said which reminders it has: the answer also says what the device lacks;
//   - when the page comes back to the front: a phone puts a page to sleep, timers included;
//   - when a part of the page asks it to, after making a change itself.

import { oneAtATime } from "./one_at_a_time.js";
import { fetchReminders } from "./server_api.js";

// After the server could not be reached, the feed tries again this often.
const TRY_AGAIN_SECONDS = 15;

/**
 * Returns:
 *   latest()        the server's last answer (see the server's reminders_api.py), or null
 *                   before the first one
 *   todaysItems()   today's items from that answer, or null before the first one
 *   subscribe(onAnswer, onCouldNotLoad)
 *                   onAnswer(answer) is called with every answer, and at once if there is one
 *                   already. onCouldNotLoad() is called when the server could not be reached
 *                   and there is still nothing to show.
 *   refresh()       ask the server now
 *   onNews(name, details)   hand it the live channel's news
 */
export function createRemindersFeed() {
  let latest = null;
  let nextAsk = null;
  const answerListeners = [];
  const couldNotLoadListeners = [];

  function askAgainIn(seconds) {
    clearTimeout(nextAsk);
    nextAsk = setTimeout(refresh, seconds * 1000);
  }

  // One fetch at a time: a page's own change and the news about it arrive a moment apart,
  // and two answers that crossed could leave the older one on the screen.
  const refresh = oneAtATime(async () => {
    try {
      latest = await fetchReminders();
      for (const listener of answerListeners) listener(latest);
      askAgainIn(latest.ask_again_in_seconds);
    } catch (problem) {
      console.error(problem);
      // What the page has stays. Only a page that has nothing yet is told.
      if (latest === null) {
        for (const listener of couldNotLoadListeners) listener();
      }
      askAgainIn(TRY_AGAIN_SECONDS);
    }
  });

  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") refresh();
  });

  refresh();

  return {
    latest: () => latest,
    todaysItems: () => (latest ? latest.today : null),

    subscribe(onAnswer, onCouldNotLoad = () => {}) {
      answerListeners.push(onAnswer);
      couldNotLoadListeners.push(onCouldNotLoad);
      if (latest !== null) onAnswer(latest);
    },

    refresh,

    onNews(name, details) {
      // "hello" comes when the channel connects, also after it was lost for a while: whatever
      // was announced meanwhile was missed, so the feed asks.
      if (name === "hello") refresh();
      // A page's own changes are announced too. It has them already, and need not ask.
      if (name === "reminders" && (latest === null || details.revision !== latest.revision)) refresh();
      // What the device lacks depends on whether it is connected, and on what it says it has.
      if (name === "display") refresh();
      if (name === "device_reminders" && (latest === null || details.has_up_to !== latest.device.has_up_to)) refresh();
    },
  };
}
