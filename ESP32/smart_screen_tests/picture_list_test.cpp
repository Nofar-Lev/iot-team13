// Tries picture_list.cpp on a computer: following the server's list of all background pictures,
// by the six rules at the top of picture_list.h, as a device does over its life: brand new,
// switched off in the middle, a picture added, taken out, changed, and a storage that fails.
//
//   g++ -std=c++17 -I ../smart_screen -I . picture_list_test.cpp ../smart_screen/picture_list.cpp ../smart_screen/kept_pictures.cpp -o t && ./t
//
// also compiled: kept_pictures.cpp
#include "picture_list.h"
#include "stand_in_storage.h"
#include <cstdio>
#include <string>
#include <vector>

static int failed = 0, checked = 0;
static void expect(bool ok, const char *what) {
  checked++;
  if (!ok) { failed++; printf("    FAILED: %s\n", what); }
}
static void test(const char *name) { printf("%s\n", name); }

static std::string addressOf(const std::string &fileName) { return "static/backgrounds/" + fileName; }

static PictureList listOf(const std::string &version, const std::vector<std::string> &fileNames) {
  PictureList list;
  list.version = version;
  for (const std::string &fileName : fileNames) list.addresses.push_back(addressOf(fileName));
  return list;
}

static const std::vector<std::string> THE_SIX = {"soft-hills.jpg", "night-sky.jpg", "calm-sea.jpg",
                                                 "morning-mist.jpg", "lavender.jpg", "forest.jpg"};

static std::vector<uint8_t> aPicture(size_t length) { return std::vector<uint8_t>(length, 7); }

// What the device does for one missing picture: fetches it (here: makes it up) and keeps it
static bool fetchAndKeep(StandInStorage &storage, const std::string &address) {
  std::vector<uint8_t> bytes = aPicture(8000 + address.size());
  PictureKeeping how = keepPicture(storage, address, bytes.data(), bytes.size());
  return how == PICTURE_KEPT || how == PICTURE_WAS_KEPT_ALREADY;
}

// The device after a heartbeat's answer, again and again, until there is nothing left to do.
// Returns the addresses it fetched, in order.
static std::vector<std::string> followUntilDone(StandInStorage &storage, PictureListFollowing &following, const PictureList &theServersList) {
  std::vector<std::string> fetched;
  for (int heartbeat = 0; heartbeat < 50; heartbeat++) {
    if (theListIsWanted(following, theServersList.version)) {
      followTheList(following, theServersList);
      forgetPicturesNotInTheList(storage, following);
      continue;
    }
    std::string next = nextPictureOfTheList(storage, following);
    if (!next.empty()) {
      fetched.push_back(next);
      if (!fetchAndKeep(storage, next)) { giveUpTheList(following); break; }
      continue;
    }
    if (!finishTheListIfItIsKept(storage, following)) break;
  }
  return fetched;
}

// A device that starts: what it knows is what its storage holds
static PictureListFollowing aDeviceThatStarts(StandInStorage &storage) {
  PictureListFollowing following;
  following.versionKept = readVersionOfTheKeptList(storage);
  return following;
}

static bool isKept(StandInStorage &storage, const std::string &fileName) {
  return keptPictureSize(storage, addressOf(fileName)) > 0;
}

int main() {
  test("A device that has never followed a list holds none");
  { StandInStorage storage;
    expect(readVersionOfTheKeptList(storage).empty(), "no version in an empty storage");
    PictureListFollowing following = aDeviceThatStarts(storage);
    expect(nextPictureOfTheList(storage, following).empty(), "no list followed: nothing to fetch");
    expect(forgetPicturesNotInTheList(storage, following) == 0, "and nothing to remove");
    expect(!finishTheListIfItIsKept(storage, following), "and nothing to finish"); }

  test("Rule 2: when the list is fetched");
  { PictureListFollowing following;
    expect(theListIsWanted(following, "v1"), "a new device, and the server names a list: wanted");
    expect(!theListIsWanted(following, ""), "the answer names none: not wanted");
    expect(!theListIsWanted(following, std::string(41, 'a')), "something too long to be a version: not wanted");
    expect(!theListIsWanted(following, "v\"1"), "nor something that is not one");
    following.versionKept = "v1";
    expect(!theListIsWanted(following, "v1"), "the storage holds it: not wanted");
    expect(theListIsWanted(following, "v2"), "the server names another: wanted");
    followTheList(following, listOf("v2", THE_SIX));
    expect(!theListIsWanted(following, "v2"), "it is being followed: not fetched again at every heartbeat");
    expect(theListIsWanted(following, "v3"), "the server's list changed meanwhile: wanted"); }

  test("A brand new device: every picture is fetched, one after the other, in the list's order");
  { StandInStorage storage;
    PictureListFollowing following = aDeviceThatStarts(storage);
    PictureList v1 = listOf("v1", THE_SIX);
    followTheList(following, v1);
    for (size_t i = 0; i < THE_SIX.size(); i++) {
      expect(nextPictureOfTheList(storage, following) == addressOf(THE_SIX[i]), "the next one that is missing");
      expect(!finishTheListIfItIsKept(storage, following), "rule 5: not finished while one is missing");
      expect(following.versionKept.empty(), "and the device does not say that it has the list");
      expect(readVersionOfTheKeptList(storage).empty(), "nor is it written down");
      fetchAndKeep(storage, addressOf(THE_SIX[i]));
    }
    expect(nextPictureOfTheList(storage, following).empty(), "nothing is missing now");
    expect(finishTheListIfItIsKept(storage, following), "finished");
    expect(following.versionKept == "v1", "the device says v1 from now on");
    expect(!following.hasAList, "and follows no list any more");
    expect(readVersionOfTheKeptList(storage) == "v1", "it is written down, for after a restart");
    expect(!theListIsWanted(following, "v1"), "and the list is not fetched again"); }

  test("Switched off in the middle: after the restart only what is missing is fetched");
  { StandInStorage storage;
    PictureList v1 = listOf("v1", THE_SIX);
    { PictureListFollowing following = aDeviceThatStarts(storage);
      followTheList(following, v1);
      for (int i = 0; i < 3; i++) fetchAndKeep(storage, nextPictureOfTheList(storage, following)); }
    // ... the power goes. What the device knew in its working memory is gone.
    PictureListFollowing following = aDeviceThatStarts(storage);
    expect(following.versionKept.empty(), "it still says that it holds no list");
    expect(theListIsWanted(following, "v1"), "so the heartbeat tells it again, and the list is wanted");
    std::vector<std::string> fetched = followUntilDone(storage, following, v1);
    expect(fetched.size() == 3, "three are fetched, not six");
    expect(fetched.size() == 3 && fetched[0] == addressOf(THE_SIX[3]), "beginning with the fourth");
    expect(following.versionKept == "v1" && readVersionOfTheKeptList(storage) == "v1", "and then it holds the list"); }

  test("A device that holds the list starts again: nothing is fetched");
  { StandInStorage storage;
    PictureList v1 = listOf("v1", THE_SIX);
    { PictureListFollowing following = aDeviceThatStarts(storage); followUntilDone(storage, following, v1); }
    PictureListFollowing following = aDeviceThatStarts(storage);
    expect(following.versionKept == "v1", "it reads from its storage which list it holds");
    expect(!theListIsWanted(following, "v1"), "the list is not wanted");
    expect(followUntilDone(storage, following, v1).empty(), "and no picture is fetched"); }

  test("A picture is added to the catalog: that one alone is fetched");
  { StandInStorage storage;
    PictureListFollowing following = aDeviceThatStarts(storage);
    followUntilDone(storage, following, listOf("v1", THE_SIX));
    std::vector<std::string> seven = THE_SIX; seven.push_back("autumn.jpg");
    std::vector<std::string> fetched = followUntilDone(storage, following, listOf("v2", seven));
    expect(fetched.size() == 1 && fetched[0] == addressOf("autumn.jpg"), "one request for a picture");
    expect(following.versionKept == "v2", "and it holds the new list"); }

  test("Rule 3: a picture is taken out of the catalog: it is removed, and nothing is fetched");
  { StandInStorage storage;
    PictureListFollowing following = aDeviceThatStarts(storage);
    followUntilDone(storage, following, listOf("v1", THE_SIX));
    std::vector<std::string> five = {"soft-hills.jpg", "night-sky.jpg", "calm-sea.jpg", "morning-mist.jpg", "forest.jpg"};
    std::vector<std::string> fetched = followUntilDone(storage, following, listOf("v2", five));
    expect(fetched.empty(), "nothing is fetched");
    expect(!isKept(storage, "lavender.jpg"), "the one that is gone from the list is gone from the storage");
    for (const std::string &fileName : five) expect(isKept(storage, fileName), "the others are there");
    expect(following.versionKept == "v2", "and it holds the new list"); }

  test("A picture is changed: it has a new file name, so the old file goes and the new one is fetched");
  { StandInStorage storage;
    PictureListFollowing following = aDeviceThatStarts(storage);
    followUntilDone(storage, following, listOf("v1", THE_SIX));
    std::vector<std::string> changed = THE_SIX; changed[5] = "forest-v2.jpg";
    std::vector<std::string> fetched = followUntilDone(storage, following, listOf("v2", changed));
    expect(fetched.size() == 1 && fetched[0] == addressOf("forest-v2.jpg"), "the new picture is fetched");
    expect(!isKept(storage, "forest.jpg") && isKept(storage, "forest-v2.jpg"), "and the old one is not kept"); }

  test("Removing touches pictures only");
  { StandInStorage storage;
    PictureListFollowing following = aDeviceThatStarts(storage);
    followUntilDone(storage, following, listOf("v1", THE_SIX));
    storage.files["/layout.json"] = aPicture(50);
    storage.files["/reminders.json"] = aPicture(50);
    storage.files["/pictures/autumn.jpg.part"] = aPicture(10);       // a writing that is cut off: the start's to remove
    followTheList(following, listOf("v2", {"calm-sea.jpg"}));
    expect(forgetPicturesNotInTheList(storage, following) == 5, "the five that the list does not name are removed");
    expect(isKept(storage, "calm-sea.jpg"), "the one it names stays");
    expect(storage.files.count("/layout.json") && storage.files.count("/reminders.json"), "the layout and the reminders stay");
    expect(storage.files.count(KEPT_LIST_VERSION_FILE) == 1, "the version stays");
    expect(storage.files.count("/pictures/autumn.jpg.part") == 1, "a half-written file is not this rule's business"); }

  test("The list changes again while it is being followed: the newer one is followed");
  { StandInStorage storage;
    PictureListFollowing following = aDeviceThatStarts(storage);
    followTheList(following, listOf("v1", THE_SIX));
    fetchAndKeep(storage, nextPictureOfTheList(storage, following));            // soft-hills
    std::vector<std::string> fetched = followUntilDone(storage, following, listOf("v2", {"soft-hills.jpg", "autumn.jpg"}));
    expect(fetched.size() == 1 && fetched[0] == addressOf("autumn.jpg"), "only what the newer list needs is fetched");
    expect(following.versionKept == "v2", "and it is the newer list that it holds"); }

  test("An address that gives no file name does not hold the list up");
  { StandInStorage storage;
    PictureListFollowing following = aDeviceThatStarts(storage);
    PictureList list = listOf("v1", {"calm-sea.jpg"});
    list.addresses.push_back("static/backgrounds/");                          // nothing after the slash
    list.addresses.push_back("static/backgrounds/a b.jpg");
    std::vector<std::string> fetched = followUntilDone(storage, following, list);
    expect(fetched.size() == 1, "the one that can be kept is fetched, the others are passed over");
    expect(following.versionKept == "v1", "and the list is finished"); }

  test("Rule 5: the version cannot be written: the device does not say that it has the list, and tries again");
  { StandInStorage storage;
    PictureListFollowing following = aDeviceThatStarts(storage);
    followTheList(following, listOf("v1", {"calm-sea.jpg"}));
    fetchAndKeep(storage, addressOf("calm-sea.jpg"));
    storage.takesOnly = 0;                                                    // the storage takes nothing more
    expect(!finishTheListIfItIsKept(storage, following), "not finished");
    expect(following.versionKept.empty() && following.hasAList, "it says nothing, and still follows the list");
    expect(readVersionOfTheKeptList(storage).empty(), "nothing is written under the version's name");
    storage.takesOnly = -1;
    expect(finishTheListIfItIsKept(storage, following), "at the next heartbeat it can");
    expect(readVersionOfTheKeptList(storage) == "v1", "and it is written"); }

  test("The power is cut while the version is written: the old version stays, whole");
  { StandInStorage storage;
    { PictureListFollowing following = aDeviceThatStarts(storage); followUntilDone(storage, following, listOf("v1", THE_SIX)); }
    PictureListFollowing following = aDeviceThatStarts(storage);
    followTheList(following, listOf("a-much-longer-version-2", THE_SIX));
    storage.powerCutAfter = 5;                                                // five characters of the new version are written
    finishTheListIfItIsKept(storage, following);
    storage.powerBackOn();
    expect(readVersionOfTheKeptList(storage) == "v1", "the device still holds v1, and says so");
    PictureListFollowing afterwards = aDeviceThatStarts(storage);
    expect(theListIsWanted(afterwards, "a-much-longer-version-2"), "so it is told again, and finishes then"); }

  test("A version file that is damaged counts as none");
  { StandInStorage storage;
    storage.files[KEPT_LIST_VERSION_FILE] = {};
    expect(readVersionOfTheKeptList(storage).empty(), "an empty file");
    storage.files[KEPT_LIST_VERSION_FILE] = std::vector<uint8_t>(41, 'a');
    expect(readVersionOfTheKeptList(storage).empty(), "one that is too long");
    storage.files[KEPT_LIST_VERSION_FILE] = {'v', '1', '\n'};
    expect(readVersionOfTheKeptList(storage).empty(), "one with a line end in it");
    storage.files[KEPT_LIST_VERSION_FILE] = {'v', '"', '1'};
    expect(readVersionOfTheKeptList(storage).empty(), "one with a quotation mark in it");
    storage.files[KEPT_LIST_VERSION_FILE] = {'0', '8', '1', '9', '6', '0', '0', '7', '5', '1', '1', '4'};
    expect(readVersionOfTheKeptList(storage) == "081960075114", "and a good one is read"); }

  test("Rule 6: a storage that is full: the list is given up, and the server is not asked again and again");
  { StandInStorage storage;
    PictureListFollowing following = aDeviceThatStarts(storage);
    PictureList v1 = listOf("v1", THE_SIX);
    storage.takesOnly = 100;                                                  // no picture fits
    std::vector<std::string> fetched = followUntilDone(storage, following, v1);
    expect(fetched.size() == 1, "one picture is fetched, and cannot be kept");
    expect(!following.hasAList && following.versionKept.empty(), "the list is not followed, and not held");
    expect(!theListIsWanted(following, "v1"), "it is not wanted again at the next heartbeat");
    expect(followUntilDone(storage, following, v1).empty(), "so nothing more is fetched");
    expect(theListIsWanted(following, "v2"), "another list would be tried");
    PictureListFollowing afterARestart = aDeviceThatStarts(storage);
    expect(theListIsWanted(afterARestart, "v1"), "and after a restart this one is tried once more"); }

  test("Giving up with no list followed changes nothing");
  { PictureListFollowing following;
    following.versionKept = "v1";
    giveUpTheList(following);
    expect(following.versionKept == "v1" && following.versionGivenUp.empty(), "as it was"); }

  test("A list with a version and no pictures: the storage is emptied of pictures, and the list is held");
  { StandInStorage storage;
    PictureListFollowing following = aDeviceThatStarts(storage);
    followUntilDone(storage, following, listOf("v1", THE_SIX));
    std::vector<std::string> fetched = followUntilDone(storage, following, listOf("v2", {}));
    expect(fetched.empty() && keptPictureNames(storage).empty(), "no picture is kept");
    expect(following.versionKept == "v2", "and it holds that list"); }

  test("A list without a version is never finished");
  { StandInStorage storage;
    PictureListFollowing following;
    followTheList(following, listOf("", {"calm-sea.jpg"}));
    fetchAndKeep(storage, addressOf("calm-sea.jpg"));
    expect(!finishTheListIfItIsKept(storage, following), "not finished");
    expect(readVersionOfTheKeptList(storage).empty(), "nothing is written"); }

  printf("\n%d checked, %d failed\n", checked, failed);
  if (failed) printf("THE LIST IS NOT FOLLOWED AS THE RULES SAY\n");
  return failed ? 1 : 0;
}
