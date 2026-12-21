/*
 * ============================================================
 *  Hardware test - INMP441 microphone (I2S)
 *  Board: Guition JC3248W535C. Project: Group 13.
 * ============================================================
 *  Environment: as in board_test.ino (USB CDC On Boot: Enabled, PSRAM: OPI PSRAM).
 *  Library: ESP_I2S (built into the esp32 core 3.x, nothing to install).
 *
 *  Wiring, with the USB cable UNPLUGGED. Choose one with WIRING below:
 *
 *    INMP441     WIRING 1 (for this test)     WIRING 2 (for the project, needs a P2 cable)
 *    VDD         P3 3V3  - never 5V           P3 3V3  - never 5V
 *    GND         P3 GND                       P3 GND
 *    L/R         P3 GND                       P3 GND
 *    SCK         P3 IO17                      P2 IO7
 *    WS          P3 IO18                      P2 IO15
 *    SD          P1 RX (GPIO44)               P2 IO16
 *
 *  WIRING 1 uses the pins of the clock (DS3231) and of the DHT11. Take BOTH off first: two
 *  parts on one wire can damage each other.
 *
 *  STEPS
 *  1. Open the Serial Monitor at 115200. Keep quiet, then speak at 30 cm, then clap.
 *  2. Type r and press Enter. Speak for 3 seconds. The board plays it back on its speaker.
 *
 *  PASS if: the bar is short when it is quiet and grows when you speak, only one side (left)
 *  has sound, and the recording can be understood.
 */

#include <ESP_I2S.h>

#define WIRING 1

#if WIRING == 1
  #define MIC_SCK 17
  #define MIC_WS  18
  #define MIC_SD  44
#else
  #define MIC_SCK 7
  #define MIC_WS  15
  #define MIC_SD  16
#endif

// The board's own speaker (speaker_test.ino)
#define I2S_BCLK 42
#define I2S_LRC  2
#define I2S_DOUT 41

#define SAMPLE_RATE    16000
#define RECORD_SECONDS 3
#define PLAY_LOUDNESS  3000     // the loudest moment when it is played back, of 32767. Was 20000: too loud
#define FRAMES         800      // 50 ms: a left and a right sample each

I2SClass mic, speaker;
bool micOK = false, speakerOK = false;
int32_t frames[FRAMES * 2];

// Reads 50 ms. The microphone sends 24 bits in a slot of 32: the sound is in the upper ones.
int readFrames() {
  size_t bytes = mic.readBytes((char *)frames, sizeof(frames));
  return bytes / (2 * sizeof(int32_t));
}

// How loud one side is, 0 to 32767, without the constant part that the microphone adds
int loudness(int count, int side) {
  if (count == 0) return 0;
  int64_t sum = 0;
  for (int i = 0; i < count; i++) sum += frames[i * 2 + side] >> 16;
  int average = sum / count;
  uint64_t squares = 0;
  for (int i = 0; i < count; i++) {
    int64_t sample = (frames[i * 2 + side] >> 16) - average;
    squares += sample * sample;
  }
  return sqrt((double)squares / count);
}

void printLevel() {
  int count = readFrames();
  if (count == 0) { Serial.println("No data from the I2S driver"); delay(500); return; }
  int left = loudness(count, 0), right = loudness(count, 1);
  static int loudest = 0, lines = 0;
  if (max(left, right) > loudest) loudest = max(left, right);
  if (++lines % 4) return;                     // 5 lines a second are enough to read

  // Each # is twice as loud as the one before
  char bar[17] = "";
  for (int level = loudest, n = 0; level > 0 && n < 16; level /= 2) { bar[n++] = '#'; bar[n] = 0; }
  Serial.printf("left %5d   right %5d   %s\n", left, right, bar);
  if (left == 0 && right == 0) {
    Serial.println("  Only zeros: check VDD, GND and SD. Is SD on the pin that WIRING says?");
  }
  loudest = 0;
}

void recordAndPlay() {
  int total = SAMPLE_RATE * RECORD_SECONDS;
  int16_t *recording = (int16_t *)ps_malloc(total * sizeof(int16_t));
  if (!recording) { Serial.println("Problem: no memory (is PSRAM on?)"); return; }

  Serial.printf("SPEAK NOW (%d seconds)...\n", RECORD_SECONDS);
  int done = 0, side = -1, loudest = 1;
  while (done < total) {
    int count = readFrames();
    if (count == 0) { Serial.println("Problem: no data from the microphone"); free(recording); return; }
    if (side < 0) side = loudness(count, 1) > loudness(count, 0) ? 1 : 0;
    for (int i = 0; i < count && done < total; i++) recording[done++] = frames[i * 2 + side] >> 16;
  }

  // Take the constant part out, and bring the loudest moment to PLAY_LOUDNESS
  int64_t sum = 0;
  for (int i = 0; i < total; i++) sum += recording[i];
  int average = sum / total;
  for (int i = 0; i < total; i++) loudest = max(loudest, abs(recording[i] - average));
  float louder = min((float)PLAY_LOUDNESS / loudest, 60.0f);
  for (int i = 0; i < total; i++) recording[i] = constrain((int)((recording[i] - average) * louder), -32767, 32767);
  Serial.printf("Recorded. Loudest sample %d of 32767, played back at %.1f times that. Playing...\n", loudest, louder);

  if (speakerOK) {
    speaker.write((uint8_t *)recording, total * sizeof(int16_t));
    static int16_t silence[1600] = {0};                       // or the last sound repeats
    for (int i = 0; i < 3; i++) speaker.write((uint8_t *)silence, sizeof(silence));
  }
  free(recording);
  Serial.println("Finished. Type r to record again.");
}

void setup() {
  Serial.begin(115200);
  delay(1500);
  Serial.printf("\n===== INMP441 test: SCK %d, WS %d, SD %d =====\n", MIC_SCK, MIC_WS, MIC_SD);

  // Both sides are read, so that a wrong L/R wire is seen and does not look like a dead part
  mic.setPins(MIC_SCK, MIC_WS, -1, MIC_SD);
  micOK = mic.begin(I2S_MODE_STD, SAMPLE_RATE, I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_STEREO);
  if (!micOK) Serial.println("Problem: the microphone's I2S did not start");

  speaker.setPins(I2S_BCLK, I2S_LRC, I2S_DOUT);
  speakerOK = speaker.begin(I2S_MODE_STD, SAMPLE_RATE, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_MONO);
  if (!speakerOK) Serial.println("Problem: the speaker's I2S did not start");
  Serial.println("Type r and press Enter to record 3 seconds and hear them.");
}

void loop() {
  if (!micOK) { delay(1000); return; }
  if (Serial.available()) {
    char c = Serial.read();
    if (c == 'r' || c == 'R') recordAndPlay();
  }
  printLevel();
}
