// wifi_on_the_board.cpp - see wifi_on_the_board.h

#include "wifi_on_the_board.h"
#include <Arduino.h>
#include <WiFi.h>
#include "wifi_watch.h"

static String networkName, networkPassword;
static WifiWatch watch;
static WifiFailures failures;

// Called by the Wi-Fi library, from a task of its own, whenever something happens to the connection
static void whatHappenedToTheWifi(WiFiEvent_t event, WiFiEventInfo_t info) {
  if (event == ARDUINO_EVENT_WIFI_STA_DISCONNECTED) {
    int reason = info.wifi_sta_disconnected.reason;
    if (thisFailureIsToBeSaid(failures, reason)) {
      Serial.printf("Wi-Fi: not connected: %s (the Wi-Fi's reason %d; time %lu since there was Wi-Fi)\n",
                    wifiReasonInWords(reason), reason, (unsigned long)failures.timesOfTheLast);
    }
  } else if (event == ARDUINO_EVENT_WIFI_STA_GOT_IP) {
    theWifiIsThere(failures);
    Serial.printf("Wi-Fi: connected, signal %d dBm\n", (int)WiFi.RSSI());
  }
}

void wifiStart(const char *name, const char *password) {
  networkName = name;
  networkPassword = password;
  WiFi.onEvent(whatHappenedToTheWifi);
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);               // VOICE: no power saving. It makes every request wait, and we run on USB
  WiFi.setAutoReconnect(true);        // the library tries again by itself after most failures
  WiFi.begin(networkName.c_str(), networkPassword.c_str());
}

void wifiLookAfter() {
  bool isConnected = WiFi.status() == WL_CONNECTED;
  uint32_t now = millis();
  uint32_t without = secondsWithoutWifi(watch, isConnected, now);
  if (!theWifiIsToBeStartedAgain(watch, isConnected, now)) return;
  // What switching the device off and on does for the Wi-Fi, and for nothing else: the library
  // may have given up (wifi_watch.h)
  Serial.printf("Wi-Fi: none for %lu s: the connection is started again from the beginning (time %lu since there was Wi-Fi)\n",
                (unsigned long)without, (unsigned long)watch.startsSoFar);
  WiFi.disconnect();
  WiFi.begin(networkName.c_str(), networkPassword.c_str());
}
