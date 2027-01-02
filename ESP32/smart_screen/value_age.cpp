// value_age.cpp - see value_age.h

#include "value_age.h"

static const uint32_t THE_LONGEST = 0xFFFFFFFFu;

void inStepNow(ValuesAge &age, uint32_t uptimeSeconds) {
  age.hasValues = true;
  age.isKnown = true;
  age.secondsAtTheMark = 0;
  age.markUptimeSeconds = uptimeSeconds;
}

void cameFromTheStorage(ValuesAge &age, bool clockIsKnown, int64_t now, int64_t lastInStep, uint32_t uptimeSeconds) {
  age.hasValues = true;
  age.markUptimeSeconds = uptimeSeconds;
  age.isKnown = clockIsKnown && lastInStep > 0 && now >= lastInStep;
  if (!age.isKnown) { age.secondsAtTheMark = THE_LONGEST; return; }
  int64_t seconds = now - lastInStep;
  age.secondsAtTheMark = seconds > (int64_t)THE_LONGEST ? THE_LONGEST : (uint32_t)seconds;
}

uint32_t secondsOutOfStep(const ValuesAge &age, uint32_t uptimeSeconds) {
  if (!age.hasValues) return 0;
  if (!age.isKnown) return THE_LONGEST;
  uint32_t since = uptimeSeconds >= age.markUptimeSeconds ? uptimeSeconds - age.markUptimeSeconds : 0;
  uint32_t room = THE_LONGEST - age.secondsAtTheMark;
  return since > room ? THE_LONGEST : age.secondsAtTheMark + since;
}

WeatherShown weatherShownAt(const ValuesAge &age, uint32_t uptimeSeconds, const OutOfStepLengths &lengths) {
  uint32_t seconds = secondsOutOfStep(age, uptimeSeconds);
  if (lengths.weatherUnknownAfter && seconds >= lengths.weatherUnknownAfter) return WEATHER_UNKNOWN;
  if (lengths.weatherUncertainAfter && seconds >= lengths.weatherUncertainAfter) return WEATHER_UNCERTAIN;
  return WEATHER_AS_IT_CAME;
}

bool ratesAreShownAt(const ValuesAge &age, uint32_t uptimeSeconds, const OutOfStepLengths &lengths) {
  if (!lengths.rateUnknownAfter) return true;
  return secondsOutOfStep(age, uptimeSeconds) < lengths.rateUnknownAfter;
}

bool theTimeInStepIsToBeSaved(int64_t now, int64_t lastSaved, uint32_t every) {
  if (lastSaved <= 0) return true;               // never
  if (now < lastSaved) return true;              // the clock was set back
  return now - lastSaved >= (int64_t)every;
}

const char *weatherShownInWords(WeatherShown shown) {
  switch (shown) {
    case WEATHER_AS_IT_CAME: return "as it came";
    case WEATHER_UNCERTAIN:  return "UNCERTAIN: the picture, no numbers";
    case WEATHER_UNKNOWN:    return "UNKNOWN";
  }
  return "?";
}
