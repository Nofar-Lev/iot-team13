// widget_values.h
// The values of the weather and the exchange rate widgets, as the server sends them.
//
// The device never asks a weather service or a bank. The server gives the last values it has
// with the answer to every heartbeat, in "widget_values" (Documentation/
// server_api_for_the_device.md, section 3). This file takes them out of that answer and keeps
// them, so that a widget can ask for its own.
//
// The server decides everything: which picture, which words, and whether there is a number at
// all. Nothing here works out whether it is day or night, or how old a value is.
//
//   widgetValuesTake(...)   after every heartbeat that was answered
//   weatherIn("Haifa")      what a weather widget shows; nullptr: the server sent nothing for it
//   rateOf("USD", "ILS")    what an exchange rate widget shows; nullptr likewise

#pragma once
#include <ArduinoJson.h>

// 1: everything about the widgets' values is told on the Serial Monitor, in lines that start with
// "  widgets:". For the first runs on the board. 0: nothing is printed.
#define WIDGETS_DEBUG 1
#if WIDGETS_DEBUG
  #define WIDGETS_SAY(...) Serial.printf(__VA_ARGS__)
#else
  #define WIDGETS_SAY(...) do {} while (0)
#endif

static const int MOST_CITIES = 12;   // more than a layout is likely to have; the rest are left out
static const int MOST_RATES  = 9;    // every pair that the editor offers

struct WeatherValue {
  char city[25];              // as in the widget's setting (at most 24 letters)
  char picture[24];           // "condition": the name of the picture to draw, such as "partly_cloudy"
  char words[32];             // "condition_label": the words to write, such as "Partly cloudy"
  bool hasTemperature, hasHigh, hasLow;   // false: the server sent null, and the widget shows "--"
  float temperature, high, low;           // always in Celsius
};

struct RateValue {
  char from[4], to[4];        // "USD", "ILS"
  bool known;                 // false: the server sent null, and the widget shows "--"
  float rate;                 // how many of "to" one of "from" is worth
};

// Takes the values out of the heartbeat's answer: pass it the answer's "widget_values".
// An answer without them changes nothing: what was kept stays.
// true: something is different from what was kept, so the widgets have something new to show.
bool widgetValuesTake(JsonVariantConst values);

const WeatherValue *weatherIn(const char *city);
const RateValue *rateOf(const char *from, const char *to);

// One line on the Serial Monitor with everything that is kept (only with WIDGETS_DEBUG)
void widgetValuesPrint();
