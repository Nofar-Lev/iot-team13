// voice_mic.cpp - see voice_mic.h

#include "voice_mic.h"
#include <Arduino.h>
#include <ESP_I2S.h>
#include <atomic>
#include "voice_net.h"

// On P2, so that the clock unit (P3: IO17, IO18) and the DHT11 (P1 RX: GPIO44) stay connected too.
// Not GPIO5 (it reads the battery) and not GPIO46 (a strapping pin). VDD to 3V3, GND to GND, L/R to GND,
// on the breadboard: P2 has no power pins.
static const int MIC_SCK = 6, MIC_WS = 7, MIC_SD = 15;

static const int MIC_RATE      = 16000;                          // samples a second
static const int MOST_SAMPLES  = MIC_RATE * VOICE_MOST_SECONDS;  // 2 bytes each: 480 KB, in the PSRAM
static const int LEAST_SAMPLES = MIC_RATE / 2;                   // shorter is a tap by mistake
static const int THROW_AWAY    = MIC_RATE / 10;                  // old sound that still waits in the driver
static const int SENT_LOUDNESS = 20000;                          // the loudest moment, of 32767
static const int MOST_LOUDER   = 60;
static const int FRAMES        = 320;                            // 20 ms
static const int HEADER_BYTES  = 44;                             // what a WAV file begins with
static const uint32_t LONGEST_HOLD_MS = 10000;

static I2SClass mic;
static int32_t  frames[FRAMES * 2];      // a left and a right sample each
static uint8_t *file = nullptr;          // the WAV file: its header, and then the recording
static int16_t *recording = nullptr;
static TaskHandle_t task = nullptr;

// Whose turn it is. The task has the recording while the state is MIC_RECORDING, and the main
// loop has it otherwise. So the task changes the state last, when it has finished with it.
static std::atomic<int>  state{MIC_NONE};
static std::atomic<bool> finish{false}, cancel{false}, maySend{false};
static int recorded = 0;
static const char *problem = nullptr;

// Takes the constant part out that the microphone adds, and makes a quiet voice louder.
static void clean() {
  int64_t sum = 0;
  for (int i = 0; i < recorded; i++) sum += recording[i];
  int average = sum / recorded, loudest = 0;
  for (int i = 0; i < recorded; i++) loudest = max(loudest, abs(recording[i] - average));
  Serial.printf("[mic] %.1f seconds, loudest sample %d of 32767\n", (float)recorded / MIC_RATE, loudest);
  if (loudest == 0) { problem = "No sound came from the microphone. Check its wires."; return; }
  float louder = min((float)SENT_LOUDNESS / loudest, (float)MOST_LOUDER);
  for (int i = 0; i < recorded; i++) recording[i] = constrain((int)((recording[i] - average) * louder), -32767, 32767);
}

static void recordOnce() {
  int toThrowAway = THROW_AWAY;
  while (!finish.load() && !cancel.load() && recorded < MOST_SAMPLES) {
    int count = mic.readBytes((char *)frames, sizeof(frames)) / (2 * sizeof(int32_t));
    if (count == 0) { problem = "The microphone does not answer."; return; }
    if (toThrowAway > 0) { toThrowAway -= count; continue; }
    // The left side (L/R is on GND). 24 bits in a slot of 32: the sound is in the upper ones.
    for (int i = 0; i < count && recorded < MOST_SAMPLES; i++) recording[recorded++] = frames[i * 2] >> 16;
  }
  if (cancel.load()) { Serial.println("[mic] thrown away"); return; }
  if (recorded < LEAST_SAMPLES) { problem = "That was too short. Tap, speak, and tap again."; return; }
  clean();
}

static void putNumber(int at, uint32_t number, int bytes) {
  for (int i = 0; i < bytes; i++) file[at + i] = number >> (8 * i);   // the small end first
}

// A WAV file says first what is in it: 1 channel, 16 bits, 16000 samples a second.
static void writeTheHeader() {
  uint32_t bytes = recorded * sizeof(int16_t);
  memcpy(file, "RIFF....WAVEfmt ", 16);
  putNumber(4, HEADER_BYTES - 8 + bytes, 4);
  putNumber(16, 16, 4);                 // the size of this part
  putNumber(20, 1, 2);                  // plain numbers, not compressed
  putNumber(22, 1, 2);
  putNumber(24, MIC_RATE, 4);
  putNumber(28, MIC_RATE * 2, 4);       // bytes a second
  putNumber(32, 2, 2);                  // bytes a sample
  putNumber(34, 16, 2);
  memcpy(file + 36, "data", 4);
  putNumber(40, bytes, 4);
}

static void send() {
  // "I am listening" must reach the server before the recording does. After it, it would replace it.
  uint32_t since = millis();
  while (!maySend.load() && millis() - since < LONGEST_HOLD_MS) delay(10);
  writeTheHeader();
  int status = voiceNetSendSound(file, HEADER_BYTES + recorded * sizeof(int16_t));
  if (status == 200) return;            // also when Gemini did not answer: the conversation says so
  if (status == 404) problem = "This server cannot listen yet. It needs the new version.";
  else if (status < 0) problem = "The server did not answer. Please try again.";
  else problem = "The server did not accept the recording.";
}

static void inTheBackground(void *) {
  for (;;) {
    ulTaskNotifyTake(pdTRUE, portMAX_DELAY);   // sleeps here until the button is tapped
    if (state.load() != MIC_RECORDING) continue;
    recordOnce();
    if (!cancel.load() && !problem) {
      state.store(MIC_SENDING);
      send();
    }
    state.store(MIC_READY);
  }
}

void voiceMicBegin() {
  mic.setPins(MIC_SCK, MIC_WS, -1, MIC_SD);
  if (!mic.begin(I2S_MODE_STD, MIC_RATE, I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_STEREO)) {
    Serial.println("Problem: the microphone's I2S did not start");
    return;
  }
  file = (uint8_t *)ps_malloc(HEADER_BYTES + MOST_SAMPLES * sizeof(int16_t));
  recording = (int16_t *)(file + HEADER_BYTES);
  // 12 KB of stack, because this task also sends
  if (!file || xTaskCreatePinnedToCore(inTheBackground, "voice_mic", 12288, nullptr, 2, &task, 0) != pdPASS) {
    Serial.println("Problem: no memory for the microphone");
    return;
  }
  state.store(MIC_READY);
  Serial.printf("Microphone: SCK %d, WS %d, SD %d\n", MIC_SCK, MIC_WS, MIC_SD);
}

MicState voiceMicState() { return (MicState)state.load(); }

bool voiceMicStart() {
  if (state.load() != MIC_READY) return false;
  recorded = 0;
  problem = nullptr;
  finish.store(false);
  cancel.store(false);
  maySend.store(false);
  state.store(MIC_RECORDING);
  xTaskNotifyGive(task);
  return true;
}

void voiceMicFinish() { finish.store(true); }
void voiceMicCancel() { cancel.store(true); }    // the task sees it within 20 ms
void voiceMicMaySend() { maySend.store(true); }

const char *voiceMicProblem() { return state.load() == MIC_READY ? problem : nullptr; }
