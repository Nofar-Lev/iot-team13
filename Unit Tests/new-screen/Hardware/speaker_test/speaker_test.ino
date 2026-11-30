/*
 * ============================================================
 *  Test 6 - Speaker test: JC3248W535C built-in speaker output (I2S)
 *  Project: Configurable Ambient Reminder & Info Display - Group 13
 * ============================================================
 *  Environment: same as board_test.ino.
 *  Library: ESP_I2S (built into the esp32 core 3.x, nothing to install).
 *  I2S pins on this board: BCLK 42, LRC (WS) 2, DOUT 41.
 *
 *  STEPS
 *  1. 1 kHz tone for 2 seconds.
 *  2. The same tone at low, medium and high volume.
 *  3. Reminder alert chime, 3 times.
 *  4. Short confirmation tone (the "Done" sound).
 *  5. 5 seconds of silence: listen for hum or noise.
 *
 *  PASS if: every sound is clear with no crackling, the volume levels are
 *  different, the chime is heard from 3 meters away, the confirmation tone
 *  sounds different from the chime, and the silence is quiet.
 */

#include <ESP_I2S.h>

#define I2S_BCLK 42
#define I2S_LRC  2
#define I2S_DOUT 41
#define SAMPLE_RATE 16000

I2SClass i2s;

// Play a sine tone; volume 0.0 - 1.0
void playTone(int freq, int ms, float volume) {
  const int chunk = 256;
  int16_t buf[chunk];
  int total = SAMPLE_RATE * ms / 1000;
  static uint32_t phase = 0;
  for (int done = 0; done < total; done += chunk) {
    int n = min(chunk, total - done);
    for (int i = 0; i < n; i++) {
      buf[i] = (int16_t)(volume * 12000 * sin(2 * PI * freq * phase / SAMPLE_RATE));
      phase++;
    }
    i2s.write((uint8_t *)buf, n * sizeof(int16_t));
  }
}

void silence(int ms) {
  playTone(0, ms, 0);
}

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("Speaker test started");

  i2s.setPins(I2S_BCLK, I2S_LRC, I2S_DOUT);
  if (!i2s.begin(I2S_MODE_STD, SAMPLE_RATE, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_MONO)) {
    Serial.println("Problem: I2S init failed");
    return;
  }

  Serial.println("Step 1: 1 kHz tone");
  playTone(1000, 2000, 0.6);
  silence(500);

  Serial.println("Step 2: low, medium, high volume");
  playTone(1000, 1000, 0.15); silence(300);
  playTone(1000, 1000, 0.5);  silence(300);
  playTone(1000, 1000, 1.0);  silence(500);

  Serial.println("Step 3: alert chime x3");
  for (int r = 0; r < 3; r++) {
    playTone(880, 150, 0.8);
    playTone(1320, 300, 0.8);
    silence(300);
  }

  Serial.println("Step 4: confirmation tone");
  playTone(1760, 120, 0.6);
  silence(80);
  playTone(2093, 160, 0.6);

  Serial.println("Step 5: 5 s of silence - listen for hum");
  silence(5000);

  Serial.println("Speaker test finished");
}

void loop() {}