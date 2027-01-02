// value_age.h
// How old the weather and the exchange rates on the device are, and what that means for what
// the widgets show.
//
// While the device is in step with the server, nothing on it is old: it is in step at every
// heartbeat whose answer names the version the device has, and right after it fetched the
// values. A device that has lost its connection, or was only just switched on and shows what
// it kept in its storage, hears nothing. It then counts by itself from the last time it was
// in step, and shows a value by its age, whatever the reason that it is old:
//
//   the weather   as it came, until "uncertain after";
//                 then its picture with the words "Uncertain" and no numbers;
//                 from "unknown after", the picture of "unknown" and the words "Unknown"
//   a rate        as it came, until "unknown after"; then "--"
//
// The three lengths of time come from the server with the values (when_out_of_step), so that
// the rule is written in one place. A length of 0 means that the server gave none: that part
// of the rule is then not applied.
//
// Two clocks are used, each for what it is good at. While the device runs, the time since it
// was last in step is counted by how long it has been running, which no setting of the clock
// can disturb. Over a restart, the moment it was last in step is kept in the storage as the
// clock's time. When the clock is not known at a start, the age of what was kept is not
// known either, and it is shown as the oldest: a number that cannot be vouched for is not shown.
//
// Nothing here knows the board or the server: the program hands over the times.

#pragma once
#include <stdint.h>

struct OutOfStepLengths {            // in seconds; 0: the server gave none
  uint32_t weatherUncertainAfter = 0;
  uint32_t weatherUnknownAfter = 0;
  uint32_t rateUnknownAfter = 0;
};

enum WeatherShown { WEATHER_AS_IT_CAME, WEATHER_UNCERTAIN, WEATHER_UNKNOWN };

struct ValuesAge {
  bool hasValues = false;            // false: nothing was ever fetched or read from the storage
  bool isKnown = true;               // false: kept values, and a clock that is not known
  uint32_t secondsAtTheMark = 0;     // how long out of step it was at the mark below
  uint32_t markUptimeSeconds = 0;    // a moment, in seconds of the device's running
};

// The device is in step with the server at this moment: the count begins again at 0
void inStepNow(ValuesAge &age, uint32_t uptimeSeconds);

// At a start: the values came from the storage. clockIsKnown: the device knows the time.
// now, lastInStep: the clock's time now and when it was last in step, in seconds. A time in
// step that lies in the future (a clock that was set back) counts as not known.
void cameFromTheStorage(ValuesAge &age, bool clockIsKnown, int64_t now, int64_t lastInStep, uint32_t uptimeSeconds);

// For how long the device has been out of step. It does not wrap: it stops at the largest number.
uint32_t secondsOutOfStep(const ValuesAge &age, uint32_t uptimeSeconds);

WeatherShown weatherShownAt(const ValuesAge &age, uint32_t uptimeSeconds, const OutOfStepLengths &lengths);
bool ratesAreShownAt(const ValuesAge &age, uint32_t uptimeSeconds, const OutOfStepLengths &lengths);

// The moment in step is written to the storage now and then, not at every heartbeat: writing
// takes long and wears the storage. true: it was last written `every` seconds ago or more, or
// never, or the clock was set back since.
bool theTimeInStepIsToBeSaved(int64_t now, int64_t lastSaved, uint32_t every);

// For the Serial Monitor
const char *weatherShownInWords(WeatherShown shown);
