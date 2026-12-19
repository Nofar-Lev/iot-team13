// Which of the device's pages comes next, as the assistant's conversation moves on.
//
// The Voice page opens by itself when a conversation starts. When it is over, the device goes
// to the page that shows what changed, or back to the page it was on.
//
// This file has no page elements in it: it only decides, and device_main.js does it. The real
// device will follow the same rules.

import { isOver } from "../common/assistant_words.js";
import { MOST_ROWS } from "../display/widgets/reminders.js";
import { rowsToShow } from "../display/widgets/reminders_rows.js";

// "Added ✓", before the page that shows it.
export const A_GLANCE_MS = 2000;
// "Added ✓ Once, tomorrow at 09:00", when no page shows it.
export const READING_MS = 15000;
// How long the changed reminder stays lit up, and how long the temporary page stays.
export const LIST_STAYS_MS = 10000;

/**
 * Whether the Voice page opens by itself for this conversation.
 * justOpened: the device did not see it happen. It does not open for an old result then.
 */
export function opensTheVoicePage(conversation, justOpened) {
  // Someone who left the page in the middle of a question is not called back to read "Cancelled".
  if (conversation.stage === "idle" || conversation.stage === "cancelled") return false;
  return !(isOver(conversation) && justOpened);
}

/**
 * How long a conversation that is over stays on the Voice page. null: until the person
 * leaves. An answer may be long, and nobody knows how fast it is read; a problem must be seen.
 */
export function howLongItStays(conversation) {
  if (conversation.stage === "cancelled") return A_GLANCE_MS;
  if (conversation.changed) return conversation.changed.is_today ? A_GLANCE_MS : READING_MS;
  return null;
}

/**
 * Where the change can be seen after a command:
 *   { screen }          the first of the layout's screens that has the widget
 *   { screen: null }    no screen has it: a temporary page shows it
 *   null                nowhere: it is not for today, or the widget has no row for it
 *
 * screens: the layout's. todaysItems: today's reminders as this device has them, or null.
 */
export function whereItShows({ changed, show }, screens, todaysItems) {
  if (!changed?.is_today) return null;
  const hasARow = rowsToShow(todaysItems ?? [], MOST_ROWS).some((item) => item.reminder_id === changed.reminder_id);
  if (!changed.removed && !hasARow) return null;
  const index = screens.findIndex((screen) => screen.widgets.some((widget) => widget.type === show));
  return { screen: index === -1 ? null : index };
}
