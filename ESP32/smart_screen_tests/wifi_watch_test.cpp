// Tries wifi_watch.cpp on a computer: when the Wi-Fi's connection is started again, and which
// failures are said on the Serial Monitor, over minutes and days without Wi-Fi.
//
//   g++ -std=c++17 -I ../smart_screen wifi_watch_test.cpp ../smart_screen/wifi_watch.cpp -o t && ./t
#include "wifi_watch.h"
#include <cstdio>
#include <string>

static int failed = 0, checked = 0;
static void expect(bool ok, const char *what) {
  checked++;
  if (!ok) { failed++; printf("    FAILED: %s\n", what); }
}
static void test(const char *name) { printf("%s\n", name); }

// The device's loop for so long, looking at the Wi-Fi every 50 ms. Returns how often the
// connection was started again.
static int runFor(WifiWatch &watch, bool isConnected, uint32_t &nowMs, uint32_t forMs) {
  int starts = 0;
  for (uint32_t passed = 0; passed < forMs; passed += 50) {
    nowMs += 50;
    if (theWifiIsToBeStartedAgain(watch, isConnected, nowMs)) starts++;
  }
  return starts;
}

int main() {
  const uint32_t SECOND = 1000, MINUTE = 60 * SECOND, HOUR = 60 * MINUTE;

  test("While there is Wi-Fi, the connection is never started again");
  { WifiWatch watch; uint32_t now = 0;
    expect(runFor(watch, true, now, 6 * HOUR) == 0, "six hours with Wi-Fi: not once");
    expect(secondsWithoutWifi(watch, true, now) == 0, "0 seconds without"); }

  test("The case of 2 January: a start with no Wi-Fi, and the library has given up");
  { WifiWatch watch; uint32_t now = 15 * SECOND;                       // after the 15 seconds the start waits
    expect(runFor(watch, false, now, 29 * SECOND) == 0, "in the first 29 seconds: nothing, a try may still be under way");
    expect(runFor(watch, false, now, 2 * SECOND) == 1, "at half a minute without: the connection is started again");
    expect(watch.startsSoFar == 1, "the first time");
    expect(runFor(watch, false, now, 28 * SECOND) == 0, "the new try gets its time");
    expect(runFor(watch, false, now, 3 * SECOND) == 1, "half a minute later, still none: started again");
    expect(secondsWithoutWifi(watch, false, now) >= 61 && secondsWithoutWifi(watch, false, now) <= 63, "about a minute without Wi-Fi so far");
    expect(runFor(watch, true, now, 5 * SECOND) == 0, "the phone is brought near, and the joining works");
    expect(watch.startsSoFar == 0 && secondsWithoutWifi(watch, true, now) == 0, "and the count is over"); }

  test("For as long as there is no Wi-Fi, it is started again every half minute, and no more often");
  { WifiWatch watch; uint32_t now = 0;
    expect(runFor(watch, false, now, 10 * MINUTE + SECOND) == 20, "ten minutes: twenty times");
    WifiWatch night; uint32_t then = 0;
    expect(runFor(night, false, then, 8 * HOUR + SECOND) == 960, "a night of eight hours: 960 times"); }

  test("The Wi-Fi goes away while the device runs");
  { WifiWatch watch; uint32_t now = 0;
    runFor(watch, true, now, HOUR);
    expect(runFor(watch, false, now, 20 * SECOND) == 0, "twenty seconds without: the library is left to it");
    expect(runFor(watch, true, now, MINUTE) == 0, "it came back by itself: nothing was done");
    expect(runFor(watch, false, now, 31 * SECOND) == 1, "gone again, for longer: started again after half a minute, counted from when it went"); }

  test("A short loss does not add up with an earlier one");
  { WifiWatch watch; uint32_t now = 0;
    int starts = 0;
    for (int i = 0; i < 50; i++) {                 // fifty losses of twenty seconds, a minute apart
      starts += runFor(watch, false, now, 20 * SECOND);
      starts += runFor(watch, true, now, MINUTE);
    }
    expect(starts == 0, "none of them reaches half a minute: never started again"); }

  test("The board's milliseconds begin again at 0 after 49 days: the count goes on through it");
  { WifiWatch watch; uint32_t now = 0xFFFFFFFFu - 10 * SECOND;          // ten seconds before they begin again
    theWifiIsToBeStartedAgain(watch, false, now);
    int starts = runFor(watch, false, now, 31 * SECOND);                 // the time passes 0 on the way
    expect(now < 60 * SECOND, "the milliseconds did begin again");
    expect(starts == 1, "started again once, half a minute after the Wi-Fi went, and not at once or never");
    expect(secondsWithoutWifi(watch, false, now) >= 30 && secondsWithoutWifi(watch, false, now) <= 32, "and the time without is right"); }

  test("Every reason has words, and the ones that a weak signal causes say so");
  { for (int reason : {1, 2, 3, 4, 8, 15, 36, 200, 201, 202, 203, 204, 205, 210, 999}) {
      expect(std::string(wifiReasonInWords(reason)).size() > 10, "words for the reason");
    }
    expect(std::string(wifiReasonInWords(201)).find("no network of this name") != std::string::npos, "201: no network of this name");
    expect(std::string(wifiReasonInWords(202)).find("weak") != std::string::npos, "202: says that a weak signal can look like a wrong password");
    expect(std::string(wifiReasonInWords(15)).find("weak") != std::string::npos, "15: the same"); }

  test("A failure is said the first time its reason is met, and then every tenth time of that reason");
  { WifiFailures failures;
    expect(thisFailureIsToBeSaid(failures, 201), "the first 'not found' is said");
    int said = 0;
    for (int i = 0; i < 99; i++) if (thisFailureIsToBeSaid(failures, 201)) said++;
    expect(said == 10, "of the next 99, ten are said: the 10th, 20th, ... 100th");
    expect(failures.timesOfTheLast == 100, "and it knows that this was the hundredth");
    expect(thisFailureIsToBeSaid(failures, 202), "another reason is said at once");
    expect(!thisFailureIsToBeSaid(failures, 202), "and not again right after");
    expect(!thisFailureIsToBeSaid(failures, 201), "the first reason once more: not said, it is its 101st time");
    theWifiIsThere(failures);
    expect(thisFailureIsToBeSaid(failures, 201), "after the Wi-Fi was there, the first failure is said again"); }

  test("What the device wrote on 2 January: two reasons taking turns while the network is away");
  { WifiFailures failures;
    int lines = 0;
    for (int i = 0; i < 40; i++) {                       // forty tries: not found, then left to look again
      if (thisFailureIsToBeSaid(failures, 201)) lines++;
      if (thisFailureIsToBeSaid(failures, 36)) lines++;
    }
    expect(lines == 10, "ten lines for eighty failures, where counting 'in a row' wrote all eighty");
    WifiFailures night;
    int inANight = 0;
    for (int i = 0; i < 9600; i++) {                     // a night, a try every three seconds
      if (thisFailureIsToBeSaid(night, 201)) inANight++;
      if (thisFailureIsToBeSaid(night, 36)) inANight++;
    }
    expect(inANight == 1922, "a night without the network: 1,922 lines, not 19,200"); }

  test("More different reasons than there is room for: nothing breaks, and they are still said");
  { WifiFailures failures;
    bool allSaid = true;
    for (int reason = 100; reason < 120; reason++) if (!thisFailureIsToBeSaid(failures, reason)) allSaid = false;
    expect(allSaid, "twenty reasons, each new: each is said");
    expect(failures.count == WifiFailures::MOST_REASONS, "and the list is as long as it may be, no longer"); }

  printf("\n%d checked, %d failed\n", checked, failed);
  if (failed) printf("THE WI-FI IS NOT LOOKED AFTER AS THE RULES SAY\n");
  return failed ? 1 : 0;
}
