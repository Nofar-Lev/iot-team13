// busy_message.h
// A message in the middle of the display while the device is getting something that its
// screens need before they are whole: today, the background pictures, when the device is set
// up or a picture was added.
//
// While it shows, the screens are held on purpose: a touch does not reach what is under it,
// and a swipe is ignored (smart_screen.ino asks busyMessageIsShown()). Nobody should move
// through screens that do not have their backgrounds yet, and the device cannot look at the
// touch screen anyway while it fetches a picture or writes it to its storage. The message
// says why the display does not answer, and for how long.
//
// A reminder that rings is drawn above it, and works as always.

#pragma once
#include <lvgl.h>

// Once, when the screen is built. `screen`: the main screen; the message is made on top of
// everything that was made on it before.
void busyMessageBuild(lv_obj_t *screen);

// Shows the message, and draws it at once: the caller is about to do something that takes
// long, and the display would otherwise show it only afterwards.
// title: what the device is doing ("Getting the backgrounds"). detail: how far it is
// ("3 of 6"), or "" for none.
void busyMessageShow(const char *title, const char *detail);

void busyMessageHide();
bool busyMessageIsShown();
