// voice_net.h
// Requests to the server that are made in the background.
//
// A request can take from 20 milliseconds to some seconds. While the main loop waits for one, the
// screen does not draw and does not feel a finger. The chip has two cores: loop() runs on one,
// and the requests here run on the other.
//
// There are two lines to the server, each with a task of its own, so that a slow request on one
// never holds up the other: the Voice page's, and the heartbeat's. On each, one request at a time:
//
//   ...Start(...)    hands the request over, and comes back at once. false: one is on its way
//   ...Answer(...)   false until the answer is here; then true, once. status below 0: not reached

#pragma once
#include <stddef.h>
#include <stdint.h>
#include <string>

//void voiceNetBegin();   // once, in setup()

void voiceNetBegin();   // once, in setup()

// Only one request to the server at a time, from anywhere in the program: the chip has memory for
// one secure (https) connection at a time, and a second one at the same moment fails at once (-1).
// Every request takes the turn first, and gives it back when it has finished.
void serverTurnTake();
void serverTurnGive();

bool voiceNetStart(const char *method, const char *path, const std::string &body);
bool voiceNetAnswer(int &status, std::string &answer);

// Sends a recording, and waits until it was understood. Only for the microphone's own task. Its status
int voiceNetSendSound(uint8_t *file, size_t bytes);

bool heartbeatStart(const std::string &body);
bool heartbeatAnswer(int &status, std::string &answer, unsigned long &tookMs);
