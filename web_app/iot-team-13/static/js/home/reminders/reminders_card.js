// The reminders card of the home page: today's items, and under them, folded shut, the
// reminders of the other days.
//
// The card shows what the server has. The server works out both lists, on the display's own
// clock, and says how long its answer stays true (until the next item's time passes, or the
// day ends). The card asks again when that time is up, so an item turns to "Missed" and the
// list starts fresh at midnight with nobody touching the page.

import { fetchReminders } from "../../common/server_api.js";
import { otherDaysRow, todaysRow } from "./reminder_rows.js";
import { icon } from "../../common/icons.js";
import { el } from "../../common/dom.js";
import { todaysSummary } from "./todays_summary.js";
import { whenSentence } from "./when_sentence.js";

// After the server could not be reached, the card tries again this often.
const TRY_AGAIN_SECONDS = 15;

/**
 * catalog:  the reminder catalog (api/reminder-catalog).
 * elements: the parts of the card that are already in the page: { card, summary, todaysList,
 *           fold, otherDaysList }.
 */
export function setUpRemindersCard({ catalog, elements }) {
  const { card, summary, todaysList, fold, otherDaysList } = elements;

  let otherDaysAreUnfolded = false;
  let howManyOtherDays = 0;
  let nextAsk = null;

  // --- The fold over the other days -----------------------------------------------------------

  function showFold() {
    fold.hidden = howManyOtherDays === 0;
    fold.setAttribute("aria-expanded", String(otherDaysAreUnfolded));
    fold.replaceChildren(
      icon(otherDaysAreUnfolded ? "down" : "forward"),
      el("span", "", "On other days"),
      el("span", "reminders-fold__count", `(${howManyOtherDays})`),
    );
    otherDaysList.hidden = howManyOtherDays === 0 || !otherDaysAreUnfolded;
  }

  fold.addEventListener("click", () => {
    otherDaysAreUnfolded = !otherDaysAreUnfolded;
    showFold();
  });

  // --- Showing what the server has --------------------------------------------------------------

  function show(answer) {
    summary.textContent = todaysSummary(answer.today, answer.reminders.length);

    todaysList.replaceChildren(...answer.today.map(todaysRow));
    todaysList.hidden = answer.today.length === 0;

    otherDaysList.replaceChildren(
      ...answer.other_days.map((reminder) => otherDaysRow(reminder, whenSentence(reminder, catalog, answer.date))),
    );
    howManyOtherDays = answer.other_days.length;
    showFold();

    // For whoever looks at the page from outside (the tests): what is shown, and of which day.
    card.dataset.revision = String(answer.revision);
    card.dataset.date = answer.date;
    card.dataset.state = "shown";
  }

  function askAgainIn(seconds) {
    clearTimeout(nextAsk);
    nextAsk = setTimeout(showWhatTheServerHas, seconds * 1000);
  }

  async function showWhatTheServerHas() {
    try {
      const answer = await fetchReminders();
      show(answer);
      askAgainIn(answer.ask_again_in_seconds);
    } catch (problem) {
      console.error(problem);
      // What was shown stays; only a card that has nothing yet says that it could not load.
      if (card.dataset.state !== "shown") {
        summary.textContent = "The reminders could not be loaded. Trying again.";
        card.dataset.state = "not-loaded";
      }
      askAgainIn(TRY_AGAIN_SECONDS);
    }
  }

  // A phone puts a page to sleep when it is not in front, timers included. When the page is
  // looked at again, it asks at once, so it never shows yesterday's list.
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") showWhatTheServerHas();
  });

  showFold();
  return showWhatTheServerHas();
}
