// sky_pictures.cpp - see sky_pictures.h

#include "sky_pictures.h"
#include "sky_pictures_pixels.h"
#include "widget_values.h"      // WIDGETS_SAY
#include <Arduino.h>
#include <string.h>

static const char *WHEN_THERE_IS_NONE = "cloudy";

// What LVGL needs to know about each picture: its size, its form, and where its pixels are.
// Filled the first time a picture is asked for.
static lv_image_dsc_t pictures[SKY_PICTURE_COUNT];
static bool picturesAreReady = false;

static void makeThePicturesReady() {
  const int across = SKY_PICTURE_PIXELS_ACROSS;
  for (int i = 0; i < SKY_PICTURE_COUNT; i++) {
    lv_image_dsc_t &picture = pictures[i];
    memset(&picture, 0, sizeof(picture));
    picture.header.magic = LV_IMAGE_HEADER_MAGIC;
    picture.header.cf = LV_COLOR_FORMAT_ARGB8888;       // four bytes for a pixel, the fourth: how solid
    picture.header.w = across;
    picture.header.h = across;
    picture.header.stride = across * 4;
    picture.data_size = across * across * 4;
    picture.data = SKY_PICTURE_PIXELS[i].pixels;
  }
  picturesAreReady = true;
  WIDGETS_SAY("  widgets: %d pictures of the sky are ready, %d x %d pixels each\n", SKY_PICTURE_COUNT, across, across);
}

// Which picture has this name: its place in the list, or -1
static int placeOf(const char *name) {
  for (int i = 0; i < SKY_PICTURE_COUNT; i++) {
    if (strcmp(SKY_PICTURE_PIXELS[i].name, name) == 0) return i;
  }
  return -1;
}

bool hasSkyPicture(const char *name) {
  return placeOf(name) >= 0;
}

const lv_image_dsc_t *skyPicture(const char *name) {
  if (!picturesAreReady) makeThePicturesReady();
  int place = placeOf(name);
  if (place < 0) {
    WIDGETS_SAY("  widgets: there is no picture named \"%s\": the cloud is shown for it\n", name);
    place = placeOf(WHEN_THERE_IS_NONE);
  }
  return &pictures[place < 0 ? 0 : place];
}
