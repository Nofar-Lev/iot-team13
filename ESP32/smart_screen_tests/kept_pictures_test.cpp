// Tries kept_pictures.cpp on a computer: keeping a background picture in the device's storage,
// by the four rules at the top of kept_pictures.h, with a storage that fills up, that fails,
// and whose power is cut in the middle of a writing.
//
//   g++ -std=c++17 -I ../smart_screen kept_pictures_test.cpp ../smart_screen/kept_pictures.cpp -o t && ./t
#include "kept_pictures.h"
#include <cstdio>
#include <map>
#include <string>
#include <vector>

static int failed = 0, checked = 0;
static void expect(bool ok, const char *what) {
  checked++;
  if (!ok) { failed++; printf("    FAILED: %s\n", what); }
}
static void test(const char *name) { printf("%s\n", name); }

// A storage in the computer's memory, which can be made to misbehave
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

static const std::string SEA = "static/backgrounds/calm-sea.jpg";
static const std::string HILLS = "static/backgrounds/soft-hills.jpg";
static const std::string SEA_KEPT = "/pictures/calm-sea.jpg";
static const std::string SEA_HALF = "/pictures/calm-sea.jpg.part";

static std::vector<uint8_t> aPictureOf(size_t length, uint8_t firstByte) {
  std::vector<uint8_t> bytes(length);
  for (size_t i = 0; i < length; i++) bytes[i] = (uint8_t)(firstByte + i * 7);
  return bytes;
}

// What the device does when it needs a picture it has kept: asks for the size, then reads
static bool keptIs(PictureStorage &storage, const std::string &address, const std::vector<uint8_t> &bytes) {
  long size = keptPictureSize(storage, address);
  if (size != (long)bytes.size()) return false;
  std::vector<uint8_t> read(bytes.size());
  return readKeptPicture(storage, address, read.data(), read.size()) && read == bytes;
}

// THE thing this is for: nothing under a picture's own name is ever anything but a whole picture
static bool nothingHalfUnderAPicturesName(StandInStorage &storage, const std::string &path, size_t wholeLength) {
  long size = storage.sizeOf(path);
  return size < 0 || size == (long)wholeLength;
}

int main() {
  std::vector<uint8_t> sea = aPictureOf(8563, 3), hills = aPictureOf(8484, 90);

  test("Rule 1: the name a picture is kept under");
  { expect(keptPictureName(SEA) == "calm-sea.jpg", "what follows the last slash");
    expect(keptPicturePath(SEA) == SEA_KEPT, "in the pictures' folder");
    expect(keptPictureName("forest-v2.jpg") == "forest-v2.jpg", "an address with no slash is its own name");
    expect(keptPictureName("static/backgrounds/Night_Sky.2.JPG") == "Night_Sky.2.JPG", "letters, digits, dot, dash, underscore"); }

  test("An address that gives no usable name is not kept under any");
  { expect(keptPictureName("") == "", "an empty address");
    expect(keptPictureName("static/backgrounds/") == "", "nothing after the slash");
    expect(keptPictureName("static/backgrounds/..") == "", "two dots");
    expect(keptPictureName("static/backgrounds/.hidden") == "", "a name that begins with a dot");
    expect(keptPictureName("static/backgrounds/a b.jpg") == "", "a space");
    expect(keptPictureName("static/backgrounds/a\\b.jpg") == "", "a backslash");
    expect(keptPictureName("static/backgrounds/sea.jpg?x=1") == "", "a question mark");
    expect(keptPictureName("static/backgrounds/sea.jpg.part") == "", "a name that would look half-written");
    expect(keptPictureName("x/" + std::string(65, 'a')) == "", "longer than 64");
    expect(keptPictureName("x/" + std::string(64, 'a')).size() == 64, "64 is allowed");
    expect(keptPicturePath("static/backgrounds/") == "", "and so no path");
    StandInStorage storage;
    expect(keepPicture(storage, "static/backgrounds/", sea.data(), sea.size()) == PICTURE_HAS_NO_NAME, "keeping it says so");
    expect(storage.files.empty(), "and writes nothing");
    expect(keptPictureSize(storage, "static/backgrounds/") < 0, "and it is not kept"); }

  test("A picture is kept, and read back byte for byte");
  { StandInStorage storage;
    expect(keptPictureSize(storage, SEA) < 0, "not kept before");
    expect(keepPicture(storage, SEA, sea.data(), sea.size()) == PICTURE_KEPT, "kept");
    expect(storage.hasThePicturesFolder, "the folder was made");
    expect(storage.files.count(SEA_KEPT) == 1, "under its own name");
    expect(storage.files.count(SEA_HALF) == 0, "and nothing is left under the other name");
    expect(keptIs(storage, SEA, sea), "the same bytes come back");
    expect(keptPictureSize(storage, HILLS) < 0, "another picture is not kept by that"); }

  test("Rule 2: it is written under another name first");
  { StandInStorage storage;
    storage.powerCutAfter = (long)sea.size();            // every byte is on the storage; the power goes before the rename
    keepPicture(storage, SEA, sea.data(), sea.size());
    storage.powerBackOn();
    expect(storage.files.count(SEA_HALF) == 1, "the bytes went to the other name");
    expect(storage.files.count(SEA_KEPT) == 0, "and not to the picture's own"); }

  test("The power is cut in the middle of the writing: no half picture under the picture's name");
  for (long cutAfter : {0L, 1L, 4096L, (long)sea.size() - 1}) {
    StandInStorage storage;
    storage.powerCutAfter = cutAfter;
    keepPicture(storage, SEA, sea.data(), sea.size());
    storage.powerBackOn();
    expect(nothingHalfUnderAPicturesName(storage, SEA_KEPT, sea.size()), "nothing half under its name");
    expect(keptPictureSize(storage, SEA) < 0, "the device knows that it does not have it");
    expect(forgetHalfWrittenPictures(storage) == 1, "rule 3: at the next start the leftover is removed");
    expect(storage.files.empty(), "and the storage is clean");
    expect(keepPicture(storage, SEA, sea.data(), sea.size()) == PICTURE_KEPT, "it is fetched and kept again");
    expect(keptIs(storage, SEA, sea), "whole this time"); }

  test("The power is cut after the writing and before the rename");
  { StandInStorage storage;
    storage.powerCutBeforeRename = true;
    keepPicture(storage, SEA, sea.data(), sea.size());
    storage.powerBackOn();
    expect(keptPictureSize(storage, SEA) < 0, "not kept");
    expect(forgetHalfWrittenPictures(storage) == 1, "the leftover is removed at the next start");
    expect(storage.files.empty(), "clean"); }

  test("The storage is full: the picture is not kept, and nothing is left of it");
  { StandInStorage storage;
    storage.takesOnly = 5000;
    expect(keepPicture(storage, SEA, sea.data(), sea.size()) == PICTURE_NOT_WRITTEN, "it says that it was not written");
    expect(storage.files.empty(), "neither under its name nor under the other");
    expect(keptPictureSize(storage, SEA) < 0, "not kept"); }

  test("The rename fails: not kept, nothing left");
  { StandInStorage storage;
    storage.renamingFails = true;
    expect(keepPicture(storage, SEA, sea.data(), sea.size()) == PICTURE_NOT_RENAMED, "it says so");
    expect(storage.files.empty(), "nothing is left");
    storage.renamingFails = false;
    expect(keepPicture(storage, SEA, sea.data(), sea.size()) == PICTURE_KEPT, "and the next try keeps it"); }

  test("Rule 4: a picture that is kept is not written again");
  { StandInStorage storage;
    keepPicture(storage, SEA, sea.data(), sea.size());
    int writesBefore = storage.writes;
    expect(keepPicture(storage, SEA, sea.data(), sea.size()) == PICTURE_WAS_KEPT_ALREADY, "it says that it was there");
    expect(storage.writes == writesBefore, "and nothing was written"); }

  test("A file of the picture's name with another length is replaced by the picture");
  { StandInStorage storage;
    storage.files[SEA_KEPT] = std::vector<uint8_t>(100, 0);          // something else under this name
    expect(keepPicture(storage, SEA, sea.data(), sea.size()) == PICTURE_KEPT, "kept");
    expect(keptIs(storage, SEA, sea), "the picture is what is there now"); }

  test("...and a power cut while it is being replaced leaves the old file or none, never half of the new");
  { StandInStorage storage;
    storage.files[SEA_KEPT] = std::vector<uint8_t>(100, 0);
    storage.powerCutAfter = 3000;
    keepPicture(storage, SEA, sea.data(), sea.size());
    storage.powerBackOn();
    expect(storage.files[SEA_KEPT].size() == 100, "the writing did not touch the file of that name");
    forgetHalfWrittenPictures(storage);
    expect(storage.files.size() == 1, "the leftover is gone, the old file is there"); }

  test("Two pictures are kept apart");
  { StandInStorage storage;
    keepPicture(storage, SEA, sea.data(), sea.size());
    keepPicture(storage, HILLS, hills.data(), hills.size());
    expect(keptIs(storage, SEA, sea) && keptIs(storage, HILLS, hills), "each gives its own bytes");
    std::vector<std::string> names = keptPictureNames(storage);
    expect(names.size() == 2 && names[0] == "calm-sea.jpg" && names[1] == "soft-hills.jpg", "both are listed"); }

  test("Reading: only a whole picture, of the length that was asked for");
  { StandInStorage storage;
    std::vector<uint8_t> into(sea.size());
    expect(!readKeptPicture(storage, SEA, into.data(), into.size()), "a picture that is not kept is not read");
    keepPicture(storage, SEA, sea.data(), sea.size());
    expect(!readKeptPicture(storage, SEA, into.data(), into.size() - 1), "not with another length");
    expect(!readKeptPicture(storage, SEA, nullptr, into.size()), "not into nothing");
    storage.files[SEA_KEPT].resize(10);                              // the file was damaged meanwhile
    expect(!readKeptPicture(storage, SEA, into.data(), into.size()), "not when the file is shorter than it was"); }

  test("An empty file is no picture");
  { StandInStorage storage;
    storage.files[SEA_KEPT] = {};
    expect(keptPictureSize(storage, SEA) < 0, "it counts as not kept");
    expect(keepPicture(storage, SEA, sea.data(), 0) == PICTURE_NOT_WRITTEN, "and no bytes are not kept as a picture"); }

  test("A damaged picture is forgotten, and can then be kept again");
  { StandInStorage storage;
    keepPicture(storage, SEA, sea.data(), sea.size());
    keepPicture(storage, HILLS, hills.data(), hills.size());
    expect(forgetKeptPicture(storage, SEA), "forgotten");
    expect(keptPictureSize(storage, SEA) < 0, "it is not kept any more");
    expect(keptIs(storage, HILLS, hills), "the other one is untouched");
    expect(forgetKeptPicture(storage, SEA), "forgetting what is not there is no failure");
    expect(keepPicture(storage, SEA, sea.data(), sea.size()) == PICTURE_KEPT, "kept again"); }

  test("Rule 3 touches only what was left half-written");
  { StandInStorage storage;
    keepPicture(storage, SEA, sea.data(), sea.size());
    storage.files["/pictures/lavender.jpg.part"] = std::vector<uint8_t>(300, 1);
    storage.files["/pictures/forest.jpg.part"] = std::vector<uint8_t>(0);
    storage.files["/layout.json"] = std::vector<uint8_t>(50, 2);       // the layout, in the storage's top folder
    storage.files["/reminders.json.part"] = std::vector<uint8_t>(5, 2);  // not in the pictures' folder: not ours
    expect(forgetHalfWrittenPictures(storage) == 2, "the two leftovers of pictures are removed");
    expect(keptIs(storage, SEA, sea), "a whole picture stays");
    expect(storage.files.count("/layout.json") == 1 && storage.files.count("/reminders.json.part") == 1, "files elsewhere stay");
    expect(forgetHalfWrittenPictures(storage) == 0, "a second time there is nothing to remove");
    std::vector<std::string> names = keptPictureNames(storage);
    expect(names.size() == 1 && names[0] == "calm-sea.jpg", "the list of kept pictures has the whole one only"); }

  test("The words for the Serial Monitor");
  { for (PictureKeeping how : {PICTURE_KEPT, PICTURE_WAS_KEPT_ALREADY, PICTURE_HAS_NO_NAME, PICTURE_NOT_WRITTEN, PICTURE_NOT_RENAMED}) {
      expect(std::string(pictureKeepingInWords(how)).size() > 5, "every outcome has words");
    } }

  printf("\n%d checked, %d failed\n", checked, failed);
  if (failed) printf("A PICTURE COULD BE LEFT HALF-WRITTEN, OR IS NOT KEPT AS THE RULES SAY\n");
  return failed ? 1 : 0;
}
