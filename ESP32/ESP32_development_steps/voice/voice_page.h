// voice_page.h
// The Voice page: what the assistant heard, its question or its result, and the buttons.
// It is always the last page, after the layout's screens, and opens by itself when somebody
// speaks or types on the website. The rules are in
// Documentation/web_app_design_decisions/assistant.md, and are the same as on the website's
// /device page.
//
// The main program does four things with it:
//   setup():        voiceBuild(...)          once, after its own screen is built
//   loop():         voiceLoop(...)           every time, and does what it answers
//   on a swipe:     voiceOpen(), voiceClose()
//   in its list:    voiceLitReminder()       the reminder to light up

#pragma once
#include <lvgl.h>
#include <string>

// How the page asks the server, without ever waiting for it: one function hands a request over,
// and the other says whether the answer is here (voice_net.h has both).
typedef bool (*VoiceStart)(const char *method, const char *path, const std::string &body);
typedef bool (*VoiceAnswer)(int &status, std::string &answer);

// The microphone on the device (voice_mic.h has all of them). The page never waits for it either.
static const int VOICE_MOST_SECONDS = 15;   // a recording stops by itself after that
enum MicState {
  MIC_NONE,        // there is none: no button
  MIC_READY,
  MIC_RECORDING,
  MIC_SENDING      // until the server has understood it
};
struct VoiceMic {
  MicState (*state)();
  bool (*start)();
  void (*finish)();
  void (*cancel)();
  void (*maySend)();          // the server knows that this recording comes
  const char *(*problem)();   // why the last recording came to nothing, or nullptr
};

// What voiceLoop asks the main program to do
enum VoiceWish {
  VOICE_NOTHING,
  VOICE_FETCH_THE_LIST,   // a reminder was just changed: get the new list now, not in 2 seconds
  VOICE_SHOW_THE_LIST,    // go to the screen with the reminders. If there is none: voiceStay()
  VOICE_REDRAW_THE_LIST   // the light on the changed reminder goes out
};

void voiceBuild(lv_obj_t *parent, VoiceStart start, VoiceAnswer answer, const VoiceMic &mic);
void voiceSetScreens(int count);   // how many screens come before this page, for the dots

// busy: a reminder rings. Nothing is asked or counted then, so that Done and Snooze answer at once.
VoiceWish voiceLoop(bool busy);

void voiceOpen();    // a swipe brought the user here
void voiceClose();
void voiceStay();    // no screen shows the list: the result stays here 15 seconds, to be read
bool voiceIsOpen();

// For the log: what just changed on the page and how late it is here, or "" for nothing
std::string voiceNews();

// The id of the reminder to light up now, or "" for none
const char *voiceLitReminder();
