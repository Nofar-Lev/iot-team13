// A page's copy of what the widgets show from the world: the weather, the exchange rates.
//
// The server fetches them from services on the internet and keeps them (the server's
// widget_values.py). A page asks the server for what its own display needs: the cities of its
// weather widgets, the currencies of its exchange rate widgets. So an editor gets the weather
// of a city the moment it is typed, before anything is saved.
//
// The feed asks the server:
//   - when the page's layout starts to need something else (a moment after the last change, so
//     that a city that is being typed is not asked for letter by letter);
//   - again after as long as the server says: a minute, or two seconds while a value is still
//     being fetched;
//   - when the page comes back to the front: a phone puts a page to sleep, timers included.

import { oneAtATime } from "./one_at_a_time.js";
import { fetchWidgetValues } from "./server_api.js";

// How long nothing must change before the server is asked for something new.
const AFTER_THE_LAST_CHANGE_MS = 400;
// After the server could not be reached, the feed tries again this often.
const TRY_AGAIN_SECONDS = 15;

/**
 * What a layout needs from the world, each thing once.
 * Returns { cities: ["Haifa"], pairs: [["USD", "ILS"]] }.
 */
export function whatALayoutNeeds(layout) {
  const cities = [];
  const pairs = [];
  for (const screen of layout?.screens ?? []) {
    for (const { type, settings } of screen.widgets ?? []) {
      if (type === "weather" && !cities.includes(settings.city)) cities.push(settings.city);
      const isNew = !pairs.some(([from, to]) => from === settings.from && to === settings.to);
      if (type === "exchange_rate" && isNew) pairs.push([settings.from, settings.to]);
    }
  }
  return { cities, pairs };
}

const nameOf = (from, to) => `${from}-${to}`;

/**
 * Returns:
 *   follow(layout)    the layout the page shows now: its values are asked for, and kept fresh
 *   weatherIn(city)   the weather's entry for this city as the server gave it, or null if
 *                     there is none yet
 *   rate(from, to)    the entry of this exchange rate, or null
 *   subscribe(onChange)   onChange() is called whenever new values arrived
 */
export function createWidgetValuesFeed() {
  let needed = { cities: [], pairs: [] };
  let weather = new Map();     // by the city's name
  let rates = new Map();       // by "USD-ILS"
  let nextAsk = null;
  const listeners = [];

  function askAgainIn(seconds) {
    clearTimeout(nextAsk);
    nextAsk = setTimeout(refresh, seconds * 1000);
  }

  const refresh = oneAtATime(async () => {
    clearTimeout(nextAsk);
    if (needed.cities.length === 0 && needed.pairs.length === 0) return;
    try {
      const answer = await fetchWidgetValues(needed.cities, needed.pairs);
      weather = new Map(answer.weather.map((entry) => [entry.city, entry]));
      rates = new Map(answer.exchange_rates.map((entry) => [nameOf(entry.from, entry.to), entry]));
      for (const listener of listeners) listener();
      askAgainIn(answer.ask_again_in_seconds);
    } catch (problem) {
      console.error(problem);     // what the page has stays
      askAgainIn(TRY_AGAIN_SECONDS);
    }
  });

  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") refresh();
  });

  return {
    follow(layout) {
      const next = whatALayoutNeeds(layout);
      if (JSON.stringify(next) === JSON.stringify(needed)) return;
      const hadNothing = needed.cities.length === 0 && needed.pairs.length === 0;
      needed = next;
      // The first time there is nothing to wait for. After that, a moment: a city is typed
      // one letter at a time.
      clearTimeout(nextAsk);
      nextAsk = setTimeout(refresh, hadNothing ? 0 : AFTER_THE_LAST_CHANGE_MS);
    },
    weatherIn: (city) => weather.get(city) ?? null,
    rate: (from, to) => rates.get(nameOf(from, to)) ?? null,
    subscribe(onChange) {
      listeners.push(onChange);
    },
  };
}
