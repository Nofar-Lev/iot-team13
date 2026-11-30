/*
 * ============================================================
 *  Test 4 - Backlight test: JC3248W535C display backlight (PWM, GPIO 1)
 *  Project: Configurable Ambient Reminder & Info Display - Group 13
 * ============================================================
 *  Environment: same as board_test.ino.
 *  Library: GFX Library for Arduino.
 *
 *  STEPS
 *  1. Brightness 0%, 25%, 50%, 75%, 100% - 2 seconds each.
 *  2. Smooth fade up and down over about 3 seconds each way.
 *  3. Reminder alert: the screen flashes twice a second for 10 seconds
 *     (this replaces the LED in our design).
 *
 *  PASS if: each step is visibly brighter than the one before, 0% is dark,
 *  the fade is smooth with no flicker, and the alert flashing is steady
 *  and easy to notice.
 */

#include <Arduino_GFX_Library.h>

#define BLACK  0x0000
#define WHITE  0xFFFF
#define RED    0xF800

#define GFX_BL 1  // backlight pin (PWM)

Arduino_DataBus *bus = new Arduino_ESP32QSPI(45, 47, 21, 48, 40, 39);
Arduino_GFX *panel = new Arduino_AXS15231B(bus, GFX_NOT_DEFINED, 0, false, 320, 480);
Arduino_Canvas *gfx = new Arduino_Canvas(320, 480, panel);

void showText(uint16_t bg, uint16_t fg, const char *line1, const char *line2) {
  gfx->fillScreen(bg);
  gfx->setTextColor(fg);
  gfx->setTextSize(3);
  gfx->setCursor((320 - strlen(line1) * 18) / 2, 200);
  gfx->print(line1);
  gfx->setTextSize(2);
  gfx->setCursor((320 - strlen(line2) * 12) / 2, 250);
  gfx->print(line2);
  gfx->flush();
}

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("Backlight test started");

  if (!gfx->begin(40000000)) Serial.println("Problem: display init failed");
  analogWrite(GFX_BL, 255);

  // Step 1: brightness levels
  int percents[] = {0, 25, 50, 75, 100};
  for (int p : percents) {
    char label[16];
    sprintf(label, "%d%%", p);
    showText(WHITE, BLACK, "Brightness", label);
    analogWrite(GFX_BL, map(p, 0, 100, 0, 255));
    Serial.printf("Step 1: brightness %d%%\n", p);
    delay(2000);
  }

  // Step 2: smooth fade
  showText(WHITE, BLACK, "Fade", "0% -> 100% -> 0%");
  Serial.println("Step 2: fade up and down");
  for (int v = 0; v <= 255; v++) { analogWrite(GFX_BL, v); delay(12); }
  for (int v = 255; v >= 0; v--) { analogWrite(GFX_BL, v); delay(12); }

  // Step 3: reminder alert flashing, 2 times a second for 10 seconds
  showText(RED, WHITE, "ALERT", "Flashing 2x per second");
  Serial.println("Step 3: alert flashing");
  for (int i = 0; i < 20; i++) {
    analogWrite(GFX_BL, 255);
    delay(250);
    analogWrite(GFX_BL, 0);
    delay(250);
  }

  analogWrite(GFX_BL, 255);
  showText(BLACK, WHITE, "Done", "Backlight test finished");
  Serial.println("Backlight test finished");
}

void loop() {}