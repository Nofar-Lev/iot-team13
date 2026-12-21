/*
 * ============================================================
 *  Network test - the device talking to our own server (HTTPS)
 *  Board: Guition JC3248W535C (ESP32-S3)
 *  Project: Configurable Ambient Reminder & Info Display - Group 13
 * ============================================================
 *  Environment: esp32 core 3.3.3 or newer, ESP32S3 Dev Module,
 *  USB CDC On Boot: Enabled. Library: ArduinoJson 7.
 *
 *  The five conversations of Documentation/server_api_for_the_device.md,
 *  each asked once and its answer checked. No screen, no sensors:
 *  only the board, a Wi-Fi network and the server.
 *
 *    Test 1  Wi-Fi, and where the network says the server is
 *    Test 2  The heartbeat:  POST api/device/heartbeat
 *    Test 3  The layout:     GET  api/device/layout
 *    Test 4  A picture:      GET  the first background's address
 *    Test 5  The reminders:  GET  api/device/reminders
 *    Test 6  The reports:    POST api/device/reports
 *    Test 7  Ten heartbeats in a row, with the time each one takes
 *
 *  It changes nothing on the server. Its heartbeats say nothing about
 *  what the device has, and its one report is wrong on purpose, so
 *  the server refuses it and stores nothing. While it runs, the web
 *  app says "Device online".
 *
 *  Before running: copy secrets_example.h, name the copy secrets.h,
 *  and fill in the Wi-Fi name, its password and the server's address.
 *
 *  PASS if: the last line says "7 of 7 passed".
 *  Run once on the phone hotspot that will be used at a presentation.
 */

#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include "secrets.h"

int testsPassed = 0;
int testsRun = 0;
String firstPictureAddress = "";   // found by test 3, fetched by test 4

// One line for the result of a test, and the count for the last line.
void result(int number, bool passed, const String &what) {
  testsRun++;
  if (passed) testsPassed++;
  Serial.printf("Test %d: %s%s%s\n", number, passed ? "PASS" : "FAIL",
                what.length() ? " - " : "", what.c_str());
}

// Sends one request. Returns the status: 200 is good, a negative number means that no
// connection could be opened. The answer's text is put in `answer`, and how long the
// request took in `tookMs`. (The same function as in ESP32/smart_screen, with the time added.)
int askServer(const char *method, const String &path, const String &body, String &answer,
              unsigned long &tookMs) {
  HTTPClient http;
  String url = String(SERVER_ADDRESS) + path;   // SERVER_ADDRESS ends with "/", path has no "/" at its start
  http.setConnectTimeout(5000);
  http.setTimeout(5000);
  unsigned long startedAt = millis();
  if (!http.begin(url)) {
    Serial.printf("%s %s: the address could not be opened\n", method, path.c_str());
    tookMs = millis() - startedAt;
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
  tookMs = millis() - startedAt;
  Serial.printf("%s %s -> %d (%lu ms, %u bytes)\n", method, path.c_str(), status, tookMs,
                (unsigned)answer.length());
  if (status != 200) Serial.println(answer);     // the server says what is wrong, in a sentence
  return status;
}

// The server's name alone (no "https://", no port, nothing after it), taken from SERVER_ADDRESS.
String hostOfServer() {
  String address = SERVER_ADDRESS;
  int start = address.indexOf("://");
  start = (start < 0) ? 0 : start + 3;
  int end = address.indexOf('/', start);
  String host = (end < 0) ? address.substring(start) : address.substring(start, end);
  int port = host.indexOf(':');
  return (port < 0) ? host : host.substring(0, port);
}

// ---------- Test 1: Wi-Fi, and where the network says the server is ----------
bool testWifi() {
  Serial.println("\n--- Test 1: Wi-Fi and the server's name ---");
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  unsigned long startedAt = millis();
  WiFi.begin(WIFI_NAME, WIFI_PASSWORD);
  while (WiFi.status() != WL_CONNECTED && millis() - startedAt < 15000) delay(250);
  if (WiFi.status() != WL_CONNECTED) {
    result(1, false, "no Wi-Fi after 15 seconds: the name or the password, or a 5 GHz hotspot");
    return false;
  }
  Serial.printf("Wi-Fi connected in %lu ms, IP %s, signal %d dBm\n", millis() - startedAt,
                WiFi.localIP().toString().c_str(), WiFi.RSSI());

  IPAddress whereTheServerIs;
  String host = hostOfServer();
  if (!WiFi.hostByName(host.c_str(), whereTheServerIs)) {
    result(1, false, "the network does not know the server's name");
    return false;
  }
  Serial.printf("The server's name leads to %s\n", whereTheServerIs.toString().c_str());
  if (whereTheServerIs == IPAddress(0, 0, 0, 0)) {
    result(1, false, "0.0.0.0: this hotspot blocks the server's name. Use another phone's hotspot");
    return false;
  }
  result(1, true, "");
  return true;
}

// ---------- Test 2: the heartbeat ----------
void testHeartbeat() {
  Serial.println("\n--- Test 2: the heartbeat ---");
  String answer;
  unsigned long tookMs;
  int status = askServer("POST", "api/device/heartbeat", "{}", answer, tookMs);
  JsonDocument doc;
  if (status != 200 || deserializeJson(doc, answer)) { result(2, false, "no answer, or not JSON"); return; }

  int version = doc["api_version"] | 0;
  String date = doc["now"]["device_date"] | "";
  String timeOfDay = doc["now"]["device_time"] | "";
  String weekday = doc["now"]["device_weekday"] | "";
  float askAgainIn = doc["ask_again_in_seconds"] | 0.0f;
  bool saysWhatIsNewest = doc["layout"]["revision"].is<int>() && doc["reminders"]["complete_up_to"].is<const char *>();
  Serial.printf("The device's time by the server: %s %s (%s). Compare with a phone.\n",
                date.c_str(), timeOfDay.c_str(), weekday.c_str());
  Serial.printf("Ask again in %.1f s; newest layout: revision %d\n", askAgainIn, (int)(doc["layout"]["revision"] | -1));

  bool good = version == 1 && date.length() == 10 && timeOfDay.length() == 8 && weekday.length() == 3 &&
              askAgainIn > 0 && saysWhatIsNewest;
  result(2, good, good ? "" : "a part of the answer is missing or has the wrong shape");
}

// ---------- Test 3: the layout ----------
void testLayout() {
  Serial.println("\n--- Test 3: the layout ---");
  String answer;
  unsigned long tookMs;
  int status = askServer("GET", "api/device/layout", "", answer, tookMs);
  JsonDocument doc;
  if (status != 200 || deserializeJson(doc, answer)) { result(3, false, "no answer, or not JSON"); return; }

  int columns = doc["grid"]["columns"] | 0, rows = doc["grid"]["rows"] | 0, cell = doc["grid"]["cell_pixels"] | 0;
  JsonArray screens = doc["screens"];
  int widgets = 0;
  for (JsonObject screen : screens) {
    widgets += screen["widgets"].as<JsonArray>().size();
    if (firstPictureAddress == "") firstPictureAddress = screen["background"]["address"] | "";
  }
  Serial.printf("Revision %d: %d screen(s), %d widget(s), a grid of %d x %d cells of %d pixels\n",
                (int)(doc["revision"] | -1), (int)screens.size(), widgets, columns, rows, cell);

  bool good = doc["revision"].is<int>() && screens.size() >= 1 && columns * cell == 480 && rows * cell == 320;
  result(3, good, good ? "" : "no screens, or the grid is not 480 x 320");
}

// ---------- Test 4: a background picture ----------
void testPicture() {
  Serial.println("\n--- Test 4: a background picture ---");
  if (firstPictureAddress == "") {
    Serial.println("No screen of the layout has a background picture, so there is nothing to fetch.");
    result(4, true, "nothing to fetch: give a screen a background in the editor and run again");
    return;
  }
  HTTPClient http;
  http.setConnectTimeout(5000);
  http.setTimeout(10000);
  unsigned long startedAt = millis();
  if (!http.begin(String(SERVER_ADDRESS) + firstPictureAddress)) { result(4, false, "the address could not be opened"); return; }
  int status = http.GET();
  int length = http.getSize();                   // the server always gives the length
  uint8_t firstBytes[2] = {0, 0};
  int got = 0;
  if (status == 200 && length > 0) {
    WiFiClient *stream = http.getStreamPtr();
    uint8_t piece[512];
    while (got < length && millis() - startedAt < 10000) {
      int n = stream->readBytes(piece, min((int)sizeof(piece), length - got));
      if (n <= 0) continue;
      if (got == 0 && n >= 2) { firstBytes[0] = piece[0]; firstBytes[1] = piece[1]; }
      got += n;
    }
  }
  http.end();
  Serial.printf("GET %s -> %d (%lu ms), %d of %d bytes, starts with %02X %02X\n", firstPictureAddress.c_str(),
                status, millis() - startedAt, got, length, firstBytes[0], firstBytes[1]);

  // Every JPEG file starts with the two bytes FF D8.
  bool good = status == 200 && length > 0 && got == length && firstBytes[0] == 0xFF && firstBytes[1] == 0xD8;
  result(4, good, good ? "" : "the picture did not arrive whole, or it is not a JPEG");
}

// ---------- Test 5: the reminders ----------
void testReminders() {
  Serial.println("\n--- Test 5: the reminders ---");
  String answer;
  unsigned long tookMs;
  int status = askServer("GET", "api/device/reminders", "", answer, tookMs);
  JsonDocument doc;
  if (status != 200 || deserializeJson(doc, answer)) { result(5, false, "no answer, or not JSON"); return; }

  JsonArray reminders = doc["reminders"];
  bool everyOneIsWhole = true;
  for (JsonObject reminder : reminders) {
    String id = reminder["id"] | "", text = reminder["text"] | "", timeOfDay = reminder["time"] | "";
    Serial.printf("  %s  %s\n", timeOfDay.c_str(), text.c_str());
    if (id == "" || timeOfDay.length() != 5 || reminder["repeat"].isNull()) everyOneIsWhole = false;
  }
  Serial.printf("%d reminder(s); the list is complete up to \"%s\"\n", (int)reminders.size(),
                (const char *)(doc["complete_up_to"] | ""));

  bool good = doc["reminders"].is<JsonArray>() && doc["complete_up_to"].is<const char *>() &&
              !doc["cleared_today"].isNull() && everyOneIsWhole;
  result(5, good, good ? "" : "a part of the answer is missing, or a reminder lacks its id, time or repeat");
}

// ---------- Test 6: the reports ----------
void testReports() {
  Serial.println("\n--- Test 6: the reports ---");
  // A report that is wrong on purpose: "unit_test" is not something that can happen to a
  // reminder. The server must answer 200, refuse this report by its id, and say why.
  String reportId = "unit-test-" + String(millis());
  String body = "{\"reports\":[{\"id\":\"" + reportId + "\",\"reminder_id\":\"unit-test\","
                "\"date\":\"2026-01-01\",\"what\":\"unit_test\",\"at\":\"2026-01-01T00:00:00\"}]}";
  String answer;
  unsigned long tookMs;
  int status = askServer("POST", "api/device/reports", body, answer, tookMs);
  JsonDocument doc;
  if (status != 200 || deserializeJson(doc, answer)) { result(6, false, "no answer, or not JSON"); return; }

  String refusedId = doc["refused"][0]["id"] | "";
  String problem = doc["refused"][0]["problem"] | "";
  Serial.printf("The server refused it, as it should, and said: %s\n", problem.c_str());

  bool good = doc["received"].as<JsonArray>().size() == 0 && refusedId == reportId && problem.length() > 0;
  result(6, good, good ? "" : "the server did not refuse the wrong report by its id");
}

// ---------- Test 7: ten heartbeats in a row ----------
void testTenHeartbeats() {
  Serial.println("\n--- Test 7: ten heartbeats in a row ---");
  const int HOW_MANY = 10;
  int answered = 0;
  unsigned long shortest = 0xFFFFFFFF, longest = 0, total = 0;
  for (int i = 0; i < HOW_MANY; i++) {
    String answer;
    unsigned long tookMs;
    if (askServer("POST", "api/device/heartbeat", "{}", answer, tookMs) == 200) {
      answered++;
      total += tookMs;
      if (tookMs < shortest) shortest = tookMs;
      if (tookMs > longest) longest = tookMs;
    }
    delay(2000);                                 // the pace the server asks for
  }
  if (answered > 0) {
    Serial.printf("%d of %d answered. Shortest %lu ms, longest %lu ms, on average %lu ms.\n",
                  answered, HOW_MANY, shortest, longest, total / answered);
    Serial.println("(Each one opens a new https connection, and the board does nothing else meanwhile.)");
  }
  result(7, answered == HOW_MANY, answered == HOW_MANY ? "" : "not every heartbeat was answered");
}

void setup() {
  Serial.begin(115200);
  delay(2000);
  Serial.println("\n===== Network test: the device talking to our server =====");
  Serial.printf("Free memory at the start: %u bytes\n", (unsigned)ESP.getFreeHeap());

  if (testWifi()) {
    testHeartbeat();
    testLayout();
    testPicture();
    testReminders();
    testReports();
    testTenHeartbeats();
  }

  Serial.printf("\nFree memory at the end: %u bytes\n", (unsigned)ESP.getFreeHeap());
  Serial.printf("===== %d of 7 passed =====\n", testsPassed);
}

void loop() {
  // The test runs once. Press RESET to run it again.
}
