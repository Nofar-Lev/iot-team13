// The lines of the reminders card: one of today's items, and one reminder of the other days.
//
// A line is a button: pressing it opens the reminder, to change it. Next to it is a small X
// (removing.js says what it does). A reminder that the device does not have yet, as it is
// now, also carries a small mark that says so.

import { el } from "../../common/dom.js";
import { icon } from "../../common/icons.js";
import { UNKNOWN, pictureOfItem, statusWords } from "../../common/item_status.js";

/** The name, in icons.js, of the picture a reminder was given. */
export const pictureOfReminder = (iconId) => `reminder_icon_${iconId}`;

// What the mark on a line means, for a screen reader and for a mouse that rests on it.
const NOT_ON_THE_DEVICE_YET = "The device does not have this yet";
// The same mark in dark red: the reminder's time passed before the device ever got it.
const TOO_LATE_FOR_THE_DEVICE = "The device did not get this before its time passed";
// Why an item says "Unknown". Only the device knows what became of a reminder.
const NO_WORD_FROM_THE_DEVICE = "The device has not said what became of this";

/**
 * The few words at the end of an item's line that say what became of it. "Unknown" also
 * carries the mark of no communication with the device, since that is why it is unknown.
 */
function stateLabel(item, words) {
  const label = el("span", "reminder__state");
  if (item.status === UNKNOWN) {
    label.append(icon("not_connected"));
    label.title = NO_WORD_FROM_THE_DEVICE;
    label.dataset.reason = "no-word-from-the-device";
  }
  label.append(words);
  return label;
}

/**
 * A line of a list: one button that holds everything and opens the reminder, the mark of a
 * reminder that the device does not have yet, and the X.
 */
function row({ reminderId, text, pictureName, parts, onOpen, onX, isWaitingForDevice, isTooLate = false, className = "reminder" }) {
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
  line.append(open);
  if (isWaitingForDevice) {
    const whatItMeans = isTooLate ? TOO_LATE_FOR_THE_DEVICE : NOT_ON_THE_DEVICE_YET;
    const mark = el("span", isTooLate ? "reminder__device-mark reminder__device-mark--too-late" : "reminder__device-mark");
    mark.setAttribute("role", "img");
    mark.setAttribute("aria-label", whatItMeans);
    mark.title = whatItMeans;
    mark.append(icon("not_connected"));
    line.append(mark);
    line.dataset.waitingForDevice = "true";
    if (isTooLate) line.dataset.tooLateForDevice = "true";
  }
  line.append(x);
  return line;
}

/**
 * One of today's items: its picture, its time, its text, and what became of it ("Done",
 * "Unknown", "Snoozed until 17:10"; common/item_status.js). An item that is not simply still
 * to come shows the mark of what became of it where its own picture would be.
 *
 * One case has a look of its own: an item whose time has passed, of a reminder that the
 * device does not have. It is not "unknown": it is known that the device never rang it. It
 * shows no label and keeps its own picture, and its mark of "the device does not have this"
 * is dark red: it is too late to tell the device. If the device takes the reminder after
 * all, the item becomes an ordinary one again, and the device says what became of it.
 * onOpen(reminderId), onX(reminderId): called when the line, or its X, is pressed.
 * isWaitingForDevice: the device does not have this reminder yet, as it is now.
 */
export function todaysRow(item, { onOpen, onX, isWaitingForDevice }) {
  const isTooLate = item.status === UNKNOWN && isWaitingForDevice;
  const parts = [el("span", "reminder__time", item.time), el("span", "reminder__text", item.text)];
  const words = statusWords(item);
  if (words && !isTooLate) parts.push(stateLabel(item, words));

  const line = row({
    reminderId: item.reminder_id,
    text: item.text,
    pictureName: isTooLate ? pictureOfReminder(item.icon) : pictureOfItem(item),
    parts,
    onOpen,
    onX,
    isWaitingForDevice,
    isTooLate,
    className: isTooLate ? "reminder reminder--too-late" : `reminder reminder--${item.status}`,
  });
  line.dataset.status = item.status;
  return line;
}

/** One reminder of the other days: its picture, its text, and the sentence that says when. */
export function otherDaysRow(reminder, when, { onOpen, onX, isWaitingForDevice }) {
  return row({
    reminderId: reminder.id,
    text: reminder.text,
    pictureName: pictureOfReminder(reminder.icon),
    parts: [el("span", "reminder__text", reminder.text), el("span", "reminder__when", when)],
    onOpen,
    onX,
    isWaitingForDevice,
  });
}
