// The reminders card of the home page: today's items, and under them, folded shut, the
// reminders of the other days. Add opens the form for a new reminder; pressing a line opens
// the form for that reminder; the small X on a line hides or removes it.
//
// The card shows what the server has. The server works out both lists, on the display's own
// clock, and says how long its answer stays true (until the next item's time passes, or the
// day ends). The card asks again when that time is up, so an item turns to "Missed" and the
// list starts fresh at midnight with nobody touching the page.
//
// It also asks again when the live channel says that the reminders changed, so a reminder
// that is added on a phone appears on a laptop's page at once. Nothing is ever "in progress"
// here that could be lost: every change is saved the moment it is made, so the rule is short,
// the card shows what the server has. A form or a question that is open stays open while
// the lists behind it change.

import { el } from "../../common/dom.js";
import { icon } from "../../common/icons.js";
import { oneAtATime } from "../../common/one_at_a_time.js";
import { fetchReminders } from "../../common/server_api.js";
import { createReminderForm } from "./reminder_form.js";
import { otherDaysRow, todaysRow } from "./reminder_rows.js";
import { createRemoving } from "./removing.js";
import { needsSecondAddButton } from "./second_add_button.js";
import { todaysSummary } from "./todays_summary.js";
import { whenSentence } from "./when_sentence.js";

// After the server could not be reached, the card tries again this often.
const TRY_AGAIN_SECONDS = 15;

/**
 * catalog:  the reminder catalog (api/reminder-catalog).
 * dialog:   the page's dialog (common/dialog.js), where the form and the questions are shown.
 * elements: the parts of the card that are already in the page: { card, summary, todaysList,
 *           fold, otherDaysList, addButton, addButtonBelow }.
 * Returns { onNews(name, details) }: what the card wants to be told from the live channel.
 */
export function setUpRemindersCard({ catalog, dialog, elements }) {
  const { card, summary, todaysList, fold, otherDaysList, addButton, addButtonBelow } = elements;

  let shown = null;                    // the server's last answer, or null before the first
  let otherDaysAreUnfolded = false;
  let nextAsk = null;

  // --- Adding and changing ----------------------------------------------------------------------

  const form = createReminderForm({ dialog, catalog, onSaved: () => showWhatTheServerHas() });

  const reminderWithId = (reminderId) => shown.reminders.find((one) => one.id === reminderId);

  function openReminder(reminderId) {
    const reminder = reminderWithId(reminderId);
    if (reminder) form.openToChange(reminder, shown.date);
  }

  // --- The small X ----------------------------------------------------------------------------

  const removing = createRemoving({ dialog, catalog, onChanged: () => showWhatTheServerHas() });

  function xOnTodaysItem(reminderId) {
    const item = shown.today.find((one) => one.reminder_id === reminderId);
    const reminder = reminderWithId(reminderId);
    if (item && reminder) removing.xOnTodaysItem(item, reminder, shown.date);
  }

  function xOnOtherDays(reminderId) {
    const reminder = reminderWithId(reminderId);
    if (reminder) removing.xOnOtherDays(reminder, shown.date);
  }

  for (const button of [addButton, addButtonBelow]) {
    button.prepend(icon("plus"));
    // Until the server has answered once, the form would not know which day it is.
    button.disabled = true;
    button.addEventListener("click", () => form.openToAdd(shown.date));
  }

  // --- The fold over the other days, and the second Add button under a long list -----------------

  function showFoldAndSecondButton() {
    const howManyOtherDays = shown ? shown.other_days.length : 0;
    const howManyToday = shown ? shown.today.length : 0;

    fold.hidden = howManyOtherDays === 0;
    fold.setAttribute("aria-expanded", String(otherDaysAreUnfolded));
    fold.replaceChildren(
      icon(otherDaysAreUnfolded ? "down" : "forward"),
      el("span", "", "On other days"),
      el("span", "reminders-fold__count", `(${howManyOtherDays})`),
    );
    otherDaysList.hidden = howManyOtherDays === 0 || !otherDaysAreUnfolded;

    addButtonBelow.hidden = !needsSecondAddButton(howManyToday, howManyOtherDays, otherDaysAreUnfolded);
  }

  fold.addEventListener("click", () => {
    otherDaysAreUnfolded = !otherDaysAreUnfolded;
    showFoldAndSecondButton();
  });

  // --- Showing what the server has --------------------------------------------------------------

  function show(answer) {
    shown = answer;
    summary.textContent = todaysSummary(answer.today, answer.reminders.length);

    todaysList.replaceChildren(
      ...answer.today.map((item) => todaysRow(item, { onOpen: openReminder, onX: xOnTodaysItem })),
    );
    todaysList.hidden = answer.today.length === 0;

    otherDaysList.replaceChildren(...answer.other_days.map((reminder) => otherDaysRow(
      reminder, whenSentence(reminder, catalog, answer.date), { onOpen: openReminder, onX: xOnOtherDays },
    )));
    showFoldAndSecondButton();
    addButton.disabled = false;
    addButtonBelow.disabled = false;

    // For whoever looks at the page from outside (the tests): what is shown, and of which day.
    card.dataset.revision = String(answer.revision);
    card.dataset.date = answer.date;
    card.dataset.state = "shown";
  }

  function askAgainIn(seconds) {
    clearTimeout(nextAsk);
    nextAsk = setTimeout(showWhatTheServerHas, seconds * 1000);
  }

  // One fetch at a time: the page's own change and the news about it arrive a moment apart,
  // and two answers that crossed could leave the older one on the screen.
  const showWhatTheServerHas = oneAtATime(async () => {
    try {
      const answer = await fetchReminders();
      show(answer);
      askAgainIn(answer.ask_again_in_seconds);
    } catch (problem) {
      console.error(problem);
      // What was shown stays; only a card that has nothing yet says that it could not load.
      if (shown === null) {
        summary.textContent = "The reminders could not be loaded. Trying again.";
        card.dataset.state = "not-loaded";
      }
      askAgainIn(TRY_AGAIN_SECONDS);
    }
  });

  // A phone puts a page to sleep when it is not in front, timers included. When the page is
  // looked at again, it asks at once, so it never shows yesterday's list.
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") showWhatTheServerHas();
  });

  showFoldAndSecondButton();
  showWhatTheServerHas();

  return {
    onNews(name, details) {
      // "hello" comes when the channel connects, also after it was lost for a while: whatever
      // was announced meanwhile was missed, so the card asks.
      if (name === "hello") showWhatTheServerHas();
      // The page's own changes are announced too. It has them already, and need not ask.
      if (name === "reminders" && (shown === null || details.revision !== shown.revision)) showWhatTheServerHas();
    },
  };
}
