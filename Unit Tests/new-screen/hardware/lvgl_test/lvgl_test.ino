/*
 * ============================================================
 *  Test 5 - LVGL test on the JC3248W535C display
 *  Project: Configurable Ambient Reminder & Info Display - Group 13
 * ============================================================
 *  Environment: esp32 core 3.3.3, ESP32S3 Dev Module, PSRAM = OPI PSRAM.
 *  Libraries: GFX Library for Arduino 1.7, lvgl 9.2.2.
 *  lv_conf.h (in Documents/Arduino/libraries, next to the lvgl folder):
 *    "#if 1", LV_COLOR_DEPTH 16, LV_FONT_MONTSERRAT_24 1
 *
 *  Based on the lvgl-basic example from github.com/sirisakG2/JC3248W535C
 *  (display, touch and flush code), with our own screen: a big DONE
 *  button with a counter, a brightness slider, a dark mode switch and
 *  a seconds counter.
 *
 *  STEPS
 *  1. Tap the big DONE button several times.
 *  2. Drag the brightness slider from 0 to 100.
 *  3. Turn the dark mode switch off and on.
 *  4. Watch the seconds counter.
 *
 *  PASS if: every tap prints "pressed" and raises the counter, the slider
 *  changes the backlight, the switch changes between dark and light mode,
 *  and the seconds counter never freezes.
 */

#include <Arduino.h>
#include <Wire.h>
#include <lvgl.h>
#include <Arduino_GFX_Library.h>


// Guition JC3248W535C: AXS15231B 320x480 QSPI LCD + capacitive touch (I2C 0x3B)
#define GFX_BL 1
#define TOUCH_SDA 4
#define TOUCH_SCL 8
#define TOUCH_ADDR 0x3B
#define SCR_W 320
#define SCR_H 480

Arduino_DataBus *bus = new Arduino_ESP32QSPI(45 /*CS*/, 47 /*SCK*/, 21 /*D0*/, 48 /*D1*/, 40 /*D2*/, 39 /*D3*/);
Arduino_GFX *panel = new Arduino_AXS15231B(bus, GFX_NOT_DEFINED, 0, false, SCR_W, SCR_H);
Arduino_Canvas *gfx = new Arduino_Canvas(SCR_W, SCR_H, panel, 0, 0, 0);

// ---------- Touch (from the lvgl-basic example) ----------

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

static void touch_cb(lv_indev_t *, lv_indev_data_t *data) {
  int x, y;
  if (readTouch(x, y)) {
    data->point.x = constrain(x, 0, SCR_W - 1);
    data->point.y = constrain(y, 0, SCR_H - 1);
    data->state = LV_INDEV_STATE_PRESSED;
  } else {
    data->state = LV_INDEV_STATE_RELEASED;
  }
}

// ---------- Display (from the lvgl-basic example) ----------

// LVGL draws small parts into a buffer; copy each into the canvas,
// then send the whole canvas once after the last part of the frame.
static void flush_cb(lv_display_t *disp, const lv_area_t *a, uint8_t *px) {
  gfx->draw16bitRGBBitmap(a->x1, a->y1, (uint16_t *)px, a->x2 - a->x1 + 1, a->y2 - a->y1 + 1);
  if (lv_display_flush_is_last(disp)) gfx->flush();
  lv_display_flush_ready(disp);
}

// ---------- Our screen ----------

static lv_obj_t *counter_label;
static lv_obj_t *done_label;
static lv_obj_t *mode_label;
static int done_count = 0;
static int seconds = 0;

static void on_done(lv_event_t *) {
  done_count++;
  Serial.printf("pressed (%d)\n", done_count);
  lv_label_set_text_fmt(done_label, "Done pressed: %d", done_count);
}

static void on_slider(lv_event_t *e) {
  lv_obj_t *s = (lv_obj_t *)lv_event_get_target(e);
  lv_obj_t *lbl = (lv_obj_t *)lv_event_get_user_data(e);
  int value = lv_slider_get_value(s);
  lv_label_set_text_fmt(lbl, "Brightness: %d%%", value);
  analogWrite(GFX_BL, map(value, 0, 100, 10, 255));  // never fully dark
  Serial.printf("slider %d\n", value);
}

static void set_dark_mode(bool dark) {
  lv_obj_t *scr = lv_screen_active();
  lv_color_t text = dark ? lv_color_white() : lv_color_hex(0x101820);
  lv_obj_set_style_bg_color(scr, dark ? lv_color_hex(0x101820) : lv_color_hex(0xF2F2F2), 0);
  lv_obj_set_style_text_color(scr, text, 0);
  lv_obj_set_style_text_color(mode_label, text, 0);  // label inside the row
  lv_label_set_text(mode_label, dark ? "Dark mode: ON" : "Dark mode: OFF");
}

static void on_switch(lv_event_t *e) {
  lv_obj_t *sw = (lv_obj_t *)lv_event_get_target(e);
  bool on = lv_obj_has_state(sw, LV_STATE_CHECKED);
  set_dark_mode(on);
  Serial.printf("switch %s\n", on ? "ON (dark)" : "OFF (light)");
}

static void on_second(lv_timer_t *) {
  seconds++;
  lv_label_set_text_fmt(counter_label, "Running: %d s", seconds);
}

static void build_ui() {
  lv_obj_t *scr = lv_screen_active();
  // Items stacked from top to bottom, centered
  lv_obj_set_flex_flow(scr, LV_FLEX_FLOW_COLUMN);
  lv_obj_set_flex_align(scr, LV_FLEX_ALIGN_START, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER);
  lv_obj_set_style_pad_row(scr, 18, 0);
  lv_obj_set_style_pad_top(scr, 20, 0);

  // Labels take their color from the screen, so dark mode changes them all
  lv_obj_t *title = lv_label_create(scr);
  lv_obj_set_style_text_font(title, &lv_font_montserrat_24, 0);
  lv_label_set_text(title, "LVGL test - Group 13");

  counter_label = lv_label_create(scr);
  lv_label_set_text(counter_label, "Running: 0 s");

  // Big DONE button, like the reminder card
  lv_obj_t *btn = lv_button_create(scr);
  lv_obj_set_size(btn, 240, 100);
  lv_obj_set_style_bg_color(btn, lv_color_hex(0x2E7D32), 0);
  lv_obj_add_event_cb(btn, on_done, LV_EVENT_CLICKED, NULL);
  lv_obj_t *btn_text = lv_label_create(btn);
  lv_obj_set_style_text_font(btn_text, &lv_font_montserrat_24, 0);
  lv_obj_set_style_text_color(btn_text, lv_color_white(), 0);
  lv_label_set_text(btn_text, "DONE");
  lv_obj_center(btn_text);

  done_label = lv_label_create(scr);
  lv_label_set_text(done_label, "Done pressed: 0");

  // Brightness slider
  lv_obj_t *sl_lbl = lv_label_create(scr);
  lv_label_set_text(sl_lbl, "Brightness: 100%");
  lv_obj_t *slider = lv_slider_create(scr);
  lv_obj_set_width(slider, 240);
  lv_slider_set_range(slider, 0, 100);
  lv_slider_set_value(slider, 100, LV_ANIM_OFF);
  lv_obj_add_event_cb(slider, on_slider, LV_EVENT_VALUE_CHANGED, sl_lbl);

  // Dark mode switch in a row: label on the left, switch on the right
  lv_obj_t *row = lv_obj_create(scr);
  lv_obj_set_size(row, 240, 60);
  lv_obj_set_style_bg_opa(row, LV_OPA_TRANSP, 0);
  lv_obj_set_style_border_width(row, 0, 0);
  lv_obj_set_flex_flow(row, LV_FLEX_FLOW_ROW);
  lv_obj_set_flex_align(row, LV_FLEX_ALIGN_SPACE_BETWEEN, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER);
  mode_label = lv_label_create(row);
  lv_obj_t *sw = lv_switch_create(row);
  lv_obj_add_state(sw, LV_STATE_CHECKED);  // start in dark mode
  lv_obj_add_event_cb(sw, on_switch, LV_EVENT_VALUE_CHANGED, NULL);

  set_dark_mode(true);
  lv_timer_create(on_second, 1000, NULL);
}

// ---------- Setup and loop ----------

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("LVGL test started");

  if (!gfx->begin(40000000)) Serial.println("Problem: display init failed");
  pinMode(GFX_BL, OUTPUT);
  digitalWrite(GFX_BL, HIGH);
  Wire.begin(TOUCH_SDA, TOUCH_SCL);
  Wire.setClock(400000);

  lv_init();
  lv_tick_set_cb([]() -> uint32_t { return millis(); });

  lv_display_t *disp = lv_display_create(SCR_W, SCR_H);
  const size_t buf_bytes = SCR_W * 40 * sizeof(uint16_t);  // 40-line buffer
  void *buf = heap_caps_malloc(buf_bytes, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
  lv_display_set_buffers(disp, buf, NULL, buf_bytes, LV_DISPLAY_RENDER_MODE_PARTIAL);
  lv_display_set_flush_cb(disp, flush_cb);

  lv_indev_t *indev = lv_indev_create();
  lv_indev_set_type(indev, LV_INDEV_TYPE_POINTER);
  lv_indev_set_read_cb(indev, touch_cb);

  build_ui();
}

void loop() {
  lv_timer_handler();
  delay(5);
}