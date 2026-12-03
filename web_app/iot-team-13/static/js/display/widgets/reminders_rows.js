// Which of today's items the reminders widget shows, and the few words in its corner.
//
// The widget has room for a handful of rows. On a day with more items than that, the ones
// still to come matter most, so they get the rows first; what room is left goes to the items
// that passed most recently. The rows are always in order of time.
//
// The real device will follow the same rule. It has no page elements in it.

/**
 * items:    today's items, earliest first, each with a status.
 * mostRows: how many rows the widget has.
 */
export function rowsToShow(items, mostRows) {
  if (items.length <= mostRows) return items;

  const stillToCome = items.filter((item) => item.status === "waiting");
  if (stillToCome.length >= mostRows) return stillToCome.slice(0, mostRows);

  // Fewer are still to come than there are rows: the rest of the rows go to what came just
  // before them. That is the end of the list, since everything to come is at its end.
  return items.slice(items.length - mostRows);
}

/** The words in the widget's corner: how much of today is still ahead. */
export function countWords(items) {
  if (items.length === 0) return "";
  const stillToCome = items.filter((item) => item.status === "waiting").length;
  return stillToCome === 0 ? "nothing more" : `${stillToCome} to come`;
}

/**
 * The picture at the start of a row. An item that is missed or done shows the mark of what
 * became of it; one that is still to come shows the picture its reminder was given.
 */
export function pictureOfRow(item) {
  if (item.status === "waiting") return `reminder_icon_${item.icon}`;
  return `reminder_${item.status}`;
}
