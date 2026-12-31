// server_connection.cpp - see server_connection.h

#include "server_connection.h"
#include <Arduino.h>
#include <errno.h>
#include <esp_heap_caps.h>
#include "secrets.h"

static const char *DEVICE_HEADER = "X-Smart-Screen-Device";

// However the bytes come, a whole answer may take this long and no longer
static const uint32_t WHOLE_ANSWER_MS = 15000;

// A secure connection asks for two pieces of the chip's inner memory of about this size: one
// for what it sends and one for what it receives.
static const size_t PIECE_OF_A_SECURE_CONNECTION = 16800;

// For the Serial Monitor: is there room for those two pieces at this moment? It asks for them
// and gives them straight back. Said at the first request, and then only when the answer has
// changed, so the moment at which the room is lost, or comes back, is one line in the text.
// (The largest free piece alone does not tell: it was the same before the requests began to
// fail and after. What fails is the second piece.)
// It is right only if the request before has let go of its connection: closeToServer().
static void sayWhetherThereIsRoomForAConnection() {
  void *first = heap_caps_malloc(PIECE_OF_A_SECURE_CONNECTION, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
  void *second = first ? heap_caps_malloc(PIECE_OF_A_SECURE_CONNECTION, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT) : nullptr;
  int found = (first ? 1 : 0) + (second ? 1 : 0);
  if (second) heap_caps_free(second);
  if (first) heap_caps_free(first);

  static int foundLastTime = -1;
  if (found == foundLastTime) return;
  foundLastTime = found;
  multi_heap_info_t inside;
  heap_caps_get_info(&inside, MALLOC_CAP_INTERNAL);
  Serial.printf("  room for a secure connection (two pieces of %u bytes inside the chip): %s. "
                "Inside the chip: %u bytes free in %u pieces, the largest %u\n",
                (unsigned)PIECE_OF_A_SECURE_CONNECTION,
                found == 2 ? "BOTH ARE THERE" : found == 1 ? "ONLY ONE IS THERE: this request may fail" : "NEITHER IS THERE: this request may fail",
                (unsigned)inside.total_free_bytes, (unsigned)inside.free_blocks, (unsigned)inside.largest_free_block);
}

bool openToServer(HTTPClient &http, NetworkClientSecure &connection, const String &path) {
  if (SERVER_DEBUG) sayWhetherThereIsRoomForAConnection();
  connection.setInsecure();                      // as http.begin(address) alone does: the server's certificate is not checked
  if (!http.begin(connection, String(SERVER_ADDRESS) + path)) return false;
  http.addHeader(DEVICE_HEADER, "yes");
  return true;
}

void closeToServer(HTTPClient &http, NetworkClientSecure &connection) {
  http.end();
  connection.stop();                             // gives back the connection's memory now
}

void sayWhyItFailed(NetworkClientSecure &connection, const char *who, int status) {
  if (status >= 0) return;
  char itSays[100] = "";
  int itsCode = connection.lastError(itSays, sizeof(itSays));
  Serial.printf("  [%s] failed (%d). The secure connection says: \"%s\" (%d), errno %d. "
                "Memory inside the chip: %u free, the largest piece %u. Memory outside it (PSRAM): %u free, the largest piece %u\n",
                who, status, itSays, itsCode, errno,
                (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL), (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL),
                (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM), (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_SPIRAM));
}

// The connection of a request, as the reader wants it: something that hands over what has
// arrived, and never waits.
class ConnectionAsSource : public AnswerSource {
 public:
  explicit ConnectionAsSource(NetworkClient *connection) : connection(connection) {}
  int takeWhatArrived(uint8_t *into, size_t most) override {
    return connection ? connection->read(into, most) : -1;      // below 1: nothing has arrived yet
  }
  bool isOpen() override {
    return connection && connection->connected();
  }
 private:
  NetworkClient *connection;
};

static uint32_t nowMs() { return millis(); }
static void sleepMs(uint32_t ms) { delay(ms); }                 // lets every other task run meanwhile
static const AnswerClock THE_BOARDS_CLOCK = {nowMs, sleepMs};

static void say(const char *who, AnswerRead how, size_t got, size_t length, uint32_t tookMs) {
  if (how != ANSWER_WHOLE) {
    Serial.printf("  [%s] the answer was not read: %s (%u of %u bytes, after %lu ms)\n", who, answerReadInWords(how),
                  (unsigned)got, (unsigned)length, (unsigned long)tookMs);
  } else if (SERVER_DEBUG && tookMs > 300) {                    // only the ones that had to wait
    Serial.printf("  [%s] the answer of %u bytes was waited for: %lu ms, sleeping\n", who, (unsigned)length,
                  (unsigned long)tookMs);
  }
}

AnswerRead readAnswerOf(HTTPClient &http, uint8_t *into, size_t length, size_t &got, uint32_t quietMs, const char *who) {
  ConnectionAsSource source(http.getStreamPtr());
  AnswerLimits limits = {quietMs, WHOLE_ANSWER_MS};
  uint32_t startedAt = millis();
  AnswerRead how = readAnswer(source, into, length, limits, THE_BOARDS_CLOCK, got);
  say(who, how, got, length, millis() - startedAt);
  return how;
}

AnswerRead readAnswerOf(HTTPClient &http, std::string &text, uint32_t quietMs, const char *who) {
  int length = http.getSize();
  if (length < 0) {
    // The server did not say how long the answer is. Ours always does; if this is ever seen,
    // the answer is read the library's way, which works and may wait without sleeping.
    Serial.printf("  [%s] the server gave no length for its answer: read the library's way\n", who);
    text = http.getString().c_str();
    return ANSWER_WHOLE;
  }
  ConnectionAsSource source(http.getStreamPtr());
  AnswerLimits limits = {quietMs, WHOLE_ANSWER_MS};
  uint32_t startedAt = millis();
  AnswerRead how = readAnswerAsText(source, (size_t)length, limits, THE_BOARDS_CLOCK, text);
  say(who, how, text.size(), (size_t)length, millis() - startedAt);
  return how;
}
