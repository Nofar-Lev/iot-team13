// Talking to the server: reading the catalogs, the example data, the saved layout and the
// reminders.
//
// Saving is the editors' business, and goes through the editing session (../editing/).
//
// Every address in the app's pages and scripts is relative: "api/layout", never one that
// starts with a slash. The app is served under a path, and a relative address is right under
// any path, while one that starts with a slash points outside the app. (Every page sits
// directly under the app's path, which is what makes a plain relative address correct.)

async function readJson(address) {
  const answer = await fetch(address, { cache: "no-store" });
  if (!answer.ok) throw new Error(`The server answered ${answer.status} for ${address}`);
  return answer.json();
}

/** Every widget type, its sizes and settings; the grid; the backgrounds. */
export const fetchCatalog = () => readJson("api/catalog");

/**
 * The weather in these cities and these exchange rates, as the server has them now.
 * cities: ["Haifa"]. pairs: [["USD", "ILS"]]. See the server's widget_values_api.py.
 */
export function fetchWidgetValues(cities, pairs, { tryAgain = false } = {}) {
  const asked = new URLSearchParams();
  for (const city of cities) asked.append("city", city);
  for (const [from, to] of pairs) asked.append("rate", `${from}-${to}`);
  // "Try again" was pressed: the server asks the weather service now, and does not wait out
  // the minute after a failure.
  if (tryAgain) asked.append("try_again", "1");
  return readJson(`api/widget-values?${asked}`);
}

/** Example values for the widgets that have no real data source yet. */
export const fetchDemoData = () => readJson("api/demo-data");

/** The saved layout: { revision, saved_at, layout }. */
export const fetchSavedLayout = () => readJson("api/layout");

/** What a reminder may hold: its icons, the days of the week, how long its text may be. */
export const fetchReminderCatalog = () => readJson("api/reminder-catalog");

/**
 * Everything a page shows of the reminders: { revision, date, time, today, other_days,
 * reminders, ask_again_in_seconds }. The server's reminders_api.py says what each one is.
 */
export const fetchReminders = () => readJson("api/reminders");
