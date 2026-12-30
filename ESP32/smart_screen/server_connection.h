// server_connection.h
// What every request to the server has in common, whoever makes it: the heartbeat, the Voice
// page, the layout, the reminders, the reports, a picture.
//
//   - It says that it is the device's. The server takes any such request as a sign that the
//     device is there, not only a heartbeat (Documentation/server_api_for_the_device.md).
//   - Its answer is read by sleeping while it waits, with a limit of time (answer_reading.h),
//     and never with the library's getString(), which waits without sleeping and restarted the
//     device.

#pragma once
#include <HTTPClient.h>
#include <string>
#include "answer_reading.h"

// 1: every request says on the Serial Monitor how its answer was read. For the first runs on
// the board. 0: only what went wrong is said.
#define SERVER_DEBUG 1

// After begin(), before GET or POST: marks the request as the device's own
void sayItIsTheDevice(HTTPClient &http);

// After GET or POST gave a status above 0: the answer's text.
// quietMs: no byte for so long, and it gives up. who: for the Serial Monitor ("heartbeat", ...).
// On anything but ANSWER_WHOLE the text holds what did arrive.
AnswerRead readAnswerOf(HTTPClient &http, std::string &text, uint32_t quietMs, const char *who);

// The same for an answer that is not text (a picture), into `into`, which has room for
// `length` bytes: the length the server gave, from http.getSize().
AnswerRead readAnswerOf(HTTPClient &http, uint8_t *into, size_t length, size_t &got, uint32_t quietMs, const char *who);
