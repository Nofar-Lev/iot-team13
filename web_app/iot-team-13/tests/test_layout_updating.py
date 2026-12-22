"""A layout that was saved under an earlier widget catalog is brought up to today's, and is not lost.

The case that made this necessary: the clock once had a setting for a time set by hand
("time_mode", "offset_minutes"). It was taken out. Every layout saved before that still has it.
"""
import copy
import json

import pytest

from server.app import create_app
from server.draft_store import DraftStore
from server.layout_store import LayoutStore
from server.layout_updating import brought_up_to_the_catalog
from server.layout_validation import validate_layout
from server.widget_catalog import WidgetCatalog

SETTINGS_OF_THE_OLD_CLOCK = {"format": "12h", "show_seconds": True, "time_mode": "manual", "offset_minutes": 90}


@pytest.fixture
def saved_the_old_way(one_clock_layout):
    """A layout as it was saved when the clock could be set by hand."""
    layout = copy.deepcopy(one_clock_layout)
    layout["screens"][0]["widgets"][0]["settings"] = dict(SETTINGS_OF_THE_OLD_CLOCK)
    return layout


def settings_of_the_clock(layout):
    return layout["screens"][0]["widgets"][0]["settings"]


# ---- The rule itself --------------------------------------------------------------------------------

def test_the_rules_refuse_a_layout_saved_the_old_way(saved_the_old_way, catalog):
    assert validate_layout(saved_the_old_way, catalog) != []    # which is why it has to be brought up to date


def test_a_setting_the_catalog_no_longer_has_is_dropped(saved_the_old_way, catalog):
    updated = brought_up_to_the_catalog(saved_the_old_way, catalog)
    assert settings_of_the_clock(updated) == {"format": "12h", "show_seconds": True}   # what the user chose stays
    assert validate_layout(updated, catalog) == []


def test_the_layout_that_was_handed_in_is_not_changed(saved_the_old_way, catalog):
    brought_up_to_the_catalog(saved_the_old_way, catalog)
    assert settings_of_the_clock(saved_the_old_way) == SETTINGS_OF_THE_OLD_CLOCK


def test_a_setting_the_catalog_has_added_gets_its_default(one_clock_layout, catalog):
    raw = copy.deepcopy(catalog.raw)
    clock = next(entry for entry in raw["widgets"] if entry["type"] == "clock")
    clock["settings"].append({"key": "colour", "label": "Colour", "kind": "choice", "default": "white",
                              "choices": [{"value": "white", "label": "White"}, {"value": "gold", "label": "Gold"}]})
    newer_catalog = WidgetCatalog(raw=raw)
    assert validate_layout(one_clock_layout, newer_catalog) != []

    updated = brought_up_to_the_catalog(one_clock_layout, newer_catalog)
    assert settings_of_the_clock(updated) == {"format": "24h", "show_seconds": False, "colour": "white"}
    assert validate_layout(updated, newer_catalog) == []


def test_a_layout_that_is_up_to_date_comes_back_the_same(default_layout, catalog):
    assert brought_up_to_the_catalog(default_layout, catalog) == default_layout


def test_every_widget_on_every_screen_is_brought_up_to_date(default_layout, catalog):
    older = copy.deepcopy(default_layout)
    clocks = [widget for screen in older["screens"] for widget in screen["widgets"] if widget["type"] == "clock"]
    assert len(clocks) >= 2
    for clock in clocks:
        clock["settings"].update({"time_mode": "automatic", "offset_minutes": 0})
    assert brought_up_to_the_catalog(older, catalog) == default_layout


def test_what_updating_cannot_mend_is_left_for_the_rules(one_clock_layout, catalog):
    one_clock_layout["screens"][0]["widgets"][0]["type"] = "a_widget_that_was_removed"
    updated = brought_up_to_the_catalog(one_clock_layout, catalog)
    assert updated == one_clock_layout
    assert validate_layout(updated, catalog) != []


@pytest.mark.parametrize("not_a_layout", [None, "a layout", 12, [], {}, {"screens": "two"}, {"screens": [None, 5]},
                                           {"screens": [{"widgets": "many"}]}, {"screens": [{"widgets": [None, {"type": "clock"}]}]},
                                           {"screens": [{"widgets": [{"type": "clock", "settings": "none"}]}]}])
def test_something_that_is_not_shaped_like_a_layout_breaks_nothing(not_a_layout, catalog):
    assert brought_up_to_the_catalog(not_a_layout, catalog) == not_a_layout


# ---- Through the stores and the whole server ---------------------------------------------------------

def write_as_saved(config, layout, revision=7):
    config.saved_layout_path.write_text(json.dumps({"layout": layout, "revision": revision, "saved_at": "2026-12-01T10:00:00+00:00"}))


def test_a_layout_saved_the_old_way_is_still_the_saved_layout_after_the_change(config, catalog, saved_the_old_way):
    write_as_saved(config, saved_the_old_way)
    store = LayoutStore(
        config.saved_layout_path, config.default_layout_path,
        validator=lambda layout: validate_layout(layout, catalog),
        updater=lambda layout: brought_up_to_the_catalog(layout, catalog),
    )
    current = store.current()
    assert current.revision == 7                         # the same layout, not the one the app starts with
    assert settings_of_the_clock(current.layout) == {"format": "12h", "show_seconds": True}


def test_without_updating_that_layout_would_be_lost(config, catalog, saved_the_old_way):
    write_as_saved(config, saved_the_old_way)
    store = LayoutStore(config.saved_layout_path, config.default_layout_path, validator=lambda layout: validate_layout(layout, catalog))
    assert store.current().revision == 0                 # the starting layout: this is what must not happen


def test_a_draft_left_the_old_way_is_still_the_draft(config, catalog, saved_the_old_way):
    config.draft_layout_path.write_text(json.dumps(saved_the_old_way))
    drafts = DraftStore(
        config.draft_layout_path, validator=lambda layout: validate_layout(layout, catalog),
        updater=lambda layout: brought_up_to_the_catalog(layout, catalog),
    )
    assert settings_of_the_clock(drafts.current()) == {"format": "12h", "show_seconds": True}


def test_the_whole_server_keeps_a_layout_that_was_saved_the_old_way(config, saved_the_old_way):
    write_as_saved(config, saved_the_old_way)
    client = create_app(config).test_client()

    for_the_pages = client.get("/api/layout").get_json()
    assert for_the_pages["revision"] == 7
    assert settings_of_the_clock(for_the_pages["layout"]) == {"format": "12h", "show_seconds": True}

    for_the_device = client.get("/api/device/layout").get_json()
    assert for_the_device["revision"] == 7
    assert for_the_device["screens"][0]["widgets"][0]["settings"] == {"format": "12h", "show_seconds": True}


def test_an_editor_that_still_sends_the_old_setting_is_told(config, saved_the_old_way):
    from live_channel import save_as_an_editor
    steps = save_as_an_editor(create_app(config), saved_the_old_way)
    status, answer = steps["draft"]
    assert status == 400 and "time_mode" in json.dumps(answer)    # a page with a mistake hears of it


# ---- A text that the device cannot show ---------------------------------------------------------------
#
# A city could be typed in Hebrew before the rules refused it. Such a layout must not be lost.

def with_the_weather_of(layout, city):
    layout = copy.deepcopy(layout)
    layout["screens"][0]["widgets"] = [
        {"type": "weather", "size": "2x1", "col": 0, "row": 0, "settings": {"city": city, "units": "celsius"}}]
    return layout


def city_of(layout):
    return layout["screens"][0]["widgets"][0]["settings"]["city"]


@pytest.mark.parametrize("as_saved, as_read", [
    ("חיפה", "Haifa"),                  # nothing is left of it: the catalog's city
    ("Haifa חיפה", "Haifa"),            # what can be shown stays
    ("Tel Aviv 🌞", "Tel Aviv"),
    ("Mom\u2019s town", "Mom's town"),   # a curly apostrophe becomes the plain one
    ("Tel Aviv", "Tel Aviv"),           # and a good city is not touched
])
def test_a_city_that_cannot_be_shown_is_put_right_and_the_layout_is_kept(one_clock_layout, catalog, as_saved, as_read):
    saved = with_the_weather_of(one_clock_layout, as_saved)
    updated = brought_up_to_the_catalog(saved, catalog)
    assert city_of(updated) == as_read
    assert validate_layout(updated, catalog) == []
    assert city_of(saved) == as_saved    # the one that was handed in is not changed


def test_a_layout_saved_with_a_hebrew_city_is_still_the_users_layout_after_a_restart(config, one_clock_layout):
    config.saved_layout_path.parent.mkdir(parents=True, exist_ok=True)
    saved = {"layout": with_the_weather_of(one_clock_layout, "חיפה"), "revision": 3, "saved_at": "2026-12-01T10:00:00Z"}
    config.saved_layout_path.write_text(json.dumps(saved), encoding="utf-8")

    answer = create_app(config).test_client().get("/api/layout").get_json()
    assert answer["revision"] == 3                    # not the layout the server starts with
    assert city_of(answer["layout"]) == "Haifa"

