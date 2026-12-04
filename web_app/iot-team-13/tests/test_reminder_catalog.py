"""The reminder catalog that ships with the code: the icons, the days, the longest text."""
from server.config import ServerConfig
from server.reminder_catalog import ReminderCatalog
from server.todays_items import DAY_IDS_FROM_MONDAY


def shipped_catalog():
    return ReminderCatalog.load(ServerConfig().reminder_catalog_path)


def test_there_are_eight_icons_and_the_usual_one_is_the_bell():
    catalog = shipped_catalog()
    assert catalog.icon_ids == ["bell", "pill", "phone", "meal", "water", "bed", "calendar", "heart"]
    assert catalog.raw["usual_icon"] == "bell"


def test_every_icon_and_day_has_a_name_to_show():
    catalog = shipped_catalog()
    assert all(icon["name"] for icon in catalog.raw["icons"])
    assert all(day["name"] and len(day["short_name"]) == 3 for day in catalog.raw["days"])


def test_the_week_starts_on_sunday():
    assert shipped_catalog().day_ids == ["sun", "mon", "tue", "wed", "thu", "fri", "sat"]


def test_the_days_are_the_ones_the_rule_for_today_knows():
    assert set(shipped_catalog().day_ids) == set(DAY_IDS_FROM_MONDAY)


def test_a_text_may_be_twenty_five_characters_long():
    assert shipped_catalog().longest_text == 25
