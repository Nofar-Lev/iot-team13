// server_jobs.h
// Which request to the server goes next.
//
// The device makes one request at a time: the chip has memory for one secure connection. Several
// things may want one at the same moment: the heartbeat is due, a new layout is to be fetched, a
// finger pressed Yes on the Voice page. This file keeps what is wanted and names the next, by
// these rules:
//
//   1. One at a time. While a request is out, nothing else goes.
//   2. What a person is waiting for goes first, and at once: the Voice page's requests, a
//      recording, a report of Done or Snooze.
//   3. Then the heartbeat. The server must go on hearing from the device, whatever there is to
//      fetch, so nothing that is only data ever goes before a heartbeat that is wanted.
//   4. Then data, in this order: the layout, the reminders, the widgets' values, the list of
//      background pictures, a picture.
//   5. While the Voice page is in a conversation, data waits. The device's own work comes first.
//   6. After a request, a short rest before the next one, unless a person is waiting.
//
// Nothing here knows the network, the screen or the board: it is plain logic, and it is tried
// on a computer (ESP32/smart_screen_tests/server_jobs_test.cpp).

#pragma once
#include <stdint.h>

// The kinds of request, in the order of rule 2 to 4: an earlier one goes before a later one.
enum ServerAsk {
  ASK_VOICE,           // the Voice page: its question, a press on Yes or No
  ASK_SOUND,           // a recording from the microphone
  ASK_REPORTS,         // what became of a reminder: Done, Snooze, missed
  ASK_HEARTBEAT,
  ASK_LAYOUT,
  ASK_REMINDERS,
  ASK_WIDGET_VALUES,
  ASK_BACKGROUNDS,     // the list of all the background pictures
  ASK_PICTURE,         // one background picture
  ASK_KINDS,           // how many kinds there are: not a kind
  ASK_NOTHING = -1
};

// Where one kind of request stands. It goes round: FREE, WANTED, OUT, ANSWERED, FREE.
enum AskState {
  ASK_IS_FREE,         // nobody wants one
  ASK_IS_WANTED,       // asked for, and waiting for its turn
  ASK_IS_OUT,          // on its way to the server
  ASK_IS_ANSWERED      // the answer is here, and waits to be taken
};

struct ServerJobs {
  AskState state[ASK_KINDS];
  bool voiceIsBusy;             // the Voice page is in a conversation (rule 5)
  bool somethingFinished;       // false until the first request has come back
  uint32_t lastFinishedAt;      // when the last request came back, on the board's clock
};

// How long the rest of rule 6 is
static const uint32_t REST_BETWEEN_REQUESTS_MS = 200;

void serverJobsClear(ServerJobs &jobs);

const char *askInWords(ServerAsk what);
bool aPersonWaitsFor(ServerAsk what);     // rule 2
bool isOnlyData(ServerAsk what);          // rules 4 and 5

// "I want this kind of request made." false: one of this kind is wanted, out or answered already,
// and has to be taken first.
bool wantIt(ServerJobs &jobs, ServerAsk what);

// The request to make now, or ASK_NOTHING. It does not change anything.
ServerAsk nextToAsk(const ServerJobs &jobs, uint32_t now);

// The three steps of a request that is made, in order
void itWentOut(ServerJobs &jobs, ServerAsk what);
void itCameBack(ServerJobs &jobs, ServerAsk what, uint32_t now);     // answered or failed: either way it is over
bool takeIt(ServerJobs &jobs, ServerAsk what);                       // true once, when its answer waits; the kind is free again

// Whether a heartbeat is due: so long after the last one came back. The server says how long
// in every answer; before the first heartbeat one is due at once.
bool heartbeatIsDue(bool oneCameBackAlready, uint32_t lastOneCameBackAt, uint32_t waitMs, uint32_t now);
