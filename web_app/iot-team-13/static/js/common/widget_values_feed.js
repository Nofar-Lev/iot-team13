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
//
// An editor also has it check a city that is not in the layout yet: the one that is being
// typed, which becomes the widget's city only if the weather service knows it.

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
 *   subscribe(onChange)   onChange() is called whenever new values arrived, and when the
 *                     server could not be reached
 *   check(city)       have this city checked too, though no widget has it yet
 *   stopChecking()    the city that was being checked is no longer of interest
 *   tryAgain()        "Try again" was pressed under a city that could not be checked: ask
 *                     now, and have the server ask the weather service now
 *   stateOf(city)     "found", "not_found", "checking" or "could_not_check" (the server's
 *                     widget_values.py). "could_not_check" also when our own server could
 *                     not be reached; "checking" while no answer has come yet
 */
export function createWidgetValuesFeed() {
  let needed = { cities: [], pairs: [] };      // what the layout needs
  let cityToCheck = null;                      // and one city more, that an editor asked about
  let couldNotReachTheServer = false;
  let isToTryAgain = false;                    // "Try again" was pressed: the next question says so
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
    const cities = cityToCheck === null || needed.cities.includes(cityToCheck) ? needed.cities : [...needed.cities, cityToCheck];
    if (cities.length === 0 && needed.pairs.length === 0) return;
    try {
      const tryAgain = isToTryAgain;
      isToTryAgain = false;
      const answer = await fetchWidgetValues(cities, needed.pairs, { tryAgain });
      weather = new Map(answer.weather.map((entry) => [entry.city, entry]));
      rates = new Map(answer.exchange_rates.map((entry) => [nameOf(entry.from, entry.to), entry]));
      couldNotReachTheServer = false;
      askAgainIn(answer.ask_again_in_seconds);
    } catch (problem) {
      console.error(problem);     // what the page has stays
      couldNotReachTheServer = true;
      askAgainIn(TRY_AGAIN_SECONDS);
    }
    for (const listener of listeners) listener();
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
    check(city) {
      if (city === cityToCheck) return;
      cityToCheck = city;
      // A moment after the last letter, like a change of the layout.
      clearTimeout(nextAsk);
      nextAsk = setTimeout(refresh, AFTER_THE_LAST_CHANGE_MS);
    },
    stopChecking() {
      cityToCheck = null;
    },
    tryAgain() {
      isToTryAgain = true;
      // Until the answer comes, the city is being checked again, and is said to be.
      if (cityToCheck !== null) weather.delete(cityToCheck);
      couldNotReachTheServer = false;
      for (const listener of listeners) listener();
      clearTimeout(nextAsk);
      refresh();
    },
    stateOf(city) {
      const entry = weather.get(city);
      if (entry) return entry.state;
      return couldNotReachTheServer ? "could_not_check" : "checking";
    },
  };
}
