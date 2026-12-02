// The lines of the reminders card: one of today's items, and one reminder of the other days.
//
// A line is a button: pressing it opens the reminder, to change it.

import { el } from "../../common/dom.js";
import { icon } from "../../common/icons.js";

/** The name, in icons.js, of the picture a reminder was given. */
export const pictureOfReminder = (iconId) => `reminder_icon_${iconId}`;

/** A line of a list, with everything in it inside one button that opens the reminder. */
function row({ reminderId, pictureName, parts, onOpen, className = "reminder" }) {
  const open = el("button", "reminder__open");
  open.type = "button";
  open.append(icon(pictureName), ...parts);
  open.addEventListener("click", () => onOpen(reminderId));

  const line = el("li", className);
  line.dataset.reminderId = reminderId;
  line.dataset.picture = pictureName;
  line.append(open);
  return line;
}

/**
 * One of today's items: its picture, its time, its text, and "Missed" if its time has passed.
 * A missed item shows the "missed" mark where its own picture would be.
 * onOpen(reminderId): called when the line is pressed.
 */
export function todaysRow(item, onOpen) {
  const missed = item.status === "missed";
  const parts = [el("span", "reminder__time", item.time), el("span", "reminder__text", item.text)];
  if (missed) parts.push(el("span", "reminder__state", "Missed"));

  const line = row({
    reminderId: item.reminder_id,
    pictureName: missed ? "reminder_missed" : pictureOfReminder(item.icon),
    parts,
    onOpen,
    className: `reminder reminder--${item.status}`,
  });
  line.dataset.status = item.status;
  return line;
}

/** One reminder of the other days: its picture, its text, and the sentence that says when. */
export function otherDaysRow(reminder, when, onOpen) {
  return row({
    reminderId: reminder.id,
    pictureName: pictureOfReminder(reminder.icon),
    parts: [el("span", "reminder__text", reminder.text), el("span", "reminder__when", when)],
    onOpen,
  });
}
