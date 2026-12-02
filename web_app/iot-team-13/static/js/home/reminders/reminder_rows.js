// The lines of the reminders card: one of today's items, and one reminder of the other days.

import { el } from "../../common/dom.js";
import { icon } from "../../common/icons.js";

/** The name, in icons.js, of the picture a reminder was given. */
export const pictureOfReminder = (iconId) => `reminder_icon_${iconId}`;

/**
 * One of today's items: its picture, its time, its text, and "Missed" if its time has passed.
 * A missed item shows the "missed" mark where its own picture would be.
 */
export function todaysRow(item) {
  const missed = item.status === "missed";
  const pictureName = missed ? "reminder_missed" : pictureOfReminder(item.icon);

  const row = el("li", `reminder reminder--${item.status}`);
  row.dataset.reminderId = item.reminder_id;
  row.dataset.status = item.status;
  row.dataset.picture = pictureName;
  row.append(
    icon(pictureName),
    el("span", "reminder__time", item.time),
    el("span", "reminder__text", item.text),
  );
  if (missed) row.append(el("span", "reminder__state", "Missed"));
  return row;
}

/** One reminder of the other days: its picture, its text, and the sentence that says when. */
export function otherDaysRow(reminder, when) {
  const pictureName = pictureOfReminder(reminder.icon);

  const row = el("li", "reminder");
  row.dataset.reminderId = reminder.id;
  row.dataset.picture = pictureName;
  row.append(
    icon(pictureName),
    el("span", "reminder__text", reminder.text),
    el("span", "reminder__when", when),
  );
  return row;
}
