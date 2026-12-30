// exchange_rate_widget.h
// The exchange rate widget: a card with its two currencies ("USD > ILS") and the rate under them.
//
// The rate is the one that the server sent with the last heartbeat (widget_values.h). Until there
// is one, and whenever the server sends none, the widget shows "--".
//
// The main program makes the card and tells this file what happens to it:
//
//   exchangeRateWidgetsForget()      the screen is being drawn again: its widgets are gone
//   exchangeRateWidgetMake(...)      once for each exchange rate widget of the screen
//   exchangeRateWidgetsShowValues()  after the screen was drawn, and when a heartbeat brought new values

#pragma once
#include <lvgl.h>

void exchangeRateWidgetsForget();

// card: the widget's empty card, already in its place. width: how wide a text may be, in pixels
void exchangeRateWidgetMake(lv_obj_t *card, const char *from, const char *to, int width);

void exchangeRateWidgetsShowValues();
