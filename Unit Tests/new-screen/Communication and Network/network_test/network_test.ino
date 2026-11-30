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

const char *WIFI_NAME = "YOUR_WIFI";
const char *WIFI_PASS = "YOUR_PASSWORD";

// ---------- Test 1: Wi-Fi ----------
bool testWifi() {
  Serial.println("\n--- Test 1: Wi-Fi ---");
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  unsigned long t0 = millis();
  WiFi.begin(WIFI_NAME, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED && millis() - t0 < 15000) delay(250);

  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("Problem: could not connect within 15 s");
    return false;
  }
  Serial.printf("Connected in %lu ms\n", millis() - t0);
  Serial.printf("IP: %s, signal: %d dBm\n", WiFi.localIP().toString().c_str(), WiFi.RSSI());
  Serial.println("Test 1: PASS");
  return true;
}

// ---------- Test 4: weather ----------
void testWeather() {
  Serial.println("\n--- Test 4: weather (Open-Meteo, Haifa) ---");
  HTTPClient http;
  http.begin("https://api.open-meteo.com/v1/forecast?latitude=32.79&longitude=34.99&current=temperature_2m,relative_humidity_2m");
  unsigned long t0 = millis();
  int code = http.GET();
  Serial.printf("HTTP code: %d (%lu ms)\n", code, millis() - t0);

  if (code == 200) {
    String body = http.getString();
    int cur = body.indexOf("\"current\":");
    int t = body.indexOf("\"temperature_2m\":", cur);
    int h = body.indexOf("\"relative_humidity_2m\":", cur);
    if (cur >= 0 && t >= 0 && h >= 0) {
      float temp = body.substring(t + 17).toFloat();
      int hum = body.substring(h + 23).toInt();
      Serial.printf("Haifa now: %.1f C, humidity %d%%\n", temp, hum);
      Serial.println("Test 4: PASS");
    } else {
      Serial.println("Problem: answer received but temperature not found");
    }
  } else {
    Serial.println("Problem: weather request failed");
  }
  http.end();
}

// ---------- Test 2a: time from a web header (fallback) ----------
void testWebTime() {
  Serial.println("\n--- Test 2a: time from web header (fallback) ---");
  HTTPClient http;
  const char *keys[] = {"Date"};
  http.begin("http://www.google.com");
  http.collectHeaders(keys, 1);
  int code = http.GET();
  if (code > 0 && http.hasHeader("Date")) {
    Serial.printf("Web time (UTC): %s\n", http.header("Date").c_str());
    Serial.println("Test 2a: PASS - compare with your phone (Israel = UTC+2)");
  } else {
    Serial.printf("Problem: no Date header (HTTP code %d)\n", code);
  }
  http.end();
}

// ---------- Test 2b: NTP (last) ----------
void testNtp() {
  Serial.println("\n--- Test 2b: NTP ---");
  configTzTime("IST-2IDT,M3.4.4/26,M10.5.0", "pool.ntp.org");
  struct tm now;
  if (getLocalTime(&now, 10000)) {
    Serial.println(&now, "NTP time (Israel): %d/%m/%Y %H:%M:%S");
    Serial.println("Test 2b: PASS");
  } else {
    Serial.println("Test 2b: NTP failed - probably blocked on this network");
    Serial.println("(the fallback in test 2a is what we will use here)");
  }
}

void setup() {
  Serial.begin(115200);
  delay(2000);

  // Stop if the previous run crashed, so the test does not loop forever
  if (esp_reset_reason() == ESP_RST_PANIC) {
    Serial.println("The previous run crashed - test stopped.");
    Serial.println("Press RESET (or re-upload) to run again.");
    while (true) delay(1000);
  }

  Serial.println("===== Network tests 1, 2, 4 =====");
  if (testWifi()) {
    testWeather();
    testWebTime();
    testNtp();
  }
  Serial.println("\nAll done. Now turn the Wi-Fi OFF for 1 minute, then ON again.");
}

// Test 1, part 2: automatic reconnect - the board retries by itself every 5 s
void loop() {
  static bool wasConnected = true;
  static unsigned long lostAt = 0;
  static unsigned long lastRetry = 0;
  static int retries = 0;

  bool connected = WiFi.status() == WL_CONNECTED;

  // Just lost the connection
  if (wasConnected && !connected) {
    lostAt = millis();
    retries = 0;
    Serial.println("Wi-Fi disconnected - retrying every 5 s...");
  }

  // Still disconnected: try again every 5 seconds
  if (!connected && millis() - lastRetry > 5000) {
    lastRetry = millis();
    retries++;
    Serial.printf("  reconnect attempt %d\n", retries);
    WiFi.disconnect();
    WiFi.begin(WIFI_NAME, WIFI_PASS);
  }

  // Connection is back
  if (!wasConnected && connected) {
    Serial.printf("Reconnected by itself after %lu s (%d attempts), IP %s - Test 1 reconnect: PASS\n",
                  (millis() - lostAt) / 1000, retries, WiFi.localIP().toString().c_str());
  }

  wasConnected = connected;
  delay(200);
}