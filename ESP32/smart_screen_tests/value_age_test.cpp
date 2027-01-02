// Tries value_age.cpp on a computer: how long the device has been out of step with the server,
// and what the weather and the rates show at that age, over the life of a device: in step,
// cut off for hours and for days, switched off and on, with a clock that is known, not known,
// and set back.
//
//   g++ -std=c++17 -I ../smart_screen value_age_test.cpp ../smart_screen/value_age.cpp -o t && ./t
#include "value_age.h"
#include <cstdio>
#include <string>

static int failed = 0, checked = 0;
static void expect(bool ok, const char *what) {
  checked++;
  if (!ok) { failed++; printf("    FAILED: %s\n", what); }
}
static void test(const char *name) { printf("%s\n", name); }

static const uint32_t MINUTE = 60, HOUR = 60 * MINUTE, DAY = 24 * HOUR;

// As the server gives them
static OutOfStepLengths theServersRule() {
  OutOfStepLengths lengths;
  lengths.weatherUncertainAfter = 3 * HOUR;
  lengths.weatherUnknownAfter = DAY;
  lengths.rateUnknownAfter = 4 * DAY;
  return lengths;
}

int main() {
  OutOfStepLengths rule = theServersRule();

  test("A device that has no values is not out of step with anything");
  { ValuesAge age;
    expect(secondsOutOfStep(age, 5000) == 0, "0 seconds");
    expect(weatherShownAt(age, 5000, rule) == WEATHER_AS_IT_CAME, "nothing to call old"); }

  test("In step at every heartbeat: the weather is shown as it came, however long the device runs");
  { ValuesAge age;
    for (uint32_t uptime = 10; uptime < 30 * DAY; uptime += 2 * HOUR + 59 * MINUTE) {
      inStepNow(age, uptime);                                    // a heartbeat, with the device's version
      expect(weatherShownAt(age, uptime + 2, rule) == WEATHER_AS_IT_CAME, "as it came");
    }
    expect(ratesAreShownAt(age, 30 * DAY, rule), "and the rates are shown"); }

  test("The same weather for five hours, and in step all the while: never uncertain");
  { ValuesAge age;
    bool everUncertain = false;
    for (uint32_t uptime = 0; uptime <= 5 * HOUR; uptime += 2) {   // a heartbeat every two seconds, nothing new to fetch
      inStepNow(age, uptime);
      if (weatherShownAt(age, uptime + 1, rule) != WEATHER_AS_IT_CAME) everUncertain = true;
    }
    expect(!everUncertain, "the count begins again at every heartbeat"); }

  test("Cut off from the server: uncertain after three hours, unknown after a day");
  { ValuesAge age;
    inStepNow(age, 1000);                                          // the last heartbeat that was answered
    expect(secondsOutOfStep(age, 1000 + 90) == 90, "a minute and a half later: 90 seconds out of step");
    expect(weatherShownAt(age, 1000 + 3 * HOUR - 1, rule) == WEATHER_AS_IT_CAME, "one second before three hours: as it came");
    expect(weatherShownAt(age, 1000 + 3 * HOUR, rule) == WEATHER_UNCERTAIN, "at three hours: uncertain");
    expect(weatherShownAt(age, 1000 + DAY - 1, rule) == WEATHER_UNCERTAIN, "one second before a day: still uncertain");
    expect(weatherShownAt(age, 1000 + DAY, rule) == WEATHER_UNKNOWN, "at a day: unknown");
    expect(ratesAreShownAt(age, 1000 + 4 * DAY - 1, rule), "a rate is shown until four days");
    expect(!ratesAreShownAt(age, 1000 + 4 * DAY, rule), "and not from four days on"); }

  test("The connection comes back: as it came again, at once");
  { ValuesAge age;
    inStepNow(age, 0);
    expect(weatherShownAt(age, 2 * DAY, rule) == WEATHER_UNKNOWN, "two days cut off: unknown");
    inStepNow(age, 2 * DAY + 5);
    expect(weatherShownAt(age, 2 * DAY + 6, rule) == WEATHER_AS_IT_CAME, "in step again: as it came");
    expect(secondsOutOfStep(age, 2 * DAY + 6) == 1, "and the count is at 1 second"); }

  test("Switched off and on: the age goes on from the time that was kept");
  { int64_t lastInStep = 1800000000;                                // the clock's time when it was last in step
    ValuesAge age;
    cameFromTheStorage(age, true, lastInStep + 2 * HOUR, lastInStep, 7);       // it starts two hours later
    expect(secondsOutOfStep(age, 7) == 2 * HOUR, "two hours out of step at the start");
    expect(weatherShownAt(age, 7, rule) == WEATHER_AS_IT_CAME, "under three hours: as it came");
    expect(weatherShownAt(age, 7 + HOUR, rule) == WEATHER_UNCERTAIN, "an hour of running later, still with no server: uncertain");
    expect(weatherShownAt(age, 7 + 22 * HOUR, rule) == WEATHER_UNKNOWN, "and after a day in all: unknown"); }

  test("Why a restart is no case of its own: the same age shows the same, restarted or not");
  { int64_t lastInStep = 1800000000;
    for (uint32_t hours : {1u, 2u, 3u, 5u, 23u, 24u, 100u}) {
      ValuesAge stayedOn, restarted;
      inStepNow(stayedOn, 0);
      cameFromTheStorage(restarted, true, lastInStep + (int64_t)hours * HOUR, lastInStep, 3);
      expect(weatherShownAt(stayedOn, hours * HOUR, rule) == weatherShownAt(restarted, 3, rule), "the same weather");
      expect(ratesAreShownAt(stayedOn, hours * HOUR, rule) == ratesAreShownAt(restarted, 3, rule), "the same rates");
    } }

  test("Switched on after a week: unknown, and no rate");
  { ValuesAge age;
    cameFromTheStorage(age, true, 1800000000 + 7 * (int64_t)DAY, 1800000000, 2);
    expect(weatherShownAt(age, 2, rule) == WEATHER_UNKNOWN, "unknown");
    expect(!ratesAreShownAt(age, 2, rule), "no rate"); }

  test("A clock that is not known: the age is not known, and nothing is vouched for");
  { ValuesAge age;
    cameFromTheStorage(age, false, 0, 1800000000, 2);
    expect(!age.isKnown, "not known");
    expect(weatherShownAt(age, 2, rule) == WEATHER_UNKNOWN, "the weather is unknown");
    expect(!ratesAreShownAt(age, 2, rule), "a rate is not shown");
    inStepNow(age, 40);
    expect(weatherShownAt(age, 41, rule) == WEATHER_AS_IT_CAME, "until the server is reached: then as it came"); }

  test("A clock that was set back, or no time in step in the storage: not known either");
  { ValuesAge age;
    cameFromTheStorage(age, true, 1800000000 - 50, 1800000000, 2);           // "now" is before the time in step
    expect(weatherShownAt(age, 2, rule) == WEATHER_UNKNOWN, "a time in step in the future");
    ValuesAge other;
    cameFromTheStorage(other, true, 1800000000, 0, 2);
    expect(weatherShownAt(other, 2, rule) == WEATHER_UNKNOWN, "no time in step at all"); }

  test("The count does not wrap after a very long time");
  { ValuesAge age;
    cameFromTheStorage(age, true, 1800000000 + 4000000000LL, 1800000000, 0);  // 126 years
    expect(secondsOutOfStep(age, 0) == 4000000000u, "as long as it is");
    expect(secondsOutOfStep(age, 400000000u) == 0xFFFFFFFFu, "and it stops at the largest number");
    expect(weatherShownAt(age, 400000000u, rule) == WEATHER_UNKNOWN, "still unknown, not young again");
    ValuesAge far;
    cameFromTheStorage(far, true, 1800000000 + 9000000000LL, 1800000000, 0);  // more than fits
    expect(secondsOutOfStep(far, 0) == 0xFFFFFFFFu, "more than fits is the largest number"); }

  test("A server that gave no lengths: that part of the rule is not applied");
  { ValuesAge age;
    inStepNow(age, 0);
    OutOfStepLengths none;
    expect(weatherShownAt(age, 30 * DAY, none) == WEATHER_AS_IT_CAME, "no rule for the weather: as it came");
    expect(ratesAreShownAt(age, 30 * DAY, none), "no rule for a rate: shown");
    OutOfStepLengths onlyUnknown;
    onlyUnknown.weatherUnknownAfter = DAY;
    expect(weatherShownAt(age, 5 * HOUR, onlyUnknown) == WEATHER_AS_IT_CAME, "no 'uncertain' given: as it came until a day");
    expect(weatherShownAt(age, DAY, onlyUnknown) == WEATHER_UNKNOWN, "then unknown"); }

  test("When the rule changes on the server, the device follows the new lengths");
  { ValuesAge age;
    inStepNow(age, 0);
    OutOfStepLengths shorter = rule;
    shorter.weatherUncertainAfter = 2 * HOUR;
    expect(weatherShownAt(age, 2 * HOUR + 1, rule) == WEATHER_AS_IT_CAME, "by the old rule: as it came");
    expect(weatherShownAt(age, 2 * HOUR + 1, shorter) == WEATHER_UNCERTAIN, "by the new one: uncertain"); }

  test("The time in step is written now and then, not at every heartbeat");
  { const uint32_t every = 15 * MINUTE;
    expect(theTimeInStepIsToBeSaved(1800000000, 0, every), "never written: now");
    expect(!theTimeInStepIsToBeSaved(1800000000 + 2, 1800000000, every), "two seconds later: no");
    expect(!theTimeInStepIsToBeSaved(1800000000 + every - 1, 1800000000, every), "one second before a quarter of an hour: no");
    expect(theTimeInStepIsToBeSaved(1800000000 + every, 1800000000, every), "a quarter of an hour later: yes");
    expect(theTimeInStepIsToBeSaved(1800000000 - 100, 1800000000, every), "the clock was set back: yes");
    int writes = 0; int64_t saved = 0;
    for (int64_t now = 1800000000; now < 1800000000 + (int64_t)DAY; now += 2) {   // a day of heartbeats
      if (theTimeInStepIsToBeSaved(now, saved, every)) { saved = now; writes++; }
    }
    expect(writes == 96, "96 writings in a day of 43,200 heartbeats"); }

  test("The words for the Serial Monitor");
  { for (WeatherShown shown : {WEATHER_AS_IT_CAME, WEATHER_UNCERTAIN, WEATHER_UNKNOWN}) {
      expect(std::string(weatherShownInWords(shown)).size() > 5, "every stage has words");
    } }

  printf("\n%d checked, %d failed\n", checked, failed);
  if (failed) printf("AN OLD VALUE IS NOT SHOWN BY ITS AGE AS THE RULES SAY\n");
  return failed ? 1 : 0;
}
