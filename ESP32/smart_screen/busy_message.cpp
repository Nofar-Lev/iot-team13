// busy_message.cpp - see busy_message.h

#include "busy_message.h"

static lv_obj_t *holder = nullptr;       // covers the whole display, and takes every touch
static lv_obj_t *titleLabel = nullptr;
static lv_obj_t *detailLabel = nullptr;

void busyMessageBuild(lv_obj_t *screen) {
  holder = lv_obj_create(screen);
  lv_obj_remove_style_all(holder);
  lv_obj_set_pos(holder, 0, 0);
  lv_obj_set_size(holder, lv_pct(100), lv_pct(100));
  lv_obj_set_style_bg_color(holder, lv_color_black(), 0);
  lv_obj_set_style_bg_opa(holder, LV_OPA_40, 0);          // what is under it is dimmed: it is held
  lv_obj_add_flag(holder, LV_OBJ_FLAG_CLICKABLE);         // a touch ends here
  lv_obj_remove_flag(holder, LV_OBJ_FLAG_SCROLLABLE);

  lv_obj_t *card = lv_obj_create(holder);
  lv_obj_remove_style_all(card);
  lv_obj_set_size(card, LV_SIZE_CONTENT, LV_SIZE_CONTENT);
  lv_obj_set_style_pad_hor(card, 22, 0);
  lv_obj_set_style_pad_ver(card, 16, 0);
  lv_obj_set_style_pad_row(card, 6, 0);
  lv_obj_set_style_radius(card, 14, 0);
  lv_obj_set_style_bg_color(card, lv_color_hex(0x1B2436), 0);
  lv_obj_set_style_bg_opa(card, LV_OPA_90, 0);
  lv_obj_set_flex_flow(card, LV_FLEX_FLOW_COLUMN);
  lv_obj_set_flex_align(card, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER);
  lv_obj_remove_flag(card, LV_OBJ_FLAG_SCROLLABLE);
  lv_obj_center(card);

  titleLabel = lv_label_create(card);
  lv_obj_set_style_text_font(titleLabel, &lv_font_montserrat_24, 0);
  lv_obj_set_style_text_color(titleLabel, lv_color_white(), 0);
  lv_label_set_text(titleLabel, "");

  detailLabel = lv_label_create(card);
  lv_obj_set_style_text_font(detailLabel, &lv_font_montserrat_14, 0);
  lv_obj_set_style_text_color(detailLabel, lv_color_hex(0xB0B8C8), 0);
  lv_label_set_text(detailLabel, "");

  lv_obj_add_flag(holder, LV_OBJ_FLAG_HIDDEN);
}

void busyMessageShow(const char *title, const char *detail) {
  if (!holder) return;
  lv_label_set_text(titleLabel, title);
  lv_label_set_text(detailLabel, detail ? detail : "");
  if (detail && detail[0]) lv_obj_remove_flag(detailLabel, LV_OBJ_FLAG_HIDDEN);
  else lv_obj_add_flag(detailLabel, LV_OBJ_FLAG_HIDDEN);
  lv_obj_remove_flag(holder, LV_OBJ_FLAG_HIDDEN);
  lv_obj_move_foreground(holder);        // above whatever was made on the screen since
  lv_refr_now(NULL);                     // on the display now, before the caller begins
}

void busyMessageHide() {
  if (holder) lv_obj_add_flag(holder, LV_OBJ_FLAG_HIDDEN);
}

bool busyMessageIsShown() {
  return holder && !lv_obj_has_flag(holder, LV_OBJ_FLAG_HIDDEN);
}
