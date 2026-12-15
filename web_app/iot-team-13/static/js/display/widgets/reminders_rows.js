// Which of today's items the reminders widget shows, and the few words in its corner.
//
// The widget has room for a handful of rows. On a day with more items than that, the ones
// that still have something ahead of them matter most, so they get the rows first; what room
// is left goes to the items that were over most recently. The rows are always in order of time.
//
// The real device will follow the same rule. It has no page elements in it.

import { isStillAhead, pictureOfItem } from "../../common/item_status.js";

/**
 * items:    today's items, earliest first, each with a status.
 * mostRows: how many rows the widget has.
 */
export function rowsToShow(items, mostRows) {
  if (items.length <= mostRows) return items;

  // An item that is ringing or snoozed is not over: it is among the ones still ahead.
  const stillAhead = items.filter(isStillAhead);
  if (stillAhead.length >= mostRows) return stillAhead.slice(0, mostRows);

  // Fewer are still ahead than there are rows: the rest of the rows go to the items that
  // were over most recently.
  const over = items.filter((item) => !isStillAhead(item));
  const shown = new Set([...stillAhead, ...over.slice(over.length - (mostRows - stillAhead.length))]);
  return items.filter((item) => shown.has(item));
}

/** The words in the widget's corner: how much of today is still ahead. */
export function countWords(items) {
  if (items.length === 0) return "";
  const stillToCome = items.filter(isStillAhead).length;
  return stillToCome === 0 ? "nothing more" : `${stillToCome} to come`;
}

/**
 * The picture at the start of a row. An item that is simply still to come shows the picture
 * its reminder was given; any other shows the mark of what became of it.
 */
export const pictureOfRow = pictureOfItem;
