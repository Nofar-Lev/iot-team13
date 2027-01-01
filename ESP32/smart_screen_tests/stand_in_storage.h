// stand_in_storage.h
// A storage in the computer's memory, in the shape that kept_pictures.h asks for, for the test
// programs of this folder. It can be made to misbehave as a real one does: to be full, to fail
// a rename, and to lose its power in the middle of a writing.

#pragma once
#include <map>
#include <string>
#include <vector>
#include "kept_pictures.h"

class StandInStorage : public PictureStorage {
 public:
  std::map<std::string, std::vector<uint8_t>> files;
  bool hasThePicturesFolder = false;
  int writes = 0;                 // how many files were written
  long takesOnly = -1;            // the storage is full: a write takes so many bytes, and goes on living
  long powerCutAfter = -1;        // the power is cut when so many bytes of the next write are on the storage
  bool powerCutBeforeRename = false;
  bool renamingFails = false;
  bool hasPower = true;

  // The device is switched on again: what was on the storage is still there
  void powerBackOn() { hasPower = true; powerCutAfter = -1; powerCutBeforeRename = false; }

  long sizeOf(const std::string &path) override {
    if (!hasPower) return -1;
    auto file = files.find(path);
    return file == files.end() ? -1 : (long)file->second.size();
  }
  long read(const std::string &path, uint8_t *into, size_t most) override {
    if (!hasPower) return -1;
    auto file = files.find(path);
    if (file == files.end()) return -1;
    size_t count = file->second.size() < most ? file->second.size() : most;
    for (size_t i = 0; i < count; i++) into[i] = file->second[i];
    return (long)count;
  }
  long write(const std::string &path, const uint8_t *bytes, size_t length) override {
    if (!hasPower) return -1;
    writes++;
    size_t taken = length;
    if (takesOnly >= 0 && (size_t)takesOnly < taken) taken = (size_t)takesOnly;
    if (powerCutAfter >= 0 && (size_t)powerCutAfter < taken) taken = (size_t)powerCutAfter;
    files[path] = std::vector<uint8_t>(bytes, bytes + taken);
    if (powerCutAfter >= 0) { hasPower = false; return -1; }       // the program never sees an answer
    return (long)taken;
  }
  bool rename(const std::string &from, const std::string &to) override {
    if (powerCutBeforeRename) hasPower = false;
    if (!hasPower || renamingFails) return false;
    if (files.count(to) || !files.count(from)) return false;         // as the board's storage: not onto a file that exists
    files[to] = files[from];
    files.erase(from);
    return true;
  }
  bool remove(const std::string &path) override {
    if (!hasPower) return false;
    return files.erase(path) > 0;
  }
  bool makeFolder(const std::string &folder) override {
    if (!hasPower) return false;
    if (folder == KEPT_PICTURES_FOLDER) hasThePicturesFolder = true;
    return true;
  }
  std::vector<std::string> namesIn(const std::string &folder) override {
    std::vector<std::string> names;
    if (!hasPower) return names;
    std::string start = folder + "/";
    for (const auto &file : files) {
      if (file.first.compare(0, start.size(), start) == 0) names.push_back(file.first.substr(start.size()));
    }
    return names;
  }
};
