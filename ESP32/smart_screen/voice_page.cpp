// voice_page.cpp - see voice_page.h
//
// It asks "GET api/assistant" again and again, and looks at the "revision" in the answer: a
// number that grows with every change. The same number means that there is nothing new to draw.
// The requests are made in the background (voice_net.cpp), so the page never waits for one.
// (Later the heartbeat will carry that number, and this extra request can go.)

#include "voice_page.h"
#include <ArduinoJson.h>

// ---------- The rules ----------
static const uint32_t ASK_EVERY_MS         = 500;
static const uint32_t TRY_AGAIN_MS         = 500;     // after a lost request
static const int      LOST_BEFORE_SLOWER   = 3;       // after so many in a row: 1, 2, and then 4 seconds
static const uint32_t LOST_MS              = 10000;   // no answer for so long: the connection is lost
static const uint32_t A_GLANCE_MS          = 2000;    // "Added", before the list shows it
static const uint32_t READING_MS           = 15000;   // "Added. Once, tomorrow at 09:00"
static const uint32_t LIGHT_MS             = 10000;   // how long the changed reminder is lit up
static const int      MOST_MOVEMENT        = 30;      // a press that moved further is a swipe

static const char *NOTHING_HAPPENING = "What should I remember?";
static const char *WHAT_TO_DO        = "Speak or type on the website, and it shows here.";
static const char *WHAT_TO_DO_HERE   = "Tap the button and speak, or use the website.";

// ---------- The look, as on the website's Voice page ----------
// One plain colour: the screen has too few steps of colour for the website's gradient, and shows stripes.
static const uint32_t PAGE_COLOR = 0x21284A, MAIN_COLOR = 0x5D69E6;
static const int TEXT_X = 36, TEXT_Y = 18, TEXT_WIDTH = 408;
static const int TEXT_HEIGHT = 272, TEXT_HEIGHT_ABOVE_BUTTONS = 196;
static const uint32_t STOP_COLOR = 0xD64545;
static const int BUTTON_WIDTH = 150, BUTTON_HEIGHT = 56;

// ---------- The conversation, as the server told it last ----------
static bool        known = false;        // false until the first answer, and after a lost connection
static long        revision = -1;
static std::string stage = "idle";
static std::string changedId;            // after a command: the reminder it changed
static bool        hasChanged = false, wasRemoved = false, isToday = false;

// ---------- The page ----------
static VoiceStart  startRequest = nullptr;
static VoiceAnswer takeAnswer = nullptr;
static lv_obj_t   *page, *textBox, *heardLabel, *messageLabel, *secondsLabel, *buttonsRow, *dotsRow;
static lv_obj_t   *yesButton, *noButton, *oneButton, *oneLabel;
static bool        isOpen = false;
static bool        openedByItself = false;   // and not with a swipe: then it also closes by itself
static bool        isShowingAResult = false;

static VoiceMic    mic;
static lv_obj_t   *micButton, *micPicture, *stopPicture;
static MicState    micWas = MIC_NONE;        // what the page shows: MIC_RECORDING, MIC_SENDING, or neither
static uint32_t    recordingSince = 0;
static bool        serverThinksWeListen = false;   // told with "on": true, and not yet with false
static bool        isListeningOnItsWay = false;    // the request that tells it

enum Press { PRESS_NONE, PRESS_YES, PRESS_NO, PRESS_ONE, PRESS_MIC };
static Press       pressed = PRESS_NONE;     // a press is kept here, and handled in voiceLoop
static lv_point_t  pressedAt;

// ---------- Times (in the milliseconds of lv_tick_get; 0 = none) ----------
static bool        isAsking = false, isPressOnItsWay = false;   // a request is in the background
static uint32_t    failingSince = 0, lastAnswerAt = 0;
static int         lostInARow = 0;
static std::string news;
static uint32_t    askAt = 0, answerUntil = 0, leaveAt = 0, lightUntil = 0, busySince = 0;
static bool        listIsNext = false;       // at leaveAt: go to the list, and not just back
static bool        fetchNow = false;
static std::string litId;

static bool isDue(uint32_t moment) { return moment != 0 && (int32_t)(lv_tick_get() - moment) >= 0; }
static uint32_t in(uint32_t ms) { uint32_t t = lv_tick_get() + ms; return t ? t : 1; }

static bool isOver(const std::string &s) { return s == "done" || s == "cancelled" || s == "failed"; }

// The fonts on the device have English letters only. The few other signs that the server
// uses are replaced; anything else becomes "?", where the font would draw an empty box.
static std::string forTheFont(const char *text) {
  static const char *const SIGNS[][2] = {
    {"\xE2\x9C\x93", LV_SYMBOL_OK}, {"\xE2\x80\xA6", "..."}, {"\xE2\x80\x99", "'"}, {"\xE2\x80\x98", "'"},
    {"\xE2\x80\x9C", "\""}, {"\xE2\x80\x9D", "\""}, {"\xE2\x80\x93", "-"}, {"\xE2\x80\x94", "-"},
    {"\xC2\xB0", "\xC2\xB0"}, {"\xC2\xA0", " "},
  };
  std::string out;
  for (const char *c = text ? text : ""; *c;) {
    if ((unsigned char)*c < 0x80) { out += *c++; continue; }
    bool found = false;
    for (auto &sign : SIGNS) {
      size_t length = strlen(sign[0]);
      if (strncmp(c, sign[0], length) == 0) { out += sign[1]; c += length; found = true; break; }
    }
    if (found) continue;
    out += '?';
    c++;
    while (((unsigned char)*c & 0xC0) == 0x80) c++;   // the rest of the same letter
  }
  return out;
}

// ---------- Drawing ----------
static void setVisible(lv_obj_t *object, bool visible) {
  if (visible) lv_obj_remove_flag(object, LV_OBJ_FLAG_HIDDEN);
  else lv_obj_add_flag(object, LV_OBJ_FLAG_HIDDEN);
}

// A short text stands in the middle. One that is too long starts at the top, and is scrolled.
static void placeTheText(bool aboveButtons) {
  int height = aboveButtons ? TEXT_HEIGHT_ABOVE_BUTTONS : TEXT_HEIGHT;
  lv_obj_set_height(textBox, height);
  lv_obj_set_style_pad_top(textBox, 0, 0);
  lv_obj_update_layout(textBox);
  int used = lv_obj_get_height(messageLabel);
  if (!lv_obj_has_flag(heardLabel, LV_OBJ_FLAG_HIDDEN)) used += lv_obj_get_height(heardLabel) + 10;
  if (used < height) lv_obj_set_style_pad_top(textBox, (height - used) / 2, 0);
  lv_obj_scroll_to_y(textBox, 0, LV_ANIM_OFF);
}

static void draw(const std::string &heard, const std::string &message, bool yesAndNo, const char *one) {
  lv_label_set_text(heardLabel, heard.c_str());
  setVisible(heardLabel, !heard.empty());
  lv_label_set_text(messageLabel, message.c_str());
  setVisible(yesButton, yesAndNo);
  setVisible(noButton, yesAndNo);
  setVisible(oneButton, one != nullptr);
  setVisible(micButton, false);
  if (one) lv_label_set_text(oneLabel, one);
  lv_label_set_text(secondsLabel, "");
  lv_obj_set_style_opa(buttonsRow, LV_OPA_COVER, 0);
  placeTheText(yesAndNo || one != nullptr);
}

static void showMicButton(bool isRecording) {
  if (mic.state() == MIC_NONE) return;
  setVisible(micButton, true);
  setVisible(micPicture, !isRecording);
  setVisible(stopPicture, isRecording);
  lv_obj_set_style_bg_color(micButton, lv_color_hex(isRecording ? STOP_COLOR : MAIN_COLOR), 0);
  placeTheText(true);
}

static void stopWaiting() {
  leaveAt = 0;
  listIsNext = false;
}

static void drawNothingHappening() {
  isShowingAResult = false;
  answerUntil = 0;
  draw(mic.state() == MIC_NONE ? WHAT_TO_DO : WHAT_TO_DO_HERE, NOTHING_HAPPENING, false, nullptr);
  showMicButton(false);
}

static bool micIsBusy() { return micWas == MIC_RECORDING || micWas == MIC_SENDING; }

// What is being recorded is thrown away: the user left, a reminder rings, or a sentence came from the
// website. A recording that is on its way was finished by the user, so it is not a thing to take back.
static void dropTheRecording() {
  if (micWas != MIC_RECORDING) return;
  mic.cancel();
  micWas = MIC_READY;
  drawNothingHappening();
}

static void tapTheMic() {
  if (mic.state() == MIC_RECORDING) { mic.finish(); return; }
  if (micIsBusy() || !mic.start()) return;     // the last one is still on its way
  micWas = MIC_RECORDING;
  recordingSince = lv_tick_get();
  stopWaiting();
  answerUntil = 0;                             // a Yes that was awaited is dropped: the user says it again
  draw("", "Listening...", false, nullptr);
  showMicButton(true);
}

// Follows the microphone, which works in the background
static void updateTheMic() {
  if (!micIsBusy()) return;
  MicState now = mic.state();
  if (now == MIC_RECORDING) {
    static int shown = -1;
    int seconds = (lv_tick_get() - recordingSince) / 1000;
    if (seconds == shown && lv_label_get_text(secondsLabel)[0]) return;
    shown = seconds;
    lv_label_set_text_fmt(secondsLabel, "%d of %d seconds. Tap to finish.", seconds, VOICE_MOST_SECONDS);
  } else if (now != micWas) {
    micWas = now;
    if (now == MIC_SENDING) {
      serverThinksWeListen = false;            // the recording itself will end that
      draw("", "Sending...", false, nullptr);
      return;
    }
    const char *problem = mic.problem();
    if (!problem) {                            // sent: the next answer brings what became of it,
      revision = -1;                           // and is shown also if it was seen on the way
      return;
    }
    drawNothingHappening();
    lv_label_set_text(messageLabel, problem);
    placeTheText(true);
    isShowingAResult = true;                   // gone when the page is opened again
  }
}

static void updateSeconds() {
  static int shown = -1;
  int seconds = answerUntil == 0 ? -1 : (int32_t)(answerUntil - lv_tick_get() + 999) / 1000;
  if (seconds < 0 && answerUntil != 0) seconds = 0;
  if (seconds == shown && (seconds < 0 || lv_label_get_text(secondsLabel)[0])) return;
  shown = seconds;
  if (seconds >= 0) lv_label_set_text_fmt(secondsLabel, "%d second%s left", seconds, seconds == 1 ? "" : "s");
}

// ---------- Opening and closing ----------
static void putOut() {
  lightUntil = 0;
  litId.clear();
}

void voiceOpen() {
  isOpen = true;
  openedByItself = false;
  setVisible(page, true);
}

void voiceClose() {
  stopWaiting();
  dropTheRecording();
  isOpen = false;
  openedByItself = false;
  setVisible(page, false);
  if (isShowingAResult) drawNothingHappening();   // it was read
}

bool voiceIsOpen() { return isOpen; }
std::string voiceNews() {
  std::string latest;
  latest.swap(news);
  return latest;
}
const char *voiceLitReminder() { return litId.c_str(); }

// Back to the screen that was on. Somebody who came with a swipe stays.
static void leave() {
  stopWaiting();
  if (openedByItself) voiceClose();
  else drawNothingHappening();
}

void voiceStay() {
  putOut();
  leaveAt = in(READING_MS);
  listIsNext = false;
  setVisible(oneButton, true);
  lv_label_set_text(oneLabel, "Done");
  placeTheText(true);
}

// ---------- Taking in what the server says ----------
// isAfterLeaving: this answers "nobody is speaking any more"
static void take(const std::string &answer, bool isAfterLeaving) {
  JsonDocument doc;
  if (deserializeJson(doc, answer)) return;
  // A refused press comes with the conversation as it is now, inside the refusal.
  JsonVariant c = doc.as<JsonVariant>();
  if (c["conversation"].is<JsonObject>()) c = c["conversation"].as<JsonVariant>();
  if (!c["revision"].is<long>()) return;

  // Then an old result is not news. A lower number: the server was started again.
  bool justConnected = !known || c["revision"].as<long>() < revision;
  std::string newStage = c["stage"] | "idle";
  bool isNew = justConnected || c["revision"].as<long>() != revision || newStage != stage;
  known = true;
  revision = c["revision"];
  stage = newStage;

  bool waitsForTheUser = stage == "asking" || stage == "confirming";
  uint32_t until = waitsForTheUser && c["seconds_left"].is<float>() ? in((uint32_t)(c["seconds_left"].as<float>() * 1000)) : 0;
  answerUntil = micIsBusy() ? 0 : until;     // while recording, the line shows the recording's seconds
  if (!isNew) return;
  if (pressed != PRESS_MIC) pressed = PRESS_NONE;
  news = stage + ", revision " + std::to_string(revision);
  if (answerUntil) news += ", " + std::to_string((int32_t)(answerUntil - lv_tick_get()) / 1000) + " seconds left";
  if (lastAnswerAt) news += ", " + std::to_string(lv_tick_get() - lastAnswerAt) + " ms after the last answer";

  bool over = isOver(stage);
  if (justConnected && isOpen && isShowingAResult && (over || stage == "idle")) return;   // it is being read

  // Somebody who left in the middle of a question is not called back to read "Cancelled".
  bool opens = stage != "idle" && stage != "cancelled" && !(over && justConnected);
  if (micIsBusy()) {
    if (micWas == MIC_RECORDING && stage == "listening" && c["message"].is<const char *>()) {
      draw("Listening...", forTheFont(c["message"]), false, nullptr);   // the question, while it is answered
      showMicButton(true);
    }
    if (!opens || stage == "listening") return;          // our own recording, which goes on
    dropTheRecording();
    micWas = MIC_READY;                                  // it was sent, and this is what became of it
    answerUntil = until;
  }
  if (isAfterLeaving && stage == "cancelled") return;    // the page says already what happened
  // The user left while speaking. A question that was being answered waits again, and is not a reason
  // to call them back.
  if (isAfterLeaving && !isOpen) opens = false;
  if (opens) {
    stopWaiting();
    if (lightUntil) lightUntil = in(0);      // voiceLoop puts it out, and has the list drawn again
    if (!isOpen) { voiceOpen(); openedByItself = true; }
  }
  bool waitsUnseen = isAfterLeaving && waitsForTheUser;
  if ((!isOpen && !waitsUnseen) || stage == "idle" || (over && justConnected)) {
    drawNothingHappening();
    if (isOpen) leave();
    return;
  }

  JsonVariant changed = c["changed"];
  hasChanged = changed.is<JsonObject>();
  changedId  = changed["reminder_id"] | "";
  wasRemoved = changed["removed"] | false;
  isToday    = changed["is_today"] | false;

  std::string heard = c["heard"].is<const char *>() ? "You said: " + forTheFont(c["heard"]) : "";
  std::string message = forTheFont(c["message"] | "");
  if (stage == "listening") {
    if (message.empty()) message = "Listening...";
    else heard = "Listening...";                // the question stays in sight while it is answered
  }
  if (stage == "thinking") message = "Thinking...";

  bool isRead = over && stage != "cancelled" && !(hasChanged && isToday);
  draw(heard, message, stage == "confirming", stage == "asking" ? "Cancel" : (isRead ? "Done" : nullptr));
  if (waitsForTheUser) showMicButton(false);   // to answer by voice, or to say it again differently
  isShowingAResult = over;

  stopWaiting();
  if (!over) return;
  if (stage == "cancelled") leaveAt = in(A_GLANCE_MS);
  else if (hasChanged && isToday) { leaveAt = in(A_GLANCE_MS); listIsNext = true; }
  else if (hasChanged) leaveAt = in(READING_MS);
  // An answer, or a problem: it stays until Done, or a swipe.
  if (hasChanged) fetchNow = true;
}

static const char *LISTENING_ADDRESS = "api/assistant/listening";

// A press is felt at once, also when the answer takes a while.
static void showSending() {
  lv_obj_set_style_opa(buttonsRow, LV_OPA_50, 0);
  answerUntil = 0;
  lv_label_set_text(secondsLabel, "Sending...");
}

static void ask(const char *method, const char *path, const std::string &body) {
  if (!startRequest(method, path, body)) return;   // cannot happen while isAsking is kept
  isAsking = true;
  isListeningOnItsWay = strcmp(path, LISTENING_ADDRESS) == 0;
  isPressOnItsWay = !body.empty() && !isListeningOnItsWay;
  if (isPressOnItsWay) showSending();
}

static void answered(int status, const std::string &answer) {
  bool wasPress = isPressOnItsWay;
  bool wasListening = isListeningOnItsWay;
  isAsking = isPressOnItsWay = isListeningOnItsWay = false;
  if (status == 200 || status == 409) {
    failingSince = 0;
    lostInARow = 0;
    if (wasPress) { lv_obj_set_style_opa(buttonsRow, LV_OPA_COVER, 0); lv_label_set_text(secondsLabel, ""); }
    take(answer, wasListening && !serverThinksWeListen);
    lastAnswerAt = in(0);
    askAt = in(ASK_EVERY_MS);
    return;
  }

  if (wasPress) {
    // The question is still there, so the press can be tried again.
    lv_obj_set_style_opa(buttonsRow, LV_OPA_COVER, 0);
    lv_label_set_text(secondsLabel, "That did not get through. Try again.");
  }
  // One lost request is nothing: what is on the page stays true. After a longer time without
  // an answer, nobody knows what happened meanwhile.
  if (failingSince == 0) failingSince = in(0);
  if (lv_tick_get() - failingSince > LOST_MS) known = false;
  if (status == 404 && !isShowingAResult) lv_label_set_text(messageLabel, "This server has no assistant yet.");
  lostInARow++;
  askAt = in(TRY_AGAIN_MS << LV_CLAMP(0, lostInARow - LOST_BEFORE_SLOWER, 3));
}

// ---------- The buttons ----------
static void onPressed(lv_event_t *) { lv_indev_get_point(lv_indev_active(), &pressedAt); }

static void onClicked(lv_event_t *event) {
  // A swipe that begins and ends on a wide "Yes" must not count as a Yes.
  lv_point_t now;
  lv_indev_get_point(lv_indev_active(), &now);
  if (LV_ABS(now.x - pressedAt.x) > MOST_MOVEMENT || LV_ABS(now.y - pressedAt.y) > MOST_MOVEMENT) return;
  pressed = (Press)(intptr_t)lv_event_get_user_data(event);
  bool isSent = pressed == PRESS_YES || pressed == PRESS_NO || (pressed == PRESS_ONE && stage == "asking");
  if (isSent) showSending();
}

static lv_obj_t *makeRow(int y, int height, int gap) {
  lv_obj_t *row = lv_obj_create(page);
  lv_obj_remove_style_all(row);
  lv_obj_set_pos(row, 0, y);
  lv_obj_set_size(row, 480, height);
  lv_obj_set_flex_flow(row, LV_FLEX_FLOW_ROW);
  lv_obj_set_flex_align(row, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER);
  lv_obj_set_style_pad_column(row, gap, 0);
  lv_obj_remove_flag(row, LV_OBJ_FLAG_SCROLLABLE);
  lv_obj_remove_flag(row, LV_OBJ_FLAG_CLICKABLE);
  return row;
}

static lv_obj_t *makePageButton(const char *text, bool isMain, Press press, lv_obj_t **label) {
  lv_obj_t *button = lv_button_create(buttonsRow);
  lv_obj_set_size(button, BUTTON_WIDTH, BUTTON_HEIGHT);
  lv_obj_set_ext_click_area(button, 8);               // a touch just beside it counts too
  lv_obj_set_style_radius(button, 14, 0);
  lv_obj_set_style_shadow_width(button, 0, 0);
  lv_obj_set_style_bg_color(button, isMain ? lv_color_hex(MAIN_COLOR) : lv_color_white(), 0);
  lv_obj_set_style_bg_opa(button, isMain ? LV_OPA_COVER : LV_OPA_10, 0);
  lv_obj_set_style_border_color(button, lv_color_white(), 0);
  lv_obj_set_style_border_opa(button, LV_OPA_30, 0);
  lv_obj_set_style_border_width(button, isMain ? 0 : 1, 0);
  lv_obj_t *l = lv_label_create(button);
  lv_obj_set_style_text_font(l, &lv_font_montserrat_24, 0);
  lv_obj_set_style_text_color(l, lv_color_white(), 0);
  lv_label_set_text(l, text);
  lv_obj_center(l);
  if (label) *label = l;
  lv_obj_add_event_cb(button, onPressed, LV_EVENT_PRESSED, nullptr);
  lv_obj_add_event_cb(button, onClicked, LV_EVENT_CLICKED, (void *)(intptr_t)press);
  return button;
}

static lv_obj_t *makePageText(lv_obj_t *parent, const lv_font_t *font, lv_opa_t opacity, int width) {
  lv_obj_t *l = lv_label_create(parent);
  lv_obj_set_width(l, width);
  lv_label_set_long_mode(l, LV_LABEL_LONG_WRAP);
  lv_obj_set_style_text_align(l, LV_TEXT_ALIGN_CENTER, 0);
  lv_obj_set_style_text_font(l, font, 0);
  lv_obj_set_style_text_color(l, lv_color_white(), 0);
  lv_obj_set_style_text_opa(l, opacity, 0);
  lv_label_set_text(l, "");
  return l;
}

// The fonts have no microphone, so it is put together from a few shapes.
static lv_obj_t *makeShape(lv_obj_t *parent, int x, int y, int width, int height, int radius) {
  lv_obj_t *shape = lv_obj_create(parent);
  lv_obj_remove_style_all(shape);
  lv_obj_set_pos(shape, x, y);
  lv_obj_set_size(shape, width, height);
  lv_obj_set_style_radius(shape, radius, 0);
  lv_obj_set_style_bg_color(shape, lv_color_white(), 0);
  lv_obj_set_style_bg_opa(shape, LV_OPA_COVER, 0);
  lv_obj_remove_flag(shape, LV_OBJ_FLAG_CLICKABLE);
  return shape;
}

static void makeMicButton() {
  micButton = lv_button_create(buttonsRow);
  lv_obj_set_size(micButton, BUTTON_HEIGHT, BUTTON_HEIGHT);
  lv_obj_set_ext_click_area(micButton, 16);
  lv_obj_set_style_radius(micButton, LV_RADIUS_CIRCLE, 0);
  lv_obj_set_style_shadow_width(micButton, 0, 0);
  lv_obj_set_style_pad_all(micButton, 0, 0);
  lv_obj_add_event_cb(micButton, onPressed, LV_EVENT_PRESSED, nullptr);
  lv_obj_add_event_cb(micButton, onClicked, LV_EVENT_CLICKED, (void *)(intptr_t)PRESS_MIC);

  micPicture = makeShape(micButton, 0, 0, 24, 32, 0);
  lv_obj_set_style_bg_opa(micPicture, LV_OPA_TRANSP, 0);
  lv_obj_center(micPicture);
  makeShape(micPicture, 7, 0, 10, 18, 5);                       // the head
  lv_obj_t *holder = lv_arc_create(micPicture);                 // the half circle under it
  lv_obj_remove_style_all(holder);
  lv_obj_set_pos(holder, 2, 4);
  lv_obj_set_size(holder, 20, 20);
  lv_arc_set_bg_angles(holder, 0, 180);
  lv_obj_set_style_arc_width(holder, 3, LV_PART_MAIN);
  lv_obj_set_style_arc_color(holder, lv_color_white(), LV_PART_MAIN);
  lv_obj_set_style_arc_opa(holder, LV_OPA_COVER, LV_PART_MAIN);
  lv_obj_remove_flag(holder, LV_OBJ_FLAG_CLICKABLE);
  makeShape(micPicture, 11, 23, 3, 6, 0);                       // the stand
  makeShape(micPicture, 6, 29, 13, 3, 1);

  stopPicture = makeShape(micButton, 0, 0, 20, 20, 4);
  lv_obj_center(stopPicture);
}

void voiceSetScreens(int count) {
  if (!dotsRow || (int)lv_obj_get_child_count(dotsRow) == count + 1) return;
  lv_obj_clean(dotsRow);
  for (int i = 0; i <= count; i++) {
    lv_obj_t *dot = lv_obj_create(dotsRow);
    lv_obj_remove_style_all(dot);
    lv_obj_set_size(dot, 8, 8);
    lv_obj_set_style_radius(dot, LV_RADIUS_CIRCLE, 0);
    lv_obj_set_style_bg_color(dot, lv_color_white(), 0);
    lv_obj_set_style_bg_opa(dot, i == count ? LV_OPA_COVER : LV_OPA_40, 0);
    lv_obj_remove_flag(dot, LV_OBJ_FLAG_CLICKABLE);
  }
}

void voiceBuild(lv_obj_t *parent, VoiceStart start, VoiceAnswer answer, const VoiceMic &newMic) {
  mic = newMic;
  startRequest = start;
  takeAnswer = answer;

  // It covers the whole screen. The ringing screen is on a higher layer, so it covers this one.
  page = lv_obj_create(parent);
  lv_obj_remove_style_all(page);
  lv_obj_set_size(page, 480, 320);
  lv_obj_set_style_bg_color(page, lv_color_hex(PAGE_COLOR), 0);
  lv_obj_set_style_bg_opa(page, LV_OPA_COVER, 0);
  lv_obj_remove_flag(page, LV_OBJ_FLAG_SCROLLABLE);

  // The texts, one under the other. A long one is scrolled with a finger, up and down.
  textBox = lv_obj_create(page);
  lv_obj_remove_style_all(textBox);
  lv_obj_set_pos(textBox, TEXT_X, TEXT_Y);
  lv_obj_set_size(textBox, TEXT_WIDTH, TEXT_HEIGHT);
  lv_obj_set_flex_flow(textBox, LV_FLEX_FLOW_COLUMN);
  lv_obj_set_style_pad_row(textBox, 10, 0);
  lv_obj_set_scroll_dir(textBox, LV_DIR_VER);
  heardLabel   = makePageText(textBox, &lv_font_montserrat_14, LV_OPA_70, TEXT_WIDTH);
  messageLabel = makePageText(textBox, &lv_font_montserrat_24, LV_OPA_COVER, TEXT_WIDTH);

  secondsLabel = makePageText(page, &lv_font_montserrat_14, LV_OPA_70, 480);
  lv_obj_set_pos(secondsLabel, 0, 218);

  buttonsRow = makeRow(240, BUTTON_HEIGHT, 16);
  yesButton = makePageButton("Yes", true, PRESS_YES, nullptr);
  noButton  = makePageButton("No", false, PRESS_NO, nullptr);
  oneButton = makePageButton("Done", false, PRESS_ONE, &oneLabel);
  makeMicButton();
  dotsRow = makeRow(304, 16, 8);

  drawNothingHappening();
  setVisible(page, false);
  askAt = in(ASK_EVERY_MS);
}

// ---------- In every loop ----------
static void handlePress() {
  Press press = pressed;
  pressed = PRESS_NONE;
  if (press == PRESS_ONE && stage != "asking") { leave(); return; }          // Done
  if (press == PRESS_ONE) { ask("POST", "api/assistant", "{\"text\":\"cancel\"}"); return; }
  // With the revision, so that a late press cannot answer another question than the one on the page
  ask("POST", "api/assistant/answer", std::string("{\"yes\":") + (press == PRESS_YES ? "true" : "false") +
                                      ",\"revision\":" + std::to_string(revision) + "}");
}

VoiceWish voiceLoop(bool busy) {
  if (busy) {
    if (busySince == 0) busySince = in(0);
    pressed = PRESS_NONE;
    dropTheRecording();
    return VOICE_NOTHING;
  }
  if (busySince != 0) {
    // What was waiting here goes on where it stopped. The server's own 30 seconds did not stop.
    uint32_t pause = lv_tick_get() - busySince;
    if (leaveAt) leaveAt += pause;
    if (lightUntil) lightUntil += pause;
    busySince = 0;
    askAt = in(0);
  }

  int status;
  std::string answer;
  if (isAsking && takeAnswer(status, answer)) answered(status, answer);
  // The microphone is on the device, so its button waits for nobody
  if (pressed == PRESS_MIC) { pressed = PRESS_NONE; tapTheMic(); }
  updateTheMic();
  // A press waits for the request that is on its way. That one may bring a new question, and
  // then the press was about the old one: take() forgets it.
  if (!isAsking) {
    // The website shows "Listening..." too, and a question that waits is kept meanwhile
    bool isRecording = micWas == MIC_RECORDING;
    if (micWas == MIC_SENDING) mic.maySend();          // nothing else is on its way
    if (micWas != MIC_SENDING && isRecording != serverThinksWeListen) {
      serverThinksWeListen = isRecording;
      ask("POST", LISTENING_ADDRESS, isRecording ? "{\"on\":true}" : "{\"on\":false}");
    }
    else if (pressed != PRESS_NONE) handlePress();
    else if (isDue(askAt)) ask("GET", "api/assistant", "");
  }
  updateSeconds();

  if (fetchNow) { fetchNow = false; return VOICE_FETCH_THE_LIST; }
  if (isDue(lightUntil)) { putOut(); return VOICE_REDRAW_THE_LIST; }
  if (isDue(leaveAt)) {
    if (!listIsNext) { leave(); return VOICE_NOTHING; }
    stopWaiting();
    if (!wasRemoved) { litId = changedId; lightUntil = in(LIGHT_MS); }
    return VOICE_SHOW_THE_LIST;
  }
  return VOICE_NOTHING;
}
