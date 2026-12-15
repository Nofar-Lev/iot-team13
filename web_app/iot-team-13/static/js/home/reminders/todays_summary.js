// The one line under the card's title that sums up today: "Today: 3 still to come".

import { isStillAhead } from "../../common/item_status.js";

/**
 * todaysItems:      today's items as the server gives them, each with a status.
 * howManyReminders: how many reminders there are altogether, on any day.
 */
export function todaysSummary(todaysItems, howManyReminders) {
  if (howManyReminders === 0) return "No reminders yet.";
  if (todaysItems.length === 0) return "Nothing for today.";

  // An item that is ringing, or snoozed, is not over: it counts with the ones to come.
  const stillToCome = todaysItems.filter(isStillAhead).length;
  if (stillToCome === 0) return "Today: nothing more to come";
  return `Today: ${stillToCome} still to come`;
}
