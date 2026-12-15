// What became of one of today's items, and the words for it.
//
// The server says it with every item ("status"; server/todays_items.py has the rules):
//
//   waiting   its time has not come
//   unknown   its time has passed, and the device has not said what happened
//   ringing   it rang on the device, and nobody has answered yet
//   snoozed   someone asked to be reminded again; the item also says until when
//   done      Done was pressed on the device
//   missed    it rang and nobody answered
//
// The server tells the first two by the clock. The other four are what the device reported.
// It has no page elements in it.

export const WAITING = "waiting";
export const UNKNOWN = "unknown";
export const RINGING = "ringing";
export const SNOOZED = "snoozed";
export const DONE = "done";
export const MISSED = "missed";

const STILL_AHEAD = [WAITING, RINGING, SNOOZED];

/** Whether an item still has something ahead of it today. If not, it is over. */
export const isStillAhead = (item) => STILL_AHEAD.includes(item.status);

/**
 * The few words that say what became of an item: "Done", "Snoozed until 17:10". An item
 * that is simply still to come has none.
 */
export function statusWords(item) {
  switch (item.status) {
    case UNKNOWN: return "Unknown";
    case RINGING: return "Ringing";
    case SNOOZED: return item.until ? `Snoozed until ${item.until}` : "Snoozed";
    case DONE: return "Done";
    case MISSED: return "Missed";
    default: return "";
  }
}

/**
 * The name, in icons.js, of the picture at the start of an item's line. An item that is
 * still to come shows the picture its reminder was given; any other shows the mark of what
 * became of it.
 */
export function pictureOfItem(item) {
  return item.status === WAITING ? `reminder_icon_${item.icon}` : `reminder_${item.status}`;
}
