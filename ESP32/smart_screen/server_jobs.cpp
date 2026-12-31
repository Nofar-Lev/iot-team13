// server_jobs.cpp - see server_jobs.h

#include "server_jobs.h"

void serverJobsClear(ServerJobs &jobs) {
  for (int kind = 0; kind < ASK_KINDS; kind++) jobs.state[kind] = ASK_IS_FREE;
  jobs.voiceIsBusy = false;
  jobs.somethingFinished = false;
  jobs.lastFinishedAt = 0;
}

const char *askInWords(ServerAsk what) {
  switch (what) {
    case ASK_VOICE:         return "voice";
    case ASK_SOUND:         return "recording";
    case ASK_REPORTS:       return "reports";
    case ASK_HEARTBEAT:     return "heartbeat";
    case ASK_LAYOUT:        return "layout";
    case ASK_REMINDERS:     return "reminders";
    case ASK_WIDGET_VALUES: return "widget values";
    case ASK_BACKGROUNDS:   return "list of backgrounds";
    case ASK_PICTURE:       return "picture";
    default:                return "nothing";
  }
}

bool aPersonWaitsFor(ServerAsk what) {
  return what == ASK_VOICE || what == ASK_SOUND || what == ASK_REPORTS;
}

bool isOnlyData(ServerAsk what) {
  return what == ASK_LAYOUT || what == ASK_REMINDERS || what == ASK_WIDGET_VALUES
      || what == ASK_BACKGROUNDS || what == ASK_PICTURE;
}

static bool isAKind(ServerAsk what) {
  return what >= 0 && what < ASK_KINDS;
}

bool wantIt(ServerJobs &jobs, ServerAsk what) {
  if (!isAKind(what) || jobs.state[what] != ASK_IS_FREE) return false;
  jobs.state[what] = ASK_IS_WANTED;
  return true;
}

ServerAsk nextToAsk(const ServerJobs &jobs, uint32_t now) {
  for (int kind = 0; kind < ASK_KINDS; kind++) {
    if (jobs.state[kind] == ASK_IS_OUT) return ASK_NOTHING;                 // rule 1
  }
  // Subtraction of unsigned numbers stays right when the clock goes round to zero.
  bool theRestIsOver = !jobs.somethingFinished || now - jobs.lastFinishedAt >= REST_BETWEEN_REQUESTS_MS;

  for (int kind = 0; kind < ASK_KINDS; kind++) {                            // in the order of the rules
    ServerAsk what = (ServerAsk)kind;
    if (jobs.state[kind] != ASK_IS_WANTED) continue;
    if (aPersonWaitsFor(what)) return what;                                 // rule 2: at once
    if (!theRestIsOver) return ASK_NOTHING;                                 // rule 6: nothing later may pass it either
    if (isOnlyData(what) && jobs.voiceIsBusy) continue;                     // rule 5
    return what;                                                            // rules 3 and 4
  }
  return ASK_NOTHING;
}

void itWentOut(ServerJobs &jobs, ServerAsk what) {
  if (isAKind(what) && jobs.state[what] == ASK_IS_WANTED) jobs.state[what] = ASK_IS_OUT;
}

void itCameBack(ServerJobs &jobs, ServerAsk what, uint32_t now) {
  if (!isAKind(what) || jobs.state[what] != ASK_IS_OUT) return;
  jobs.state[what] = ASK_IS_ANSWERED;
  jobs.somethingFinished = true;
  jobs.lastFinishedAt = now;
}

bool takeIt(ServerJobs &jobs, ServerAsk what) {
  if (!isAKind(what) || jobs.state[what] != ASK_IS_ANSWERED) return false;
  jobs.state[what] = ASK_IS_FREE;
  return true;
}

bool heartbeatIsDue(bool oneCameBackAlready, uint32_t lastOneCameBackAt, uint32_t waitMs, uint32_t now) {
  return !oneCameBackAlready || now - lastOneCameBackAt >= waitMs;
}
