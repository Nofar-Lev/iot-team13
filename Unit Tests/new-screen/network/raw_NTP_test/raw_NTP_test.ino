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
/*
 *  Raw NTP check - send an NTP request by hand over UDP.
 *  If this works but configTzTime() did not, the problem is in the
 *  esp32 core's NTP function, not the network.
 */
#include <WiFi.h>
#include <WiFiUdp.h>

const char *WIFI_NAME = "YOUR_WIFI";
const char *WIFI_PASS = "YOUR_PASSWORD";

WiFiUDP udp;

void setup() {
  Serial.begin(115200);
  delay(2000);
  Serial.println("===== Raw NTP check =====");

  WiFi.begin(WIFI_NAME, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) delay(250);
  Serial.printf("Wi-Fi OK, IP %s\n", WiFi.localIP().toString().c_str());

  udp.begin(2390);
  IPAddress server(216, 239, 35, 0);  // time.google.com

  for (int attempt = 1; attempt <= 3; attempt++) {
    uint8_t packet[48] = {0};
    packet[0] = 0b11100011;  // NTP request header
    udp.beginPacket(server, 123);
    udp.write(packet, 48);
    udp.endPacket();
    Serial.printf("Attempt %d: request sent, waiting... ", attempt);

    unsigned long t0 = millis();
    while (millis() - t0 < 3000) {
      if (udp.parsePacket() >= 48) {
        uint8_t buf[48];
        udp.read(buf, 48);
        uint32_t secs1900 = ((uint32_t)buf[40] << 24) | ((uint32_t)buf[41] << 16) |
                            ((uint32_t)buf[42] << 8) | buf[43];
        time_t unixTime = secs1900 - 2208988800UL;
        struct tm t;
        gmtime_r(&unixTime, &t);
        Serial.printf("answer in %lu ms\n", millis() - t0);
        Serial.printf("UTC time: %02d/%02d/%d %02d:%02d:%02d\n",
                      t.tm_mday, t.tm_mon + 1, t.tm_year + 1900,
                      t.tm_hour, t.tm_min, t.tm_sec);
        Serial.println("Raw NTP: PASS - the network allows NTP; the core's NTP function is the problem");
        return;
      }
      delay(10);
    }
    Serial.println("no answer");
  }
  Serial.println("Raw NTP: FAIL - NTP (UDP port 123) is blocked on this network");
}

void loop() {}