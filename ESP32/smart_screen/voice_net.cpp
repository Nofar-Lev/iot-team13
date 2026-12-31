// voice_net.cpp - see voice_net.h

#include "voice_net.h"
#include <Arduino.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include <atomic>
#include <esp_heap_caps.h>
#include "secrets.h"
#include "server_connection.h"   // the device's header, and reading an answer by sleeping

static SemaphoreHandle_t serverTurn = nullptr;   // one request to the server at a time

void serverTurnTake() { if (serverTurn) xSemaphoreTake(serverTurn, portMAX_DELAY); }
void serverTurnGive() { if (serverTurn) xSemaphoreGive(serverTurn); }

// How long to wait for the connection, and then for the answer.
// A question for news is cheap to repeat, so it gives up soon. If several are lost in a row, the
// network may be slow and not broken: then it waits longer. A press, or a heartbeat, always gets
// the longer time: the server may have received it already.
static const int SHORT_WAIT_MS = 1000;
static const int LONG_CONNECT_MS = 3000, LONG_ANSWER_MS = 4000;
static const int LOST_BEFORE_LONG_WAIT = 3;
// The server answers a recording when Gemini has written it down (15 s at most) and understood it (10 s)
static const int SOUND_ANSWER_MS = 30000;
// Our own status, next to the library's negative ones: the server answered, and its answer did
// not arrive whole in time.
static const int ANSWER_NOT_WHOLE = -20;

// Who may touch the request and the answer of a line. Only one side at a time, so nothing is ever
// read while the other core is writing it:
//   FREE and ANSWERED: the main loop        ASKED: the background task
enum Turn { FREE, ASKED, ANSWERED };

struct Line {
  const char *name;
  std::atomic<int> turn{FREE};
  std::string method, path, body, answer;
  int status = 0;
  int lostInARow = 0;
  unsigned long tookMs = 0;
  TaskHandle_t task = nullptr;
  explicit Line(const char *newName) : name(newName) {}
};

static Line voiceLine("voice"), heartbeatLine("heartbeat");

static void makeTheRequest(Line &line) {
  line.answer.clear();
  if (WiFi.status() != WL_CONNECTED) { line.status = -1; return; }
  bool isShort = line.method == "GET" && line.lostInARow < LOST_BEFORE_LONG_WAIT;
  serverTurnTake();
  NetworkClientSecure connection;              // before http: http lets go of it when it goes away
  HTTPClient http;
  http.setConnectTimeout(isShort ? SHORT_WAIT_MS : LONG_CONNECT_MS);
  http.setTimeout(isShort ? SHORT_WAIT_MS : LONG_ANSWER_MS);
  if (!openToServer(http, connection, line.path.c_str())) { line.status = -1000; serverTurnGive(); return; }
  if (line.method == "POST") {
    http.addHeader("Content-Type", "application/json");
    line.status = http.POST((uint8_t *)line.body.data(), line.body.size());
  } else {
    line.status = http.GET();
  }
  // The answer is read by sleeping while it waits, and with a limit of time. The library's
  // getString() waited for the rest of a long answer without sleeping: the chip's idle task
  // got no turn, and the watchdog restarted the device (Documentation/the_device_glitches.md).
  if (line.status > 0) {
    uint32_t quietMs = isShort ? SHORT_WAIT_MS : LONG_ANSWER_MS;
    if (readAnswerOf(http, line.answer, quietMs, line.name) != ANSWER_WHOLE) {
      line.status = ANSWER_NOT_WHOLE;          // as a request that failed: the caller tries again
      line.answer.clear();
    }
  }
  sayWhyItFailed(connection, line.name, line.status);
  closeToServer(http, connection);             // before the turn is given: its memory is free for the next
  serverTurnGive();
}

static void inTheBackground(void *which) {
  Line &line = *(Line *)which;
  for (;;) {
    ulTaskNotifyTake(pdTRUE, portMAX_DELAY);   // sleeps here until there is a request
    if (line.turn.load() != ASKED) continue;
    uint32_t startedAt = millis();
    makeTheRequest(line);
    line.tookMs = millis() - startedAt;
    line.lostInARow = line.status > 0 ? 0 : line.lostInARow + 1;
    // The many quiet questions are not printed, only what was pressed, what failed and what was slow.
    // (The main program prints the heartbeat.)
    if (&line == &voiceLine && (line.method == "POST" || line.status != 200 || line.tookMs > 500)) {
      Serial.printf("[%s] %s %s -> %d in %lu ms (lost in a row: %d, Wi-Fi signal %d dBm, largest free block %u)\n", line.name,
                    line.method.c_str(), line.path.c_str(), line.status, line.tookMs, line.lostInARow, (int)WiFi.RSSI(),
                    (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL));
    }
    line.turn.store(ANSWERED);
  }
}

static bool start(Line &line, const char *method, const char *path, const std::string &body) {
  if (!line.task || line.turn.load() != FREE) return false;
  line.method = method;
  line.path = path;
  line.body = body;
  line.turn.store(ASKED);
  xTaskNotifyGive(line.task);
  return true;
}

static bool takeTheAnswer(Line &line, int &status, std::string &answer, unsigned long &tookMs) {
  if (line.turn.load() != ANSWERED) return false;
  status = line.status;
  tookMs = line.tookMs;
  answer.swap(line.answer);
  line.turn.store(FREE);
  return true;
}

void voiceNetBegin() {
  serverTurn = xSemaphoreCreateMutex();
  // Core 0, where the Wi-Fi works too. loop() is on core 1. 12 KB are enough for https.
  for (Line *line : {&voiceLine, &heartbeatLine}) {
    if (xTaskCreatePinnedToCore(inTheBackground, line->name, 12288, line, 1, &line->task, 0) != pdPASS) {
      line->task = nullptr;
      Serial.printf("Problem: no memory for the background task \"%s\"\n", line->name);
    }
  }
}

bool voiceNetStart(const char *method, const char *path, const std::string &body) {
  return start(voiceLine, method, path, body);
}

bool voiceNetAnswer(int &status, std::string &answer) {
  unsigned long tookMs;
  return takeTheAnswer(voiceLine, status, answer, tookMs);
}

int voiceNetSendSound(uint8_t *file, size_t bytes) {
  if (WiFi.status() != WL_CONNECTED) return -1;
  uint32_t startedAt = millis();
  serverTurnTake();
  NetworkClientSecure connection;              // before http: http lets go of it when it goes away
  HTTPClient http;
  http.setConnectTimeout(LONG_CONNECT_MS);
  http.setTimeout(SOUND_ANSWER_MS);
  if (!openToServer(http, connection, "api/assistant/sound")) { serverTurnGive(); return -1000; }
  http.addHeader("Content-Type", "audio/wav");
  int status = http.POST(file, bytes);
  std::string whatIsWrong;                     // the server says it in a sentence
  if (status > 0 && status != 200) readAnswerOf(http, whatIsWrong, LONG_ANSWER_MS, "mic");
  String answer = whatIsWrong.c_str();
  sayWhyItFailed(connection, "mic", status);
  closeToServer(http, connection);
  serverTurnGive();
  Serial.printf("[mic] sent %u KB -> %d in %lu ms %s\n", (unsigned)(bytes / 1024), status,
                (unsigned long)(millis() - startedAt), answer.substring(0, 150).c_str());
  return status;
}

bool heartbeatStart(const std::string &body) {
  return start(heartbeatLine, "POST", "api/device/heartbeat", body);
}

bool heartbeatAnswer(int &status, std::string &answer, unsigned long &tookMs) {
  return takeTheAnswer(heartbeatLine, status, answer, tookMs);
}