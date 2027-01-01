// kept_pictures.h
// The background pictures that the device keeps in its storage, so that a picture is fetched
// from the server once and is there after every restart, with or without internet.
//
// The rules:
//
//   1. A picture is kept under its own file name, in one folder: the picture at
//      "static/backgrounds/calm-sea.jpg" is kept as "/pictures/calm-sea.jpg".
//   2. It is written under another name first ("calm-sea.jpg.part"), and renamed when all of
//      it is written. A power cut in the middle of the writing then never leaves half a
//      picture that looks like a whole one, and that would never be fetched again.
//   3. When the device starts, whatever is left under such a name is removed.
//   4. A picture that is kept is not written again: a picture never changes under its name
//      (a changed picture gets a new file name on the server).
//
// Nothing in this file knows the board: it is handed the storage as something that can read,
// write, rename and remove. On the board that is the FFat storage
// (picture_storage_on_the_board.h); on a computer a test hands it a stand-in, and cuts the
// power in the middle of a writing.

#pragma once
#include <stddef.h>
#include <stdint.h>
#include <string>
#include <vector>

// What the pictures are kept in
class PictureStorage {
 public:
  virtual ~PictureStorage() {}
  // How many bytes the file has. Below 0: there is no such file.
  virtual long sizeOf(const std::string &path) = 0;
  // Reads up to `most` bytes of the file into `into`. How many were read; below 0: it failed.
  virtual long read(const std::string &path, uint8_t *into, size_t most) = 0;
  // Writes the file anew, with these bytes. How many were written, which may be fewer than
  // asked when the storage is full; below 0: the file could not be opened.
  virtual long write(const std::string &path, const uint8_t *bytes, size_t length) = 0;
  virtual bool rename(const std::string &from, const std::string &to) = 0;
  virtual bool remove(const std::string &path) = 0;
  // The folder is there afterwards, whether it was made now or before
  virtual bool makeFolder(const std::string &folder) = 0;
  // The names of the files in the folder, without the folder
  virtual std::vector<std::string> namesIn(const std::string &folder) = 0;
};

extern const char *const KEPT_PICTURES_FOLDER;   // "/pictures"

// The file name a picture is kept under: what follows the address's last "/". Empty when the
// address has no name that can be a file's (nothing after the "/", other characters than
// letters, digits, ".", "-" and "_", longer than 64, or one that would look half-written).
std::string keptPictureName(const std::string &address);

// Where it is kept: "/pictures/calm-sea.jpg". Empty when the address has no usable name.
std::string keptPicturePath(const std::string &address);

// How many bytes the kept picture has. Below 0: it is not kept.
long keptPictureSize(PictureStorage &storage, const std::string &address);

// Reads the kept picture into `into`, which has room for `length` bytes: the number that
// keptPictureSize() gave. false when not all of it could be read.
bool readKeptPicture(PictureStorage &storage, const std::string &address, uint8_t *into, size_t length);

enum PictureKeeping {
  PICTURE_KEPT,              // it is in the storage, whole
  PICTURE_WAS_KEPT_ALREADY,  // it was there, with this length: nothing was written
  PICTURE_HAS_NO_NAME,       // the address gives no file name to keep it under
  PICTURE_NOT_WRITTEN,       // the storage did not take all of it (full, or failing)
  PICTURE_NOT_RENAMED        // written whole, and could not be given its name
};

// For the Serial Monitor
const char *pictureKeepingInWords(PictureKeeping how);

// Keeps these bytes as the picture of this address (rules 2 and 4). On anything but the first
// two outcomes nothing is left in the storage under the picture's name.
PictureKeeping keepPicture(PictureStorage &storage, const std::string &address, const uint8_t *bytes, size_t length);

// Removes a kept picture: one that turned out to be damaged. true when it is not there afterwards.
bool forgetKeptPicture(PictureStorage &storage, const std::string &address);

// Rule 3, for the device's start: removes what a writing that was cut off left behind.
// Returns how many files were removed.
int forgetHalfWrittenPictures(PictureStorage &storage);

// The file names of the pictures that are kept whole, for the Serial Monitor
std::vector<std::string> keptPictureNames(PictureStorage &storage);
