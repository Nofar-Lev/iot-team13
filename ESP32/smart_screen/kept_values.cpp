// kept_values.cpp - see kept_values.h

#include "kept_values.h"
#include <cstdio>
#include <cstdlib>

const char *const KEPT_VALUES_FILE = "/values.json";
const char *const KEPT_TIME_IN_STEP_FILE = "/values.in_step";

// The answer for a display full of weather is under 4 KB. Anything far beyond is not one.
static const long THE_LONGEST_ANSWER = 32 * 1024;

// Under another name first, renamed when it is whole. Until the rename, the file of this name
// is not touched.
static bool keepWhole(PictureStorage &storage, const std::string &path, const std::string &text) {
  if (text.empty()) return false;
  std::string halfWritten = path + ".part";
  long written = storage.write(halfWritten, (const uint8_t *)text.data(), text.size());
  if (written != (long)text.size() || storage.sizeOf(halfWritten) != (long)text.size()) {
    storage.remove(halfWritten);
    return false;
  }
  if (storage.sizeOf(path) >= 0) storage.remove(path);
  if (!storage.rename(halfWritten, path)) { storage.remove(halfWritten); return false; }
  return true;
}

static std::string readWhole(PictureStorage &storage, const std::string &path, long longest) {
  long size = storage.sizeOf(path);
  if (size <= 0 || size > longest) return "";
  std::string text((size_t)size, ' ');
  if (storage.read(path, (uint8_t *)&text[0], (size_t)size) != size) return "";
  return text;
}

bool keepTheValues(PictureStorage &storage, const std::string &answerAsItCame) {
  if ((long)answerAsItCame.size() > THE_LONGEST_ANSWER) return false;
  return keepWhole(storage, KEPT_VALUES_FILE, answerAsItCame);
}

std::string readTheKeptValues(PictureStorage &storage) {
  return readWhole(storage, KEPT_VALUES_FILE, THE_LONGEST_ANSWER);
}

bool keepTheTimeInStep(PictureStorage &storage, int64_t seconds) {
  if (seconds <= 0) return false;
  char text[24];
  snprintf(text, sizeof(text), "%lld", (long long)seconds);
  return keepWhole(storage, KEPT_TIME_IN_STEP_FILE, text);
}

bool readTheTimeInStep(PictureStorage &storage, int64_t &seconds) {
  std::string text = readWhole(storage, KEPT_TIME_IN_STEP_FILE, 20);
  if (text.empty()) return false;
  for (char c : text) {
    if (c < '0' || c > '9') return false;          // digits only: anything else is not a time
  }
  int64_t read = (int64_t)strtoll(text.c_str(), nullptr, 10);
  if (read <= 0) return false;
  seconds = read;                                  // the caller's number is changed only by a time
  return true;
}
