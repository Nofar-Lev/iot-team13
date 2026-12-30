// answer_reading.cpp - see answer_reading.h

#include "answer_reading.h"

// How long one sleep is, while nothing arrives. Short enough that an answer is not noticeably
// later for it, long enough that every other task gets its turn many times a second.
static const uint32_t ONE_SLEEP_MS = 5;

const char *answerReadInWords(AnswerRead how) {
  switch (how) {
    case ANSWER_WHOLE:    return "whole";
    case ANSWER_TOO_SLOW: return "too slow: a limit of time passed";
    case ANSWER_CUT_OFF:  return "cut off: the connection ended before the last byte";
  }
  return "?";
}

AnswerRead readAnswer(AnswerSource &from, uint8_t *into, size_t length, const AnswerLimits &limits,
                      const AnswerClock &clock, size_t &got) {
  got = 0;
  const uint32_t startedAt = clock.nowMs();
  uint32_t lastByteAt = startedAt;

  while (got < length) {
    int arrived = from.takeWhatArrived(into + got, length - got);
    if (arrived > 0) {
      got += (size_t)arrived;
      lastByteAt = clock.nowMs();
      continue;                                   // there may be more waiting already
    }

    // Nothing this time. A connection that has ended may still hold bytes that arrived before
    // it did: one more look, and then it is over.
    if (!from.isOpen()) {
      arrived = from.takeWhatArrived(into + got, length - got);
      if (arrived <= 0) return ANSWER_CUT_OFF;
      got += (size_t)arrived;
      lastByteAt = clock.nowMs();
      continue;
    }

    // Subtraction of unsigned numbers stays right when the clock goes round to zero.
    const uint32_t now = clock.nowMs();
    if (now - lastByteAt >= limits.quietMs) return ANSWER_TOO_SLOW;
    if (now - startedAt >= limits.wholeMs) return ANSWER_TOO_SLOW;
    clock.sleepMs(ONE_SLEEP_MS);                  // the wait: everything else runs meanwhile
  }
  return ANSWER_WHOLE;
}

AnswerRead readAnswerAsText(AnswerSource &from, size_t length, const AnswerLimits &limits,
                            const AnswerClock &clock, std::string &text) {
  text.assign(length, '\0');
  size_t got = 0;
  AnswerRead how = readAnswer(from, length ? (uint8_t *)&text[0] : nullptr, length, limits, clock, got);
  text.resize(got);
  return how;
}
