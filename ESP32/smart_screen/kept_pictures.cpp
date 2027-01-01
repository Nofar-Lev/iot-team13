// kept_pictures.cpp - see kept_pictures.h

#include "kept_pictures.h"

const char *const KEPT_PICTURES_FOLDER = "/pictures";

// What a picture is called while it is being written (rule 2)
static const std::string HALF_WRITTEN = ".part";
static const size_t LONGEST_NAME = 64;

static bool endsWith(const std::string &text, const std::string &ending) {
  return text.size() >= ending.size() && text.compare(text.size() - ending.size(), ending.size(), ending) == 0;
}

static bool mayBeInAFileName(char c) {
  return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '.' || c == '-' || c == '_';
}

std::string keptPictureName(const std::string &address) {
  size_t lastSlash = address.rfind('/');
  std::string name = (lastSlash == std::string::npos) ? address : address.substr(lastSlash + 1);
  if (name.empty() || name.size() > LONGEST_NAME) return "";
  if (name[0] == '.') return "";                       // ".", "..", and hidden files
  if (endsWith(name, HALF_WRITTEN)) return "";         // it would be removed at the next start
  for (char c : name) {
    if (!mayBeInAFileName(c)) return "";
  }
  return name;
}

std::string keptPicturePath(const std::string &address) {
  std::string name = keptPictureName(address);
  return name.empty() ? "" : std::string(KEPT_PICTURES_FOLDER) + "/" + name;
}

long keptPictureSize(PictureStorage &storage, const std::string &address) {
  std::string path = keptPicturePath(address);
  if (path.empty()) return -1;
  long size = storage.sizeOf(path);
  return size > 0 ? size : -1;                         // an empty file is no picture
}

bool readKeptPicture(PictureStorage &storage, const std::string &address, uint8_t *into, size_t length) {
  std::string path = keptPicturePath(address);
  if (path.empty() || !into || length == 0) return false;
  if (storage.sizeOf(path) != (long)length) return false;
  return storage.read(path, into, length) == (long)length;
}

const char *pictureKeepingInWords(PictureKeeping how) {
  switch (how) {
    case PICTURE_KEPT:             return "kept in the storage";
    case PICTURE_WAS_KEPT_ALREADY: return "was in the storage already";
    case PICTURE_HAS_NO_NAME:      return "NOT kept: its address gives no file name";
    case PICTURE_NOT_WRITTEN:      return "NOT kept: the storage did not take all of it (full?)";
    case PICTURE_NOT_RENAMED:      return "NOT kept: written, and could not be given its name";
  }
  return "?";
}

PictureKeeping keepPicture(PictureStorage &storage, const std::string &address, const uint8_t *bytes, size_t length) {
  std::string path = keptPicturePath(address);
  if (path.empty()) return PICTURE_HAS_NO_NAME;
  if (!bytes || length == 0) return PICTURE_NOT_WRITTEN;
  if (storage.sizeOf(path) == (long)length) return PICTURE_WAS_KEPT_ALREADY;      // rule 4

  storage.makeFolder(KEPT_PICTURES_FOLDER);
  std::string halfWritten = path + HALF_WRITTEN;
  // Rule 2: under another name first. Until the rename below, nothing under the picture's own
  // name is touched by the writing.
  long written = storage.write(halfWritten, bytes, length);
  if (written != (long)length || storage.sizeOf(halfWritten) != (long)length) {
    storage.remove(halfWritten);
    return PICTURE_NOT_WRITTEN;
  }
  // A file of this name with another length is not this picture (it should not happen, by
  // rule 4). The storage does not rename onto a file that exists, so it goes first. If the
  // power is cut between these two lines, the picture is not there, and is fetched again.
  if (storage.sizeOf(path) >= 0) storage.remove(path);
  if (!storage.rename(halfWritten, path)) {
    storage.remove(halfWritten);
    return PICTURE_NOT_RENAMED;
  }
  return PICTURE_KEPT;
}

bool forgetKeptPicture(PictureStorage &storage, const std::string &address) {
  std::string path = keptPicturePath(address);
  if (path.empty()) return true;
  if (storage.sizeOf(path) < 0) return true;
  return storage.remove(path);
}

int forgetHalfWrittenPictures(PictureStorage &storage) {
  int removed = 0;
  for (const std::string &name : storage.namesIn(KEPT_PICTURES_FOLDER)) {
    if (!endsWith(name, HALF_WRITTEN)) continue;
    if (storage.remove(std::string(KEPT_PICTURES_FOLDER) + "/" + name)) removed++;
  }
  return removed;
}

std::vector<std::string> keptPictureNames(PictureStorage &storage) {
  std::vector<std::string> whole;
  for (const std::string &name : storage.namesIn(KEPT_PICTURES_FOLDER)) {
    if (!endsWith(name, HALF_WRITTEN)) whole.push_back(name);
  }
  return whole;
}
