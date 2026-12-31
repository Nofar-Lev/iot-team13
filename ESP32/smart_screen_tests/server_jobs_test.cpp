// Tries server_jobs.cpp on a computer: which request goes next, by the six rules at the top of
// server_jobs.h, in the situations the device really gets into.
//
//   g++ -std=c++17 -I ../smart_screen server_jobs_test.cpp ../smart_screen/server_jobs.cpp -o t && ./t
#include "server_jobs.h"
#include <cstdio>
#include <string>

static int failed = 0, checked = 0;
static void expect(bool ok, const char *what) {
  checked++;
  if (!ok) { failed++; printf("    FAILED: %s\n", what); }
}
static void test(const char *name) { printf("%s\n", name); }
static const char *next(const ServerJobs &jobs, uint32_t now) { return askInWords(nextToAsk(jobs, now)); }
static bool is(const char *a, const char *b) { return std::string(a) == b; }

// One request from start to end: it goes out, comes back at `now`, and is taken
static void make(ServerJobs &jobs, ServerAsk what, uint32_t now) {
  itWentOut(jobs, what);
  itCameBack(jobs, what, now);
  takeIt(jobs, what);
}

int main() {
  ServerJobs jobs;

  test("Nothing is wanted: nothing goes");
  { serverJobsClear(jobs);
    expect(nextToAsk(jobs, 0) == ASK_NOTHING, "nothing"); }

  test("The first heartbeat of a device that has just started goes at once");
  { serverJobsClear(jobs);
    expect(heartbeatIsDue(false, 0, 2000, 5), "one is due before any came back");
    expect(wantIt(jobs, ASK_HEARTBEAT), "it can be wanted");
    expect(is(next(jobs, 5), "heartbeat"), "and goes, with no rest to wait out"); }

  test("Rule 1: while one request is out, nothing else goes, whatever it is");
  { serverJobsClear(jobs);
    wantIt(jobs, ASK_HEARTBEAT); itWentOut(jobs, ASK_HEARTBEAT);
    wantIt(jobs, ASK_VOICE); wantIt(jobs, ASK_LAYOUT);
    expect(nextToAsk(jobs, 100) == ASK_NOTHING, "not even what a person waits for");
    itCameBack(jobs, ASK_HEARTBEAT, 900);
    expect(is(next(jobs, 900), "voice"), "when it is back, the next one goes"); }

  test("Rule 2: what a person is waiting for goes first, and does not wait out the rest");
  { serverJobsClear(jobs);
    wantIt(jobs, ASK_HEARTBEAT); make(jobs, ASK_HEARTBEAT, 1000);
    wantIt(jobs, ASK_HEARTBEAT); wantIt(jobs, ASK_LAYOUT); wantIt(jobs, ASK_REPORTS); wantIt(jobs, ASK_VOICE);
    expect(is(next(jobs, 1001), "voice"), "the Voice page first, a millisecond after the last request");
    make(jobs, ASK_VOICE, 1500);
    expect(is(next(jobs, 1500), "reports"), "then the report of Done, at once too");
    make(jobs, ASK_REPORTS, 1900);
    expect(nextToAsk(jobs, 1950) == ASK_NOTHING, "the heartbeat waits out the rest");
    expect(is(next(jobs, 1900 + REST_BETWEEN_REQUESTS_MS), "heartbeat"), "and then goes before the layout"); }

  test("A recording goes before a report and after the Voice page's own request");
  { serverJobsClear(jobs);
    wantIt(jobs, ASK_REPORTS); wantIt(jobs, ASK_SOUND);
    expect(is(next(jobs, 0), "recording"), "the recording");
    wantIt(jobs, ASK_VOICE);
    expect(is(next(jobs, 0), "voice"), "the Voice page's request before it"); }

  test("Rule 3: a heartbeat that is wanted goes before every kind of data");
  { ServerAsk data[] = {ASK_LAYOUT, ASK_REMINDERS, ASK_WIDGET_VALUES, ASK_BACKGROUNDS, ASK_PICTURE};
    for (ServerAsk kind : data) {
      serverJobsClear(jobs);
      wantIt(jobs, kind); wantIt(jobs, ASK_HEARTBEAT);
      expect(is(next(jobs, 0), "heartbeat"), askInWords(kind)); } }

  test("Rule 4: data goes in its order: layout, reminders, widget values, the list, a picture");
  { serverJobsClear(jobs);
    wantIt(jobs, ASK_PICTURE); wantIt(jobs, ASK_BACKGROUNDS); wantIt(jobs, ASK_WIDGET_VALUES);
    wantIt(jobs, ASK_REMINDERS); wantIt(jobs, ASK_LAYOUT);
    uint32_t now = 0;
    const char *order[] = {"layout", "reminders", "widget values", "list of backgrounds", "picture"};
    for (const char *expected : order) {
      ServerAsk what = nextToAsk(jobs, now);
      expect(is(askInWords(what), expected), expected);
      make(jobs, what, now + 800);
      now += 800 + REST_BETWEEN_REQUESTS_MS; }
    expect(nextToAsk(jobs, now) == ASK_NOTHING, "and then nothing is left"); }

  test("Fetching can never push the heartbeats out: with pictures always wanted, every due heartbeat still goes");
  { serverJobsClear(jobs);
    uint32_t now = 0, lastHeartbeatBack = 0; bool oneBack = false;
    int heartbeats = 0, pictures = 0; uint32_t longestGap = 0, lastHeartbeatOut = 0;
    for (int step = 0; step < 4000; step++, now += 50) {
      wantIt(jobs, ASK_PICTURE);                                            // there is always another picture to fetch
      if (heartbeatIsDue(oneBack, lastHeartbeatBack, 2000, now)) wantIt(jobs, ASK_HEARTBEAT);
      ServerAsk what = nextToAsk(jobs, now);
      if (what == ASK_NOTHING) continue;
      itWentOut(jobs, what);
      uint32_t back = now + (what == ASK_PICTURE ? 1300 : 700);            // as long as they take on the board
      if (what == ASK_HEARTBEAT) {
        if (heartbeats > 0 && now - lastHeartbeatOut > longestGap) longestGap = now - lastHeartbeatOut;
        lastHeartbeatOut = now; heartbeats++; lastHeartbeatBack = back; oneBack = true;
      } else pictures++;
      now = back; itCameBack(jobs, what, now); takeIt(jobs, what); }
    expect(heartbeats > 40, "many heartbeats went");
    expect(pictures > 40, "and many pictures between them");
    expect(longestGap <= 2000 + 700 + 1300 + 2 * REST_BETWEEN_REQUESTS_MS + 100, "never further apart than a wait, a heartbeat, one picture and the rests");
    expect(longestGap < 8000, "well inside the eight seconds after which the server says the device is gone"); }

  test("Rule 5: while the Voice page is in a conversation, data waits, and heartbeats go on");
  { serverJobsClear(jobs);
    jobs.voiceIsBusy = true;
    wantIt(jobs, ASK_LAYOUT); wantIt(jobs, ASK_PICTURE);
    expect(nextToAsk(jobs, 0) == ASK_NOTHING, "the layout and the picture wait");
    wantIt(jobs, ASK_HEARTBEAT);
    expect(is(next(jobs, 0), "heartbeat"), "a heartbeat goes all the same");
    make(jobs, ASK_HEARTBEAT, 700);
    expect(nextToAsk(jobs, 5000) == ASK_NOTHING, "the data still waits, however long");
    jobs.voiceIsBusy = false;
    expect(is(next(jobs, 5000), "layout"), "and goes when the conversation is over"); }

  test("Rule 6: a short rest after every request, for a heartbeat and for data");
  { serverJobsClear(jobs);
    wantIt(jobs, ASK_LAYOUT); make(jobs, ASK_LAYOUT, 1000);
    wantIt(jobs, ASK_REMINDERS);
    expect(nextToAsk(jobs, 1000 + REST_BETWEEN_REQUESTS_MS - 1) == ASK_NOTHING, "not a millisecond early");
    expect(is(next(jobs, 1000 + REST_BETWEEN_REQUESTS_MS), "reminders"), "then it goes"); }

  test("During the rest a later kind does not slip past an earlier one");
  { serverJobsClear(jobs);
    wantIt(jobs, ASK_LAYOUT); make(jobs, ASK_LAYOUT, 1000);
    jobs.voiceIsBusy = true;
    wantIt(jobs, ASK_HEARTBEAT); wantIt(jobs, ASK_PICTURE);
    expect(nextToAsk(jobs, 1050) == ASK_NOTHING, "nothing during the rest");
    expect(is(next(jobs, 1300), "heartbeat"), "the heartbeat after it"); }

  test("A kind can be wanted once at a time: a second wish is refused until the first was taken");
  { serverJobsClear(jobs);
    expect(wantIt(jobs, ASK_LAYOUT), "the first wish");
    expect(!wantIt(jobs, ASK_LAYOUT), "refused while it waits");
    itWentOut(jobs, ASK_LAYOUT);
    expect(!wantIt(jobs, ASK_LAYOUT), "refused while it is out");
    itCameBack(jobs, ASK_LAYOUT, 500);
    expect(!wantIt(jobs, ASK_LAYOUT), "refused while its answer waits to be taken");
    expect(takeIt(jobs, ASK_LAYOUT), "taken");
    expect(!takeIt(jobs, ASK_LAYOUT), "and only once");
    expect(wantIt(jobs, ASK_LAYOUT), "now it can be wanted again"); }

  test("An answer that nobody has taken yet does not hold up the other kinds");
  { serverJobsClear(jobs);
    wantIt(jobs, ASK_LAYOUT); itWentOut(jobs, ASK_LAYOUT); itCameBack(jobs, ASK_LAYOUT, 1000);
    wantIt(jobs, ASK_HEARTBEAT);
    expect(is(next(jobs, 1500), "heartbeat"), "the heartbeat goes"); }

  test("Steps in the wrong order change nothing");
  { serverJobsClear(jobs);
    itWentOut(jobs, ASK_LAYOUT); itCameBack(jobs, ASK_LAYOUT, 10);
    expect(jobs.state[ASK_LAYOUT] == ASK_IS_FREE && !jobs.somethingFinished, "out and back with no wish before them");
    expect(!takeIt(jobs, ASK_LAYOUT), "nothing to take");
    expect(!wantIt(jobs, ASK_NOTHING) && !wantIt(jobs, ASK_KINDS), "what is not a kind cannot be wanted");
    itWentOut(jobs, ASK_NOTHING); itCameBack(jobs, ASK_KINDS, 10);
    expect(nextToAsk(jobs, 100) == ASK_NOTHING, "and nothing came of it"); }

  test("When a heartbeat is due: so long after the last one came back");
  { expect(heartbeatIsDue(false, 0, 2000, 0), "at once, before any");
    expect(!heartbeatIsDue(true, 1000, 2000, 2999), "not before the wait is over");
    expect(heartbeatIsDue(true, 1000, 2000, 3000), "when it is over");
    expect(heartbeatIsDue(true, 1000, 500, 1500), "the wait is the server's to set");
    expect(!heartbeatIsDue(true, 0xFFFFFF00u, 2000, 0x00000100u), "across the clock's turn to zero: 512 ms have passed");
    expect(heartbeatIsDue(true, 0xFFFFFF00u, 2000, 0x00000800u), "and 2304 ms"); }

  test("The rest holds across the clock's turn to zero");
  { serverJobsClear(jobs);
    wantIt(jobs, ASK_LAYOUT); make(jobs, ASK_LAYOUT, 0xFFFFFFF0u);
    wantIt(jobs, ASK_REMINDERS);
    expect(nextToAsk(jobs, 0x00000010u) == ASK_NOTHING, "32 ms later: still resting");
    expect(is(next(jobs, 0x000000E0u), "reminders"), "240 ms later: it goes"); }

  test("Every kind has a name, and is a person's, the heartbeat, or data");
  { int persons = 0, data = 0;
    for (int kind = 0; kind < ASK_KINDS; kind++) {
      expect(!is(askInWords((ServerAsk)kind), "nothing"), "a name");
      persons += aPersonWaitsFor((ServerAsk)kind); data += isOnlyData((ServerAsk)kind);
      expect(!(aPersonWaitsFor((ServerAsk)kind) && isOnlyData((ServerAsk)kind)), "not both"); }
    expect(persons == 3 && data == 5 && ASK_KINDS == 9, "three for a person, the heartbeat, five of data"); }

  printf("\n%d checks, %d failed\n", checked, failed);
  return failed ? 1 : 0;
}
