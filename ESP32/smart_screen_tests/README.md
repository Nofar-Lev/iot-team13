# The device's program, tried on a computer

Parts of the device's program that need no board: they are plain logic, with no screen, no
network and no chip in them. Each is tried here by a small program that is compiled for the
computer and run.

**It does not replace a run on the board.** It finds mistakes in the logic before a program
is put on the device, which takes long.

| Test | What it tries | Of the program |
|---|---|---|
| `server_jobs_test.cpp` | Which request to the server goes next, by six rules: one at a time; what a person waits for first; then the heartbeat; then data in its order; data waits while the Voice page is busy; a short rest between requests. Among the cases: with a picture always waiting to be fetched, every due heartbeat still goes, never more than about four seconds apart | `smart_screen/server_jobs.cpp` |
| `answer_reading_test.cpp` | Reading the server's answer: whole at once; in two pieces with the second late; a piece that never comes; a connection that ends in the middle; bytes that trickle in; the clock going round to zero. It checks that the reader **sleeps while it waits and never spins**, and that it gives up at its limit of time | `smart_screen/answer_reading.cpp` |
| `kept_pictures_test.cpp` | Keeping a background picture in the storage: under which name; read back byte for byte; the power cut at several points of a writing, and after it; a storage that is full; a rename that fails; a kept picture is not written again; a damaged one is forgotten; what a cut-off writing left is removed at the start, and nothing else. The runner also takes the "other name first" out of a copy of the keeper, and the test has to notice | `kept_pictures.h/.cpp` |
| `picture_list_test.cpp` | Following the server's list of all pictures: a brand new device fetches every one, in order, and says that it holds the list only when the last is kept; switched off in the middle, it fetches only what is missing; a picture added, taken out, changed; the list changing while it is followed; the version that cannot be written, and the power cut while it is; a storage that is full: the list is given up and the server is not asked again. The runner also takes the "is anything missing" out of a copy of the follower, and the test has to notice | `picture_list.h/.cpp`, with `kept_pictures.cpp` |

## To run them

From the repository's folder, all of them:

```
python3 -m pytest ESP32/smart_screen_tests
```

Or one by hand:

```
cd ESP32/smart_screen_tests
g++ -std=c++17 -I ../smart_screen answer_reading_test.cpp ../smart_screen/answer_reading.cpp -o answer_reading_test
./answer_reading_test
```

`stand_in_storage.h` is the storage that these tests hand to the program: in the computer's
memory, and able to be full, to fail a rename, and to lose its power in the middle of a
writing. A test program that needs more than one file of the device's program names the
others in a line `// also compiled: ...`.

It needs `g++` and, for the first way, Python with `pytest`. Where there is no `g++`, the
tests are skipped.
