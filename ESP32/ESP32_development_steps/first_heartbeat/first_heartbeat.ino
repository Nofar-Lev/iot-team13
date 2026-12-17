// first_heartbeat.ino
// Step 1: connect to Wi-Fi, send ONE heartbeat with {"has": {}}, print the status and the answer.
// No screen, no LVGL, no loop.

#include <WiFi.h>
#include <HTTPClient.h>
#include "secrets.h"

// Sends one request. Returns the status: 200 is good. A negative number means that there
// was no connection at all. The answer's text is put in `answer`.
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

void setup() {
  Serial.begin(115200);
  delay(2000);
  Serial.println("\n===== Step 1: the first heartbeat =====");

  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_NAME, WIFI_PASSWORD);
  unsigned long startedAt = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - startedAt < 15000) delay(250);
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("Problem: no Wi-Fi after 15 seconds");
    return;
  }
  Serial.printf("Wi-Fi connected in %lu ms, IP %s\n",
                millis() - startedAt, WiFi.localIP().toString().c_str());

  String body = "{\"has\": {}}";
  Serial.printf("Sending: %s\n", body.c_str());

  String answer;
  unsigned long sentAt = millis();
  int status = askServer("POST", "api/device/heartbeat", body, answer);
  Serial.printf("\nThe request took %lu ms\n", millis() - sentAt);

  if (status == 200) {
    Serial.println("The server's answer:");
    Serial.println(answer);
  }
  Serial.println("===== Done =====");
}

void loop() {
  // Step 1 sends only one heartbeat. The loop comes in Step 2.
}