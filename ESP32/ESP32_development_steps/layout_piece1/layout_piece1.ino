// layout_piece1.ino
// Step 6, piece 1: fetchLayout (5.3), save/load /layout.json, and draw each widget of the
// first screen as an empty card in its place (7.2), with its type and size written in it.
// Not yet: widget contents (piece 2), background picture (piece 3), swiping screens (piece 4).
// Everything from Step 5 is kept: ringing, Done/Snooze, reports, settings panel, reminders,
// DS3231, heartbeat. The big clock and the list are not drawn in this piece.
//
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
#include <time.h>
#include <sys/time.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "secrets.h"

// ---------- The ringing rules (step 5). Make them small for a demonstration ----------
const unsigned long RING_SECONDS   = 60;       // how long a reminder rings
const unsigned long SNOOZE_SECONDS = 5 * 60;   // how long a snooze is
const int           MOST_SNOOZES   = 3;        // after this many, there is no Snooze button

// ---------- DS3231 clock unit: on P3, its own I2C bus (Wire1) ----------
#define CLOCK_SDA_PIN 17
#define CLOCK_SCL_PIN 18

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

#define MAX_TODAY   30     // most reminders on one day
#define MAX_REPORTS 50     // most reports waiting for the server
#define PANEL_H     200    // height of the panel that slides down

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

// The touch reports upright positions (x 0..319, y 0..479).
// For rotation 1 (tested): screen x = raw y, screen y = 319 - raw x.
static void touch_cb(lv_indev_t *, lv_indev_data_t *data) {
  int rawX, rawY;
  if (readTouch(rawX, rawY)) {
    data->point.x = constrain(rawY, 0, LAND_W - 1);
    data->point.y = constrain((SCR_W - 1) - rawX, 0, LAND_H - 1);
    data->state = LV_INDEV_STATE_PRESSED;
  } else {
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
uint32_t soundSample = 0;
int volumeLevel = 80;                  // 0..100

// ---------- One function for every request (section 4) ----------
int askServer(const char *method, const String &path, const String &body, String &answer) {
  HTTPClient http;
  String url = String(SERVER_ADDRESS) + path;   // SERVER_ADDRESS ends with "/", path has no "/" at its start
  http.setConnectTimeout(5000);
  http.setTimeout(5000);
  if (!http.begin(url)) {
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
  answer = (status > 0) ? http.getString() : "";
  http.end();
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
  bool playing = soundOn || millis() < testSoundUntil;
  if (!playing) {
    if (soundWasPlaying) { writeSilence(100); soundWasPlaying = false; }
    return;
  }
  soundWasPlaying = true;
  static int16_t buf[256];
  float vol = volumeLevel / 100.0f;
  for (int i = 0; i < 256; i++) {
    uint32_t pos = soundSample % CHIME_LENGTH;
    int freq = (pos < CHIME_A_END) ? 880 : (pos < CHIME_B_END ? 1320 : 0);
    uint32_t n = soundSample % SAMPLE_RATE;    // whole-number frequencies repeat every second
    buf[i] = freq ? (int16_t)(vol * 12000 * sinf(2 * PI * freq * n / SAMPLE_RATE)) : 0;
    soundSample++;
  }
  i2s.write((uint8_t *)buf, sizeof(buf));
}

void startSound() { soundSample = 0; soundOn = true; }
void stopSound()  { soundOn = false; }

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

// ---------- The screen ----------
static lv_obj_t *layout_root;          // the 480 x 320 area the layout is drawn in
static lv_obj_t *settings_panel;
static lv_obj_t *ring_screen;
static lv_obj_t *ring_time_label;
static lv_obj_t *ring_text_label;
static lv_obj_t *ring_info_label;
static lv_obj_t *snooze_button;
static lv_obj_t *brightness_label;
static lv_obj_t *volume_label;

// In this piece the list of today's reminders is not drawn (it comes back in piece 2).
// The ringing still uses items[]; drawList() only prints the list to the Serial Monitor.
void drawList() {}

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
  lv_label_set_text(ring_time_label, it.timeOfDay.c_str());
  lv_label_set_text(ring_text_label, it.text.c_str());
  lv_label_set_text_fmt(ring_info_label, "Ring %d of %d", it.rings, MOST_SNOOZES + 1);
  if (it.snoozes < MOST_SNOOZES) lv_obj_remove_flag(snooze_button, LV_OBJ_FLAG_HIDDEN);
  else lv_obj_add_flag(snooze_button, LV_OBJ_FLAG_HIDDEN);   // 4th ring: no Snooze
  lv_obj_remove_flag(ring_screen, LV_OBJ_FLAG_HIDDEN);
  startSound();
  Serial.printf("RINGING: %s %s (ring %d)\n", it.timeOfDay.c_str(), it.text.c_str(), it.rings);
  addReport(it, "rang", "");
  drawList();
}

void finishDone(int i) {
  hideRingScreen();
  items[i].state = RS_DONE;                      // does not ring again today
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
  analogWrite(GFX_BL, map(value, 0, 100, 10, 255));  // never fully dark (as in lvgl_test.ino)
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

// ---------- The layout (section 5.3 and 7.2) ----------

// A card: rounded box (radius 14), 0x141C30 at about 30%, thin white border at 20% (7.3)
static lv_obj_t *makeCard(lv_obj_t *parent, int x, int y, int w, int h) {
  lv_obj_t *c = lv_obj_create(parent);
  lv_obj_remove_style_all(c);
  lv_obj_set_pos(c, x, y);
  lv_obj_set_size(c, w, h);
  lv_obj_set_style_radius(c, 14, 0);
  lv_obj_set_style_bg_color(c, lv_color_hex(0x141C30), 0);
  lv_obj_set_style_bg_opa(c, LV_OPA_30, 0);
  lv_obj_set_style_border_color(c, lv_color_white(), 0);
  lv_obj_set_style_border_opa(c, LV_OPA_20, 0);
  lv_obj_set_style_border_width(c, 1, 0);
  lv_obj_remove_flag(c, LV_OBJ_FLAG_SCROLLABLE);
  return c;
}

static void showMessage(const char *text) {
  lv_obj_t *l = lv_label_create(layout_root);
  lv_obj_set_style_text_font(l, &lv_font_montserrat_24, 0);
  lv_obj_set_style_text_color(l, lv_color_white(), 0);
  lv_label_set_text(l, text);
  lv_obj_center(l);
}

// Piece 1: every widget of the first screen as an empty card, with its type and size in it
void drawLayout() {
  if (!layout_root) return;
  lv_obj_clean(layout_root);
  lv_obj_set_style_bg_color(layout_root, lv_color_hex(0x26324A), 0);   // no picture yet (7.2)

  if (!haveLayout) { showMessage("Waiting for the layout..."); return; }

  int cell = layoutDoc["grid"]["cell_pixels"] | 80;
  JsonArray screens = layoutDoc["screens"];
  if (screens.size() == 0) { showMessage("The layout has no screens"); return; }

  JsonObject screen = screens[0];
  const char *picture = screen["background"]["address"] | "(none)";
  JsonArray widgets = screen["widgets"];
  Serial.printf("Drawing screen 1 of %d: background %s, %d widgets\n",
                (int)screens.size(), picture, (int)widgets.size());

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

    lv_obj_t *card = makeCard(layout_root, x + 5, y + 5, width - 10, height - 10);   // 5 px inside
    lv_obj_t *label = lv_label_create(card);
    lv_obj_set_style_text_color(label, lv_color_white(), 0);    // own colour (known problem)
    lv_obj_set_style_text_align(label, LV_TEXT_ALIGN_CENTER, 0);
    lv_label_set_text_fmt(label, "%s\n%s  (%d,%d)", type, size, col, row);
    lv_obj_center(label);
  }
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
  Serial.printf("New layout saved. revision = %d\n", layoutRevision);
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

// Once a second: the reminders' times (the clock is not drawn in this piece)
static void on_second(lv_timer_t *) {
  static char shownDay[11] = "";
  if (!haveTime) return;
  char today[11];
  clockText("%Y-%m-%d", today, sizeof(today));
  if (strcmp(today, shownDay) != 0) {           // at midnight: work out the new day, fetch nothing
    strcpy(shownDay, today);
    computeToday(true);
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
  lv_obj_set_style_bg_color(ring_screen, lv_color_hex(0x5A1A1A), 0);
  lv_obj_set_style_bg_opa(ring_screen, LV_OPA_COVER, 0);
  lv_obj_set_style_border_width(ring_screen, 0, 0);
  lv_obj_set_style_radius(ring_screen, 0, 0);
  lv_obj_remove_flag(ring_screen, LV_OBJ_FLAG_SCROLLABLE);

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

  lv_obj_t *done = makeButton(ring_screen, "Done", 0x2E7D32, 200, 80);
  lv_obj_align(done, LV_ALIGN_BOTTOM_LEFT, 10, -4);
  lv_obj_add_event_cb(done, on_done, LV_EVENT_CLICKED, NULL);

  snooze_button = makeButton(ring_screen, "Snooze", 0xC77700, 200, 80);
  lv_obj_align(snooze_button, LV_ALIGN_BOTTOM_RIGHT, -10, -4);
  lv_obj_add_event_cb(snooze_button, on_snooze, LV_EVENT_CLICKED, NULL);

  lv_obj_add_flag(ring_screen, LV_OBJ_FLAG_HIDDEN);

  lv_timer_create(on_second, 1000, NULL);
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
void doOneHeartbeat() {
  JsonDocument request;
  JsonObject has = request["has"].to<JsonObject>();
  if (haveLayout) has["layout_revision"] = layoutRevision;
  if (haveReminders) has["reminders_up_to"] = remindersUpTo;
  String body;
  serializeJson(request, body);

  heartbeatCount++;
  Serial.printf("\n[%lu] Sending: %s\n", heartbeatCount, body.c_str());

  String answer;
  unsigned long sentAt = millis();
  int status = askServer("POST", "api/device/heartbeat", body, answer);
  unsigned long took = millis() - sentAt;
  if (status != 200) {                                     // keep everything; try again later
    Serial.printf("  took %lu ms, failed; next try in %.1f s\n", took, waitSeconds);
    return;
  }

  JsonDocument doc;
  if (deserializeJson(doc, answer)) { Serial.println("The heartbeat's answer is not JSON"); return; }

  waitSeconds = doc["ask_again_in_seconds"] | 2.0f;
  const char *date = doc["now"]["device_date"] | "";
  const char *timeOfDay = doc["now"]["device_time"] | "";
  setClock(date, timeOfDay);
  timeSource = "server";

  int newestLayout = doc["layout"]["revision"] | -1;
  Serial.printf("  took %lu ms, clock set to %s %s, layout revision %d (have %d), next in %.1f s\n",
                took, date, timeOfDay, newestLayout, haveLayout ? layoutRevision : -1, waitSeconds);

  String newestReminders = doc["reminders"]["complete_up_to"] | "";
  if (!haveLayout || newestLayout != layoutRevision) fetchLayout();                 // 5.3
  if (!haveReminders || newestReminders != remindersUpTo) fetchReminders();         // 5.2
  sendReportsThatAreWaiting();                                                      // 5.5
}

// ---------- Setup and loop ----------
void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("\n===== Step 6, piece 1: the layout's cards =====");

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

  // Speaker (from speaker_test.ino)
  i2s.setPins(I2S_BCLK, I2S_LRC, I2S_DOUT);
  soundOK = i2s.begin(I2S_MODE_STD, SAMPLE_RATE, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_MONO);
  if (!soundOK) Serial.println("Problem: I2S init failed (no sound)");

  // The saved list and layout, before Wi-Fi
  if (!FFat.begin(true)) {
    Serial.println("Problem: FFat.begin failed (check the Partition Scheme)");
  } else {
    loadSavedReminders();
    loadSavedLayout();
  }
  drawLayout();

  // The clock unit, before Wi-Fi
  readClockUnit();
  if (haveTime) computeToday(true);

  // Wi-Fi (the screen keeps running while it connects)
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_NAME, WIFI_PASSWORD);
  unsigned long startedAt = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - startedAt < 15000) {
    lv_timer_handler();
    delay(5);
  }
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("Problem: no Wi-Fi after 15 seconds");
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

  // "After adding a report, send the list"
  if (reportsToSend) {
    reportsToSend = false;
    sendReportsThatAreWaiting();
  }

  if (millis() - lastHeartbeatAt >= (unsigned long)(waitSeconds * 1000)) {
    lastHeartbeatAt = millis();
    doOneHeartbeat();
  }

  feedSound();                        // 16 ms of sound, when something rings
  delay(5);
}