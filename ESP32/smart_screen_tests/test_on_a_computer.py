"""Compiles each test program of this folder for the computer, and runs it.

A test program is a .cpp file here whose name ends in _test.cpp. It is compiled together with
the file of the device's program that it tries (the same name without _test, in
../smart_screen), prints what it checks, and ends with 0 when everything held.

A file that needs more of the device's program says so in a line of its own:

    // also compiled: kept_pictures.cpp
"""
import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PROGRAM = HERE.parent / "smart_screen"
TEST_PROGRAMS = sorted(HERE.glob("*_test.cpp"))

pytestmark = pytest.mark.skipif(shutil.which("g++") is None, reason="there is no g++ on this computer")


ALSO_COMPILED = "// also compiled:"


def what_it_also_needs(test_program: Path) -> list[Path]:
    """The other files of the device's program that the test program names."""
    lines = test_program.read_text(encoding="utf-8").splitlines()
    return [PROGRAM / line[len(ALSO_COMPILED):].strip() for line in lines if line.startswith(ALSO_COMPILED)]


def built(test_program: Path, folder: Path, the_tried_file: Path = None) -> Path:
    tried = the_tried_file or PROGRAM / test_program.name.replace("_test.cpp", ".cpp")
    out = folder / test_program.stem
    sources = [str(test_program), str(tried)] + [str(path) for path in what_it_also_needs(test_program)]
    compiled = subprocess.run(
        ["g++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-I", str(PROGRAM), "-I", str(HERE), *sources, "-o", str(out)],
        capture_output=True, text=True)
    assert compiled.returncode == 0, compiled.stderr
    return out


def test_there_are_test_programs():
    assert TEST_PROGRAMS, "no *_test.cpp in this folder"


@pytest.mark.parametrize("test_program", TEST_PROGRAMS, ids=lambda path: path.stem)
def test_the_program_passes(test_program, tmp_path):
    ran = subprocess.run([str(built(test_program, tmp_path))], capture_output=True, text=True, timeout=120)
    assert ran.returncode == 0, ran.stdout[-3000:] + ran.stderr[-1000:]
    assert ", 0 failed" in ran.stdout


def test_the_reader_that_does_not_sleep_is_caught(tmp_path):
    """The fault this was written for: a wait with no sleep in it. The test program must notice
    it, or it proves nothing. The sleep is taken out of a copy of the reader, and the test
    program has to stop it."""
    reader = (PROGRAM / "answer_reading.cpp").read_text(encoding="utf-8")
    the_sleep = "    clock.sleepMs(ONE_SLEEP_MS);"
    assert reader.count(the_sleep) == 1
    without_it = tmp_path / "answer_reading_that_spins.cpp"
    without_it.write_text(reader.replace(the_sleep, "    // (no sleep)"), encoding="utf-8")

    program = built(HERE / "answer_reading_test.cpp", tmp_path, the_tried_file=without_it)
    ran = subprocess.run([str(program)], capture_output=True, text=True, timeout=120)
    assert ran.returncode != 0
    assert "THE READER SPINS" in ran.stdout


def test_a_keeper_that_writes_straight_under_the_pictures_name_is_caught(tmp_path):
    """What kept_pictures is for: a power cut in the middle of a writing must not leave half a
    picture under the picture's own name. The other name is taken out of a copy of the keeper,
    and the test program has to stop it."""
    keeper = (PROGRAM / "kept_pictures.cpp").read_text(encoding="utf-8")
    the_other_name = "  std::string halfWritten = path + HALF_WRITTEN;"
    assert keeper.count(the_other_name) == 1
    without_it = tmp_path / "kept_pictures_written_straight.cpp"
    without_it.write_text(keeper.replace(the_other_name, "  std::string halfWritten = path;"), encoding="utf-8")

    program = built(HERE / "kept_pictures_test.cpp", tmp_path, the_tried_file=without_it)
    ran = subprocess.run([str(program)], capture_output=True, text=True, timeout=120)
    assert ran.returncode != 0
    assert "nothing half under its name" in ran.stdout
    assert "A PICTURE COULD BE LEFT HALF-WRITTEN" in ran.stdout


def test_a_follower_that_writes_the_version_down_too_early_is_caught(tmp_path):
    """What picture_list is for: the device may say that it has a list only when every picture
    of it is in the storage, or a device that was switched off in the middle would never fetch
    the rest. That check is taken out of a copy of the follower, and the test program has to
    stop it."""
    follower = (PROGRAM / "picture_list.cpp").read_text(encoding="utf-8")
    the_check = "  if (!nextPictureOfTheList(storage, following).empty()) return false;"
    assert follower.count(the_check) == 1
    without_it = tmp_path / "picture_list_that_finishes_early.cpp"
    without_it.write_text(follower.replace(the_check, "  // (no check)"), encoding="utf-8")

    program = built(HERE / "picture_list_test.cpp", tmp_path, the_tried_file=without_it)
    ran = subprocess.run([str(program)], capture_output=True, text=True, timeout=120)
    assert ran.returncode != 0
    assert "THE LIST IS NOT FOLLOWED AS THE RULES SAY" in ran.stdout


def test_an_age_that_forgets_the_time_the_device_has_been_running_is_caught(tmp_path):
    """What value_age is for: a device that is cut off must come to call its weather uncertain,
    and then unknown, by itself. The running time is taken out of a copy, so that a value stays
    as young as it was at the last heartbeat, and the test program has to stop it."""
    age = (PROGRAM / "value_age.cpp").read_text(encoding="utf-8")
    the_count = "  return since > room ? THE_LONGEST : age.secondsAtTheMark + since;"
    assert age.count(the_count) == 1
    without_it = tmp_path / "value_age_that_stands_still.cpp"
    without_it.write_text(age.replace(the_count, "  (void)since; (void)room; return age.secondsAtTheMark;"), encoding="utf-8")

    program = built(HERE / "value_age_test.cpp", tmp_path, the_tried_file=without_it)
    ran = subprocess.run([str(program)], capture_output=True, text=True, timeout=120)
    assert ran.returncode != 0
    assert "at three hours: uncertain" in ran.stdout
    assert "AN OLD VALUE IS NOT SHOWN BY ITS AGE" in ran.stdout


def test_a_watch_that_never_starts_the_wifi_again_is_caught(tmp_path):
    """What wifi_watch is for: a device that has been without Wi-Fi for half a minute starts
    its connection again, whatever the library is doing. That is taken out of a copy, and the
    test program has to stop it."""
    watch = (PROGRAM / "wifi_watch.cpp").read_text(encoding="utf-8")
    the_start = "  watch.startsSoFar++;\n  return true;"
    assert watch.count(the_start) == 1
    without_it = tmp_path / "wifi_watch_that_only_watches.cpp"
    without_it.write_text(watch.replace(the_start, "  return false;"), encoding="utf-8")

    program = built(HERE / "wifi_watch_test.cpp", tmp_path, the_tried_file=without_it)
    ran = subprocess.run([str(program)], capture_output=True, text=True, timeout=120)
    assert ran.returncode != 0
    assert "THE WI-FI IS NOT LOOKED AFTER AS THE RULES SAY" in ran.stdout
