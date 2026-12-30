// weather_widget.cpp - see weather_widget.h

#include "weather_widget.h"
#include "sky_pictures.h"
#include "widget_values.h"
#include <Arduino.h>
#include <math.h>
#include <string.h>

static const int MOST_ON_A_SCREEN = 12;
static const uint32_t MAIN_COLOR = 0xFFFFFF, SOFT_COLOR = 0xB0B8C8;
static const int PICTURE = 48;                    // the pictures are 48 x 48
static const int PICTURE_TOP_IN_LARGE = 34;       // in the large size: under the city's line
static const char *NOT_KNOWN = "--";
static const char *DEGREES = "\xC2\xB0";          // the small circle of "23°"

// Until the first answer has come, and for a city the server sent nothing for
static const char *PICTURE_WHILE_WAITING = "loading";
static const char *WORDS_WHILE_WAITING = "Loading...";

struct WeatherWidget {
  lv_obj_t *picture, *temperature;
  lv_obj_t *words, *range;                        // only in the large size; nullptr in the small one
  char city[25];
  bool fahrenheit, large;
  int roomForTemperature;                         // how wide the temperature may be, in pixels
  int roomForRange;                               // and the line of the highest and lowest (large size)
};
static WeatherWidget widgets[MOST_ON_A_SCREEN];
static int widgetCount = 0;

// A text of one line, at a place inside the card. width 0: as wide as the text.
// A text that is wider than its width ends in three dots.
static lv_obj_t *makeText(lv_obj_t *card, const lv_font_t *font, uint32_t color, int x, int y, int width, const char *text) {
  lv_obj_t *label = lv_label_create(card);
  lv_obj_set_style_text_font(label, font, 0);
  lv_obj_set_style_text_color(label, lv_color_hex(color), 0);
  if (width > 0) {
    lv_label_set_long_mode(label, LV_LABEL_LONG_DOT);
    lv_obj_set_size(label, width, lv_font_get_line_height(font));
  }
  lv_label_set_text(label, text);
  lv_obj_set_pos(label, x, y);
  return label;
}

void weatherWidgetsForget() {
  widgetCount = 0;
}

void weatherWidgetMake(lv_obj_t *card, const char *city, bool fahrenheit, bool large, int width, int height) {
  WeatherWidget made;
  memset(&made, 0, sizeof(made));
  strlcpy(made.city, city, sizeof(made.city));
  made.fahrenheit = fahrenheit;
  made.large = large;
  const char *title = city[0] ? city : "-";

  made.picture = lv_image_create(card);
  lv_image_set_src(made.picture, skyPicture(PICTURE_WHILE_WAITING));

  if (large) {
    // The city on top; under it the picture with the temperature next to it; then the sky in
    // words; then the day's highest and lowest.
    const int edge = 10, textWidth = width - 2 * edge;
    const int pictureTop = PICTURE_TOP_IN_LARGE, temperatureLeft = edge + PICTURE + 8;
    makeText(card, &lv_font_montserrat_14, MAIN_COLOR, edge, 10, textWidth, title);
    lv_obj_set_pos(made.picture, edge, pictureTop);
    made.temperature = makeText(card, &lv_font_montserrat_48, MAIN_COLOR, temperatureLeft, pictureTop, 0, NOT_KNOWN);
    made.roomForTemperature = width - temperatureLeft - 6;
    made.words = makeText(card, &lv_font_montserrat_14, MAIN_COLOR, edge, height - 54, textWidth, WORDS_WHILE_WAITING);
    made.range = makeText(card, &lv_font_montserrat_14, SOFT_COLOR, edge, height - 32, textWidth, "");
    made.roomForRange = textWidth;
  } else {
    // The picture on the left; next to it the temperature, and the city under it
    const int edge = 10, textLeft = edge + PICTURE + 9, textWidth = width - textLeft - 6;
    lv_obj_set_pos(made.picture, edge, (height - PICTURE) / 2);
    made.temperature = makeText(card, &lv_font_montserrat_24, MAIN_COLOR, textLeft, height / 2 - 25, 0, NOT_KNOWN);
    made.roomForTemperature = textWidth;
    makeText(card, &lv_font_montserrat_14, SOFT_COLOR, textLeft, height / 2 + 6, textWidth, title);
  }

  if (widgetCount >= MOST_ON_A_SCREEN) {            // drawn, and stays as it is
    WIDGETS_SAY("  widgets: weather in %s: too many on one screen, this one stays --\n", title);
    return;
  }
  widgets[widgetCount++] = made;
  WIDGETS_SAY("  widgets: weather in %s: made, %s, %d x %d px, %s (number %d on this screen)\n", title,
              large ? "large" : "small", width, height, fahrenheit ? "Fahrenheit" : "Celsius", widgetCount);
}

// "23°", in the widget's units, or "--" when the server sent no number
static void temperatureText(char *text, size_t room, bool has, float celsius, bool fahrenheit) {
  if (!has) { snprintf(text, room, "%s", NOT_KNOWN); return; }
  long whole = lroundf(fahrenheit ? celsius * 9 / 5 + 32 : celsius);
  snprintf(text, room, "%ld%s", whole, DEGREES);
}

void weatherWidgetsShowValues() {
  for (int i = 0; i < widgetCount; i++) {
    WeatherWidget &w = widgets[i];
    const WeatherValue *weather = weatherIn(w.city);

    const char *picture = weather ? weather->picture : PICTURE_WHILE_WAITING;
    lv_image_set_src(w.picture, skyPicture(picture));

    char temperature[12];
    temperatureText(temperature, sizeof(temperature), weather && weather->hasTemperature,
                    weather ? weather->temperature : 0, w.fahrenheit);
    // The large size writes the temperature in the big font, if there is room for it
    const lv_font_t *font = &lv_font_montserrat_24;
    if (w.large && lv_text_get_width(temperature, strlen(temperature), &lv_font_montserrat_48, 0) <= w.roomForTemperature) {
      font = &lv_font_montserrat_48;
    }
    lv_obj_set_style_text_font(w.temperature, font, 0);
    lv_label_set_text(w.temperature, temperature);
    if (w.large) {                                  // in the middle of the picture's height
      lv_obj_set_y(w.temperature, PICTURE_TOP_IN_LARGE + (PICTURE - lv_font_get_line_height(font)) / 2);
    }

    char range[40] = "";
    if (w.large) {
      lv_label_set_text(w.words, weather ? weather->words : WORDS_WHILE_WAITING);
      if (weather && weather->hasHigh && weather->hasLow) {
        char high[12], low[12];
        temperatureText(high, sizeof(high), true, weather->high, w.fahrenheit);
        temperatureText(low, sizeof(low), true, weather->low, w.fahrenheit);
        // As much as there is room for: the words, then closer together, then only the numbers.
        // The room is the number kept when the widget was made: a text that was only just made
        // does not know its own width yet, and says 0.
        const char *ways[] = {"High %s   Low %s", "High %s  Low %s", "%s / %s"};
        for (const char *way : ways) {
          snprintf(range, sizeof(range), way, high, low);
          if (lv_text_get_width(range, strlen(range), &lv_font_montserrat_14, 0) <= w.roomForRange) break;
        }
      }
      lv_label_set_text(w.range, range);
    }

    WIDGETS_SAY("  widgets: weather in %s: picture %s%s, shows %s%s%s%s%s%s\n", w.city[0] ? w.city : "-", picture,
                hasSkyPicture(picture) ? "" : " (no such picture: the cloud)", temperature,
                w.large ? ", \"" : "", w.large ? (weather ? weather->words : WORDS_WHILE_WAITING) : "",
                w.large ? "\", " : "", w.large ? (range[0] ? range : "no high and low") : "",
                weather ? "" : " (the server sent nothing for this city)");
  }
}
