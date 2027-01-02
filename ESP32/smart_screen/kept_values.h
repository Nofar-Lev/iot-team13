// kept_values.h
// The weather and the exchange rates in the device's storage, so that they are there after a
// restart, with or without internet.
//
// Two small files:
//
//   /values.json      the server's answer with the values, as it came: the values, their
//                     version, and the lengths of time for an old value. Written when values
//                     were fetched.
//   /values.in_step   the clock's time at which the device was last in step with the server,
//                     as a number of seconds. Written when values were fetched, and now and
//                     then while the device stays in step (value_age.h).
//
// Each is written under another name first and renamed when it is whole, as a picture is
// (kept_pictures.h): a power cut in the middle leaves the file that was there, whole.
//
// Nothing here knows the board: the storage is handed over (kept_pictures.h).

#pragma once
#include <stdint.h>
#include <string>
#include "kept_pictures.h"

extern const char *const KEPT_VALUES_FILE;            // "/values.json"
extern const char *const KEPT_TIME_IN_STEP_FILE;      // "/values.in_step"

// Keeps the server's answer. false: it could not be written, and what was kept before stays.
bool keepTheValues(PictureStorage &storage, const std::string &answerAsItCame);

// The answer that is kept; empty when there is none, or it is too long to be one.
std::string readTheKeptValues(PictureStorage &storage);

bool keepTheTimeInStep(PictureStorage &storage, int64_t seconds);

// false: there is none, or the file does not hold a time
bool readTheTimeInStep(PictureStorage &storage, int64_t &seconds);
