// The one line under the card's title that sums up today: "Today: 3 still to come".

/**
 * todaysItems:      today's items as the server gives them, each with a status.
 * howManyReminders: how many reminders there are altogether, on any day.
 */
export function todaysSummary(todaysItems, howManyReminders) {
  if (howManyReminders === 0) return "No reminders yet.";
  if (todaysItems.length === 0) return "Nothing for today.";

  const stillToCome = todaysItems.filter((item) => item.status === "waiting").length;
  if (stillToCome === 0) return "Today: nothing more to come";
  return `Today: ${stillToCome} still to come`;
}
