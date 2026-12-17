// heartbeat_loop.ino
// Step 2: a heartbeat every ask_again_in_seconds (starts at 2), for ever. No delay() between them.
// Not yet: the screen, the clock (Step 3), the reminders (Step 4), the reports (Step 5), the layout (Step 6).

#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include "secrets.h"

// ---------- what the device keeps (section 4) ----------
bool haveLayout = false;      int layoutRevision = 0;
bool haveReminders = false;   String remindersUpTo = "";

unsigned long lastHeartbeatAt = 0;
float waitSeconds = 2;
unsigned long heartbeatCount = 0;

// ---------- one function for every request (section 4) ----------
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

// ---------- empty for now ----------
void setClock(const char *date, const char *timeOfDay) {}   // Step 3
void fetchLayout() {}                                       // Step 6
void fetchReminders() {}                                    // Step 4
void sendReportsThatAreWaiting() {}                         // Step 5

// ---------- the heartbeat (section 5.1) ----------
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
  setClock(doc["now"]["device_date"] | "", doc["now"]["device_time"] | "");

  Serial.printf("  took %lu ms, server time %s %s, next in %.1f s\n",
                took, (const char *)(doc["now"]["device_date"] | ""),
                (const char *)(doc["now"]["device_time"] | ""), waitSeconds);

  int newestLayout = doc["layout"]["revision"] | -1;
  String newestReminders = doc["reminders"]["complete_up_to"] | "";
  if (!haveLayout || newestLayout != layoutRevision) fetchLayout();                 // 5.3
  if (!haveReminders || newestReminders != remindersUpTo) fetchReminders();         // 5.2
  sendReportsThatAreWaiting();                                                      // 5.5
}

void setup() {
  Serial.begin(115200);
  delay(2000);
  Serial.println("\n===== Step 2: the heartbeat loop =====");

  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_NAME, WIFI_PASSWORD);
  unsigned long startedAt = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - startedAt < 15000) delay(250);
  if (WiFi.status() != WL_CONNECTED) Serial.println("Problem: no Wi-Fi after 15 seconds");
  else Serial.printf("Wi-Fi connected in %lu ms, IP %s\n",
                     millis() - startedAt, WiFi.localIP().toString().c_str());
}

void loop() {
  // lv_timer_handler() goes here when the screen is added (it must be called very often)
  if (millis() - lastHeartbeatAt >= (unsigned long)(waitSeconds * 1000)) {
    lastHeartbeatAt = millis();
    doOneHeartbeat();
  }
  delay(5);
}