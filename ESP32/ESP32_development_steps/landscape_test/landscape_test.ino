// landscape_test.ino
// Step 3, part 1: the test of section 7.1 -- the screen lies on its side (480 x 320).
// Draws: a red square at (0,0), "TOP LEFT" next to it, a green square at (440,280),
// and a button in the middle that prints "pressed".
// Change from the first try: touch_cb converts the upright touch position (rotation 1).
// No Wi-Fi in this test.

#include <Arduino.h>
#include <Wire.h>
#include <lvgl.h>
#include <Arduino_GFX_Library.h>

// ---------- Screen and touch (copied from lvgl_test.ino) ----------
// Guition JC3248W535C: AXS15231B 320x480 QSPI LCD + capacitive touch (I2C 0x3B)
#define GFX_BL 1
#define TOUCH_SDA 4
#define TOUCH_SCL 8
#define TOUCH_ADDR 0x3B
#define SCR_W 320          // the panel, standing upright
#define SCR_H 480

// The screen lying on its side (section 7.1)
#define LAND_W 480
#define LAND_H 320
#define SCREEN_ROTATION 1  // if the picture is upside down, change to 3

Arduino_DataBus *bus = new Arduino_ESP32QSPI(45 /*CS*/, 47 /*SCK*/, 21 /*D0*/, 48 /*D1*/, 40 /*D2*/, 39 /*D3*/);
Arduino_GFX *panel = new Arduino_AXS15231B(bus, GFX_NOT_DEFINED, 0, false, SCR_W, SCR_H);
Arduino_Canvas *gfx = new Arduino_Canvas(SCR_W, SCR_H, panel, 0, 0, 0);

static bool readTouch(int &x, int &y) {
  static const uint8_t cmd[8] = {0xB5, 0xAB, 0xA5, 0x5A, 0, 0, 0, 8};
  uint8_t b[8];
  Wire.beginTransmission(TOUCH_ADDR);
  Wire.write(cmd, 8);
  if (Wire.endTransmission() != 0) return false;
  if (Wire.requestFrom(TOUCH_ADDR, 8) != 8) return false;
  for (int i = 0; i < 8; i++) b[i] = Wire.read();
  if (b[1] == 0 || b[1] > 4) return false;  // no finger or invalid data
  x = ((b[2] & 0x0F) << 8) | b[3];
  y = ((b[4] & 0x0F) << 8) | b[5];
  return true;
}

static bool wasTouching = false;

// The touch reports upright positions (x 0..319, y 0..479).
// For rotation 1 (section 7.1): screen x = raw y, screen y = 319 - raw x.
static void touch_cb(lv_indev_t *, lv_indev_data_t *data) {
  int rawX, rawY;
  if (readTouch(rawX, rawY)) {
    int x = constrain(rawY, 0, LAND_W - 1);
    int y = constrain((SCR_W - 1) - rawX, 0, LAND_H - 1);
    if (!wasTouching) Serial.printf("touch: raw x=%d, y=%d  ->  screen x=%d, y=%d\n", rawX, rawY, x, y);
    wasTouching = true;
    data->point.x = x;
    data->point.y = y;
    data->state = LV_INDEV_STATE_PRESSED;
  } else {
    wasTouching = false;
    data->state = LV_INDEV_STATE_RELEASED;
  }
}

static void flush_cb(lv_display_t *disp, const lv_area_t *a, uint8_t *px) {
  gfx->draw16bitRGBBitmap(a->x1, a->y1, (uint16_t *)px, a->x2 - a->x1 + 1, a->y2 - a->y1 + 1);
  if (lv_display_flush_is_last(disp)) gfx->flush();
  lv_display_flush_ready(disp);
}

// ---------- The test picture ----------
static lv_obj_t *makeSquare(lv_obj_t *parent, int x, int y, uint32_t color) {
  lv_obj_t *sq = lv_obj_create(parent);
  lv_obj_remove_style_all(sq);
  lv_obj_set_size(sq, 40, 40);
  lv_obj_set_pos(sq, x, y);
  lv_obj_set_style_bg_color(sq, lv_color_hex(color), 0);
  lv_obj_set_style_bg_opa(sq, LV_OPA_COVER, 0);
  return sq;
}

static int pressCount = 0;
static lv_obj_t *button_label;

static void on_button(lv_event_t *) {
  pressCount++;
  Serial.printf("pressed (%d)\n", pressCount);
  lv_label_set_text_fmt(button_label, "PRESS ME (%d)", pressCount);
}

static void build_ui() {
  lv_obj_t *scr = lv_screen_active();
  lv_obj_set_style_bg_color(scr, lv_color_hex(0x101820), 0);
  lv_obj_remove_flag(scr, LV_OBJ_FLAG_SCROLLABLE);

  makeSquare(scr, 0, 0, 0xFF0000);          // red, top left
  makeSquare(scr, 440, 280, 0x00FF00);      // green, bottom right

  lv_obj_t *text = lv_label_create(scr);
  lv_obj_set_style_text_font(text, &lv_font_montserrat_24, 0);
  lv_obj_set_style_text_color(text, lv_color_white(), 0);
  lv_label_set_text(text, "TOP LEFT");
  lv_obj_set_pos(text, 50, 8);

  lv_obj_t *btn = lv_button_create(scr);
  lv_obj_set_size(btn, 200, 80);
  lv_obj_center(btn);
  lv_obj_add_event_cb(btn, on_button, LV_EVENT_CLICKED, NULL);
  button_label = lv_label_create(btn);
  lv_obj_set_style_text_font(button_label, &lv_font_montserrat_24, 0);
  lv_obj_set_style_text_color(button_label, lv_color_white(), 0);
  lv_label_set_text(button_label, "PRESS ME");
  lv_obj_center(button_label);
}

// ---------- Setup and loop ----------
void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("\n===== Step 3, part 1: the screen lies on its side =====");

  if (!gfx->begin(40000000)) Serial.println("Problem: display init failed");
  gfx->setRotation(SCREEN_ROTATION);                       // section 7.1, change 2
  Serial.printf("Canvas after rotation: %d x %d\n", gfx->width(), gfx->height());
  pinMode(GFX_BL, OUTPUT);
  digitalWrite(GFX_BL, HIGH);
  Wire.begin(TOUCH_SDA, TOUCH_SCL);
  Wire.setClock(400000);

  lv_init();
  lv_tick_set_cb([]() -> uint32_t { return millis(); });

  lv_display_t *disp = lv_display_create(LAND_W, LAND_H);  // section 7.1, change 1
  const size_t buf_bytes = LAND_W * 40 * sizeof(uint16_t);  // 40-line buffer
  void *buf = heap_caps_malloc(buf_bytes, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
  lv_display_set_buffers(disp, buf, NULL, buf_bytes, LV_DISPLAY_RENDER_MODE_PARTIAL);
  lv_display_set_flush_cb(disp, flush_cb);

  lv_indev_t *indev = lv_indev_create();
  lv_indev_set_type(indev, LV_INDEV_TYPE_POINTER);
  lv_indev_set_read_cb(indev, touch_cb);

  build_ui();
  Serial.println("Drawn. Touch each corner, then the button.");
}

void loop() {
  lv_timer_handler();
  delay(5);
}