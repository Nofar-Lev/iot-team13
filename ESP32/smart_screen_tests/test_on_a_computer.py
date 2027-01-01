"""Compiles each test program of this folder for the computer, and runs it.

A test program is a .cpp file here whose name ends in _test.cpp. It is compiled together with
the file of the device's program that it tries (the same name without _test, in
../smart_screen), prints what it checks, and ends with 0 when everything held.
"""
import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PROGRAM = HERE.parent / "smart_screen"
TEST_PROGRAMS = sorted(HERE.glob("*_test.cpp"))

pytestmark = pytest.mark.skipif(shutil.which("g++") is None, reason="there is no g++ on this computer")


def built(test_program: Path, folder: Path, the_tried_file: Path = None) -> Path:
    tried = the_tried_file or PROGRAM / test_program.name.replace("_test.cpp", ".cpp")
    out = folder / test_program.stem
    compiled = subprocess.run(
        ["g++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-I", str(PROGRAM), str(test_program), str(tried), "-o", str(out)],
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
