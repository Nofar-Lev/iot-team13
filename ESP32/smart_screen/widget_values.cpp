// widget_values.cpp - see widget_values.h

#include "widget_values.h"
#include <Arduino.h>
#include <string.h>

// What is kept: all of the last answer's values. Every entry is cleared to zeros before it is
// filled, so that two lists with the same values are the same bytes (see widgetValuesTake).
static WeatherValue cities[MOST_CITIES];   static int cityCount = 0;
static RateValue rates[MOST_RATES];        static int rateCount = 0;

// The server's mark of what is kept above. The server's is 12 characters; it accepts up to 40.
static const size_t LONGEST_VERSION = 40;
static char versionKept[LONGEST_VERSION + 1] = "";

// A number of the answer, or "there is none" when the server sent null
static bool numberOf(JsonVariantConst field, float &number) {
  if (field.isNull()) return false;
  number = field.as<float>();
  return true;
}

static void readWeather(JsonObjectConst entry, WeatherValue &w) {
  memset(&w, 0, sizeof(w));
  strlcpy(w.city, entry["city"] | "", sizeof(w.city));
  strlcpy(w.picture, entry["condition"] | "unknown", sizeof(w.picture));
  strlcpy(w.words, entry["condition_label"] | "", sizeof(w.words));
  w.hasTemperature = numberOf(entry["temperature_celsius"], w.temperature);
  w.hasHigh = numberOf(entry["high_celsius"], w.high);
  w.hasLow = numberOf(entry["low_celsius"], w.low);
}

static void readRate(JsonObjectConst entry, RateValue &r) {
  memset(&r, 0, sizeof(r));
  strlcpy(r.from, entry["from"] | "", sizeof(r.from));
  strlcpy(r.to, entry["to"] | "", sizeof(r.to));
  r.known = numberOf(entry["rate"], r.rate);
}

bool widgetValuesTake(JsonVariantConst values) {
  if (values.isNull()) return false;                       // nothing to take: keep what there is

  // Read into new lists first, and compare: the widgets are drawn again only for something new
  static WeatherValue newCities[MOST_CITIES];
  static RateValue newRates[MOST_RATES];
  int newCityCount = 0, newRateCount = 0, leftOut = 0;

  for (JsonObjectConst entry : values["weather"].as<JsonArrayConst>()) {
    if (newCityCount < MOST_CITIES) readWeather(entry, newCities[newCityCount++]);
    else leftOut++;
  }
  for (JsonObjectConst entry : values["exchange_rates"].as<JsonArrayConst>()) {
    if (newRateCount < MOST_RATES) readRate(entry, newRates[newRateCount++]);
    else leftOut++;
  }
  if (leftOut > 0) WIDGETS_SAY("  widgets: %d values were left out, there is no room for them\n", leftOut);

  bool same = newCityCount == cityCount && newRateCount == rateCount
              && memcmp(newCities, cities, cityCount * sizeof(WeatherValue)) == 0
              && memcmp(newRates, rates, rateCount * sizeof(RateValue)) == 0;
  WIDGETS_SAY("  widgets: %d cities and %d rates were fetched: %s\n", newCityCount, newRateCount,
              same ? "the same as what was kept" : "SOMETHING NEW");
  if (same) return false;

  memcpy(cities, newCities, newCityCount * sizeof(WeatherValue));   cityCount = newCityCount;
  memcpy(rates, newRates, newRateCount * sizeof(RateValue));        rateCount = newRateCount;
  return true;
}

const char *widgetValuesVersion() {
  return versionKept;
}

bool widgetValuesAreWanted(const char *versionTheServerSays) {
  if (!versionTheServerSays || !versionTheServerSays[0]) return false;      // the answer names none
  return strcmp(versionTheServerSays, versionKept) != 0;
}

bool widgetValuesTakeFetched(JsonVariantConst answer) {
  const char *version = answer["version"] | "";
  bool hasTheLists = answer["weather"].is<JsonArrayConst>() && answer["exchange_rates"].is<JsonArrayConst>();
  if (!version[0] || strlen(version) > LONGEST_VERSION || !hasTheLists) {
    WIDGETS_SAY("  widgets: what was fetched is not the values (version \"%s\", the lists %s): nothing is changed\n",
                version, hasTheLists ? "are there" : "ARE MISSING");
    return false;
  }
  widgetValuesTake(answer);
  strlcpy(versionKept, version, sizeof(versionKept));        // the values and their version, together
  return true;
}

const WeatherValue *weatherIn(const char *city) {
  for (int i = 0; i < cityCount; i++) {
    if (strcmp(cities[i].city, city) == 0) return &cities[i];
  }
  return nullptr;
}

const RateValue *rateOf(const char *from, const char *to) {
  for (int i = 0; i < rateCount; i++) {
    if (strcmp(rates[i].from, from) == 0 && strcmp(rates[i].to, to) == 0) return &rates[i];
  }
  return nullptr;
}

// A temperature as the Serial Monitor shows it: "23.4", or "--" when there is none
static String shown(bool has, float number) {
  return has ? String(number, 1) : String("--");
}

// Such as:   widgets: kept: Haifa: partly_cloudy "Partly cloudy" 23.4 C (high 26.1, low 17.0) | USD>ILS 3.3500
void widgetValuesPrint() {
  if (!WIDGETS_DEBUG) return;
  Serial.print("  widgets: kept:");
  if (cityCount == 0 && rateCount == 0) Serial.print(" none");
  for (int i = 0; i < cityCount; i++) {
    const WeatherValue &w = cities[i];
    Serial.printf(" %s: %s \"%s\" %s C (high %s, low %s) |", w.city, w.picture, w.words,
                  shown(w.hasTemperature, w.temperature).c_str(),
                  shown(w.hasHigh, w.high).c_str(), shown(w.hasLow, w.low).c_str());
  }
  for (int i = 0; i < rateCount; i++) {
    const RateValue &r = rates[i];
    Serial.printf(" %s>%s %s |", r.from, r.to, r.known ? String(r.rate, 4).c_str() : "--");
  }
  Serial.println();
}
