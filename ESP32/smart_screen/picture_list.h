// picture_list.h
// Following the server's list of all background pictures, so that the device's storage holds
// exactly the pictures that can be chosen in the web app: a background that is chosen there
// shows at once, with nothing to fetch, and a picture that was taken out is not kept for ever.
//
// How it goes (Documentation/server_api_for_the_device.md, "All the pictures there are"):
//
//   1. With every heartbeat the device says which version of the list its storage holds
//      completely, or that it holds none. The answer names the newest version.
//   2. When the two differ, the device fetches the list: the version, and every picture's address.
//   3. It removes from its storage every picture that the list does not name. No screen can
//      still need one: the server gives such a screen another background.
//   4. It fetches the pictures that it does not have, one at a time (kept_pictures.h).
//   5. Only when every picture of the list is in the storage does it write the list's version
//      down, and say it in its heartbeats. Until then it goes on saying the version it had, so
//      a device that is switched off in the middle loses nothing: it is told again.
//   6. A list that the storage cannot take (it is full, or failing) is given up until the
//      device starts again. The pictures of the screens are then kept in working memory only,
//      as before there was a storage for them, and the server is not asked again and again.
//
// Nothing here knows the board, the network or JSON: the program hands over what it fetched.
// On a computer a test follows lists against a stand-in for the storage.

#pragma once
#include <string>
#include <vector>
#include "kept_pictures.h"

// The list as the server gives it
struct PictureList {
  std::string version;
  std::vector<std::string> addresses;      // "static/backgrounds/calm-sea.jpg", ...
};

struct PictureListFollowing {
  std::string versionKept;       // the list whose pictures are all in the storage; empty: none
  bool hasAList = false;         // a list was fetched, and not every picture of it is kept yet
  PictureList list;              // that list
  std::string versionGivenUp;    // rule 6: a list that the storage could not take
};

extern const char *const KEPT_LIST_VERSION_FILE;   // "/pictures.version"

// At the device's start: reads which list the storage holds completely. Empty when none.
std::string readVersionOfTheKeptList(PictureStorage &storage);

// Rule 2: is the list to be fetched now? versionTheServerSays: from the heartbeat's answer;
// empty when the answer names none.
bool theListIsWanted(const PictureListFollowing &following, const std::string &versionTheServerSays);

// After the list was fetched: it is the one that is followed from now on
void followTheList(PictureListFollowing &following, const PictureList &list);

// Rule 3: removes the kept pictures that the followed list does not name. How many were removed.
int forgetPicturesNotInTheList(PictureStorage &storage, const PictureListFollowing &following);

// Rule 4: the address of a picture of the followed list that is not in the storage; empty
// when none is missing, or no list is followed. An address that gives no file name can never
// be kept, and is passed over.
std::string nextPictureOfTheList(PictureStorage &storage, const PictureListFollowing &following);

// Rule 5: when nothing is missing, writes the version down and stops following. true when the
// storage now holds this list completely, and says so. false: something is still missing, no
// list is followed, or the version could not be written (then it is tried again).
bool finishTheListIfItIsKept(PictureStorage &storage, PictureListFollowing &following);

// Rule 6
void giveUpTheList(PictureListFollowing &following);
