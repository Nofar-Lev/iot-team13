// smart_screen.ino
// The device's program. Latest change (after the POC): the assistant's Voice page
// (voice_page, voice_net, voice_mic), merged in. Every line it needs is marked "VOICE:".
// - The Voice page is the last page, after the layout's screens, and opens by itself when
//   somebody speaks or types on the website.
// - The heartbeat is made in the background (voice_net.cpp), so the screen never stands still.
// - The microphone (INMP441) is on P2 (pins in voice_mic.cpp), so the clock unit, the DHT11 and
//   the microphone all work together.
// //Changes before the POC:
// - The ringing screen shows the current screen's background picture, dimmed, behind the
//   reminder (a dark blue-purple gradient when there is no picture).
// - Done and Snooze are rounded "pill" buttons.
// - The clock's seconds advance by 1: the clock is checked 5 times a second and redrawn
//   when the second changes, so a heartbeat no longer makes it skip a second.
// Before that (story 6, back to home): after HOME_AFTER_SECONDS
// with no touch, the display goes back to screen 1. Not while a reminder rings or the
// settings panel is open.
// Before that (stories 9 and 10):
// - While a reminder rings, the whole screen flashes twice a second (the backlight goes
//   bright / dim every 250 ms), and goes back to the brightness of the slider when it stops.
// - Done plays a short confirmation tone (two quick rising notes, 0.2 s), different from the chime.
// Before that: the Room widget shows the DHT11's temperature and humidity (section 10: "They
// can be shown on the device from its own sensor"), on top of layout_piece4.
// - DHT11 data on P1 RX (GPIO44), + and - on 3V3 / GND (tested in dht_and_clock_test).
// - Read every 5 s. A failed reading keeps the last good value; nothing yet shows "--".
// - The widget's setting `units` ("celsius" or "fahrenheit") is followed.
// - Nothing is sent to the server: there is no address for it (section 10).
// Everything else from layout_piece4 (layout, pictures, swiping, Step 5) is kept.
//
// Libraries: GFX Library for Arduino 1.7, lvgl 9.2.2, ArduinoJson 7, RTClib, JPEGDEC 1.8.5 (Larry Bank),
//            DHT sensor library (Adafruit) + Adafruit Unified Sensor
// lv_conf.h needs: LV_FONT_MONTSERRAT_24 1 and LV_FONT_MONTSERRAT_48 1

#include <Arduino.h>
#include <Wire.h>
#include <lvgl.h>
#include <Arduino_GFX_Library.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <RTClib.h>
#include <FFat.h>
#include <ESP_I2S.h>
#include <JPEGDEC.h>
#include <DHT.h>
#include <time.h>
#include <sys/time.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "secrets.h"
#include "voice_page.h"   // VOICE:
#include "voice_net.h"    // VOICE: its requests, made in the background
#include "voice_mic.h"    // VOICE: the microphone
#include "widget_values.h" // WIDGETS: the weather and the exchange rates, as the server sends them
#include "exchange_rate_widget.h" // WIDGETS: the widget that shows a rate
#include "weather_widget.h" // WIDGETS: the widget that shows the weather, with its picture of the sky
#include "start_reason.h"  // says on the Serial Monitor why the board started: switched on, or a restart
#include "kept_pictures.h"               // PICTURES: a background picture is kept in the storage, fetched once
#include "picture_storage_on_the_board.h"  // PICTURES: the board's storage, for kept_pictures
#include "picture_list.h"                 // PICTURES: the server's list of all pictures, followed
#include "busy_message.h"                 // PICTURES: "Getting the backgrounds", while the screens are held
#include "wifi_on_the_board.h"            // the Wi-Fi: why a joining failed, and starting it again after a while without
#include "kept_values.h"                  // WIDGETS: the weather and the rates in the storage, over a restart
#include "value_age.h"                    // WIDGETS: an old value is shown by its age
#include <esp_timer.h>
#include "server_connection.h"  // the device's header on every request, and reading an answer by sleeping

// ---------- The ringing rules (step 5) ----------
// POC_DEMO 1: short times for the presentation, so a whole ring -> snooze -> ... -> missed
//             chain takes under 2 minutes. POC_DEMO 0: the real times.
#define POC_DEMO 1

#if POC_DEMO
const unsigned long RING_SECONDS       = 10;   // how long a reminder rings
const unsigned long SNOOZE_SECONDS     = 20;   // how long a snooze is
const unsigned long HOME_AFTER_SECONDS = 15;   // story 6: back to screen 1 after this long with no touch
#else
const unsigned long RING_SECONDS       = 60;       // how long a reminder rings
const unsigned long SNOOZE_SECONDS     = 5 * 60;   // how long a snooze is
const unsigned long HOME_AFTER_SECONDS = 60;       // story 6: back to screen 1 after this long with no touch
#endif
const int           MOST_SNOOZES   = 3;        // after this many, there is no Snooze button

// ---------- DS3231 clock unit: on P3, its own I2C bus (Wire1) ----------
#define CLOCK_SDA_PIN 17
#define CLOCK_SCL_PIN 18

// ---------- DHT11 room sensor: data on P1 "RX" (GPIO44) ----------
#define DHT_PIN       44
#define DHT_TYPE      DHT11
#define ROOM_READ_MS  5000   // the DHT11 gives a new reading at most every 2 s

// ---------- Speaker (from speaker_test.ino) ----------
#define I2S_BCLK 42
#define I2S_LRC  2
#define I2S_DOUT 41
#define SAMPLE_RATE 16000

// ---------- Screen and touch (copied from lvgl_test.ino) ----------
// Guition JC3248W535C: AXS15231B 320x480 QSPI LCD + capacitive touch (I2C 0x3B)
#define GFX_BL 1
#define TOUCH_SDA 4
#define TOUCH_SCL 8
#define TOUCH_ADDR 0x3B
#define SCR_W 320          // the panel, standing upright
#define SCR_H 480

// The screen lying on its side (section 7.1, tested in landscape_test)
#define LAND_W 480
#define LAND_H 320
#define SCREEN_ROTATION 1

#define MAX_TODAY    30    // most reminders on one day
#define MAX_REPORTS  50    // most reports waiting for the server
#define PANEL_H      200   // height of the panel that slides down
#define MAX_LIVE     12    // most clock / date / reminders widgets on one screen
#define MAX_PICTURES 5     // pictures kept (a layout has 1 to 5 screens)
#define SWIPE_PIXELS 80    // a sideways move longer than this is a swipe

// ---------- Types. They are here, before the first function, because the Arduino IDE
// ---------- writes the functions' declarations above the first function.

// What happened today to one reminder (RS_ = "ring state")
enum RingState { RS_WAITING, RS_PENDING, RS_RINGING, RS_SNOOZED, RS_DONE, RS_MISSED };

struct TodayItem {
  String id, timeOfDay, text;
  int state;          // RingState
  int snoozes;        // how many times it was snoozed today
  int rings;          // how many times it rang today
  time_t nextRingAt;  // when RS_SNOOZED: when it rings again
};

struct Report { String id, reminderId, date, what, at, until; };

struct DueCase {
  const char *timeOfDay; const char *kind; const char *onceDate;
  const char *days[4]; int dayCount;
  const char *setAt; const char *day; bool due;
};

// Widgets that change while the screen shows them (width = the room the text has)
struct ClockWidget { lv_obj_t *main; lv_obj_t *small; bool h12; bool seconds; bool big; int width; };
struct DateWidget  { lv_obj_t *top;  lv_obj_t *main;  bool longStyle; int width; };
struct RemindersWidget { lv_obj_t *box; int width; int height; };
struct RoomWidget  { lv_obj_t *value; bool fahrenheit; int width; };

// A background picture, decoded once, kept by its address (5.4)
struct Picture { String address; uint16_t *pixels; lv_image_dsc_t dsc; };

// ---------- Screen objects ----------
Arduino_DataBus *bus = new Arduino_ESP32QSPI(45 /*CS*/, 47 /*SCK*/, 21 /*D0*/, 48 /*D1*/, 40 /*D2*/, 39 /*D3*/);
Arduino_GFX *panel = new Arduino_AXS15231B(bus, GFX_NOT_DEFINED, 0, false, SCR_W, SCR_H);
Arduino_Canvas *gfx = new Arduino_Canvas(SCR_W, SCR_H, panel, 0, 0, 0);

static bool readTouch(int &x, int &y) {
  static const uint8_t cmd[8] = {0xB5, 0xAB, 0xA5, 0x5A, 0, 0, 0, 8};
  uint8_t b[8];
  Wire.beginTransmission(TOUCH_ADDR);
  Wire.write(cmd, 8);
  if (Wire.endTransmission() != 0) return false;
  if (Wire.requestFrom(TOUCH_ADDR, 8) != 8) return false;
  for (int i = 0; i < 8; i++) b[i] = Wire.read();
  if (b[1] == 0 || b[1] > 4) return false;  // no finger or invalid data
  x = ((b[2] & 0x0F) << 8) | b[3];
  y = ((b[4] & 0x0F) << 8) | b[5];
  return true;
}

// A swipe seen by touch_cb, handled in loop(): 1 = next screen (swipe to the left),
// -1 = the screen before (swipe to the right), 0 = none
volatile int swipeRequest = 0;
volatile unsigned long lastTouchAt = 0;   // millis() of the last touch (story 6, back to home)

// The touch reports upright positions (x 0..319, y 0..479).
// For rotation 1 (tested): screen x = raw y, screen y = 319 - raw x.
// It also remembers where the finger started and where it was last; when the finger
// lifts, a long sideways move is a swipe.
static void touch_cb(lv_indev_t *, lv_indev_data_t *data) {
  static bool down = false;
  static int startX = 0, startY = 0, lastX = 0, lastY = 0;
  int rawX, rawY;
  if (readTouch(rawX, rawY)) {
    int x = constrain(rawY, 0, LAND_W - 1);
    int y = constrain((SCR_W - 1) - rawX, 0, LAND_H - 1);
    if (!down) { down = true; startX = x; startY = y; }
    lastTouchAt = millis();
    lastX = x; lastY = y;
    data->point.x = x;
    data->point.y = y;
    data->state = LV_INDEV_STATE_PRESSED;
  } else {
    if (down) {
      down = false;
      int dx = lastX - startX, dy = lastY - startY;
      if (abs(dx) > SWIPE_PIXELS && abs(dx) > 2 * abs(dy)) swipeRequest = (dx < 0) ? 1 : -1;
    }
    data->point.x = lastX;
    data->point.y = lastY;
    data->state = LV_INDEV_STATE_RELEASED;
  }
}

static void flush_cb(lv_display_t *disp, const lv_area_t *a, uint8_t *px) {
  gfx->draw16bitRGBBitmap(a->x1, a->y1, (uint16_t *)px, a->x2 - a->x1 + 1, a->y2 - a->y1 + 1);
  if (lv_display_flush_is_last(disp)) gfx->flush();
  lv_display_flush_ready(disp);
}

// ---------- What the device keeps (section 4) ----------
bool haveLayout = false;      int layoutRevision = 0;
bool haveReminders = false;   String remindersUpTo = "";
JsonDocument remindersDoc;    // the list the device has now (5.2)
JsonDocument layoutDoc;       // the layout the device has now (5.3)

unsigned long lastHeartbeatAt = 0;
float waitSeconds = 2;
unsigned long heartbeatCount = 0;

// The clock
RTC_DS3231 clockUnit;
bool haveClockUnit = false;
bool haveTime = false;                 // false until the clock unit or the server gave the time
const char *timeSource = "nowhere";    // "clock unit" or "server"

// Today's reminders, with what happened to each today
TodayItem items[MAX_TODAY];
int todayCount = 0;
String todayDate = "";                 // the day items[] is about
String ringingId = "";                 // the reminder that rings now, or ""
unsigned long ringStartedMs = 0;

// Reports waiting for the server (5.5)
Report reports[MAX_REPORTS];
int reportCount = 0;
unsigned long reportCounter = 0;
bool reportsToSend = false;

// Touches on the ringing screen, handled in loop()
volatile int touchAction = 0;          // 1 = Done, 2 = Snooze

// Sound and brightness (on the device only)
I2SClass i2s;
bool soundOK = false;
bool soundOn = false;
bool soundWasPlaying = false;
unsigned long testSoundUntil = 0;
unsigned long confirmSoundUntil = 0;   // the Done tone plays until then
int brightnessPwm = 255;               // the slider's brightness (10..255), restored after flashing
#define FLASH_MS        250            // the screen flashes twice a second: 250 ms bright, 250 ms dim
#define FLASH_DIM_PWM   10             // the dim half of a flash (never fully dark)
#define CONFIRM_NOTE    1600           // samples: 100 ms per note of the Done tone
uint32_t soundSample = 0;
int volumeLevel = 80;                  // 0..100

// The widgets on the screen now (filled by drawLayout)
ClockWidget clockWidgets[MAX_LIVE];          int clockCount = 0;
DateWidget dateWidgets[MAX_LIVE];            int dateCount = 0;
RemindersWidget reminderWidgets[MAX_LIVE];   int reminderWidgetCount = 0;
RoomWidget roomWidgets[MAX_LIVE];            int roomCount = 0;

// The room sensor
DHT dht(DHT_PIN, DHT_TYPE);
bool haveRoom = false;                 // false until the first good reading
float roomCelsius = 0, roomHumidity = 0;
unsigned long lastRoomReadAt = 0;
int roomFailsInARow = 0;

// Pictures kept by address (piece 3)
Picture pictures[MAX_PICTURES];
bool picturesAreKept = false;             // PICTURES: the storage works, so pictures are kept in it
PictureListFollowing picturesFollowing;   // PICTURES: which list of pictures the storage holds, and the one being followed
unsigned long lastListFailAt = 0;         // PICTURES: the list could not be fetched: wait before the next try
unsigned long lastValuesFailAt = 0;       // WIDGETS: the values could not be fetched: wait before the next try
ValuesAge valuesAge;                      // WIDGETS: for how long the device has been out of step with the server
int64_t timeInStepSavedAt = 0;            // WIDGETS: the clock's time in step that the storage holds; 0: none
// WIDGETS: the time in step is written to the storage when values were fetched, and otherwise
// only this often. Writing takes some tenths of a second and wears the storage, and the age of
// a value is a matter of hours.
static const uint32_t SAVE_THE_TIME_IN_STEP_EVERY_SECONDS = 15 * 60;
JPEGDEC jpeg;
static uint16_t *decodeTarget = nullptr;
unsigned long lastPictureFailAt = 0;

// The screen of the layout that is shown now (piece 4), counted from 0
int currentScreen = 0;

// ---------- One function for every request (section 4) ----------
int askServer(const char *method, const String &path, const String &body, String &answer) {
  NetworkClientSecure connection;                // before http: http lets go of it when it goes away
  HTTPClient http;
  http.setConnectTimeout(5000);
  http.setTimeout(5000);
  serverTurnTake();                              // VOICE: one request to the server at a time
  if (!openToServer(http, connection, path)) {   // SERVER_ADDRESS ends with "/", path has no "/" at its start
    serverTurnGive();                            // VOICE:
    Serial.printf("%s %s: the address could not be opened\n", method, path.c_str());
    return -1000;
  }
  int status;
  if (strcmp(method, "POST") == 0) {
    http.addHeader("Content-Type", "application/json");
    status = http.POST(body);
  } else {
    status = http.GET();
  }
  // Read by sleeping, with a limit of time: not with the library's getString() (server_connection.h)
  answer = "";
  if (status > 0) {
    std::string text;
    if (readAnswerOf(http, text, 5000, path.c_str()) == ANSWER_WHOLE) answer = text.c_str();
    else status = -20;                           // answered, and the answer did not arrive whole
  }
  sayWhyItFailed(connection, path.c_str(), status);
  closeToServer(http, connection);               // before the turn is given: its memory is free for the next
  serverTurnGive();                              // VOICE:
  Serial.printf("%s %s -> %d\n", method, path.c_str(), status);
  if (status != 200) Serial.println(answer);     // the server says what is wrong, in a sentence
  return status;
}

// The server's name alone (no "https://", nothing after it), taken from SERVER_ADDRESS.
String hostOfServer() {
  String a = SERVER_ADDRESS;
  int start = a.indexOf("://");
  start = (start < 0) ? 0 : start + 3;
  int end = a.indexOf('/', start);
  return (end < 0) ? a.substring(start) : a.substring(start, end);
}

// ---------- Setting the clock (section 5.1) ----------
void setClock(const char *date, const char *timeOfDay) {       // "2026-12-03", "17:43:58"
  struct tm t = {};
  if (sscanf(date, "%d-%d-%d", &t.tm_year, &t.tm_mon, &t.tm_mday) != 3) return;
  if (sscanf(timeOfDay, "%d:%d:%d", &t.tm_hour, &t.tm_min, &t.tm_sec) != 3) return;
  int year = t.tm_year, month = t.tm_mon;      // kept for the clock unit, before they are changed
  t.tm_year -= 1900;
  t.tm_mon -= 1;
  setenv("TZ", "UTC0", 1);     // the clock keeps the device's time as it is
  tzset();
  struct timeval now = { mktime(&t), 0 };
  settimeofday(&now, nullptr);
  haveTime = true;
  if (haveClockUnit) clockUnit.adjust(DateTime(year, month, t.tm_mday, t.tm_hour, t.tm_min, t.tm_sec));
}

// On start, before Wi-Fi: take the time from the clock unit, if it has one.
void readClockUnit() {
  Wire1.begin(CLOCK_SDA_PIN, CLOCK_SCL_PIN);
  haveClockUnit = clockUnit.begin(&Wire1);
  if (!haveClockUnit) {
    Serial.printf("Clock unit (DS3231): NOT found on SDA %d / SCL %d. The time is not known until the first heartbeat\n",
                  CLOCK_SDA_PIN, CLOCK_SCL_PIN);
    return;
  }
  if (clockUnit.lostPower()) {
    Serial.println("Clock unit found, but it lost its time (battery). The time is not known until the first heartbeat");
    return;
  }
  DateTime u = clockUnit.now();
  char date[11], timeOfDay[9];
  snprintf(date, sizeof(date), "%04d-%02d-%02d", u.year(), u.month(), u.day());
  snprintf(timeOfDay, sizeof(timeOfDay), "%02d:%02d:%02d", u.hour(), u.minute(), u.second());
  Serial.printf("Clock unit found. It says %s %s\n", date, timeOfDay);
  setClock(date, timeOfDay);
  timeSource = "clock unit";
}

// The device's clock as text
void clockText(const char *format, char *out, size_t size, time_t when = 0) {
  time_t t0 = when ? when : time(nullptr);
  struct tm t;
  localtime_r(&t0, &t);
  strftime(out, size, format, &t);
}

// ---------- Section 8: which reminders are due (copied exactly) ----------

// The day of the week of a date "YYYY-MM-DD", as the server names it: "sun" ... "sat".
const char *weekdayOf(const char *date) {
  static const char *const NAMES[7] = {"sun", "mon", "tue", "wed", "thu", "fri", "sat"};
  static const int OFFSETS[12] = {0, 3, 2, 5, 0, 3, 5, 1, 4, 6, 2, 4};
  int year = atoi(date), month = atoi(date + 5), day = atoi(date + 8);
  if (month < 3) year -= 1;
  return NAMES[(year + year / 4 - year / 100 + year / 400 + OFFSETS[month - 1] + day) % 7];
}

// Is a reminder due on a day?
//   kind       repeat.kind: "once", "daily" or "weekly"
//   onceDate   repeat.date when the kind is "once"; "" otherwise
//   days       repeat.days when the kind is "weekly": texts like "sun"; dayCount is how many
//   timeOfDay  time: "HH:MM"
//   setAt      set_at: "YYYY-MM-DDTHH:MM:SS"
//   day        the day that is asked about: "YYYY-MM-DD"
bool isDueOn(const char *kind, const char *onceDate, const char *const days[], int dayCount,
             const char *timeOfDay, const char *setAt, const char *day) {
  // Rule 1: the day is one of its days.
  bool isOneOfItsDays = false;
  if (strcmp(kind, "daily") == 0) {
    isOneOfItsDays = true;
  } else if (strcmp(kind, "once") == 0) {
    isOneOfItsDays = strcmp(onceDate, day) == 0;
  } else if (strcmp(kind, "weekly") == 0) {
    const char *weekday = weekdayOf(day);
    for (int i = 0; i < dayCount; i++) {
      if (strcmp(days[i], weekday) == 0) isOneOfItsDays = true;
    }
  }
  if (!isOneOfItsDays) return false;

  // Rule 2: it already existed at its time on that day. Both texts have the form
  // "YYYY-MM-DDTHH:MM", which sorts in the order of time, so comparing the first 16
  // characters compares the two moments with the seconds dropped.
  if (strlen(setAt) < 16) return true;
  char itsMoment[17];
  snprintf(itsMoment, sizeof(itsMoment), "%sT%s", day, timeOfDay);
  return strncmp(itsMoment, setAt, 16) >= 0;
}

// The thirteen cases of section 8, run once on start.
void runThirteenCases() {
  static const DueCase CASES[13] = {
    {"08:00", "daily",  "", {}, 0,                                  "2026-12-02T22:00:30", "2026-12-02", false},
    {"08:00", "daily",  "", {}, 0,                                  "2026-12-02T22:00:30", "2026-12-03", true},
    {"17:00", "weekly", "", {"sun", "wed", "thu", "sat"}, 4,        "2026-12-01T09:12:00", "2026-12-01", false},
    {"17:00", "weekly", "", {"sun", "wed", "thu", "sat"}, 4,        "2026-12-01T09:12:00", "2026-12-02", true},
    {"17:00", "weekly", "", {"sun", "wed", "thu", "sat"}, 4,        "2026-12-01T09:12:00", "2026-12-04", false},
    {"17:00", "weekly", "", {"sun", "wed", "thu", "sat"}, 4,        "2026-12-01T09:12:00", "2026-12-05", true},
    {"14:30", "once",   "2026-12-09", {}, 0,                        "2026-12-03T11:05:10", "2026-12-08", false},
    {"14:30", "once",   "2026-12-09", {}, 0,                        "2026-12-03T11:05:10", "2026-12-09", true},
    {"14:30", "once",   "2026-12-09", {}, 0,                        "2026-12-03T11:05:10", "2026-12-10", false},
    {"21:00", "daily",  "", {}, 0,                                  "2026-12-03T21:00:40", "2026-12-03", true},
    {"21:00", "daily",  "", {}, 0,                                  "2026-12-03T21:01:00", "2026-12-03", false},
    {"07:00", "weekly", "", {"thu"}, 1,                             "2026-12-03T09:00:00", "2026-12-03", false},
    {"07:00", "weekly", "", {"thu"}, 1,                             "2026-12-03T09:00:00", "2026-12-10", true},
  };
  Serial.println("\n--- The 13 cases of section 8 ---");
  int correct = 0;
  for (int i = 0; i < 13; i++) {
    const DueCase &c = CASES[i];
    bool got = isDueOn(c.kind, c.onceDate, c.days, c.dayCount, c.timeOfDay, c.setAt, c.day);
    if (got == c.due) correct++;
    else Serial.printf("  case %d WRONG: got %s\n", i + 1, got ? "true" : "false");
  }
  Serial.printf("  %d of 13 correct\n\n", correct);
}

// ---------- Sound (the chime of speaker_test.ino, fed in small pieces) ----------
// One chime: 880 Hz for 150 ms, 1320 Hz for 300 ms, then 1050 ms of silence (1.5 s in all).
#define CHIME_A_END   2400      // samples: 150 ms at 16 kHz
#define CHIME_B_END   7200      // + 300 ms
#define CHIME_LENGTH 24000      // 1.5 s

void writeSilence(int ms) {
  static int16_t zeros[256] = {0};
  int total = SAMPLE_RATE * ms / 1000;
  for (int done = 0; done < total; done += 256) i2s.write((uint8_t *)zeros, sizeof(zeros));
}

// Called in every loop(): writes 16 ms of sound when something should play.
void feedSound() {
  if (!soundOK) return;
  bool confirming = millis() < confirmSoundUntil;
  bool playing = soundOn || confirming || millis() < testSoundUntil;
  if (!playing) {
    if (soundWasPlaying) { writeSilence(100); soundWasPlaying = false; }
    return;
  }
  soundWasPlaying = true;
  static int16_t buf[256];
  float vol = volumeLevel / 100.0f;
  for (int i = 0; i < 256; i++) {
    int freq;
    if (confirming && !soundOn) {                // the Done tone: 1047 Hz, then 1568 Hz
      freq = (soundSample < CONFIRM_NOTE) ? 1047 : (soundSample < 2 * CONFIRM_NOTE ? 1568 : 0);
    } else {                                     // the chime
      uint32_t pos = soundSample % CHIME_LENGTH;
      freq = (pos < CHIME_A_END) ? 880 : (pos < CHIME_B_END ? 1320 : 0);
    }
    uint32_t n = soundSample % SAMPLE_RATE;    // whole-number frequencies repeat every second
    buf[i] = freq ? (int16_t)(vol * 12000 * sinf(2 * PI * freq * n / SAMPLE_RATE)) : 0;
    soundSample++;
  }
  i2s.write((uint8_t *)buf, sizeof(buf));
}

void startSound() { soundSample = 0; soundOn = true; }
void stopSound()  { soundOn = false; }
void playConfirmTone() { soundSample = 0; confirmSoundUntil = millis() + 200; }

// Story 9: while a reminder rings, flash the whole screen by switching the backlight
// between bright and dim. When nothing rings, keep the slider's brightness.
void updateFlash() {
  static bool flashing = false;
  static bool bright = true;
  static unsigned long lastToggleAt = 0;
  if (ringingId != "") {
    if (!flashing) { flashing = true; bright = true; lastToggleAt = millis(); analogWrite(GFX_BL, 255); }
    if (millis() - lastToggleAt >= FLASH_MS) {
      lastToggleAt = millis();
      bright = !bright;
      analogWrite(GFX_BL, bright ? 255 : FLASH_DIM_PWM);
    }
  } else if (flashing) {
    flashing = false;
    analogWrite(GFX_BL, brightnessPwm);            // back to the slider's brightness
  }
}

// ---------- Reports (section 5.5) ----------
void addReport(const TodayItem &it, const char *what, const char *until) {
  char at[20];
  clockText("%Y-%m-%dT%H:%M:%S", at, sizeof(at));
  if (reportCount == MAX_REPORTS) {             // full: drop the oldest
    Serial.println("Problem: too many reports waiting; the oldest is dropped");
    for (int i = 1; i < reportCount; i++) reports[i - 1] = reports[i];
    reportCount--;
  }
  reportCounter++;
  Report &r = reports[reportCount++];
  r.id = String(at) + "-" + String(reportCounter);
  r.reminderId = it.id;
  r.date = todayDate;
  r.what = what;
  r.at = at;
  r.until = until;
  Serial.printf("Report added: %s \"%s\" %s%s%s (id %s)\n", what, it.text.c_str(), at,
                until[0] ? ", until " : "", until, r.id.c_str());
  reportsToSend = true;                         // "After adding a report, send the list"
}

void removeReport(const char *id) {
  for (int i = 0; i < reportCount; i++) {
    if (reports[i].id == id) {
      for (int j = i + 1; j < reportCount; j++) reports[j - 1] = reports[j];
      reportCount--;
      return;
    }
  }
}

void sendReportsThatAreWaiting() {
  if (reportCount == 0) return;
  JsonDocument request;
  JsonArray list = request["reports"].to<JsonArray>();
  int n = min(reportCount, 100);                // at most 100 in one request
  for (int i = 0; i < n; i++) {
    JsonObject o = list.add<JsonObject>();
    o["id"] = reports[i].id;
    o["reminder_id"] = reports[i].reminderId;
    o["date"] = reports[i].date;
    o["what"] = reports[i].what;
    o["at"] = reports[i].at;
    if (reports[i].what == "snoozed") o["until"] = reports[i].until;
  }
  String body;
  serializeJson(request, body);
  Serial.printf("Sending %d report(s): %s\n", n, body.c_str());

  String answer;
  if (askServer("POST", "api/device/reports", body, answer) != 200) {
    Serial.println("  The reports are kept, and sent again after the next heartbeat");
    return;
  }
  JsonDocument doc;
  if (deserializeJson(doc, answer)) { Serial.println("The reports' answer is not JSON"); return; }
  for (JsonVariant v : doc["received"].as<JsonArray>()) removeReport(v | "");
  for (JsonObject r : doc["refused"].as<JsonArray>()) {
    const char *id = r["id"] | "";
    Serial.printf("  REFUSED %s: %s   <- a bug in the program\n", id, (const char *)(r["problem"] | ""));
    removeReport(id);
  }
  Serial.printf("  Answer: %s   (%d report(s) still waiting)\n", answer.c_str(), reportCount);
}

// ---------- Background pictures (section 5.4, piece 3) ----------

// Copied from section 5.4.
// Returns the picture's bytes in PSRAM (free them with free()), or nullptr. `length` gets the size.
uint8_t *fetchPicture(const String &address, int &length) {
  NetworkClientSecure connection;                // before http: http lets go of it when it goes away
  HTTPClient http;
  http.setTimeout(10000);
  // One request to the server at a time, as everywhere else (voice_net.h): the chip has memory for
  // one secure connection. Without the turn, a picture was fetched while a heartbeat or the Voice
  // page's question was on its way, and failed (-1).
  serverTurnTake();
  if (!openToServer(http, connection, address)) { serverTurnGive(); return nullptr; }
  int status = http.GET();
  length = http.getSize();                       // the server always gives the length
  if (status != 200 || length <= 0) {
    Serial.printf("picture %s -> %d\n", address.c_str(), status);
    sayWhyItFailed(connection, address.c_str(), status);
    closeToServer(http, connection);
    serverTurnGive();
    return nullptr;
  }
  uint8_t *bytes = (uint8_t *)ps_malloc(length);
  size_t got = 0;
  // Read by sleeping, with a limit of time (server_connection.h). The loop that was here asked
  // the connection again and again with no pause, for up to ten seconds.
  bool whole = bytes && readAnswerOf(http, bytes, (size_t)length, got, 4000, address.c_str()) == ANSWER_WHOLE;
  closeToServer(http, connection);
  serverTurnGive();
  if (!whole) { free(bytes); return nullptr; }   // free(nullptr) does nothing
  return bytes;
}

// JPEGDEC hands over the picture in small blocks; copy each into the 480 x 320 buffer
static int jpegDraw(JPEGDRAW *p) {
  for (int row = 0; row < p->iHeight; row++) {
    int y = p->y + row;
    if (y >= LAND_H) break;
    int w = min((int)p->iWidth, LAND_W - p->x);
    if (w <= 0) break;
    memcpy(decodeTarget + y * LAND_W + p->x, p->pPixels + row * p->iWidth, w * 2);
  }
  return 1;
}

Picture *findPicture(const char *address) {
  for (int i = 0; i < MAX_PICTURES; i++) {
    if (pictures[i].pixels && pictures[i].address == address) return &pictures[i];
  }
  return nullptr;
}

bool layoutUses(const String &address) {
  for (JsonObject s : layoutDoc["screens"].as<JsonArray>()) {
    if (address == (const char *)(s["background"]["address"] | "")) return true;
  }
  return false;
}

// A free place for a picture: an empty one, or one the layout no longer uses
Picture *freePictureSlot() {
  for (int i = 0; i < MAX_PICTURES; i++) if (!pictures[i].pixels) return &pictures[i];
  for (int i = 0; i < MAX_PICTURES; i++) {
    if (!layoutUses(pictures[i].address)) {
      free(pictures[i].pixels);
      pictures[i].pixels = nullptr;
      return &pictures[i];
    }
  }
  return nullptr;
}

// PICTURES: the picture's bytes from the device's storage, in PSRAM (free them with free()), or
// nullptr when it is not kept there. `length` gets the size.
static uint8_t *pictureFromTheStorage(const char *address, int &length) {
  PictureStorage &storage = pictureStorageOnTheBoard();
  long size = keptPictureSize(storage, address);
  if (size <= 0) return nullptr;
  uint8_t *bytes = (uint8_t *)ps_malloc(size);
  if (!bytes) return nullptr;
  if (!readKeptPicture(storage, address, bytes, (size_t)size)) {
    free(bytes);
    Serial.printf("Picture %s: it is in the storage and could not be read\n", address);
    return nullptr;
  }
  length = (int)size;
  return bytes;
}

// The picture as 16-bit pixels in PSRAM (7.3), kept in working memory by its address.
// Its bytes come from the device's storage when the picture is kept there, and only otherwise
// from the server; a picture that was fetched is then kept in the storage (kept_pictures.h).
// mayFetch false: from the storage or not at all, for the start, before there is Wi-Fi.
bool loadPicture(const char *address, bool mayFetch) {
  Picture *slot = freePictureSlot();
  if (!slot) { Serial.println("Problem: no free place for another picture"); return false; }

  unsigned long startedAt = millis();
  int length = 0;
  bool fromTheStorage = true;
  uint8_t *bytes = pictureFromTheStorage(address, length);
  if (!bytes) {
    fromTheStorage = false;
    if (!mayFetch) { Serial.printf("Picture %s: not in the storage; it is fetched when there is a connection\n", address); return false; }
    bytes = fetchPicture(address, length);
    if (!bytes) { Serial.printf("Picture %s: could not be fetched\n", address); return false; }
  }

  uint16_t *pixels = (uint16_t *)ps_malloc(LAND_W * LAND_H * 2);   // 307200 bytes
  if (!pixels) { free(bytes); Serial.println("Problem: ps_malloc failed (is PSRAM on?)"); return false; }
  memset(pixels, 0, LAND_W * LAND_H * 2);

  bool ok = false;
  if (jpeg.openRAM(bytes, length, jpegDraw)) {
    jpeg.setPixelType(RGB565_LITTLE_ENDIAN);
    decodeTarget = pixels;
    Serial.printf("Picture %s: %d bytes, %d x %d, %s\n", address, length, jpeg.getWidth(), jpeg.getHeight(),
                  fromTheStorage ? "FROM THE STORAGE: no request" : "fetched from the server");
    ok = jpeg.decode(0, 0, 0);
    jpeg.close();
  } else {
    Serial.printf("Picture %s: JPEGDEC could not open it (error %d)\n", address, jpeg.getLastError());
  }
  // A picture that was fetched and is a good picture is kept, so that it is never fetched again
  if (ok && !fromTheStorage) {
    unsigned long keepingStartedAt = millis();
    PictureKeeping how = keepPicture(pictureStorageOnTheBoard(), address, bytes, (size_t)length);
    Serial.printf("Picture %s: %s (%lu ms)\n", address, pictureKeepingInWords(how), millis() - keepingStartedAt);
  }
  free(bytes);                                  // the JPEG bytes are not needed after decoding
  if (!ok) {
    free(pixels);
    Serial.printf("Picture %s: could not be decoded\n", address);
    if (!fromTheStorage) return false;
    // The kept file is damaged: it goes, and the picture is fetched as if it had never been kept
    forgetKeptPicture(pictureStorageOnTheBoard(), address);
    Serial.printf("Picture %s: the kept one was removed from the storage\n", address);
    return mayFetch ? loadPicture(address, true) : false;
  }

  slot->address = address;
  slot->pixels = pixels;
  memset(&slot->dsc, 0, sizeof(slot->dsc));
  slot->dsc.header.magic = LV_IMAGE_HEADER_MAGIC;
  slot->dsc.header.cf = LV_COLOR_FORMAT_RGB565;
  slot->dsc.header.w = LAND_W;
  slot->dsc.header.h = LAND_H;
  slot->dsc.header.stride = LAND_W * 2;
  slot->dsc.data_size = LAND_W * LAND_H * 2;
  slot->dsc.data = (const uint8_t *)pixels;
  Serial.printf("Picture %s: ready in %lu ms\n", address, millis() - startedAt);
  return true;
}

// PICTURES: at the start, before there is Wi-Fi: what a writing that was cut off left behind is
// removed, and the Serial Monitor gets the list of what is kept
void lookAtTheKeptPictures() {
  PictureStorage &storage = pictureStorageOnTheBoard();
  int removed = forgetHalfWrittenPictures(storage);
  if (removed) Serial.printf("Pictures: %d half-written file(s) from a writing that was cut off: removed\n", removed);
  std::vector<std::string> names = keptPictureNames(storage);
  Serial.printf("Pictures kept in the storage: %d\n", (int)names.size());
  for (const std::string &name : names) {
    Serial.printf("  %s, %ld bytes\n", name.c_str(), storage.sizeOf(std::string(KEPT_PICTURES_FOLDER) + "/" + name));
  }
  sayHowFullTheStorageIs();
  picturesFollowing.versionKept = readVersionOfTheKeptList(storage);
  if (picturesFollowing.versionKept.empty()) Serial.println("Pictures: the storage holds no complete list of pictures yet");
  else Serial.printf("Pictures: the storage holds the whole list of version %s\n", picturesFollowing.versionKept.c_str());
  picturesAreKept = true;
}

// PICTURES: the server's list of all pictures: its version, and every picture's address.
// false when it could not be fetched or read.
bool fetchTheListOfPictures(PictureList &list) {
  String answer;
  int status = askServer("GET", "api/device/backgrounds", "", answer);
  if (status != 200) return false;
  JsonDocument doc;
  if (deserializeJson(doc, answer)) { Serial.println("Pictures: the list is not JSON"); return false; }
  list.version = (const char *)(doc["version"] | "");
  list.addresses.clear();
  for (JsonObject picture : doc["backgrounds"].as<JsonArray>()) {
    const char *address = picture["address"] | "";
    if (address[0]) list.addresses.push_back(address);
  }
  return !list.version.empty();
}

// PICTURES: fetches one picture of the list and keeps it in the storage. It is not decoded: no
// screen needs it now. It is only asked whether it is a picture the device can show.
void keepAPictureOfTheList(const std::string &address) {
  unsigned long startedAt = millis();
  int length = 0;
  uint8_t *bytes = fetchPicture(String(address.c_str()), length);
  if (!bytes) {
    Serial.printf("Pictures: %s of the list could not be fetched; tried again in 30 s\n", address.c_str());
    lastPictureFailAt = millis();
    return;
  }
  bool isAPicture = jpeg.openRAM(bytes, length, jpegDraw);
  if (isAPicture) jpeg.close();
  PictureKeeping how = isAPicture ? keepPicture(pictureStorageOnTheBoard(), address, bytes, (size_t)length) : PICTURE_NOT_WRITTEN;
  free(bytes);
  if (how == PICTURE_KEPT || how == PICTURE_WAS_KEPT_ALREADY) {
    Serial.printf("Pictures: %s of the list: %d bytes fetched, %s (%lu ms in all)\n", address.c_str(), length,
                  pictureKeepingInWords(how), millis() - startedAt);
    return;
  }
  // It arrived and cannot be kept. Asking for it again at every heartbeat would change nothing:
  // the list is given up until the device starts again (picture_list.h, rule 6).
  Serial.printf("Pictures: %s of the list: %s. THE LIST IS GIVEN UP until the next start\n", address.c_str(),
                isAPicture ? pictureKeepingInWords(how) : "it is not a picture the device can show");
  giveUpTheList(picturesFollowing);
}

// PICTURES: the address of a picture that a screen of the layout has and that is not in
// working memory yet; nullptr when there is none
const char *pictureTheLayoutMisses() {
  if (!haveLayout) return nullptr;
  for (JsonObject s : layoutDoc["screens"].as<JsonArray>()) {
    const char *address = s["background"]["address"] | "";
    if (address[0] && !findPicture(address)) return address;
  }
  return nullptr;
}

// PICTURES: is there a picture that still has to come from the server?
bool aPictureIsStillToFetch() {
  PictureStorage &storage = pictureStorageOnTheBoard();
  const char *ofTheLayout = pictureTheLayoutMisses();
  if (ofTheLayout && !(picturesAreKept && keptPictureSize(storage, ofTheLayout) > 0)) return true;
  return picturesAreKept && !nextPictureOfTheList(storage, picturesFollowing).empty();
}

// PICTURES: the message on the display while pictures are fetched (busy_message.h), with how
// far it is when the list is known: "3 of 6" is the third picture being fetched, of six
void sayThatTheBackgroundsAreFetched() {
  char howFar[24] = "";
  if (picturesAreKept && picturesFollowing.hasAList) {
    PictureStorage &storage = pictureStorageOnTheBoard();
    int inTheList = 0, kept = 0;
    for (const std::string &address : picturesFollowing.list.addresses) {
      if (keptPictureName(address).empty()) continue;
      inTheList++;
      if (keptPictureSize(storage, address) > 0) kept++;
    }
    if (kept < inTheList) snprintf(howFar, sizeof(howFar), "%d of %d", kept + 1, inTheList);
  }
  if (!busyMessageIsShown()) Serial.println("Pictures: the display says \"Getting the backgrounds\", and the screens are held");
  busyMessageShow("Getting the backgrounds", howFar);
}

// PICTURES: everything about pictures that follows a heartbeat's answer, and never more than
// one request:
//   1. the list of all pictures, when the server names another one than the storage holds;
//   2. otherwise a picture that a screen of the layout needs: from the storage when it is kept
//      there, and only otherwise from the server;
//   3. otherwise a picture of the list that is not in the storage yet (picture_list.h).
// From the moment a picture has to be fetched until the last one is there, the display says so
// and the screens are held (busy_message.h). A failure takes the message away: the device is
// used as it is, and tries again in 30 seconds.
void getPicturesAfterAHeartbeat(const char *versionTheServerSays) {
  PictureStorage &storage = pictureStorageOnTheBoard();
  bool waitingAfterAFailure = lastPictureFailAt && millis() - lastPictureFailAt < 30000;
  bool listWaitsAfterAFailure = lastListFailAt && millis() - lastListFailAt < 30000;

  if (picturesAreKept && !listWaitsAfterAFailure && theListIsWanted(picturesFollowing, versionTheServerSays)) {
    // 1. the list
    Serial.printf("Pictures: the server's list is version %s, the storage holds %s: the list is fetched\n", versionTheServerSays,
                  picturesFollowing.versionKept.empty() ? "none" : picturesFollowing.versionKept.c_str());
    PictureList list;
    if (!fetchTheListOfPictures(list)) {
      Serial.println("Pictures: the list could not be fetched; tried again in 30 s");
      lastListFailAt = millis();
      busyMessageHide();
      return;
    }
    lastListFailAt = 0;
    followTheList(picturesFollowing, list);
    int removed = forgetPicturesNotInTheList(storage, picturesFollowing);
    int missing = 0;
    for (const std::string &address : list.addresses) {
      if (!keptPictureName(address).empty() && keptPictureSize(storage, address) < 0) missing++;
    }
    Serial.printf("Pictures: the list of version %s names %d picture(s): %d to fetch, %d removed from the storage that it does not name\n",
                  list.version.c_str(), (int)list.addresses.size(), missing, removed);
  } else if (const char *address = pictureTheLayoutMisses()) {
    // 2. a picture of one of the layout's screens
    if (waitingAfterAFailure) return;
    bool isKept = picturesAreKept && keptPictureSize(storage, address) > 0;
    if (!isKept) sayThatTheBackgroundsAreFetched();
    if (loadPicture(address, true)) { lastPictureFailAt = 0; drawLayout(); }
    else lastPictureFailAt = millis();
  } else if (picturesAreKept) {
    // 3. a picture of the list that no screen shows
    std::string next = nextPictureOfTheList(storage, picturesFollowing);
    if (!next.empty()) {
      if (waitingAfterAFailure) return;
      sayThatTheBackgroundsAreFetched();
      keepAPictureOfTheList(next);
    }
  }

  if (picturesAreKept && finishTheListIfItIsKept(storage, picturesFollowing)) {
    Serial.printf("Pictures: EVERY PICTURE OF THE LIST IS IN THE STORAGE. The device holds version %s, and says so from the next heartbeat\n",
                  picturesFollowing.versionKept.c_str());
    sayHowFullTheStorageIs();
  }

  // The message: there from the first picture that has to be fetched to the last. Also put up
  // right after the list showed that pictures are missing, so that the screens are held from then.
  bool aFailureJustHappened = lastPictureFailAt && millis() - lastPictureFailAt < 30000;
  if (aFailureJustHappened || !aPictureIsStillToFetch()) {
    if (busyMessageIsShown()) Serial.println("Pictures: the message is taken away, and the screens are free");
    busyMessageHide();
  } else {
    sayThatTheBackgroundsAreFetched();
  }
}

// PICTURES: at the start, before there is Wi-Fi: the pictures of the saved layout's screens, as
// far as they are kept in the storage. So the first screen that is drawn has its background.
void loadKeptPicturesOfTheLayout() {
  if (!haveLayout) return;
  unsigned long startedAt = millis();
  int wanted = 0, loaded = 0;
  for (JsonObject s : layoutDoc["screens"].as<JsonArray>()) {
    const char *address = s["background"]["address"] | "";
    if (!address[0] || findPicture(address)) continue;
    wanted++;
    if (loadPicture(address, false)) loaded++;
  }
  Serial.printf("Pictures: %d of the layout's %d came from the storage, in %lu ms, with no request\n",
                loaded, wanted, millis() - startedAt);
}

// ---------- The screen ----------
static lv_obj_t *layout_root;          // the 480 x 320 area the layout is drawn in
static lv_obj_t *settings_panel;
static lv_obj_t *ring_screen;
static lv_obj_t *ring_bg_image;        // the current screen's picture, behind the reminder
static lv_obj_t *ring_time_label;
static lv_obj_t *ring_text_label;
static lv_obj_t *ring_info_label;
static lv_obj_t *snooze_button;
static lv_obj_t *done_button;          // moved to the middle when there is no Snooze
static lv_obj_t *offline_badge;        // "No connection", top left (story 13)
int heartbeatFailsInARow = 0;
static lv_obj_t *brightness_label;
static lv_obj_t *volume_label;

static const char *const WEEKDAY_SHORT[7] = {"Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"};
static const char *const WEEKDAY_LONG[7]  = {"SUNDAY", "MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY"};
static const char *const MONTH_SHORT[12]  = {"Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"};
static const char *const MONTH_LONG[12]   = {"January", "February", "March", "April", "May", "June", "July",
                                             "August", "September", "October", "November", "December"};

static lv_obj_t *makeText(lv_obj_t *parent, const lv_font_t *font, uint32_t color, const char *text) {
  lv_obj_t *l = lv_label_create(parent);
  lv_obj_set_style_text_font(l, font, 0);
  lv_obj_set_style_text_color(l, lv_color_hex(color), 0);   // own colour (known problem)
  lv_label_set_text(l, text);
  return l;
}

// How wide a text is, in pixels, in a font
static int textWidth(const char *text, const lv_font_t *font) {
  return lv_text_get_width(text, strlen(text), font, 0);
}

// --- The reminders widget (7.4) ---
// Header: "Today" left, "N to come" / "nothing more" right. Up to 5 rows, 22 px high, in
// order of time. More than 5: the earliest 5 that have not passed; if fewer than 5 have not
// passed, the rest are the ones that passed most recently.
void fillRemindersWidget(const RemindersWidget &rw) {
  lv_obj_clean(rw.box);
  int inner = rw.width - 20;

  lv_obj_t *head = makeText(rw.box, &lv_font_montserrat_14, 0xFFFFFF, "Today");
  lv_obj_set_pos(head, 10, 6);

  if (!haveTime || !haveReminders) {
    lv_obj_t *m = makeText(rw.box, &lv_font_montserrat_14, 0xB0B8C8,
                           !haveTime ? "Waiting for the time..." : "No list of reminders yet");
    lv_obj_center(m);
    return;
  }
  if (todayCount == 0) {
    lv_obj_t *m = makeText(rw.box, &lv_font_montserrat_14, 0xFFFFFF, "Nothing for today");
    lv_obj_center(m);
    return;
  }

  char nowHM[6];
  clockText("%H:%M", nowHM, sizeof(nowHM));
  int firstToCome = todayCount;                  // items[] is sorted by time
  for (int i = 0; i < todayCount; i++) {
    if (strcmp(items[i].timeOfDay.c_str(), nowHM) >= 0) { firstToCome = i; break; }
  }
  int toCome = todayCount - firstToCome;

  char count[20];
  if (toCome > 0) snprintf(count, sizeof(count), "%d to come", toCome);
  else snprintf(count, sizeof(count), "nothing more");
  lv_obj_t *right = makeText(rw.box, &lv_font_montserrat_14, 0xB0B8C8, count);
  lv_obj_align(right, LV_ALIGN_TOP_RIGHT, -10, 6);

  int shown = min(5, todayCount);
  int start = (toCome >= 5) ? firstToCome : todayCount - shown;
  for (int k = 0; k < shown; k++) {
    const TodayItem &it = items[start + k];
    bool passed = strcmp(it.timeOfDay.c_str(), nowHM) < 0;
    String line = it.timeOfDay + "   " + it.text;
    // What happened to it today, on the right of its row: Done / Missed / Snoozed / Ringing
    const char *status = "";
    uint32_t statusColor = 0xFFFFFF;
    if (it.state == RS_DONE)         { status = "Done";    statusColor = 0x7BD88F; }
    else if (it.state == RS_MISSED)  { status = "Missed";  statusColor = 0xFF8A80; }
    else if (it.state == RS_SNOOZED) { status = "Snoozed"; statusColor = 0xFFC46B; }
    else if (it.state == RS_RINGING) { status = "Ringing"; statusColor = 0xFFC46B; }
    int statusWidth = status[0] ? textWidth(status, &lv_font_montserrat_14) + 8 : 0;
    if (status[0]) {
      lv_obj_t *st = makeText(rw.box, &lv_font_montserrat_14, statusColor, status);
      lv_obj_set_pos(st, rw.width - 10 - textWidth(status, &lv_font_montserrat_14), 30 + k * 22);
    }
    bool lit = it.id == voiceLitReminder();                // VOICE: the one that was just changed
    lv_obj_t *row = makeText(rw.box, &lv_font_montserrat_14, !lit && passed ? 0x7A8494 : 0xFFFFFF, line.c_str());
    if (lit) {                                               // VOICE: as on the website
      lv_obj_set_style_bg_color(row, lv_color_hex(0x86F7B0), 0);
      lv_obj_set_style_bg_opa(row, LV_OPA_40, 0);
      lv_obj_set_style_radius(row, 5, 0);
    }
    lv_obj_set_width(row, inner - statusWidth);
    lv_label_set_long_mode(row, LV_LABEL_LONG_DOT);        // too long: cut with "..."
    lv_obj_set_pos(row, 10, 30 + k * 22);
  }
}

// Redraws every reminders widget on the screen (called when the list or the minute changes)
void drawList() {
  for (int i = 0; i < reminderWidgetCount; i++) fillRemindersWidget(reminderWidgets[i]);
}

// --- The clock widget (7.3): as big as fits ---
void updateClocks() {
  time_t now = time(nullptr);
  struct tm t;
  localtime_r(&now, &t);
  for (int i = 0; i < clockCount; i++) {
    ClockWidget &c = clockWidgets[i];
    char mainText[8], smallText[12] = "";
    if (!haveTime) {
      snprintf(mainText, sizeof(mainText), "--:--");
    } else {
      int hour = t.tm_hour;
      const char *ampm = "";
      if (c.h12) {
        ampm = (hour < 12) ? "AM" : "PM";
        hour %= 12;
        if (hour == 0) hour = 12;
        snprintf(mainText, sizeof(mainText), "%d:%02d", hour, t.tm_min);       // "5:43"
      } else {
        snprintf(mainText, sizeof(mainText), "%02d:%02d", hour, t.tm_min);     // "17:43"
      }
      if (c.seconds && c.h12) snprintf(smallText, sizeof(smallText), "%02d %s", t.tm_sec, ampm);
      else if (c.seconds)     snprintf(smallText, sizeof(smallText), "%02d", t.tm_sec);
      else if (c.h12)         snprintf(smallText, sizeof(smallText), "%s", ampm);
    }
    // Biggest size that fits the widget's width, time and small text together
    const lv_font_t *mainFont = &lv_font_montserrat_48;
    const lv_font_t *smallFont = c.big ? &lv_font_montserrat_24 : &lv_font_montserrat_14;
    int need = textWidth(mainText, mainFont) + 4 + textWidth(smallText, smallFont);
    if (need > c.width) { mainFont = &lv_font_montserrat_24; smallFont = &lv_font_montserrat_14; }
    lv_obj_set_style_text_font(c.main, mainFont, 0);
    lv_obj_set_style_text_font(c.small, smallFont, 0);
    lv_label_set_text(c.main, mainText);
    lv_label_set_text(c.small, smallText);
  }
}

// --- The date widget (7.3): size 24, or 14 when the text is wider than the widget ---
void updateDates() {
  time_t now = time(nullptr);
  struct tm t;
  localtime_r(&now, &t);
  for (int i = 0; i < dateCount; i++) {
    DateWidget &d = dateWidgets[i];
    char text[24];
    if (!haveTime) {
      snprintf(text, sizeof(text), "--");
      lv_label_set_text(d.top, "");
    } else if (d.longStyle) {
      lv_label_set_text(d.top, WEEKDAY_LONG[t.tm_wday]);                                       // "WEDNESDAY"
      snprintf(text, sizeof(text), "%d %s", t.tm_mday, MONTH_LONG[t.tm_mon]);                 // "16 December"
    } else {
      snprintf(text, sizeof(text), "%s %d %s", WEEKDAY_SHORT[t.tm_wday], t.tm_mday, MONTH_SHORT[t.tm_mon]);  // "Wed 16 Dec"
    }
    const lv_font_t *font = &lv_font_montserrat_24;
    if (textWidth(text, font) > d.width) font = &lv_font_montserrat_14;
    lv_obj_set_style_text_font(d.main, font, 0);
    lv_label_set_text(d.main, text);
  }
}

// --- The room widget: "21.5°C  53%" (size 24, or 14 when wider than the widget) ---
void updateRoom() {
  for (int i = 0; i < roomCount; i++) {
    RoomWidget &r = roomWidgets[i];
    char text[24];
    if (!haveRoom) {
      snprintf(text, sizeof(text), "--");
    } else if (r.fahrenheit) {
      snprintf(text, sizeof(text), "%.1f\xC2\xB0" "F  %.0f%%", roomCelsius * 9 / 5 + 32, roomHumidity);
    } else {
      snprintf(text, sizeof(text), "%.1f\xC2\xB0" "C  %.0f%%", roomCelsius, roomHumidity);
    }
    const lv_font_t *font = &lv_font_montserrat_24;
    if (textWidth(text, font) > r.width) font = &lv_font_montserrat_14;
    lv_obj_set_style_text_font(r.value, font, 0);
    lv_label_set_text(r.value, text);
  }
}

// Every ROOM_READ_MS: read the DHT11. A failed reading keeps the last good value.
void readRoom() {
  if (lastRoomReadAt && millis() - lastRoomReadAt < ROOM_READ_MS) return;
  lastRoomReadAt = millis();
  float t = dht.readTemperature();
  float h = dht.readHumidity();
  if (isnan(t) || isnan(h)) {
    roomFailsInARow++;
    Serial.printf("Room sensor: reading failed (%d in a row)%s\n", roomFailsInARow,
                  haveRoom ? "; the last value stays" : "");
    return;
  }
  roomFailsInARow = 0;
  bool changed = !haveRoom || fabsf(t - roomCelsius) >= 0.1f || fabsf(h - roomHumidity) >= 1.0f;
  roomCelsius = t;
  roomHumidity = h;
  haveRoom = true;
  if (changed) {
    Serial.printf("Room sensor: %.1f C, %.0f %%\n", t, h);
    updateRoom();
  }
}

int findItem(const String &id) {
  for (int i = 0; i < todayCount; i++) if (items[i].id == id) return i;
  return -1;
}

void hideRingScreen() {
  lv_obj_add_flag(ring_screen, LV_OBJ_FLAG_HIDDEN);
  stopSound();
  ringingId = "";
}

// Works out today's reminders (section 8) from remindersDoc into items[].
// Keeps what happened today to a reminder that is still there with the same time.
void computeToday(bool printIt) {
  static TodayItem old[MAX_TODAY];
  int oldCount = todayCount;
  String oldDate = todayDate;
  for (int i = 0; i < oldCount; i++) old[i] = items[i];
  todayCount = 0;

  if (!haveTime || !haveReminders) { if (ringingId != "") hideRingScreen(); return; }

  char today[11];
  clockText("%Y-%m-%d", today, sizeof(today));
  todayDate = today;

  const char *clearedDate = remindersDoc["cleared_today"]["date"] | "";
  JsonArray clearedIds = remindersDoc["cleared_today"]["reminder_ids"];
  JsonArray all = remindersDoc["reminders"];
  if (printIt) Serial.printf("Today is %s (%s). The list has %d reminders:\n", today, weekdayOf(today), (int)all.size());

  for (JsonObject r : all) {
    const char *id = r["id"] | "";
    const char *text = r["text"] | "";
    const char *timeOfDay = r["time"] | "";
    const char *setAt = r["set_at"] | "";
    const char *kind = r["repeat"]["kind"] | "";
    const char *onceDate = r["repeat"]["date"] | "";
    const char *days[7];
    int dayCount = 0;
    for (JsonVariant d : r["repeat"]["days"].as<JsonArray>()) {
      if (dayCount < 7) days[dayCount++] = d | "";
    }
    bool due = isDueOn(kind, onceDate, days, dayCount, timeOfDay, setAt, today);
    bool cleared = false;
    if (due && strcmp(clearedDate, today) == 0) {            // the one exception of section 8
      for (JsonVariant c : clearedIds) if (strcmp(c | "", id) == 0) cleared = true;
    }
    if (printIt) Serial.printf("  %s %-25s (%s): %s\n", timeOfDay, text, kind,
                               cleared ? "cleared today" : (due ? "DUE TODAY" : "not today"));
    if (!due || cleared || todayCount >= MAX_TODAY) continue;

    TodayItem &it = items[todayCount++];
    it.id = id; it.timeOfDay = timeOfDay; it.text = text;
    it.state = RS_WAITING; it.snoozes = 0; it.rings = 0; it.nextRingAt = 0;
    if (oldDate == todayDate) {                               // same day: keep what happened
      for (int k = 0; k < oldCount; k++) {
        if (old[k].id == it.id && old[k].timeOfDay == it.timeOfDay) {
          it.state = old[k].state; it.snoozes = old[k].snoozes;
          it.rings = old[k].rings; it.nextRingAt = old[k].nextRingAt;
        }
      }
    }
  }

  // Sort by time ("HH:MM" sorts as text)
  for (int i = 1; i < todayCount; i++) {
    TodayItem key = items[i];
    int j = i - 1;
    while (j >= 0 && items[j].timeOfDay > key.timeOfDay) { items[j + 1] = items[j]; j--; }
    items[j + 1] = key;
  }

  // The reminder that rings now was removed, or it is a new day: stop ringing
  if (ringingId != "" && findItem(ringingId) < 0) hideRingScreen();
}

// ---------- Ringing (step 5) ----------
void startRing(int i) {
  TodayItem &it = items[i];
  it.state = RS_RINGING;
  it.rings++;
  ringingId = it.id;
  ringStartedMs = millis();
  // The ringing screen's background: the picture of the screen that is on now, dimmed
  Picture *p = nullptr;
  if (haveLayout) {
    JsonArray screens = layoutDoc["screens"];
    if (currentScreen < (int)screens.size()) p = findPicture(screens[currentScreen]["background"]["address"] | "");
  }
  if (p) { lv_image_set_src(ring_bg_image, &p->dsc); lv_obj_remove_flag(ring_bg_image, LV_OBJ_FLAG_HIDDEN); }
  else lv_obj_add_flag(ring_bg_image, LV_OBJ_FLAG_HIDDEN);       // no picture: the gradient shows
  lv_label_set_text(ring_time_label, it.timeOfDay.c_str());
  lv_label_set_text(ring_text_label, it.text.c_str());
  lv_label_set_text_fmt(ring_info_label, "Ring %d of %d", it.rings, MOST_SNOOZES + 1);
  if (it.snoozes < MOST_SNOOZES) {
    lv_obj_remove_flag(snooze_button, LV_OBJ_FLAG_HIDDEN);
    lv_obj_align(done_button, LV_ALIGN_BOTTOM_LEFT, 20, -14);   // Done left, Snooze right
  } else {
    lv_obj_add_flag(snooze_button, LV_OBJ_FLAG_HIDDEN);        // 4th ring: no Snooze
    lv_obj_align(done_button, LV_ALIGN_BOTTOM_MID, 0, -14);     // Done alone, in the middle
  }
  lv_obj_remove_flag(ring_screen, LV_OBJ_FLAG_HIDDEN);
  startSound();
  Serial.printf("RINGING: %s %s (ring %d)\n", it.timeOfDay.c_str(), it.text.c_str(), it.rings);
  addReport(it, "rang", "");
  drawList();
}

void finishDone(int i) {
  hideRingScreen();
  items[i].state = RS_DONE;                      // does not ring again today
  playConfirmTone();                             // story 10: a short sound confirms it
  addReport(items[i], "done", "");
  drawList();
}

// Snooze touched, or the ring time ended with no touch
void snoozeOrMiss(int i) {
  hideRingScreen();
  TodayItem &it = items[i];
  if (it.snoozes < MOST_SNOOZES) {
    it.snoozes++;
    it.nextRingAt = time(nullptr) + SNOOZE_SECONDS;
    it.state = RS_SNOOZED;
    char until[6];
    clockText("%H:%M", until, sizeof(until), it.nextRingAt);
    addReport(it, "snoozed", until);
  } else {
    it.state = RS_MISSED;                        // the 4th ring ended with no touch
    addReport(it, "missed", "");
  }
  drawList();
}

// Once a second
void checkReminders() {
  if (!haveTime) return;                         // no ringing before the time is known
  char nowHM[6];
  clockText("%H:%M", nowHM, sizeof(nowHM));
  time_t now = time(nullptr);

  // Its minute has come: it should ring (rings at HH:MM:00, or as soon as the board can)
  for (int i = 0; i < todayCount; i++) {
    if (items[i].state == RS_WAITING && items[i].timeOfDay == nowHM) items[i].state = RS_PENDING;
  }

  int r = (ringingId != "") ? findItem(ringingId) : -1;
  if (r >= 0) {
    if (millis() - ringStartedMs >= RING_SECONDS * 1000UL) {
      Serial.println("The ring time ended with no touch");
      snoozeOrMiss(r);
    }
    return;                                      // one reminder rings at a time
  }
  for (int i = 0; i < todayCount; i++) {
    if (items[i].state == RS_PENDING ||
        (items[i].state == RS_SNOOZED && now >= items[i].nextRingAt)) {
      startRing(i);
      return;
    }
  }
}

static void on_done(lv_event_t *)   { touchAction = 1; }
static void on_snooze(lv_event_t *) { touchAction = 2; }

// ---------- The panel that slides down ----------
static void anim_y(void *obj, int32_t v) { lv_obj_set_y((lv_obj_t *)obj, v); }

static void slidePanel(bool open) {
  lv_anim_t a;
  lv_anim_init(&a);
  lv_anim_set_var(&a, settings_panel);
  lv_anim_set_values(&a, lv_obj_get_y(settings_panel), open ? 0 : -PANEL_H);
  lv_anim_set_duration(&a, 250);
  lv_anim_set_exec_cb(&a, anim_y);
  lv_anim_start(&a);
}

static void on_open_panel(lv_event_t *)  { slidePanel(true); }
static void on_close_panel(lv_event_t *) { slidePanel(false); }
static void on_test_sound(lv_event_t *)  { soundSample = 0; testSoundUntil = millis() + 1500; }

static void on_brightness(lv_event_t *e) {
  int value = lv_slider_get_value((lv_obj_t *)lv_event_get_target(e));
  lv_label_set_text_fmt(brightness_label, "Brightness %d%%", value);
  brightnessPwm = map(value, 0, 100, 10, 255);       // never fully dark (as in lvgl_test.ino)
  if (ringingId == "") analogWrite(GFX_BL, brightnessPwm);   // while ringing, the flashing decides
}

static void on_volume(lv_event_t *e) {
  volumeLevel = lv_slider_get_value((lv_obj_t *)lv_event_get_target(e));
  lv_label_set_text_fmt(volume_label, "Volume %d%%", volumeLevel);
}

static lv_obj_t *makeButton(lv_obj_t *parent, const char *text, uint32_t color, int w, int h) {
  lv_obj_t *btn = lv_button_create(parent);
  lv_obj_set_size(btn, w, h);
  lv_obj_set_style_bg_color(btn, lv_color_hex(color), 0);
  lv_obj_t *lbl = lv_label_create(btn);
  lv_obj_set_style_text_font(lbl, &lv_font_montserrat_24, 0);
  lv_obj_set_style_text_color(lbl, lv_color_white(), 0);
  lv_label_set_text(lbl, text);
  lv_obj_center(lbl);
  return btn;
}

static lv_obj_t *makeLabel(lv_obj_t *parent, const char *text, int x, int y) {
  lv_obj_t *lbl = lv_label_create(parent);
  lv_obj_set_style_text_font(lbl, &lv_font_montserrat_24, 0);
  lv_obj_set_style_text_color(lbl, lv_color_white(), 0);
  lv_label_set_text(lbl, text);
  lv_obj_set_pos(lbl, x, y);
  return lbl;
}

// A slider that is easy to catch: thick, a big knob, and a touch area around it
static lv_obj_t *makeSlider(lv_obj_t *parent, int value, int y) {
  lv_obj_t *s = lv_slider_create(parent);
  lv_obj_set_size(s, 200, 20);                       // thicker than the default
  lv_obj_set_pos(s, 240, y + 4);
  lv_slider_set_range(s, 0, 100);
  lv_slider_set_value(s, value, LV_ANIM_OFF);
  lv_obj_set_style_pad_all(s, 8, LV_PART_KNOB);      // a bigger knob
  lv_obj_set_ext_click_area(s, 20);                  // a touch up to 20 px around it counts
  return s;
}

// ---------- The layout (section 5.3, 7.2, 7.3) ----------

// A widget's area. card = true: rounded box (radius 14), 0x141C30 at about 30%, thin white
// border at 20% (7.3). card = false: floating, nothing drawn, the text sits on the background
// and is not clipped at the area's edge (it may use the 5 px margin).
static lv_obj_t *makeArea(lv_obj_t *parent, int x, int y, int w, int h, bool card) {
  lv_obj_t *c = lv_obj_create(parent);
  lv_obj_remove_style_all(c);
  lv_obj_set_pos(c, x, y);
  lv_obj_set_size(c, w, h);
  if (card) {
    lv_obj_set_style_radius(c, 14, 0);
    lv_obj_set_style_bg_color(c, lv_color_hex(0x141C30), 0);
    lv_obj_set_style_bg_opa(c, LV_OPA_30, 0);
    lv_obj_set_style_border_color(c, lv_color_white(), 0);
    lv_obj_set_style_border_opa(c, LV_OPA_20, 0);
    lv_obj_set_style_border_width(c, 1, 0);
  } else {
    lv_obj_add_flag(c, LV_OBJ_FLAG_OVERFLOW_VISIBLE);
  }
  lv_obj_remove_flag(c, LV_OBJ_FLAG_SCROLLABLE);
  return c;
}

// Children of the area stacked in a centred column
static void centreColumn(lv_obj_t *area) {
  lv_obj_set_flex_flow(area, LV_FLEX_FLOW_COLUMN);
  lv_obj_set_flex_align(area, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER);
}

static void showMessage(const char *text) {
  lv_obj_t *l = makeText(layout_root, &lv_font_montserrat_24, 0xFFFFFF, text);
  lv_obj_center(l);
}

// One widget, inside its area (already placed 5 px inside its cells)
static void drawWidget(JsonObject w, const char *type, int columns, int rows, int x, int y, int width, int height) {
  JsonObject s = w["settings"];

  if (strcmp(type, "clock") == 0 && clockCount < MAX_LIVE) {
    lv_obj_t *area = makeArea(layout_root, x, y, width, height, false);       // floating
    lv_obj_set_flex_flow(area, LV_FLEX_FLOW_ROW);
    lv_obj_set_flex_align(area, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_END, LV_FLEX_ALIGN_CENTER);
    lv_obj_set_style_pad_column(area, 4, 0);
    ClockWidget &c = clockWidgets[clockCount++];
    c.h12 = strcmp(s["format"] | "24h", "12h") == 0;
    c.seconds = s["show_seconds"] | false;
    c.big = rows >= 2;                                                        // 4x2: the big one
    c.width = width;
    c.main = makeText(area, &lv_font_montserrat_48, 0xFFFFFF, "--:--");
    c.small = makeText(area, &lv_font_montserrat_14, 0xFFFFFF, "");
    lv_obj_set_style_pad_bottom(c.small, c.big ? 8 : 4, 0);                  // sits near the baseline
    return;
  }

  if (strcmp(type, "date") == 0 && dateCount < MAX_LIVE) {
    lv_obj_t *area = makeArea(layout_root, x, y, width, height, false);       // floating
    centreColumn(area);
    DateWidget &d = dateWidgets[dateCount++];
    d.longStyle = strcmp(s["style"] | "short", "long") == 0;
    d.width = width;
    d.top = makeText(area, &lv_font_montserrat_14, 0xFFFFFF, "");
    d.main = makeText(area, &lv_font_montserrat_24, 0xFFFFFF, "--");
    if (!d.longStyle) lv_obj_add_flag(d.top, LV_OBJ_FLAG_HIDDEN);
    return;
  }

  if (strcmp(type, "reminders") == 0 && reminderWidgetCount < MAX_LIVE) {
    lv_obj_t *area = makeArea(layout_root, x, y, width, height, true);        // card
    reminderWidgets[reminderWidgetCount++] = { area, width, height };
    return;
  }

  // Room: its title and the DHT11's values (section 10: shown from the device's own sensor)
  if (strcmp(type, "room_climate") == 0 && roomCount < MAX_LIVE) {
    lv_obj_t *area = makeArea(layout_root, x, y, width, height, true);        // card
    centreColumn(area);
    makeText(area, &lv_font_montserrat_14, 0xB0B8C8, "Room");
    RoomWidget &r = roomWidgets[roomCount++];
    r.fahrenheit = strcmp(s["units"] | "celsius", "fahrenheit") == 0;
    r.width = width - 10;
    r.value = makeText(area, &lv_font_montserrat_24, 0xFFFFFF, "--");
    return;
  }

  // WIDGETS: an exchange rate, with the rate that the server sent (exchange_rate_widget.cpp)
  if (strcmp(type, "exchange_rate") == 0) {
    lv_obj_t *area = makeArea(layout_root, x, y, width, height, true);        // card
    exchangeRateWidgetMake(area, s["from"] | "?", s["to"] | "?", width);
    return;
  }

  // WIDGETS: the weather, as the server sent it: the picture, the temperature, the city (weather_widget.cpp)
  if (strcmp(type, "weather") == 0) {
    lv_obj_t *area = makeArea(layout_root, x, y, width, height, true);        // card
    bool fahrenheit = strcmp(s["units"] | "celsius", "fahrenheit") == 0;
    weatherWidgetMake(area, s["city"] | "", fahrenheit, rows >= 2, width, height);   // 2x2: the large one
    return;
  }

  // What is left: a title and "--"
  String title = "";
  if (strcmp(type, "room_climate") == 0)  title = "Room";

  lv_obj_t *area = makeArea(layout_root, x, y, width, height, true);          // card
  if (title.length() == 0) {
    Serial.printf("  (unknown type \"%s\": an empty card)\n", type);
    return;                                                                   // unknown: empty card
  }
  centreColumn(area);
  makeText(area, &lv_font_montserrat_14, 0xB0B8C8, title.c_str());
  makeText(area, (rows >= 2) ? &lv_font_montserrat_48 : &lv_font_montserrat_24, 0xFFFFFF, "--");
}

// The screen of the layout that is shown now (currentScreen)
void drawLayout() {
  if (!layout_root) return;
  lv_obj_clean(layout_root);
  clockCount = 0; dateCount = 0; reminderWidgetCount = 0; roomCount = 0;
  exchangeRateWidgetsForget();                                             // WIDGETS:
  weatherWidgetsForget();                                                  // WIDGETS:
  lv_obj_set_style_bg_color(layout_root, lv_color_hex(0x26324A), 0);   // no picture: this colour (7.2)

  if (!haveLayout) { showMessage("Waiting for the layout..."); return; }

  int cell = layoutDoc["grid"]["cell_pixels"] | 80;
  JsonArray screens = layoutDoc["screens"];
  int screenCount = screens.size();
  if (screenCount == 0) { showMessage("The layout has no screens"); return; }
  if (currentScreen >= screenCount) currentScreen = screenCount - 1;   // a new layout has fewer screens
  if (currentScreen < 0) currentScreen = 0;

  JsonObject screen = screens[currentScreen];
  const char *picture = screen["background"]["address"] | "";
  JsonArray widgets = screen["widgets"];
  Serial.printf("Drawing screen %d of %d: background %s, %d widgets\n",
                currentScreen + 1, screenCount, picture[0] ? picture : "(none)", (int)widgets.size());

  // 1. The background picture, on the whole 480 x 320 (7.2), behind everything
  if (picture[0]) {
    Picture *p = findPicture(picture);
    if (p) {
      lv_obj_t *img = lv_image_create(layout_root);
      lv_image_set_src(img, &p->dsc);
      lv_obj_set_pos(img, 0, 0);
      Serial.println("  (background picture shown)");
    } else {
      Serial.println("  (the picture is not here yet: plain colour for now)");
    }
  }

  // 2. Each widget (they never overlap)
  for (JsonObject w : widgets) {
    const char *type = w["type"] | "?";
    const char *size = w["size"] | "1x1";
    int col = w["col"] | 0;
    int row = w["row"] | 0;
    int columns = 1, rows = 1;
    sscanf(size, "%dx%d", &columns, &rows);        // "4x2" -> 4 columns, 2 rows (split at the x)

    int x = col * cell, y = row * cell;
    int width = columns * cell, height = rows * cell;
    Serial.printf("  %-13s %s at col %d, row %d -> x %d, y %d, %d x %d\n",
                  type, size, col, row, x, y, width, height);
    drawWidget(w, type, columns, rows, x + 5, y + 5, width - 10, height - 10);   // 5 px inside
  }

  // 3. Small dots at the bottom: which screen is on (7.5). Only when there is more than one.
  voiceSetScreens(screenCount);                          // VOICE:
  int dotCount = screenCount + 1;                        // VOICE: one more dot, for the Voice page
  if (dotCount > 1) {
    const int dot = 8, gap = 8;
    int total = dotCount * dot + (dotCount - 1) * gap;
    int x0 = (LAND_W - total) / 2;
    for (int i = 0; i < dotCount; i++) {
      lv_obj_t *d = lv_obj_create(layout_root);
      lv_obj_remove_style_all(d);
      lv_obj_set_size(d, dot, dot);
      lv_obj_set_pos(d, x0 + i * (dot + gap), LAND_H - dot - 4);
      lv_obj_set_style_radius(d, LV_RADIUS_CIRCLE, 0);
      lv_obj_set_style_bg_color(d, lv_color_white(), 0);
      lv_obj_set_style_bg_opa(d, (i == currentScreen) ? LV_OPA_COVER : LV_OPA_40, 0);
      lv_obj_remove_flag(d, LV_OBJ_FLAG_CLICKABLE);
    }
  }

  updateClocks();
  updateDates();
  updateRoom();
  exchangeRateWidgetsShowValues();                                         // WIDGETS:
  weatherWidgetsShowValues();                                              // WIDGETS:
  drawList();
}

// A swipe: step 1 = the next screen, -1 = the one before (7.5). Changes at once, no animation.
void changeScreen(int step) {
  const char *direction = (step > 0) ? "left" : "right";
  bool ringing = !lv_obj_has_flag(ring_screen, LV_OBJ_FLAG_HIDDEN);
  bool panelOpen = lv_obj_get_y(settings_panel) > -PANEL_H;
  if (ringing || panelOpen) {
    Serial.printf("Swipe %s ignored (%s)\n", direction, ringing ? "a reminder rings" : "the panel is open");
    return;
  }
  if (busyMessageIsShown()) {           // PICTURES: the screens are held until their backgrounds are there
    Serial.printf("Swipe %s ignored (the backgrounds are being fetched)\n", direction);
    return;
  }
  if (!haveLayout) { Serial.printf("Swipe %s ignored (no layout yet)\n", direction); return; }
  int screenCount = layoutDoc["screens"].size();
  // VOICE: the Voice page comes after the last screen
  if (voiceIsOpen()) {
    if (step < 0) { voiceClose(); currentScreen = screenCount - 1; drawLayout(); }
    return;
  }
  if (step > 0 && currentScreen >= screenCount - 1) { voiceOpen(); return; }
  int next = currentScreen + step;
  if (next < 0 || next >= screenCount) {
    Serial.printf("Swipe %s: there is no screen there (on screen %d of %d)\n",
                  direction, currentScreen + 1, screenCount);
    return;
  }
  currentScreen = next;
  Serial.printf("Swipe %s: screen %d of %d\n", direction, currentScreen + 1, screenCount);
  drawLayout();
}

// Story 6: after HOME_AFTER_SECONDS with no touch, go back to screen 1 (the home screen).
void backToHome() {
  if (currentScreen == 0 || !haveLayout) return;
  if (millis() - lastTouchAt < HOME_AFTER_SECONDS * 1000UL) return;
  bool ringing = !lv_obj_has_flag(ring_screen, LV_OBJ_FLAG_HIDDEN);
  bool panelOpen = lv_obj_get_y(settings_panel) > -PANEL_H;
  if (ringing || panelOpen) return;
  if (voiceIsOpen()) return;          // VOICE: the Voice page closes by itself, or with a swipe
  Serial.printf("No touch for %lu s: back to screen 1\n", HOME_AFTER_SECONDS);
  currentScreen = 0;
  drawLayout();
}

// WIDGETS: for how long the device has been running, in seconds. No setting of the clock
// changes it, so it is what the time out of step is counted by while the device runs.
uint32_t uptimeSeconds() {
  return (uint32_t)(esp_timer_get_time() / 1000000);
}

// WIDGETS: gives the widgets the values as their age makes them (value_age.h), and tells the
// widgets when that has changed. Called when the device is in step, and every few seconds.
void showTheValuesByTheirAge() {
  uint32_t now = uptimeSeconds();
  const OutOfStepLengths &lengths = widgetValuesLengths();
  WeatherShown weather = weatherShownAt(valuesAge, now, lengths);
  bool ratesAreShown = ratesAreShownAt(valuesAge, now, lengths);
  if (!widgetValuesShowAtAge(weather, ratesAreShown)) return;
  if (valuesAge.isKnown) {
    WIDGETS_SAY("  widgets: out of step with the server for %lu s: the weather is shown %s; the rates %s\n",
                (unsigned long)secondsOutOfStep(valuesAge, now), weatherShownInWords(weather),
                ratesAreShown ? "as they came" : "NOT SHOWN");
  } else {
    WIDGETS_SAY("  widgets: how old the kept values are is not known (the clock is not set): the weather is shown %s; the rates %s\n",
                weatherShownInWords(weather), ratesAreShown ? "as they came" : "NOT SHOWN");
  }
  exchangeRateWidgetsShowValues();
  weatherWidgetsShowValues();
}

// WIDGETS: the device is in step with the server at this moment: a heartbeat's answer named
// the version it has, or it has just fetched the values. The count of their age begins again,
// and the moment is written to the storage, now or when it is due.
void theValuesAreInStep(bool writeTheTimeNow) {
  inStepNow(valuesAge, uptimeSeconds());
  showTheValuesByTheirAge();
  if (!picturesAreKept || !haveTime) return;               // no storage, or no clock to write the time by
  int64_t now = (int64_t)time(nullptr);
  if (!writeTheTimeNow && !theTimeInStepIsToBeSaved(now, timeInStepSavedAt, SAVE_THE_TIME_IN_STEP_EVERY_SECONDS)) return;
  unsigned long startedAt = millis();
  bool kept = keepTheTimeInStep(pictureStorageOnTheBoard(), now);
  if (kept) timeInStepSavedAt = now;
  WIDGETS_SAY("  widgets: the time in step was %s the storage (%lu ms)\n", kept ? "written to" : "NOT WRITTEN TO", millis() - startedAt);
}

// WIDGETS: at the start, before there is Wi-Fi and after the clock unit was read: the values
// that are kept in the storage, with their version, shown by how old they are
void loadTheKeptValues() {
  if (!picturesAreKept) return;
  PictureStorage &storage = pictureStorageOnTheBoard();
  std::string kept = readTheKeptValues(storage);
  if (kept.empty()) { WIDGETS_SAY("  widgets: no values are kept in the storage yet\n"); return; }
  JsonDocument doc;
  if (deserializeJson(doc, kept) || !widgetValuesTakeFetched(doc)) {
    WIDGETS_SAY("  widgets: the values in the storage could not be read: they are fetched again\n");
    return;
  }
  int64_t lastInStep = 0;
  bool hasATime = readTheTimeInStep(storage, lastInStep);
  int64_t now = haveTime ? (int64_t)time(nullptr) : 0;
  cameFromTheStorage(valuesAge, haveTime, now, hasATime ? lastInStep : 0, uptimeSeconds());
  timeInStepSavedAt = hasATime ? lastInStep : 0;
  if (valuesAge.isKnown) {
    WIDGETS_SAY("  widgets: FROM THE STORAGE, no request: version %s (%u bytes), last in step with the server %lu s ago\n",
                widgetValuesVersion(), (unsigned)kept.size(), (unsigned long)secondsOutOfStep(valuesAge, uptimeSeconds()));
  } else {
    WIDGETS_SAY("  widgets: FROM THE STORAGE, no request: version %s (%u bytes); how long ago it was in step is NOT KNOWN (%s)\n",
                widgetValuesVersion(), (unsigned)kept.size(), haveTime ? "no usable time in the storage" : "the clock is not set");
  }
  widgetValuesPrint();
  showTheValuesByTheirAge();
}

// WIDGETS: fetches the weather and the exchange rates, with their version, and tells the
// widgets that show them. Anything but a whole answer changes nothing: the device goes on
// saying the version it has, and is told again. After a failure it waits 30 seconds.
void fetchWidgetValues(const char *versionTheServerSays) {
  if (lastValuesFailAt && millis() - lastValuesFailAt < 30000) return;
  WIDGETS_SAY("  widgets: the server's values are version %s, the device has %s: THEY ARE FETCHED\n", versionTheServerSays,
              widgetValuesVersion()[0] ? widgetValuesVersion() : "none");
  String answer;
  int status = askServer("GET", "api/device/widget-values", "", answer);
  JsonDocument doc;
  if (status != 200 || deserializeJson(doc, answer) || !widgetValuesTakeFetched(doc)) {
    WIDGETS_SAY("  widgets: the values were not fetched (%d); tried again in 30 s\n", status);
    lastValuesFailAt = millis();
    return;
  }
  lastValuesFailAt = 0;
  WIDGETS_SAY("  widgets: the device has version %s now (%u bytes), and says so from the next heartbeat\n",
              widgetValuesVersion(), (unsigned)answer.length());
  if (picturesAreKept) {                                   // the answer as it came, for after a restart
    unsigned long startedAt = millis();
    bool kept = keepTheValues(pictureStorageOnTheBoard(), answer.c_str());
    WIDGETS_SAY("  widgets: the values were %s the storage (%lu ms)\n", kept ? "written to" : "NOT WRITTEN TO", millis() - startedAt);
  }
  widgetValuesPrint();
  exchangeRateWidgetsShowValues();
  weatherWidgetsShowValues();
  theValuesAreInStep(true);                                // fresh from the server: the count of their age is at 0
}

void fetchLayout() {
  String answer;
  if (askServer("GET", "api/device/layout", "", answer) != 200) return;   // keep the old layout
  JsonDocument doc;
  if (deserializeJson(doc, answer)) { Serial.println("The layout is not JSON"); return; }

  layoutDoc = doc;
  File file = FFat.open("/layout.json", FILE_WRITE);         // keep it for after a restart
  if (file) { file.print(answer); file.close(); }
  else Serial.println("Problem: could not save /layout.json");
  layoutRevision = doc["revision"] | 0;
  haveLayout = true;
  Serial.printf("New layout saved. revision = %d (%u bytes)\n", layoutRevision, (unsigned)answer.length());
  drawLayout();
}

// On start: the layout saved by the last fetchLayout, if there is one.
void loadSavedLayout() {
  File file = FFat.open("/layout.json", FILE_READ);
  if (!file) { Serial.println("No saved layout yet"); return; }
  String text = file.readString();
  file.close();
  JsonDocument doc;
  if (deserializeJson(doc, text)) { Serial.println("The saved layout is not JSON; ignoring it"); return; }
  layoutDoc = doc;
  layoutRevision = doc["revision"] | 0;
  haveLayout = true;
  Serial.printf("Saved layout loaded: revision %d\n", layoutRevision);
}

// 5 times a second, but it acts only when the second has changed: the clocks; at a new
// minute the dates and the reminders widgets; the ringing. (Running only once a second let a
// heartbeat delay it past the next second, so the seconds jumped by 2.)
static void on_second(lv_timer_t *) {
  static char shownMinute[17] = "";
  static time_t shownSecond = -1;
  time_t nowSecond = time(nullptr);
  if (nowSecond == shownSecond) return;
  shownSecond = nowSecond;
  updateClocks();
  if (!haveTime) return;
  char minuteNow[17];
  clockText("%Y-%m-%d %H:%M", minuteNow, sizeof(minuteNow));
  if (strcmp(minuteNow, shownMinute) != 0) {
    bool newDay = strncmp(minuteNow, shownMinute, 10) != 0;
    strcpy(shownMinute, minuteNow);
    if (newDay) computeToday(true);             // at midnight: work out the new day, fetch nothing
    updateDates();
    drawList();
  }
  checkReminders();
}

static void build_ui() {
  // --- The main screen: the layout area ---
  lv_obj_t *scr = lv_screen_active();
  lv_obj_set_style_bg_color(scr, lv_color_hex(0x101820), 0);
  lv_obj_remove_flag(scr, LV_OBJ_FLAG_SCROLLABLE);

  layout_root = lv_obj_create(scr);
  lv_obj_remove_style_all(layout_root);
  lv_obj_set_pos(layout_root, 0, 0);
  lv_obj_set_size(layout_root, LAND_W, LAND_H);
  lv_obj_set_style_bg_opa(layout_root, LV_OPA_COVER, 0);
  lv_obj_set_style_bg_color(layout_root, lv_color_hex(0x26324A), 0);
  lv_obj_remove_flag(layout_root, LV_OBJ_FLAG_SCROLLABLE);

  // The gear button, top right: opens the panel (made after the layout, so it is on top)
  lv_obj_t *gear = makeButton(scr, LV_SYMBOL_SETTINGS, 0x2A3550, 48, 40);
  lv_obj_align(gear, LV_ALIGN_TOP_RIGHT, -6, 6);
  lv_obj_add_event_cb(gear, on_open_panel, LV_EVENT_CLICKED, NULL);

  // The "No connection" badge, top left, hidden while heartbeats are answered (story 13)
  offline_badge = lv_obj_create(scr);
  lv_obj_remove_style_all(offline_badge);
  lv_obj_set_size(offline_badge, LV_SIZE_CONTENT, LV_SIZE_CONTENT);
  lv_obj_set_style_pad_hor(offline_badge, 12, 0);
  lv_obj_set_style_pad_ver(offline_badge, 6, 0);
  lv_obj_set_style_radius(offline_badge, LV_RADIUS_CIRCLE, 0);
  lv_obj_set_style_bg_color(offline_badge, lv_color_hex(0xB3261E), 0);
  lv_obj_set_style_bg_opa(offline_badge, LV_OPA_80, 0);
  lv_obj_remove_flag(offline_badge, LV_OBJ_FLAG_CLICKABLE);
  makeText(offline_badge, &lv_font_montserrat_14, 0xFFFFFF, LV_SYMBOL_WARNING " No connection");
  lv_obj_align(offline_badge, LV_ALIGN_TOP_LEFT, 6, 6);
  lv_obj_add_flag(offline_badge, LV_OBJ_FLAG_HIDDEN);

  // PICTURES: "Getting the backgrounds", in the middle, over everything above. Hidden until needed.
  busyMessageBuild(scr);

  // --- The panel that slides down from the top (brightness and volume) ---
  settings_panel = lv_obj_create(lv_layer_top());
  lv_obj_set_size(settings_panel, LAND_W, PANEL_H);
  lv_obj_set_pos(settings_panel, 0, -PANEL_H);           // starts hidden above the screen
  lv_obj_set_style_bg_color(settings_panel, lv_color_hex(0x1E2A44), 0);
  lv_obj_set_style_bg_opa(settings_panel, LV_OPA_COVER, 0);
  lv_obj_set_style_border_width(settings_panel, 0, 0);
  lv_obj_set_style_radius(settings_panel, 0, 0);
  lv_obj_set_style_pad_all(settings_panel, 10, 0);
  lv_obj_remove_flag(settings_panel, LV_OBJ_FLAG_SCROLLABLE);

  brightness_label = makeLabel(settings_panel, "Brightness 100%", 4, 22);
  lv_obj_t *bs = makeSlider(settings_panel, 100, 22);
  lv_obj_add_event_cb(bs, on_brightness, LV_EVENT_VALUE_CHANGED, NULL);

  volume_label = makeLabel(settings_panel, "Volume 80%", 4, 80);
  lv_obj_t *vs = makeSlider(settings_panel, volumeLevel, 80);
  lv_obj_add_event_cb(vs, on_volume, LV_EVENT_VALUE_CHANGED, NULL);

  lv_obj_t *test = makeButton(settings_panel, "Test sound", 0x3A5A8C, 180, 44);
  lv_obj_set_pos(test, 4, 132);
  lv_obj_add_event_cb(test, on_test_sound, LV_EVENT_CLICKED, NULL);

  lv_obj_t *close = makeButton(settings_panel, "Close " LV_SYMBOL_UP, 0x555F75, 160, 44);
  lv_obj_set_pos(close, 280, 132);
  lv_obj_add_event_cb(close, on_close_panel, LV_EVENT_CLICKED, NULL);

  // --- The ringing screen: on top of everything, hidden until a reminder rings ---
  ring_screen = lv_obj_create(lv_layer_top());
  lv_obj_set_size(ring_screen, LAND_W, LAND_H);
  lv_obj_set_pos(ring_screen, 0, 0);
  // With no picture: a dark blue-to-purple gradient
  lv_obj_set_style_bg_color(ring_screen, lv_color_hex(0x14213D), 0);
  lv_obj_set_style_bg_grad_color(ring_screen, lv_color_hex(0x3B1F5C), 0);
  lv_obj_set_style_bg_grad_dir(ring_screen, LV_GRAD_DIR_VER, 0);
  lv_obj_set_style_bg_opa(ring_screen, LV_OPA_COVER, 0);
  lv_obj_set_style_border_width(ring_screen, 0, 0);
  lv_obj_set_style_radius(ring_screen, 0, 0);
  lv_obj_set_style_pad_all(ring_screen, 0, 0);
  lv_obj_remove_flag(ring_screen, LV_OBJ_FLAG_SCROLLABLE);

  // The current screen's picture (set in startRing), then a dark layer over it to dim it
  ring_bg_image = lv_image_create(ring_screen);
  lv_obj_set_pos(ring_bg_image, 0, 0);
  lv_obj_add_flag(ring_bg_image, LV_OBJ_FLAG_HIDDEN);
  lv_obj_t *dim = lv_obj_create(ring_screen);
  lv_obj_remove_style_all(dim);
  lv_obj_set_size(dim, LAND_W, LAND_H);
  lv_obj_set_pos(dim, 0, 0);
  lv_obj_set_style_bg_color(dim, lv_color_hex(0x000000), 0);
  lv_obj_set_style_bg_opa(dim, LV_OPA_50, 0);
  lv_obj_remove_flag(dim, LV_OBJ_FLAG_CLICKABLE);

  ring_time_label = lv_label_create(ring_screen);
  lv_obj_set_style_text_font(ring_time_label, &lv_font_montserrat_48, 0);
  lv_obj_set_style_text_color(ring_time_label, lv_color_white(), 0);
  lv_obj_align(ring_time_label, LV_ALIGN_TOP_MID, 0, 4);

  ring_text_label = lv_label_create(ring_screen);
  lv_obj_set_width(ring_text_label, 440);
  lv_label_set_long_mode(ring_text_label, LV_LABEL_LONG_WRAP);
  lv_obj_set_style_text_align(ring_text_label, LV_TEXT_ALIGN_CENTER, 0);
  lv_obj_set_style_text_font(ring_text_label, &lv_font_montserrat_48, 0);
  lv_obj_set_style_text_color(ring_text_label, lv_color_white(), 0);
  lv_obj_align(ring_text_label, LV_ALIGN_TOP_MID, 0, 66);

  ring_info_label = lv_label_create(ring_screen);
  lv_obj_set_style_text_color(ring_info_label, lv_color_hex(0xE0C0C0), 0);
  lv_obj_align(ring_info_label, LV_ALIGN_TOP_MID, 0, 180);

  lv_obj_t *done = makeButton(ring_screen, "Done", 0x2E7D32, 200, 72);
  lv_obj_set_style_radius(done, LV_RADIUS_CIRCLE, 0);           // a rounded "pill"
  lv_obj_align(done, LV_ALIGN_BOTTOM_LEFT, 20, -14);
  done_button = done;
  lv_obj_add_event_cb(done, on_done, LV_EVENT_CLICKED, NULL);

  snooze_button = makeButton(ring_screen, "Snooze", 0xC77700, 200, 72);
  lv_obj_set_style_radius(snooze_button, LV_RADIUS_CIRCLE, 0);  // a rounded "pill"
  lv_obj_align(snooze_button, LV_ALIGN_BOTTOM_RIGHT, -20, -14);
  lv_obj_add_event_cb(snooze_button, on_snooze, LV_EVENT_CLICKED, NULL);

  lv_obj_add_flag(ring_screen, LV_OBJ_FLAG_HIDDEN);

  lv_timer_create(on_second, 200, NULL);
}

// ---------- The reminders (section 5.2) ----------
void fetchReminders() {
  String answer;
  if (askServer("GET", "api/device/reminders", "", answer) != 200) return;   // keep the old list
  JsonDocument doc;
  if (deserializeJson(doc, answer)) { Serial.println("The reminders are not JSON"); return; }

  remindersDoc = doc;                                        // 1. replace the whole list
  File file = FFat.open("/reminders.json", FILE_WRITE);      // 2. keep it for after a restart
  if (file) { file.print(answer); file.close(); }
  else Serial.println("Problem: could not save /reminders.json");
  remindersUpTo = doc["complete_up_to"] | "";                // 3.
  haveReminders = true;
  Serial.printf("New list of reminders saved. complete_up_to = \"%s\"\n", remindersUpTo.c_str());
  computeToday(true);                                        // 4. section 8
  drawList();
}

// On start: the list saved by the last fetchReminders, if there is one.
void loadSavedReminders() {
  File file = FFat.open("/reminders.json", FILE_READ);
  if (!file) { Serial.println("No saved reminders yet"); return; }
  String text = file.readString();
  file.close();
  JsonDocument doc;
  if (deserializeJson(doc, text)) { Serial.println("The saved reminders are not JSON; ignoring them"); return; }
  remindersDoc = doc;
  remindersUpTo = doc["complete_up_to"] | "";
  haveReminders = true;
  Serial.printf("Saved reminders loaded: %d reminders, complete_up_to = \"%s\"\n",
                (int)remindersDoc["reminders"].size(), remindersUpTo.c_str());
}

// ---------- The heartbeat (section 5.1) ----------
// VOICE: it was one function that waited for the answer, and the screen stood still meanwhile. Now
// startHeartbeat() hands it to the background (voice_net.cpp), and finishHeartbeat() takes the answer.
bool heartbeatIsOut = false;         // one is on its way
bool heartbeatAgain = false;         // asked for while one was on its way: that one may miss the news

void startHeartbeat() {
  JsonDocument request;
  JsonObject has = request["has"].to<JsonObject>();
  if (haveLayout) has["layout_revision"] = layoutRevision;
  if (haveReminders) has["reminders_up_to"] = remindersUpTo;
  // WIDGETS: which version of the weather and the rates the device has, or null for none. The
  // answer then names the newest version, and carries no values (widget_values.h).
  if (widgetValuesVersion()[0]) has["widget_values_version"] = widgetValuesVersion();
  else has["widget_values_version"] = nullptr;
  // PICTURES: which list of pictures the storage holds completely, or null for none. The answer
  // then names the newest list's version (picture_list.h). Not said when the storage does not work.
  if (picturesAreKept) {
    if (picturesFollowing.versionKept.empty()) has["backgrounds_version"] = nullptr;
    else has["backgrounds_version"] = picturesFollowing.versionKept.c_str();
  }
  std::string body;
  serializeJson(request, body);
  if (!heartbeatStart(body)) { heartbeatAgain = true; return; }
  heartbeatIsOut = true;
  heartbeatAgain = false;
  lastHeartbeatAt = millis();
  heartbeatCount++;
  Serial.printf("\n[%lu] Sending: %s\n", heartbeatCount, body.c_str());
}

void finishHeartbeat() {
  int status;
  std::string answer;
  unsigned long took;
  if (!heartbeatAnswer(status, answer, took)) return;      // none, or still on its way
  heartbeatIsOut = false;
  if (status != 200) {                                     // keep everything; try again later
    heartbeatFailsInARow++;
    if (heartbeatFailsInARow == 2) {                       // 2 in a row: show "No connection"
      lv_obj_remove_flag(offline_badge, LV_OBJ_FLAG_HIDDEN);
      Serial.println("  -> No connection: badge shown");
    }
    Serial.printf("  took %lu ms, failed (%d); next try in %.1f s\n", took, status, waitSeconds);
    if (busyMessageIsShown()) {                            // PICTURES: nothing can be fetched now
      Serial.println("Pictures: the message is taken away: there is no connection");
      busyMessageHide();
    }
    if (status > 0) Serial.println(answer.c_str());        // the server says what is wrong, in a sentence
    return;
  }

  JsonDocument doc;
  if (deserializeJson(doc, answer)) { Serial.println("The heartbeat's answer is not JSON"); return; }

  waitSeconds = doc["ask_again_in_seconds"] | 2.0f;
  const char *date = doc["now"]["device_date"] | "";
  const char *timeOfDay = doc["now"]["device_time"] | "";
  setClock(date, timeOfDay);
  timeSource = "server";
  if (heartbeatFailsInARow >= 2) Serial.println("  -> Connection is back: badge hidden");
  heartbeatFailsInARow = 0;
  lv_obj_add_flag(offline_badge, LV_OBJ_FLAG_HIDDEN);

  int newestLayout = doc["layout"]["revision"] | -1;
  Serial.printf("  took %lu ms, clock set to %s %s, layout revision %d (have %d), next in %.1f s\n",
                took, date, timeOfDay, newestLayout, haveLayout ? layoutRevision : -1, waitSeconds);

  multi_heap_info_t inside;                       // the chip's inner memory, which a secure connection needs
  heap_caps_get_info(&inside, MALLOC_CAP_INTERNAL);
  WIDGETS_SAY("  widgets: the answer is %u bytes long; inside the chip %u bytes free in %u pieces, the largest piece %u\n",
              (unsigned)answer.size(), (unsigned)inside.total_free_bytes, (unsigned)inside.free_blocks,
              (unsigned)inside.largest_free_block);
  // How the graphics library's own pool stands (lv_conf.h gives it one, outside the chip). With
  // a pool it is nearly whole after every screen; all zeros mean that this build's lv_conf.h
  // gives it none, and it takes its memory from the chip's common memory.
  lv_mem_monitor_t graphics;
  lv_mem_monitor(&graphics);
  WIDGETS_SAY("  graphics memory: %u of %u bytes in use, the largest free piece %u, %u%% of the free memory in pieces\n",
              (unsigned)(graphics.total_size - graphics.free_size), (unsigned)graphics.total_size,
              (unsigned)graphics.free_biggest_size, (unsigned)graphics.frag_pct);

  String newestReminders = doc["reminders"]["complete_up_to"] | "";
  if (!haveLayout || newestLayout != layoutRevision) fetchLayout();                 // 5.3
  if (!haveReminders || newestReminders != remindersUpTo) fetchReminders();         // 5.2
  sendReportsThatAreWaiting();                                                      // 5.5
  // WIDGETS: the weather and the rates are fetched when the server names another version than
  // the device has, and at no other time (widget_values.h)
  const char *newestValues = doc["widget_values"]["version"] | "";
  if (widgetValuesAreWanted(newestValues)) fetchWidgetValues(newestValues);
  else if (newestValues[0]) theValuesAreInStep(false);     // the server names the version the device has
  getPicturesAfterAHeartbeat(doc["backgrounds"]["version"] | "");                   // 5.4, PICTURES:
}

// ---------- VOICE: what the Voice page needs from this program ----------
// After "Added": the first screen that has the reminders widget
void showTheReminders() {
  JsonArray screens = layoutDoc["screens"];
  for (int i = 0; haveLayout && i < (int)screens.size(); i++) {
    for (JsonObject w : screens[i]["widgets"].as<JsonArray>()) {
      if (strcmp(w["type"] | "", "reminders") != 0) continue;
      voiceClose();
      currentScreen = i;
      drawLayout();
      return;
    }
  }
  voiceStay();                        // no screen has it
}

// ---------- Setup and loop ----------
void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("\n===== Smart Screen: POC version =====");
  printWhyTheBoardStarted();

  Serial.printf("Ringing rules: rings %lu s, snooze %lu s, at most %d snoozes, then missed%s\n",
                RING_SECONDS, SNOOZE_SECONDS, MOST_SNOOZES, POC_DEMO ? "   (POC DEMO TIMES)" : "");
  Serial.printf("Back to screen 1 after %lu s with no touch\n", HOME_AFTER_SECONDS);

  runThirteenCases();

  // Screen and touch (from lvgl_test.ino, turned as tested in landscape_test)
  if (!gfx->begin(40000000)) Serial.println("Problem: display init failed");
  gfx->setRotation(SCREEN_ROTATION);
  pinMode(GFX_BL, OUTPUT);
  digitalWrite(GFX_BL, HIGH);
  Wire.begin(TOUCH_SDA, TOUCH_SCL);
  Wire.setClock(400000);

  lv_init();
  lv_tick_set_cb([]() -> uint32_t { return millis(); });

  lv_display_t *disp = lv_display_create(LAND_W, LAND_H);
  const size_t buf_bytes = LAND_W * 40 * sizeof(uint16_t);  // 40-line buffer
  void *buf = heap_caps_malloc(buf_bytes, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
  lv_display_set_buffers(disp, buf, NULL, buf_bytes, LV_DISPLAY_RENDER_MODE_PARTIAL);
  lv_display_set_flush_cb(disp, flush_cb);

  lv_indev_t *indev = lv_indev_create();
  lv_indev_set_type(indev, LV_INDEV_TYPE_POINTER);
  lv_indev_set_read_cb(indev, touch_cb);

  build_ui();
  voiceMicBegin();                                                  // VOICE: before the page, which shows its button
  voiceBuild(lv_screen_active(), voiceNetStart, voiceNetAnswer,     // VOICE:
             {voiceMicState, voiceMicStart, voiceMicFinish, voiceMicCancel, voiceMicMaySend, voiceMicProblem});
  voiceNetBegin();                                                  // VOICE:

  // Speaker (from speaker_test.ino)
  i2s.setPins(I2S_BCLK, I2S_LRC, I2S_DOUT);
  soundOK = i2s.begin(I2S_MODE_STD, SAMPLE_RATE, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_MONO);
  if (!soundOK) Serial.println("Problem: I2S init failed (no sound)");

  // The room sensor (DHT11 on GPIO44)
  dht.begin();
  Serial.printf("Room sensor: DHT11 on GPIO%d, read every %d s\n", DHT_PIN, ROOM_READ_MS / 1000);

  // The saved list and layout, before Wi-Fi
  if (!FFat.begin(true)) {
    Serial.println("Problem: FFat.begin failed (check the Partition Scheme)");
  } else {
    lookAtTheKeptPictures();            // PICTURES:
    loadSavedReminders();
    loadSavedLayout();
    loadKeptPicturesOfTheLayout();      // PICTURES: before the first screen is drawn, and before Wi-Fi
  }

  // The clock unit, before Wi-Fi
  readClockUnit();
  if (haveTime) computeToday(true);
  loadTheKeptValues();                // WIDGETS: after the clock, by which their age is told; before the first screen
  drawLayout();

  // Wi-Fi (the screen keeps running while it connects)
  wifiStart(WIFI_NAME, WIFI_PASSWORD);   // no power saving, and it goes on trying (wifi_on_the_board.cpp)
  unsigned long startedAt = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - startedAt < 15000) {
    lv_timer_handler();
    delay(5);
  }
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("Problem: no Wi-Fi after 15 seconds. The device goes on with what it has, and goes on trying");
  } else {
    Serial.printf("Wi-Fi connected in %lu ms, IP %s\n",
                  millis() - startedAt, WiFi.localIP().toString().c_str());
    // Always print where the network says the server is (step 1 of the instructions)
    IPAddress whereTheServerIs;
    String host = hostOfServer();
    if (WiFi.hostByName(host.c_str(), whereTheServerIs)) {
      Serial.printf("The server's name leads to %s\n", whereTheServerIs.toString().c_str());
    } else {
      Serial.println("Problem: the network does not know the server's name");
    }
  }
}

void loop() {
  lv_timer_handler();                 // LVGL: draws and reads the touch. Call it very often

  // A touch on the ringing screen
  if (touchAction != 0) {
    int action = touchAction;
    touchAction = 0;
    int r = (ringingId != "") ? findItem(ringingId) : -1;
    if (r >= 0) {
      if (action == 1) { Serial.println("Done touched"); finishDone(r); }
      else { Serial.println("Snooze touched"); snoozeOrMiss(r); }
    }
  }

  // A swipe: change the screen (7.5)
  if (swipeRequest != 0) {
    int step = swipeRequest;
    swipeRequest = 0;
    changeScreen(step);
  }
  backToHome();                       // story 6

  // "After adding a report, send the list"
  if (reportsToSend) {
    reportsToSend = false;
    sendReportsThatAreWaiting();
  }

  finishHeartbeat();                                    // VOICE: if its answer is here
  if (!heartbeatIsOut && (heartbeatAgain || millis() - lastHeartbeatAt >= (unsigned long)(waitSeconds * 1000))) {
    startHeartbeat();
  }

  switch (voiceLoop(ringingId != "")) {                 // VOICE:
    case VOICE_FETCH_THE_LIST:  startHeartbeat(); break;
    case VOICE_SHOW_THE_LIST:   showTheReminders(); break;
    case VOICE_REDRAW_THE_LIST: drawList(); break;
    case VOICE_NOTHING:         break;
  }

  std::string news = voiceNews();                       // VOICE: for the log
  if (!news.empty()) Serial.printf("[voice] %s\n", news.c_str());

  readRoom();                         // the DHT11, every 5 s
  updateFlash();                      // story 9: flash the screen while a reminder rings
  wifiLookAfter();                    // no Wi-Fi for half a minute: its connection is started again

  // WIDGETS: has the age of the weather or of the rates passed one of its lengths?
  static unsigned long lastLookAtTheAge = 0;
  if (millis() - lastLookAtTheAge >= 5000) {
    lastLookAtTheAge = millis();
    showTheValuesByTheirAge();
  }

  feedSound();                        // 16 ms of sound, when something rings
  delay(5);
}