// weather_widget.h
// The weather widget: the picture of the sky, the temperature and the city; and in its large
// size (2x2) also the sky in words and the day's highest and lowest.
//
// Everything it shows is what the server sent with the last heartbeat (widget_values.h): the
// server names the picture and the words, and sends the temperatures or none. A temperature
// that the server did not send shows "--". Until the first answer has come, the widget shows
// the picture of "loading".
//
// The main program makes the card and tells this file what happens to it:
//
//   weatherWidgetsForget()       the screen is being drawn again: its widgets are gone
//   weatherWidgetMake(...)       once for each weather widget of the screen
//   weatherWidgetsShowValues()   after the screen was drawn, and when a heartbeat brought new values

#pragma once
#include <lvgl.h>

void weatherWidgetsForget();

// card: the widget's empty card, already in its place, and its size in pixels.
// large: the 2x2 size. fahrenheit: the widget's setting; the server always sends Celsius.
void weatherWidgetMake(lv_obj_t *card, const char *city, bool fahrenheit, bool large, int width, int height);

void weatherWidgetsShowValues();
