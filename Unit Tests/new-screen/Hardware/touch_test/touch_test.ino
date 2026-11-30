/*
 * ============================================================
 *  Test 3 - Touch test: JC3248W535C capacitive touch
 *  (built into the AXS15231B, I2C address 0x3B, SDA 4, SCL 8)
 *  Project: Configurable Ambient Reminder & Info Display - Group 13
 * ============================================================
 *  Environment: esp32 core 3.3.3, ESP32S3 Dev Module, PSRAM = OPI PSRAM.
 *  Library: GFX Library for Arduino 1.7 (Wire is built in).
 *  Touch reading taken from the lvgl-basic example of
 *  github.com/sirisakG2/JC3248W535C (no axis inversion needed).
 *
 *  STEPS
 *  1. Touch each of the 5 red circles (4 corners + center), lifting the
 *     finger between them. A circle turns green when it is hit.
 *  2. Draw with your finger: yellow dots appear under it.
 *  3. Swipe left, right, up and down; the direction is shown on the
 *     screen and in Serial.
 *
 *  PASS if: each touch prints its own "Touch down", all 5 circles turn
 *  green, the dots appear under the finger, and every swipe direction is
 *  detected correctly.
 */

#include <Wire.h>
#include <Arduino_GFX_Library.h>

#define BLACK  0x0000
#define WHITE  0xFFFF
#define RED    0xF800
#define GREEN  0x07E0
#define YELLOW 0xFFE0
#define CYAN   0x07FF

#define GFX_BL     1
#define TOUCH_SDA  4
#define TOUCH_SCL  8
#define TOUCH_ADDR 0x3B
#define SCR_W 320
#define SCR_H 480

Arduino_DataBus *bus = new Arduino_ESP32QSPI(45, 47, 21, 48, 40, 39);
Arduino_GFX *panel = new Arduino_AXS15231B(bus, GFX_NOT_DEFINED, 0, false, SCR_W, SCR_H);
Arduino_Canvas *gfx = new Arduino_Canvas(SCR_W, SCR_H, panel, 0, 0, 0);

struct Target { int x, y; bool hit; const char *name; };
Target targets[5] = {
  {25, 25, false, "top-left"},
  {295, 25, false, "top-right"},
  {25, 455, false, "bottom-left"},
  {295, 455, false, "bottom-right"},
  {160, 240, false, "center"}
};
bool allDonePrinted = false;

// Touch reading from the lvgl-basic example
static bool readTouch(int &x, int &y) {
  static const uint8_t cmd[8] = {0xB5, 0xAB, 0xA5, 0x5A, 0, 0, 0, 8};
  uint8_t b[8];
  Wire.beginTransmission(TOUCH_ADDR);
  Wire.write(cmd, 8);
  if (Wire.endTransmission() != 0) return false;
  if (Wire.requestFrom(TOUCH_ADDR, 8) != 8) return false;
  for (int i = 0; i < 8; i++) b[i] = Wire.read();
  if (b[1] == 0 || b[1] > 4) return false;  // no finger or invalid data
  x = constrain(((b[2] & 0x0F) << 8) | b[3], 0, SCR_W - 1);
  y = constrain(((b[4] & 0x0F) << 8) | b[5], 0, SCR_H - 1);
  return true;
}

void drawTarget(const Target &t) {
  uint16_t c = t.hit ? GREEN : RED;
  gfx->drawCircle(t.x, t.y, 18, c);
  gfx->drawCircle(t.x, t.y, 17, c);
  gfx->fillCircle(t.x, t.y, 5, c);
}

void showMessage(const char *msg, uint16_t color) {
  gfx->fillRect(0, 150, SCR_W, 30, BLACK);
  gfx->setTextSize(2);
  gfx->setTextColor(color);
  gfx->setCursor(10, 158);
  gfx->print(msg);
}

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("Touch test started");

  if (!gfx->begin(40000000)) Serial.println("Problem: display init failed");
  pinMode(GFX_BL, OUTPUT);
  digitalWrite(GFX_BL, HIGH);
  Wire.begin(TOUCH_SDA, TOUCH_SCL);
  Wire.setClock(400000);

  gfx->fillScreen(BLACK);
  gfx->setTextColor(WHITE);
  gfx->setTextSize(2);
  gfx->setCursor(10, 70);   gfx->print("1. Touch each red circle");
  gfx->setCursor(10, 95);   gfx->print("2. Draw with your finger");
  gfx->setCursor(10, 120);  gfx->print("3. Swipe left/right/up/down");
  for (auto &t : targets) drawTarget(t);
  gfx->flush();
}

void loop() {
  static bool wasTouching = false;
  static int startX, startY, lastX, lastY;

  int x, y;
  bool touching = readTouch(x, y);

  if (touching) {
    if (!wasTouching) {  // finger just touched
      startX = x; startY = y;
      Serial.printf("Touch down: x=%d y=%d\n", x, y);
    }
    lastX = x; lastY = y;
    gfx->fillCircle(x, y, 3, YELLOW);  // draw under the finger

    for (auto &t : targets) {
      if (!t.hit && abs(x - t.x) < 30 && abs(y - t.y) < 30) {
        t.hit = true;
        drawTarget(t);
        Serial.printf("Target %s: PASS (x=%d y=%d)\n", t.name, x, y);
      }
    }
    gfx->flush();
  } else if (wasTouching) {  // finger just lifted
    Serial.printf("Touch up:   x=%d y=%d\n", lastX, lastY);

    int dx = lastX - startX;
    int dy = lastY - startY;
    const char *swipe = NULL;
    if (abs(dx) > 80 && abs(dx) > abs(dy)) swipe = dx > 0 ? "Swipe RIGHT" : "Swipe LEFT";
    else if (abs(dy) > 80) swipe = dy > 0 ? "Swipe DOWN" : "Swipe UP";
    if (swipe) {
      Serial.println(swipe);
      showMessage(swipe, CYAN);
      gfx->flush();
    }

    bool all = true;
    for (auto &t : targets) all = all && t.hit;
    if (all && !allDonePrinted) {
      allDonePrinted = true;
      Serial.println("All 5 targets: PASS");
      showMessage("All 5 targets: PASS", GREEN);
      gfx->flush();
    }
  }

  wasTouching = touching;
  delay(15);
}