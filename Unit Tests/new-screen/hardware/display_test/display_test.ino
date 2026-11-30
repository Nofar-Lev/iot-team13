/*
 * ============================================================
 *  Test 2 - Display test: JC3248W535C 3.5" IPS (AXS15231B, QSPI)
 *  Project: Configurable Ambient Reminder & Info Display - Group 13
 * ============================================================
 *  Environment: same as board_test.ino (esp32 core 3.3.3,
 *  ESP32S3 Dev Module, PSRAM = OPI PSRAM).
 *  Library: GFX Library for Arduino (Moon On Our Nation).
 *
 *  The display uses QSPI: CS, clock and 4 data lines.
 *  We draw into a full-screen canvas in PSRAM and send it with flush(),
 *  because this display works best with full-screen updates.
 *
 *  STEPS
 *  1. "Hello World" in the middle of the screen (3 s)
 *  2. Full-screen red, green, blue, white, black (2 s each)
 *  3. Text in all 4 corners + a yellow frame on the edges
 *
 *  PASS if: text is sharp and not mirrored, each color is even with no
 *  dead pixels or stripes, all 4 corner words are visible, and the frame
 *  touches all 4 edges.
 */

#include <Arduino_GFX_Library.h>

// Colors in RGB565 (newer GFX versions renamed RED, GREEN, ...)
#define BLACK  0x0000
#define WHITE  0xFFFF
#define RED    0xF800
#define GREEN  0x07E0
#define BLUE   0x001F
#define YELLOW 0xFFE0

#define GFX_BL 1  // backlight pin

// QSPI bus: CS, SCK, D0, D1, D2, D3
Arduino_DataBus *bus = new Arduino_ESP32QSPI(45, 47, 21, 48, 40, 39);
// Display driver chip AXS15231B, 320 x 480, rotation 0
Arduino_GFX *panel = new Arduino_AXS15231B(bus, GFX_NOT_DEFINED, 0, false, 320, 480);
// Full-screen canvas in PSRAM
Arduino_Canvas *gfx = new Arduino_Canvas(320, 480, panel);

void showCentered(const char *text, int size, uint16_t color) {
  gfx->setTextSize(size);
  gfx->setTextColor(color);
  int w = strlen(text) * 6 * size;  // built-in font is 6 px wide per size
  gfx->setCursor((320 - w) / 2, 240 - 4 * size);
  gfx->print(text);
}

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("Display test started");

  if (!gfx->begin(40000000)) {  // 40 MHz
    Serial.println("Problem: display init failed");
    return;
  }
  pinMode(GFX_BL, OUTPUT);
  digitalWrite(GFX_BL, HIGH);  // backlight on

  // Step 1: Hello World
  gfx->fillScreen(BLACK);
  showCentered("Hello World!", 3, WHITE);
  gfx->flush();
  Serial.println("Step 1: Hello World");
  delay(3000);

  // Step 2: full-screen colors
  uint16_t colors[] = {RED, GREEN, BLUE, WHITE, BLACK};
  const char *names[] = {"red", "green", "blue", "white", "black"};
  for (int i = 0; i < 5; i++) {
    gfx->fillScreen(colors[i]);
    gfx->flush();
    Serial.printf("Step 2: %s\n", names[i]);
    delay(2000);
  }

  // Step 3: corners and frame
  gfx->fillScreen(BLACK);
  gfx->drawRect(0, 0, 320, 480, YELLOW);
  gfx->drawRect(1, 1, 318, 478, YELLOW);  // 2 px thick
  gfx->setTextSize(2);
  gfx->setTextColor(WHITE);
  gfx->setCursor(6, 6);      gfx->print("TL");
  gfx->setCursor(290, 6);    gfx->print("TR");
  gfx->setCursor(6, 458);    gfx->print("BL");
  gfx->setCursor(290, 458);  gfx->print("BR");
  showCentered("Display test done", 2, YELLOW);
  gfx->flush();
  Serial.println("Step 3: corners and frame - check visually");
}

void loop() {}