// picture_storage_on_the_board.cpp - see picture_storage_on_the_board.h

#include "picture_storage_on_the_board.h"
#include <Arduino.h>
#include <FFat.h>

namespace {

class StorageOfTheBoard : public PictureStorage {
 public:
  long sizeOf(const std::string &path) override {
    if (!FFat.exists(path.c_str())) return -1;
    File file = FFat.open(path.c_str(), FILE_READ);
    if (!file || file.isDirectory()) return -1;
    long size = (long)file.size();
    file.close();
    return size;
  }

  long read(const std::string &path, uint8_t *into, size_t most) override {
    File file = FFat.open(path.c_str(), FILE_READ);
    if (!file || file.isDirectory()) return -1;
    long got = (long)file.read(into, most);
    file.close();
    return got;
  }

  long write(const std::string &path, const uint8_t *bytes, size_t length) override {
    File file = FFat.open(path.c_str(), FILE_WRITE);       // a new file, or the old one emptied
    if (!file) return -1;
    long written = (long)file.write(bytes, length);
    file.close();
    return written;
  }

  bool rename(const std::string &from, const std::string &to) override {
    return FFat.rename(from.c_str(), to.c_str());
  }

  bool remove(const std::string &path) override {
    return FFat.remove(path.c_str());
  }

  bool makeFolder(const std::string &folder) override {
    return FFat.exists(folder.c_str()) || FFat.mkdir(folder.c_str());
  }

  std::vector<std::string> namesIn(const std::string &folder) override {
    std::vector<std::string> names;
    File inFolder = FFat.open(folder.c_str());
    if (!inFolder || !inFolder.isDirectory()) return names;
    for (File file = inFolder.openNextFile(); file; file = inFolder.openNextFile()) {
      if (!file.isDirectory()) {
        std::string name = file.name();                    // with or without the folder, by the library's version
        size_t lastSlash = name.rfind('/');
        names.push_back(lastSlash == std::string::npos ? name : name.substr(lastSlash + 1));
      }
      file.close();
    }
    inFolder.close();
    return names;
  }
};

}  // namespace

PictureStorage &pictureStorageOnTheBoard() {
  static StorageOfTheBoard storage;
  return storage;
}

void sayHowFullTheStorageIs() {
  Serial.printf("  the storage: %u of %u bytes in use\n", (unsigned)FFat.usedBytes(), (unsigned)FFat.totalBytes());
}
