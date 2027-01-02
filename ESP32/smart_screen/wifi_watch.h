// wifi_watch.h
// Looking after the Wi-Fi: when the device has been without it for a while, the connection is
// started again from the beginning; and why a joining failed is said, in words.
//
// The Wi-Fi library tries again by itself after most failures, and gives up after some: a
// joining that failed in a way that looks like a wrong password, which a very weak signal can
// cause too. On 2 January 2027 a device that had started with a faint network stayed without
// Wi-Fi for minutes with the network right next to it, until it was switched off and on, and
// nothing on the Serial Monitor said why. So the program does not leave it to the library
// alone: it does for the Wi-Fi what switching off and on does, by itself, and nothing else of
// the device is restarted.
//
// Nothing here knows the board: the program says whether there is Wi-Fi and what the time is.
// On a computer a test walks it through days without Wi-Fi.

#pragma once
#include <stdint.h>

// The connection is started again when the device has been without Wi-Fi for this long, and
// then again every so long for as long as there is none. Joining a network takes a few
// seconds: this leaves a try the time to finish.
static const uint32_t START_THE_WIFI_AGAIN_AFTER_MS = 30000;

struct WifiWatch {
  bool isCounting = false;        // there is no Wi-Fi, and the time without it is being counted
  uint32_t countingSinceMs = 0;   // since when: the Wi-Fi was lost, or the connection was last started
  uint32_t withoutSinceMs = 0;    // since when there is no Wi-Fi, for the Serial Monitor
  uint32_t startsSoFar = 0;       // how often the connection was started again since there was Wi-Fi
};

// To be called often, with whether there is Wi-Fi now. true: start the connection again now.
// The times are the board's milliseconds, which begin again at 0 after 49 days; that is allowed for.
bool theWifiIsToBeStartedAgain(WifiWatch &watch, bool isConnected, uint32_t nowMs);

// For how long there has been no Wi-Fi, in seconds; 0 while there is
uint32_t secondsWithoutWifi(const WifiWatch &watch, bool isConnected, uint32_t nowMs);

// Why a joining failed or a connection ended: the Wi-Fi's own number for it, in words
const char *wifiReasonInWords(int reason);

// A network that is not there is looked for every few seconds, for as long as it is away: the
// same lines thousands of times would bury everything else. A failure is said the first time
// its reason is met since there was Wi-Fi, and then every tenth time of that reason. Each
// reason is counted by itself: while the network is away two reasons take turns (it was not
// found; the device left to look again), and counting "in a row" would say every one of them.
struct WifiFailures {
  static const int MOST_REASONS = 8;       // more different ones than that share the last place
  int reasons[MOST_REASONS] = {0};
  uint32_t times[MOST_REASONS] = {0};
  int count = 0;
  uint32_t timesOfTheLast = 0;             // how often the reason that was just counted has been met
};
bool thisFailureIsToBeSaid(WifiFailures &failures, int reason);
void theWifiIsThere(WifiFailures &failures);      // the counts begin again
