// sky_pictures.h
// The pictures of the sky that the weather widget shows: a sun, a moon, a cloud with rain, ...
//
// The server names the picture ("condition" in the widgets' values: "sunny", "rainy",
// "partly_cloudy_night", ...) and this file hands it out. The pictures are inside the program
// (sky_pictures_pixels.h, made by a script from the web app's own drawings), so one is always
// there at once: nothing is fetched.

#pragma once
#include <lvgl.h>

// The picture of this name, for lv_image_set_src(). Never nullptr:
// a name that has no picture gets the cloud ("cloudy"), as the server's document asks.
const lv_image_dsc_t *skyPicture(const char *name);

// false: there is no picture of this name, and skyPicture() gives the cloud for it
bool hasSkyPicture(const char *name);
