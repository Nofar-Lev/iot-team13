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
#include <NetworkClientSecure.h>
#include <string>
#include "answer_reading.h"

// 1: every request says on the Serial Monitor how its answer was read. For the first runs on
// the board. 0: only what went wrong is said.
#define SERVER_DEBUG 1

// Opens a request to an address inside the app ("api/device/heartbeat"), on a secure connection
// of the caller's, and marks it as the device's own. false: the address could not be opened.
// `connection` has to be declared before `http`: http lets go of it when it goes away.
bool openToServer(HTTPClient &http, NetworkClientSecure &connection, const String &path);

// When a request is over: lets go of its secure connection, and of the memory that it holds
// inside the chip. To be called BEFORE the turn is given to the next request. The library's
// http.end() alone leaves the connection open "for reuse"; it would be closed only when the
// function that made the request is left, which is after the turn was given: for a moment the
// memory of two connections was held.
void closeToServer(HTTPClient &http, NetworkClientSecure &connection);

// After a request whose status is below 0 (no connection, or no answer): says on the Serial
// Monitor what the secure connection and the chip's memory have to say about it. A connection
// that cannot be made for lack of memory looks like any other from outside; this tells them apart.
void sayWhyItFailed(NetworkClientSecure &connection, const char *who, int status);

// After GET or POST gave a status above 0: the answer's text.
// quietMs: no byte for so long, and it gives up. who: for the Serial Monitor ("heartbeat", ...).
// On anything but ANSWER_WHOLE the text holds what did arrive.
AnswerRead readAnswerOf(HTTPClient &http, std::string &text, uint32_t quietMs, const char *who);

// The same for an answer that is not text (a picture), into `into`, which has room for
// `length` bytes: the length the server gave, from http.getSize().
AnswerRead readAnswerOf(HTTPClient &http, uint8_t *into, size_t length, size_t &got, uint32_t quietMs, const char *who);
