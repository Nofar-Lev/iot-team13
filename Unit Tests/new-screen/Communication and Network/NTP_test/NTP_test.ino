/*
 * ============================================================
 *  Network tests 1, 2 and 4 - Wi-Fi, internet time, weather API
 *  Board: Guition JC3248W535C (ESP32-S3)
 *  Project: Configurable Ambient Reminder & Info Display - Group 13
 * ============================================================
 *  Order: Wi-Fi -> weather -> time from web header -> NTP (last),
 *  because NTP retrying in the background while other requests run
 *  crashed the board on core 3.3.3.
 *  If the previous run crashed, the test stops instead of looping.
 *
 *  Run once on a phone hotspot and once on the Technion network.
 */

#include <WiFi.h>
#include <HTTPClient.h>
#include <time.h>
#include <esp_system.h>

/*
 *  NTP-only check - is NTP itself working, without other requests first?
 *  Board: Guition JC3248W535C. Same environment as board_test.ino.
 */

const char *WIFI_NAME = "YOUR_WIFI";
const char *WIFI_PASS = "YOUR_PASSWORD";

bool tryNtp(const char *server) {
  Serial.printf("Trying NTP server %s ... ", server);
  configTzTime("IST-2IDT,M3.4.4/26,M10.5.0", server);
  struct tm now;
  if (getLocalTime(&now, 20000)) {  // wait up to 20 s
    Serial.println(&now, "OK: %d/%m/%Y %H:%M:%S");
    return true;
  }
  Serial.println("no answer");
  return false;
}

void setup() {
  Serial.begin(115200);
  delay(2000);
  Serial.println("===== NTP-only check =====");

  WiFi.begin(WIFI_NAME, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) delay(250);
  Serial.printf("Wi-Fi OK, IP %s\n", WiFi.localIP().toString().c_str());

  if (tryNtp("pool.ntp.org")) return;
  if (tryNtp("time.google.com")) return;
  if (tryNtp("216.239.35.0")) return;  // time.google.com by IP, no DNS needed
  Serial.println("NTP failed on all servers");
}

void loop() {}