// The small X on a line of the reminders card: hiding today's item, removing a reminder, and
// the questions that are asked first about a reminder that repeats (what_the_x_does.js says
// which of these the X does where).

import { showToast } from "../../common/toast.js";
import { hideReminderToday, removeReminder } from "./reminder_requests.js";
import { CLEARED, ONLY_TODAY, REMOVED } from "./words_after_a_change.js";
import {
  ASK_ABOUT_OTHER_DAYS, ASK_ABOUT_TODAY, HIDE_TODAY, REMOVE_AT_ONCE,
  questionAboutOtherDays, questionAboutToday, whatTheXDoesOnOtherDays, whatTheXDoesToday,
} from "./what_the_x_does.js";

const COULD_NOT_REMOVE = "It could not be removed. Check the connection and try again.";

/**
 * dialog:    the page's dialog (common/dialog.js), where the questions are asked.
 * catalog:   the reminder catalog.
 * onChanged(what): called after something was hidden or removed (or turned out to be gone
 *            already), with what it was (words_after_a_change.js), so that the card shows the
 *            new state and says what happened. Called with null when it could not be done.
 * Returns { xOnTodaysItem(item, reminder, today), xOnOtherDays(reminder, today) }.
 */
export function createRemoving({ dialog, catalog, onChanged }) {
  // The reminders that a request is on its way for. A second press on the same X in that
  // moment does nothing, so that one reminder is never hidden or removed twice.
  const onTheirWay = new Set();

  /** Send one request, close the question if one is up, and tell the card what became of it. */
  async function carryOut(reminder, request, what) {
    if (onTheirWay.has(reminder.id)) return;
    onTheirWay.add(reminder.id);

    let worked = false;
    try {
      // "gone" is fine too: someone else removed it first, which is what was wanted.
      await request();
      worked = true;
    } catch (problem) {
      console.error(problem);
    }
    onTheirWay.delete(reminder.id);
    dialog.close();
    if (!worked) showToast(COULD_NOT_REMOVE, "problem");
    onChanged(worked ? what : null);
  }

  const hideToday = (reminder, what) => carryOut(reminder, () => hideReminderToday(reminder.id), what);
  const remove = (reminder) => carryOut(reminder, () => removeReminder(reminder.id), REMOVED);

  return {
    /** today: today's date on the display's clock, for the sentence that says when it repeats. */
    xOnTodaysItem(item, reminder, today) {
      const whatToDo = whatTheXDoesToday(item, reminder);
      if (whatToDo === HIDE_TODAY) hideToday(reminder, CLEARED);
      if (whatToDo === REMOVE_AT_ONCE) remove(reminder);
      if (whatToDo === ASK_ABOUT_TODAY) {
        dialog.show(questionAboutToday(reminder, catalog, today, {
          onOnlyToday: () => hideToday(reminder, ONLY_TODAY),
          onRemoveCompletely: () => remove(reminder),
        }));
      }
    },

    xOnOtherDays(reminder, today) {
      const whatToDo = whatTheXDoesOnOtherDays(reminder);
      if (whatToDo === REMOVE_AT_ONCE) remove(reminder);
      if (whatToDo === ASK_ABOUT_OTHER_DAYS) {
        dialog.show(questionAboutOtherDays(reminder, catalog, today, { onDelete: () => remove(reminder) }));
      }
    },
  };
}
