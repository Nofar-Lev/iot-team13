// What the small X on a line does, and what it asks first.
//
// It depends on what would be lost:
//
//   today's item that is over (done, missed,   hides it from today, without asking: it only
//     or its time passed with no word from     clears clutter
//     the device)
//   a one-time reminder, in either list        removes it at once, without asking: one
//                                              removed by a slip is typed again in seconds
//   today's item still ahead (to come,         asks: only today, or remove completely?
//     ringing or snoozed), of a reminder
//     that repeats
//   a reminder that repeats, in the list       asks: delete?
//     of the other days
//
// A reminder that repeats is something a person relies on, and there is no undo, so it is
// the one that is asked about.
//
// This file has no page elements in it: it says what to do and what to ask. removing.js does it.

import { isStillAhead } from "../../common/item_status.js";
import { whenSentence } from "./when_sentence.js";

export const HIDE_TODAY = "hide_today";
export const REMOVE_AT_ONCE = "remove_at_once";
export const ASK_ABOUT_TODAY = "ask_about_today";
export const ASK_ABOUT_OTHER_DAYS = "ask_about_other_days";

const repeats = (reminder) => reminder.repeat.kind !== "once";

/** The X on one of today's items. item: as the server gives it, with its status. */
export function whatTheXDoesToday(item, reminder) {
  if (!isStillAhead(item)) return HIDE_TODAY;
  return repeats(reminder) ? ASK_ABOUT_TODAY : REMOVE_AT_ONCE;
}

/** The X on a line of the other days. */
export function whatTheXDoesOnOtherDays(reminder) {
  return repeats(reminder) ? ASK_ABOUT_OTHER_DAYS : REMOVE_AT_ONCE;
}

const startingSmall = (sentence) => sentence.charAt(0).toLowerCase() + sentence.slice(1);

/**
 * The question about today's item of a reminder that repeats, as a message for the dialog
 * (common/dialog.js says what a message is).
 * onOnlyToday, onRemoveCompletely: what the two answers do. Leaving the question in any other
 * way (Cancel, Escape, a click beside it) changes nothing.
 */
export function questionAboutToday(reminder, catalog, today, { onOnlyToday, onRemoveCompletely }) {
  const when = startingSmall(whenSentence(reminder, catalog, today));
  return {
    name: "remove_from_today",
    title: `Remove "${reminder.text}"?`,
    text: `It repeats ${when}. With Only today, it stays under On other days.`,
    stacked: true,
    buttons: [
      { name: "only_today", label: "Only today", look: "soft", onClick: onOnlyToday },
      { name: "remove_completely", label: "Remove completely", look: "discards", onClick: onRemoveCompletely },
    ],
    cancel: { label: "Cancel" },
  };
}

/** The question about a reminder that repeats, asked from the list of the other days. */
export function questionAboutOtherDays(reminder, catalog, today, { onDelete }) {
  return {
    name: "delete_reminder",
    title: `Delete "${reminder.text}"?`,
    text: `${whenSentence(reminder, catalog, today)}. It will not come up again.`,
    buttons: [
      { name: "delete", label: "Delete", look: "discards", onClick: onDelete },
    ],
    cancel: { label: "Cancel" },
  };
}
