// picture_list.cpp - see picture_list.h

#include "picture_list.h"

const char *const KEPT_LIST_VERSION_FILE = "/pictures.version";

static const size_t LONGEST_VERSION = 40;      // the server's is 12 characters; it accepts up to 40

static bool isAVersion(const std::string &text) {
  if (text.empty() || text.size() > LONGEST_VERSION) return false;
  for (char c : text) {
    if (c <= ' ' || c > '~' || c == '"' || c == '\\') return false;    // it is sent inside JSON, as it is
  }
  return true;
}

std::string readVersionOfTheKeptList(PictureStorage &storage) {
  long size = storage.sizeOf(KEPT_LIST_VERSION_FILE);
  if (size <= 0 || size > (long)LONGEST_VERSION) return "";
  std::string version((size_t)size, ' ');
  if (storage.read(KEPT_LIST_VERSION_FILE, (uint8_t *)&version[0], (size_t)size) != size) return "";
  return isAVersion(version) ? version : "";
}

bool theListIsWanted(const PictureListFollowing &following, const std::string &versionTheServerSays) {
  if (!isAVersion(versionTheServerSays)) return false;                       // the answer names none
  if (versionTheServerSays == following.versionKept) return false;            // the storage holds it
  if (versionTheServerSays == following.versionGivenUp) return false;         // rule 6
  if (following.hasAList && following.list.version == versionTheServerSays) return false;   // it is being followed
  return true;
}

void followTheList(PictureListFollowing &following, const PictureList &list) {
  following.hasAList = true;
  following.list = list;
}

static bool isNamedBy(const PictureList &list, const std::string &fileName) {
  for (const std::string &address : list.addresses) {
    if (keptPictureName(address) == fileName) return true;
  }
  return false;
}

int forgetPicturesNotInTheList(PictureStorage &storage, const PictureListFollowing &following) {
  if (!following.hasAList) return 0;
  int removed = 0;
  for (const std::string &fileName : keptPictureNames(storage)) {
    if (isNamedBy(following.list, fileName)) continue;
    if (storage.remove(std::string(KEPT_PICTURES_FOLDER) + "/" + fileName)) removed++;
  }
  return removed;
}

std::string nextPictureOfTheList(PictureStorage &storage, const PictureListFollowing &following) {
  if (!following.hasAList) return "";
  for (const std::string &address : following.list.addresses) {
    if (keptPictureName(address).empty()) continue;              // it can never be kept
    if (keptPictureSize(storage, address) < 0) return address;
  }
  return "";
}

// The version is written as a picture is: under another name first, and renamed when whole
static bool writeVersionOfTheKeptList(PictureStorage &storage, const std::string &version) {
  std::string halfWritten = std::string(KEPT_LIST_VERSION_FILE) + ".part";
  long written = storage.write(halfWritten, (const uint8_t *)version.data(), version.size());
  if (written != (long)version.size()) { storage.remove(halfWritten); return false; }
  if (storage.sizeOf(KEPT_LIST_VERSION_FILE) >= 0) storage.remove(KEPT_LIST_VERSION_FILE);
  if (!storage.rename(halfWritten, KEPT_LIST_VERSION_FILE)) { storage.remove(halfWritten); return false; }
  return true;
}

bool finishTheListIfItIsKept(PictureStorage &storage, PictureListFollowing &following) {
  if (!following.hasAList || !isAVersion(following.list.version)) return false;
  if (!nextPictureOfTheList(storage, following).empty()) return false;
  if (!writeVersionOfTheKeptList(storage, following.list.version)) return false;
  following.versionKept = following.list.version;
  following.hasAList = false;
  following.list = PictureList();
  return true;
}

void giveUpTheList(PictureListFollowing &following) {
  if (!following.hasAList) return;
  following.versionGivenUp = following.list.version;
  following.hasAList = false;
  following.list = PictureList();
}
