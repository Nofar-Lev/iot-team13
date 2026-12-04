"""The database file itself: its tables, saving a change whole or not at all, and a damaged file."""
import sqlite3

import pytest

from server.database import Database, read_fact, write_fact


@pytest.fixture
def database_path(tmp_path):
    return tmp_path / "smart_screen.db"


def tables_of(database_path):
    connection = sqlite3.connect(database_path)
    try:
        return {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    finally:
        connection.close()


def test_a_new_database_has_its_tables(database_path):
    Database(database_path)
    assert {"reminders", "hidden_items", "past_items", "facts"} <= tables_of(database_path)


def test_the_folder_is_made_if_it_is_not_there(tmp_path):
    path = tmp_path / "kept" / "elsewhere" / "smart_screen.db"
    Database(path)
    assert path.exists()


def test_opening_a_database_again_keeps_what_is_in_it(database_path):
    with Database(database_path).changing() as connection:
        write_fact(connection, "colour", "blue")
    with Database(database_path).reading() as connection:
        assert read_fact(connection, "colour") == "blue"


def test_a_fact_that_was_never_set_is_none_and_a_fact_set_twice_keeps_the_last(database_path):
    database = Database(database_path)
    with database.changing() as connection:
        assert read_fact(connection, "colour") is None
        write_fact(connection, "colour", "blue")
        write_fact(connection, "colour", "green")
    with database.reading() as connection:
        assert read_fact(connection, "colour") == "green"


def test_a_change_is_saved_whole_when_its_block_ends(database_path):
    database = Database(database_path)
    with database.changing() as connection:
        write_fact(connection, "first", "1")
        write_fact(connection, "second", "2")
    with database.reading() as connection:
        assert (read_fact(connection, "first"), read_fact(connection, "second")) == ("1", "2")


def test_a_change_that_fails_in_the_middle_is_not_saved_at_all(database_path):
    database = Database(database_path)
    with pytest.raises(RuntimeError):
        with database.changing() as connection:
            write_fact(connection, "first", "1")
            raise RuntimeError("the power went out")
    with database.reading() as connection:
        assert read_fact(connection, "first") is None


def test_the_database_can_be_changed_again_after_a_change_that_failed(database_path):
    database = Database(database_path)
    with pytest.raises(RuntimeError):
        with database.changing():
            raise RuntimeError("the power went out")
    with database.changing() as connection:
        write_fact(connection, "first", "1")
    with database.reading() as connection:
        assert read_fact(connection, "first") == "1"


def test_removing_a_reminder_takes_its_hidden_item_with_it(database_path):
    # The tie between the two tables is switched on for every connection.
    database = Database(database_path)
    with database.changing() as connection:
        connection.execute("INSERT INTO reminders (id, text, time, icon, repeat_kind) VALUES ('r1', 'Pills', '08:00', 'pill', 'daily')")
        connection.execute("INSERT INTO hidden_items (reminder_id, day) VALUES ('r1', '2026-12-02')")
    with database.changing() as connection:
        connection.execute("DELETE FROM reminders WHERE id = 'r1'")
    with database.reading() as connection:
        assert connection.execute("SELECT count(*) FROM hidden_items").fetchone()[0] == 0


def test_the_database_refuses_a_kind_of_repeat_that_does_not_exist(database_path):
    with pytest.raises(sqlite3.IntegrityError):
        with Database(database_path).changing() as connection:
            connection.execute("INSERT INTO reminders (id, text, time, icon, repeat_kind) VALUES ('r1', 'Pills', '08:00', 'pill', 'monthly')")


def test_no_file_is_left_beside_the_database_after_a_change(database_path):
    with Database(database_path).changing() as connection:
        write_fact(connection, "first", "1")
    assert [path.name for path in database_path.parent.iterdir()] == ["smart_screen.db"]


# --- A file that is not a database ----------------------------------------------------------------------

def test_a_damaged_file_is_set_aside_and_a_new_database_is_begun(database_path, capsys):
    database_path.write_text("this is not a database at all, it is a note that someone left here\n" * 50)

    database = Database(database_path)
    with database.changing() as connection:
        write_fact(connection, "first", "1")                   # the server works on

    kept = [path for path in database_path.parent.iterdir() if ".damaged-" in path.name]
    assert len(kept) == 1
    assert kept[0].read_text().startswith("this is not a database at all")      # nothing was thrown away
    assert kept[0].name.startswith("smart_screen.damaged-") and kept[0].suffix == ".db"
    assert "could not be read" in capsys.readouterr().err


def test_a_good_database_is_never_set_aside(database_path):
    Database(database_path)
    Database(database_path)
    assert [path.name for path in database_path.parent.iterdir()] == ["smart_screen.db"]


def test_an_empty_file_becomes_a_database(database_path):
    database_path.write_bytes(b"")                             # for SQLite an empty file is a new database
    Database(database_path)
    assert "reminders" in tables_of(database_path)
    assert [path.name for path in database_path.parent.iterdir()] == ["smart_screen.db"]


# --- A database from before a column was added ------------------------------------------------------

def test_a_database_made_before_a_column_existed_gets_it_and_keeps_what_it_has(database_path):
    # The reminders table as the first version of the app made it, with one reminder in it.
    old = sqlite3.connect(database_path)
    old.executescript("""
        CREATE TABLE reminders (
            added_order INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL UNIQUE, text TEXT NOT NULL,
            time TEXT NOT NULL, icon TEXT NOT NULL, repeat_kind TEXT NOT NULL, repeat_date TEXT, repeat_days TEXT
        );
        INSERT INTO reminders (id, text, time, icon, repeat_kind) VALUES ('r1', 'Morning pills', '08:00', 'pill', 'daily');
    """)
    old.close()

    with Database(database_path).reading() as connection:
        row = connection.execute("SELECT * FROM reminders").fetchone()
    assert (row["id"], row["text"], row["time"]) == ("r1", "Morning pills", "08:00")
    assert row["set_at"] is None                       # the new column, with nothing in it


def test_opening_an_up_to_date_database_again_changes_nothing(database_path):
    Database(database_path)
    Database(database_path)                            # the column is not added a second time
    with Database(database_path).reading() as connection:
        names = [row["name"] for row in connection.execute("PRAGMA table_info(reminders)")]
    assert names.count("set_at") == 1
