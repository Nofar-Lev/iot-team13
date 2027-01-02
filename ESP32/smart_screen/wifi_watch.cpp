// wifi_watch.cpp - see wifi_watch.h

#include "wifi_watch.h"

bool theWifiIsToBeStartedAgain(WifiWatch &watch, bool isConnected, uint32_t nowMs) {
  if (isConnected) {
    watch.isCounting = false;
    watch.startsSoFar = 0;
    return false;
  }
  if (!watch.isCounting) {                       // the Wi-Fi has just gone, or was never there
    watch.isCounting = true;
    watch.countingSinceMs = nowMs;
    watch.withoutSinceMs = nowMs;
    return false;
  }
  // Unsigned: right also when the milliseconds have begun again at 0 in between
  if ((uint32_t)(nowMs - watch.countingSinceMs) < START_THE_WIFI_AGAIN_AFTER_MS) return false;
  watch.countingSinceMs = nowMs;
  watch.startsSoFar++;
  return true;
}

uint32_t secondsWithoutWifi(const WifiWatch &watch, bool isConnected, uint32_t nowMs) {
  if (isConnected || !watch.isCounting) return 0;
  return (uint32_t)(nowMs - watch.withoutSinceMs) / 1000;
}

const char *wifiReasonInWords(int reason) {
  switch (reason) {
    case 2:   return "the network did not answer the joining in time";
    case 3:   return "the network sent the device away";
    case 4:   return "the network dropped the device: it had not heard from it";
    case 1:   return "the Wi-Fi gave no reason";
    case 8:   return "the device left the network itself";
    case 36:  return "the device left, to look for the network again";
    case 15:  return "the exchange of the password was not finished in time: a weak signal, or a wrong password";
    case 200: return "the network was not heard any more: it is out of reach, or was switched off";
    case 201: return "no network of this name was found";
    case 202: return "the network refused the password: a wrong password, or a signal too weak for the exchange";
    case 203: return "the network refused the joining";
    case 204: return "the exchange of the password was not finished in time: a weak signal, or a wrong password";
    case 205: return "the connection could not be made";
    case 210: case 211: case 212: return "a network of this name was found, and not one the device may join";
    default:  return "a reason that has no words here: see the number";
  }
}

bool thisFailureIsToBeSaid(WifiFailures &failures, int reason) {
  int place = -1;
  for (int i = 0; i < failures.count; i++) {
    if (failures.reasons[i] == reason) { place = i; break; }
  }
  if (place < 0) {
    if (failures.count < WifiFailures::MOST_REASONS) place = failures.count++;
    else place = WifiFailures::MOST_REASONS - 1;          // no room: it shares the last place
    failures.reasons[place] = reason;
    failures.times[place] = 0;
  }
  failures.times[place]++;
  failures.timesOfTheLast = failures.times[place];
  return failures.times[place] == 1 || failures.times[place] % 10 == 0;
}

void theWifiIsThere(WifiFailures &failures) {
  failures.count = 0;
  failures.timesOfTheLast = 0;
}
