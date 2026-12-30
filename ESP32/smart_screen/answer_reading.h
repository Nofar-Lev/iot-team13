// answer_reading.h
// Reading the server's answer by sleeping while it waits, with a limit of time.
//
// Why this is not left to the library: HTTPClient::getString() waits for the rest of an answer
// in a loop that never sleeps and never gives up. An answer that arrives in two pieces, with
// the second one late, kept the heartbeat's task going round for seconds, the chip's idle task
// never got its turn, and the watchdog restarted the device: twenty times in 37 minutes
// (Documentation/the_device_glitches.md). Here a wait is a sleep, and it has an end.
//
// Nothing in this file knows the network or the board: it is handed something that gives bytes,
// a clock, and a way to sleep. On the board those are the connection and the board's own; on a
// computer a test hands it stand-ins, and an answer that comes late or never.

#pragma once
#include <stddef.h>
#include <stdint.h>
#include <string>

// What hands over the bytes of an answer as they arrive
class AnswerSource {
 public:
  virtual ~AnswerSource() {}
  // Up to `most` bytes that have arrived, copied to `into`. 0 or less: nothing has arrived yet.
  // It must never wait: waiting is the reader's part.
  virtual int takeWhatArrived(uint8_t *into, size_t most) = 0;
  // false: the other side has closed the connection, or it broke
  virtual bool isOpen() = 0;
};

// How the reader tells the time and sleeps
struct AnswerClock {
  uint32_t (*nowMs)();
  void (*sleepMs)(uint32_t ms);
};

struct AnswerLimits {
  uint32_t quietMs;   // no byte at all for so long: give up
  uint32_t wholeMs;   // the whole answer may take so long, however the bytes trickle in
};

enum AnswerRead {
  ANSWER_WHOLE,       // every byte is here
  ANSWER_TOO_SLOW,    // a limit of time passed
  ANSWER_CUT_OFF      // the connection ended before the last byte
};

// For the Serial Monitor
const char *answerReadInWords(AnswerRead how);

// Reads `length` bytes into `into`, which has room for them. `got` says how many arrived,
// whatever the outcome. Between two tries that brought nothing it sleeps; it never spins.
AnswerRead readAnswer(AnswerSource &from, uint8_t *into, size_t length, const AnswerLimits &limits,
                      const AnswerClock &clock, size_t &got);

// The same, into a text: for the answers that are JSON. On anything but ANSWER_WHOLE the text
// holds what did arrive.
AnswerRead readAnswerAsText(AnswerSource &from, size_t length, const AnswerLimits &limits,
                            const AnswerClock &clock, std::string &text);
