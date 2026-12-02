// The lines of the reminders card: one of today's items, and one reminder of the other days.
//
// A line is a button: pressing it opens the reminder, to change it. Next to it is a small X
// (removing.js says what it does).

import { el } from "../../common/dom.js";
import { icon } from "../../common/icons.js";

/** The name, in icons.js, of the picture a reminder was given. */
export const pictureOfReminder = (iconId) => `reminder_icon_${iconId}`;

/** A line of a list: one button that holds everything and opens the reminder, and the X. */
function row({ reminderId, text, pictureName, parts, onOpen, onX, className = "reminder" }) {
  const open = el("button", "reminder__open");
  open.type = "button";
  open.append(icon(pictureName), ...parts);
  open.addEventListener("click", () => onOpen(reminderId));

  const x = el("button", "reminder__x");
  x.type = "button";
  x.setAttribute("aria-label", `Remove "${text}"`);
  x.append(icon("close"));
  x.addEventListener("click", () => onX(reminderId));

  const line = el("li", className);
  line.dataset.reminderId = reminderId;
  line.dataset.picture = pictureName;
  line.append(open, x);
  return line;
}

/**
 * One of today's items: its picture, its time, its text, and "Missed" if its time has passed.
 * A missed item shows the "missed" mark where its own picture would be.
 * onOpen(reminderId), onX(reminderId): called when the line, or its X, is pressed.
 */
export function todaysRow(item, { onOpen, onX }) {
  const missed = item.status === "missed";
  const parts = [el("span", "reminder__time", item.time), el("span", "reminder__text", item.text)];
  if (missed) parts.push(el("span", "reminder__state", "Missed"));

  const line = row({
    reminderId: item.reminder_id,
    text: item.text,
    pictureName: missed ? "reminder_missed" : pictureOfReminder(item.icon),
    parts,
    onOpen,
    onX,
    className: `reminder reminder--${item.status}`,
  });
  line.dataset.status = item.status;
  return line;
}

/** One reminder of the other days: its picture, its text, and the sentence that says when. */
export function otherDaysRow(reminder, when, { onOpen, onX }) {
  return row({
    reminderId: reminder.id,
    text: reminder.text,
    pictureName: pictureOfReminder(reminder.icon),
    parts: [el("span", "reminder__text", reminder.text), el("span", "reminder__when", when)],
    onOpen,
    onX,
  });
}
