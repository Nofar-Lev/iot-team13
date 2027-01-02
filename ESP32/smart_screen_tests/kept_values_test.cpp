// Tries kept_values.cpp on a computer: the weather and the rates, and the time the device was
// last in step, kept in the storage and read back, with a storage that is full and one whose
// power is cut in the middle of a writing.
//
//   g++ -std=c++17 -I ../smart_screen -I . kept_values_test.cpp ../smart_screen/kept_values.cpp ../smart_screen/kept_pictures.cpp -o t && ./t
//
// also compiled: kept_pictures.cpp
#include "kept_values.h"
#include "stand_in_storage.h"
#include <cstdio>
#include <string>

static int failed = 0, checked = 0;
static void expect(bool ok, const char *what) {
  checked++;
  if (!ok) { failed++; printf("    FAILED: %s\n", what); }
}
static void test(const char *name) { printf("%s\n", name); }

static const std::string FIRST = "{\"version\":\"603b18b92d1c\",\"weather\":[{\"city\":\"Haifa\"}],\"exchange_rates\":[]}";
static const std::string LATER = "{\"version\":\"0c1d2e3f4a5b\",\"weather\":[{\"city\":\"Haifa\",\"condition\":\"rainy\"}],\"exchange_rates\":[]}";

int main() {
  test("A device that never fetched values has none kept");
  { StandInStorage storage;
    expect(readTheKeptValues(storage).empty(), "no values");
    int64_t seconds = 5;
    expect(!readTheTimeInStep(storage, seconds), "no time in step"); }

  test("The answer is kept as it came, and read back the same");
  { StandInStorage storage;
    expect(keepTheValues(storage, FIRST), "kept");
    expect(readTheKeptValues(storage) == FIRST, "character for character");
    expect(storage.files.count("/values.json") == 1 && storage.files.size() == 1, "one file, under its name");
    expect(keepTheValues(storage, LATER), "newer values are kept over them");
    expect(readTheKeptValues(storage) == LATER, "and are what is read"); }

  test("The power is cut while newer values are written: the ones before are still there, whole");
  for (long cutAfter : {0L, 1L, 40L, (long)LATER.size() - 1, (long)LATER.size()}) {
    StandInStorage storage;
    keepTheValues(storage, FIRST);
    storage.powerCutAfter = cutAfter;
    keepTheValues(storage, LATER);
    storage.powerBackOn();
    expect(readTheKeptValues(storage) == FIRST, "the values before"); }

  test("The power is cut between the writing and the rename: the ones before, or the new ones, never half");
  { StandInStorage storage;
    keepTheValues(storage, FIRST);
    storage.powerCutBeforeRename = true;
    keepTheValues(storage, LATER);
    storage.powerBackOn();
    std::string kept = readTheKeptValues(storage);
    expect(kept.empty() || kept == FIRST || kept == LATER, "nothing that is neither");
    expect(keepTheValues(storage, LATER) && readTheKeptValues(storage) == LATER, "and the next fetch keeps them"); }

  test("A storage that is full: not kept, and the ones before stay");
  { StandInStorage storage;
    keepTheValues(storage, FIRST);
    storage.takesOnly = 10;
    expect(!keepTheValues(storage, LATER), "it says that it was not kept");
    expect(readTheKeptValues(storage) == FIRST, "the values before");
    expect(storage.files.size() == 1, "and no leftover"); }

  test("What is not an answer is not kept, and not read");
  { StandInStorage storage;
    expect(!keepTheValues(storage, ""), "nothing");
    expect(!keepTheValues(storage, std::string(32 * 1024 + 1, 'x')), "something far too long");
    storage.files["/values.json"] = std::vector<uint8_t>(32 * 1024 + 1, 'x');
    expect(readTheKeptValues(storage).empty(), "a file far too long is not read");
    storage.files["/values.json"] = {};
    expect(readTheKeptValues(storage).empty(), "nor an empty one"); }

  test("The time in step is kept and read back");
  { StandInStorage storage;
    int64_t seconds = 0;
    expect(keepTheTimeInStep(storage, 1830350000), "kept");
    expect(readTheTimeInStep(storage, seconds) && seconds == 1830350000, "the same number");
    expect(keepTheTimeInStep(storage, 1830350900) && readTheTimeInStep(storage, seconds) && seconds == 1830350900, "a later one over it");
    expect(keepTheTimeInStep(storage, 5000000000LL) && readTheTimeInStep(storage, seconds) && seconds == 5000000000LL, "a time beyond the year 2038 too");
    expect(!keepTheTimeInStep(storage, 0) && !keepTheTimeInStep(storage, -5), "no time is not kept"); }

  test("The power is cut while the time is written: the time before stays");
  { StandInStorage storage;
    keepTheTimeInStep(storage, 1830350000);
    storage.powerCutAfter = 4;
    keepTheTimeInStep(storage, 1830350900);
    storage.powerBackOn();
    int64_t seconds = 0;
    expect(readTheTimeInStep(storage, seconds) && seconds == 1830350000, "the time before, whole"); }

  test("A file that does not hold a time counts as none");
  { StandInStorage storage;
    int64_t seconds = 7;
    storage.files["/values.in_step"] = {};
    expect(!readTheTimeInStep(storage, seconds), "empty");
    storage.files["/values.in_step"] = {'1', '8', 'x', '3'};
    expect(!readTheTimeInStep(storage, seconds), "a letter in it");
    storage.files["/values.in_step"] = {'-', '5'};
    expect(!readTheTimeInStep(storage, seconds), "a minus sign");
    storage.files["/values.in_step"] = {'1', '2', '\n'};
    expect(!readTheTimeInStep(storage, seconds), "a line end");
    storage.files["/values.in_step"] = std::vector<uint8_t>(21, '1');
    expect(!readTheTimeInStep(storage, seconds), "too many digits");
    storage.files["/values.in_step"] = {'0'};
    expect(!readTheTimeInStep(storage, seconds), "zero");
    expect(seconds == 7, "and what the caller had is not touched"); }

  test("The values and the time do not disturb the pictures, the layout or each other");
  { StandInStorage storage;
    storage.files["/layout.json"] = std::vector<uint8_t>(50, 2);
    storage.files["/pictures/calm-sea.jpg"] = std::vector<uint8_t>(800, 3);
    storage.files["/pictures.version"] = {'v', '1'};
    keepTheValues(storage, FIRST);
    keepTheTimeInStep(storage, 1830350000);
    expect(storage.files.size() == 5, "two files more, and no other");
    expect(storage.files["/layout.json"].size() == 50 && storage.files["/pictures/calm-sea.jpg"].size() == 800, "the others as they were");
    expect(forgetHalfWrittenPictures(storage) == 0, "nothing of theirs looks like a half-written picture"); }

  printf("\n%d checked, %d failed\n", checked, failed);
  if (failed) printf("THE VALUES ARE NOT KEPT AS THE RULES SAY\n");
  return failed ? 1 : 0;
}
