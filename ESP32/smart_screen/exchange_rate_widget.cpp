// exchange_rate_widget.cpp - see exchange_rate_widget.h

#include "exchange_rate_widget.h"
#include "widget_values.h"
#include <Arduino.h>
#include <string.h>

static const int MOST_ON_A_SCREEN = 12;           // a screen has room for 12 widgets of this size
static const uint32_t TITLE_COLOR = 0xB0B8C8, VALUE_COLOR = 0xFFFFFF;
static const char *NOT_KNOWN = "--";

struct ExchangeRateWidget {
  lv_obj_t *value;            // the text that shows the rate
  char from[4], to[4];
  int width;
};
static ExchangeRateWidget widgets[MOST_ON_A_SCREEN];
static int widgetCount = 0;

static lv_obj_t *makeText(lv_obj_t *parent, const lv_font_t *font, uint32_t color, const char *text) {
  lv_obj_t *label = lv_label_create(parent);
  lv_obj_set_style_text_font(label, font, 0);
  lv_obj_set_style_text_color(label, lv_color_hex(color), 0);
  lv_label_set_text(label, text);
  return label;
}

void exchangeRateWidgetsForget() {
  widgetCount = 0;
}

void exchangeRateWidgetMake(lv_obj_t *card, const char *from, const char *to, int width) {
  lv_obj_set_flex_flow(card, LV_FLEX_FLOW_COLUMN);          // the two texts, one under the other, centred
  lv_obj_set_flex_align(card, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER);

  char title[16];
  snprintf(title, sizeof(title), "%s > %s", from, to);
  makeText(card, &lv_font_montserrat_14, TITLE_COLOR, title);
  lv_obj_t *value = makeText(card, &lv_font_montserrat_24, VALUE_COLOR, NOT_KNOWN);

  if (widgetCount >= MOST_ON_A_SCREEN) {                    // drawn, and stays "--"
    WIDGETS_SAY("  widgets: exchange rate %s: too many on one screen, this one stays --\n", title);
    return;
  }
  ExchangeRateWidget &w = widgets[widgetCount++];
  w.value = value;
  w.width = width;
  strlcpy(w.from, from, sizeof(w.from));
  strlcpy(w.to, to, sizeof(w.to));
  WIDGETS_SAY("  widgets: exchange rate %s: made, %d px wide (number %d on this screen)\n", title, width, widgetCount);
}

void exchangeRateWidgetsShowValues() {
  for (int i = 0; i < widgetCount; i++) {
    ExchangeRateWidget &w = widgets[i];
    const RateValue *rate = rateOf(w.from, w.to);

    char text[16];
    if (rate && rate->known) snprintf(text, sizeof(text), "%.2f", rate->rate);
    else                     snprintf(text, sizeof(text), "%s", NOT_KNOWN);

    // A long number in a narrow widget: the smaller font
    const lv_font_t *font = &lv_font_montserrat_24;
    if (lv_text_get_width(text, strlen(text), font, 0) > w.width - 10) font = &lv_font_montserrat_14;
    lv_obj_set_style_text_font(w.value, font, 0);
    lv_label_set_text(w.value, text);

    WIDGETS_SAY("  widgets: exchange rate %s > %s: shows %s%s\n", w.from, w.to, text,
                !rate ? " (the server sent nothing for this pair)"
                : !rate->known ? " (the server sent no rate: it has none)" : "");
  }
}
