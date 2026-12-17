// reminders.ino
// Step 4: the reminders.
// - fetchReminders (5.2): when the heartbeat says the list changed, GET the whole list, replace,
//   save it in /reminders.json, keep complete_up_to, and show today's reminders.
// - On start: load /reminders.json, so the list is there with no internet.
// - Section 8: which reminders are due today (isDueOn, copied exactly) + cleared_today.
// - The 13 cases of section 8 are run once on start and printed.
// Everything from Step 3 is kept: landscape screen, touch, DS3231, setClock, heartbeat.
// Not yet: ringing and reports (Step 5), layout (Step 6).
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
#include <time.h>
#include <sys/time.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "secrets.h"

// ---------- DS3231 clock unit: on P3, its own I2C bus (Wire1) ----------
#define CLOCK_SDA_PIN 17
#define CLOCK_SCL_PIN 18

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

#define MAX_TODAY 30       // most reminders shown for one day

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

unsigned long lastHeartbeatAt = 0;
float waitSeconds = 2;
unsigned long heartbeatCount = 0;

// The clock
RTC_DS3231 clockUnit;
bool haveClockUnit = false;
bool haveTime = false;                 // false until the clock unit or the server gave the time
const char *timeSource = "nowhere";    // shown on the screen: "clock unit" or "server"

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
struct DueCase {
  const char *timeOfDay; const char *kind; const char *onceDate;
  const char *days[4]; int dayCount;
  const char *setAt; const char *day; bool due;
};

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
    bool ok = (got == c.due);
    if (ok) correct++;
    Serial.printf("  %2d. %s %-6s on %s: got %-5s expected %-5s %s\n", i + 1, c.timeOfDay, c.kind, c.day,
                  got ? "true" : "false", c.due ? "true" : "false", ok ? "OK" : "WRONG");
  }
  Serial.printf("  %d of 13 correct\n\n", correct);
}

// ---------- The screen ----------
static lv_obj_t *time_label;
static lv_obj_t *info_label;
static lv_obj_t *list_box;

static void addRow(const char *text, bool passed) {
  lv_obj_t *row = lv_label_create(list_box);
  lv_obj_set_width(row, 440);
  lv_label_set_long_mode(row, LV_LABEL_LONG_DOT);              // too long: cut with "..."
  lv_obj_set_style_text_font(row, &lv_font_montserrat_24, 0);
  lv_obj_set_style_text_color(row, passed ? lv_color_hex(0x7A8494) : lv_color_white(), 0);
  lv_label_set_text(row, text);
}

struct TodayItem { String timeOfDay; String text; };

// Works out today's reminders (section 8) from remindersDoc, and draws them.
// printIt: also print each reminder's result to the Serial Monitor.
void showTodaysReminders(bool printIt) {
  if (!list_box) return;
  lv_obj_clean(list_box);

  if (!haveTime) { addRow("Waiting for the time...", true); return; }
  if (!haveReminders) { addRow("No list of reminders yet", true); return; }

  time_t nowSec = time(nullptr);
  struct tm t;
  localtime_r(&nowSec, &t);
  char today[11], nowHM[6];
  strftime(today, sizeof(today), "%Y-%m-%d", &t);
  strftime(nowHM, sizeof(nowHM), "%H:%M", &t);

  const char *clearedDate = remindersDoc["cleared_today"]["date"] | "";
  JsonArray clearedIds = remindersDoc["cleared_today"]["reminder_ids"];
  JsonArray all = remindersDoc["reminders"];

  if (printIt) Serial.printf("Today is %s (%s). The list has %d reminders:\n", today, weekdayOf(today), (int)all.size());

  static TodayItem items[MAX_TODAY];
  int n = 0;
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
      for (JsonVariant c : clearedIds) {
        if (strcmp(c | "", id) == 0) cleared = true;
      }
    }
    if (printIt) Serial.printf("  %s %-25s (%s): %s\n", timeOfDay, text, kind,
                               cleared ? "cleared today" : (due ? "DUE TODAY" : "not today"));
    if (due && !cleared && n < MAX_TODAY) {
      items[n].timeOfDay = timeOfDay;
      items[n].text = text;
      n++;
    }
  }

  // Sort by time ("HH:MM" sorts as text)
  for (int i = 1; i < n; i++) {
    TodayItem key = items[i];
    int j = i - 1;
    while (j >= 0 && items[j].timeOfDay > key.timeOfDay) { items[j + 1] = items[j]; j--; }
    items[j + 1] = key;
  }

  if (n == 0) { addRow("Nothing for today", true); return; }
  for (int i = 0; i < n; i++) {
    // Passed from the minute after its time (section 8, "More rules")
    bool passed = strcmp(items[i].timeOfDay.c_str(), nowHM) < 0;
    String line = items[i].timeOfDay + "   " + items[i].text;
    addRow(line.c_str(), passed);
  }
}

static void on_second(lv_timer_t *) {
  static char shownMinute[17] = "";     // "YYYY-MM-DD HH:MM" the list was drawn for
  if (!haveTime) {
    lv_label_set_text(time_label, "--:--:--");
    lv_label_set_text(info_label, "Time not known yet");
    return;
  }
  time_t now = time(nullptr);
  struct tm t;
  localtime_r(&now, &t);
  char text[9];
  strftime(text, sizeof(text), "%H:%M:%S", &t);
  char date[11];
  strftime(date, sizeof(date), "%Y-%m-%d", &t);
  lv_label_set_text(time_label, text);
  lv_label_set_text_fmt(info_label, "%s  -  time from the %s", date, timeSource);

  // A new minute: redraw the list (a reminder may have passed). A new day: work it out again.
  char minuteNow[17];
  strftime(minuteNow, sizeof(minuteNow), "%Y-%m-%d %H:%M", &t);
  if (strcmp(minuteNow, shownMinute) != 0) {
    bool newDay = strncmp(minuteNow, shownMinute, 10) != 0;
    strcpy(shownMinute, minuteNow);
    showTodaysReminders(newDay);
  }
}

static void build_ui() {
  lv_obj_t *scr = lv_screen_active();
  lv_obj_set_style_bg_color(scr, lv_color_hex(0x101820), 0);
  lv_obj_remove_flag(scr, LV_OBJ_FLAG_SCROLLABLE);
  lv_obj_set_flex_flow(scr, LV_FLEX_FLOW_COLUMN);
  lv_obj_set_flex_align(scr, LV_FLEX_ALIGN_START, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER);
  lv_obj_set_style_pad_top(scr, 6, 0);
  lv_obj_set_style_pad_row(scr, 4, 0);

  time_label = lv_label_create(scr);
  lv_obj_set_style_text_font(time_label, &lv_font_montserrat_48, 0);
  lv_obj_set_style_text_color(time_label, lv_color_white(), 0);
  lv_label_set_text(time_label, "--:--:--");

  info_label = lv_label_create(scr);
  lv_obj_set_style_text_color(info_label, lv_color_hex(0xB0B8C8), 0);
  lv_label_set_text(info_label, "Time not known yet");

  // Today's reminders: a box that scrolls if the list is long
  list_box = lv_obj_create(scr);
  lv_obj_set_size(list_box, 464, 210);
  lv_obj_set_style_bg_color(list_box, lv_color_hex(0x141C30), 0);
  lv_obj_set_style_bg_opa(list_box, LV_OPA_COVER, 0);
  lv_obj_set_style_border_color(list_box, lv_color_white(), 0);
  lv_obj_set_style_border_opa(list_box, LV_OPA_20, 0);
  lv_obj_set_style_radius(list_box, 14, 0);
  lv_obj_set_style_pad_all(list_box, 8, 0);
  lv_obj_set_style_pad_row(list_box, 6, 0);
  lv_obj_set_flex_flow(list_box, LV_FLEX_FLOW_COLUMN);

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
  showTodaysReminders(true);                                 // 4. section 8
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

// ---------- Empty for now ----------
void fetchLayout() {}                  // Step 6
void sendReportsThatAreWaiting() {}    // Step 5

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

  Serial.printf("  took %lu ms, clock set to %s %s%s, next in %.1f s\n",
                took, date, timeOfDay, haveClockUnit ? " (also written to the clock unit)" : "", waitSeconds);

  int newestLayout = doc["layout"]["revision"] | -1;
  String newestReminders = doc["reminders"]["complete_up_to"] | "";
  if (!haveLayout || newestLayout != layoutRevision) fetchLayout();                 // 5.3
  if (!haveReminders || newestReminders != remindersUpTo) fetchReminders();         // 5.2
  sendReportsThatAreWaiting();                                                      // 5.5
}

// ---------- Setup and loop ----------
void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("\n===== Step 4: the reminders =====");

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

  // The saved list, before Wi-Fi
  if (!FFat.begin(true)) Serial.println("Problem: FFat.begin failed (check the Partition Scheme)");
  else loadSavedReminders();

  // The clock unit, before Wi-Fi
  readClockUnit();
  on_second(NULL);              // show the time and today's reminders at once, if the time is known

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
  if (millis() - lastHeartbeatAt >= (unsigned long)(waitSeconds * 1000)) {
    lastHeartbeatAt = millis();
    doOneHeartbeat();
  }
  delay(5);
}