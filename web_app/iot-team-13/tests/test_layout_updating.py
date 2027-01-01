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
from server.layout_updating import brought_up_to_the_catalog, without_widgets_of_a_kind_that_is_gone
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
    one_clock_layout["screens"][0]["widgets"][0]["size"] = "9x9"       # a size that was never there
    updated = brought_up_to_the_catalog(one_clock_layout, catalog)
    assert updated == one_clock_layout
    assert validate_layout(updated, catalog) != []


# ---- A widget of a kind that the catalog no longer has ------------------------------------------------
#
# The stand-in for it here is "sundial". A layout that has one is kept, without it.

A_SUNDIAL = {"type": "sundial", "size": "2x1", "col": 4, "row": 3, "settings": {"shadow": "long"}}


def test_a_widget_of_a_kind_that_is_gone_is_dropped_and_the_rest_stays(one_clock_layout, catalog):
    the_clock = copy.deepcopy(one_clock_layout["screens"][0]["widgets"][0])
    one_clock_layout["screens"][0]["widgets"].append(dict(A_SUNDIAL))
    assert validate_layout(one_clock_layout, catalog) != []            # as it is, the rules refuse it whole

    updated = brought_up_to_the_catalog(one_clock_layout, catalog)
    assert updated["screens"][0]["widgets"] == [the_clock]
    assert validate_layout(updated, catalog) == []
    assert len(one_clock_layout["screens"][0]["widgets"]) == 2         # the one that was handed in is not changed


def test_it_is_dropped_from_every_screen_and_a_screen_may_be_left_empty(one_clock_layout, catalog):
    one_clock_layout["screens"].append({"background": "calm-sea", "widgets": [dict(A_SUNDIAL), dict(A_SUNDIAL, col=0)]})
    one_clock_layout["screens"][0]["widgets"].insert(0, dict(A_SUNDIAL))
    updated = brought_up_to_the_catalog(one_clock_layout, catalog)
    assert [len(screen["widgets"]) for screen in updated["screens"]] == [1, 0]
    assert validate_layout(updated, catalog) == []


def test_the_place_it_leaves_is_free_for_another_widget(one_clock_layout, catalog):
    """Dropping is all that happens: nothing is moved into the place, and nothing overlaps."""
    one_clock_layout["screens"][0]["widgets"].append(dict(A_SUNDIAL))
    updated = brought_up_to_the_catalog(one_clock_layout, catalog)
    updated["screens"][0]["widgets"].append(
        {"type": "weather", "size": "2x1", "col": 4, "row": 3, "settings": {"city": "Haifa", "units": "celsius"}})
    assert validate_layout(updated, catalog) == []


def test_a_layout_that_an_editor_sends_loses_only_such_a_widget(one_clock_layout, catalog):
    one_clock_layout["screens"][0]["widgets"].append(dict(A_SUNDIAL))
    one_clock_layout["screens"][0]["widgets"][0]["settings"]["an_old_setting"] = True
    kept = without_widgets_of_a_kind_that_is_gone(one_clock_layout, catalog)
    assert [widget["type"] for widget in kept["screens"][0]["widgets"]] == ["clock"]
    # Nothing else is mended for it: what else is wrong, the rules say, and the page hears of it.
    assert kept["screens"][0]["widgets"][0]["settings"]["an_old_setting"] is True
    assert validate_layout(kept, catalog) != []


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
    # The user's layout, not the one the app starts with. It was mended, which makes it a new
    # layout for the device: the next revision.
    assert current.revision == 8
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
    assert for_the_pages["revision"] == 8                # mended: a new layout for the device
    assert settings_of_the_clock(for_the_pages["layout"]) == {"format": "12h", "show_seconds": True}

    for_the_device = client.get("/api/device/layout").get_json()
    assert for_the_device["revision"] == 8
    assert for_the_device["screens"][0]["widgets"][0]["settings"] == {"format": "12h", "show_seconds": True}


# ---- A layout that was mended is a new layout for the device -------------------------------------------

def with_a_sundial(layout):
    layout = copy.deepcopy(layout)
    layout["screens"][0]["widgets"].append(dict(A_SUNDIAL))
    return layout


def test_the_device_is_told_of_a_layout_that_lost_a_widget_and_fetches_it(config, one_clock_layout):
    """The device has revision 7, with the sundial. After the server starts without sundials,
    the heartbeat's answer names another revision, so the device fetches, and the sundial is gone."""
    write_as_saved(config, with_a_sundial(one_clock_layout))
    client = create_app(config).test_client()

    answer = client.post("/api/device/heartbeat", json={"has": {"layout_revision": 7}}).get_json()
    assert answer["layout"] == {"revision": 8}
    fetched = client.get("/api/device/layout").get_json()
    assert fetched["revision"] == 8
    assert [widget["type"] for widget in fetched["screens"][0]["widgets"]] == ["clock"]


def test_the_mended_layout_is_written_back_and_is_not_mended_again_at_every_start(config, one_clock_layout):
    write_as_saved(config, with_a_sundial(one_clock_layout))
    create_app(config)
    on_disk = json.loads(config.saved_layout_path.read_text(encoding="utf-8"))
    assert on_disk["revision"] == 8
    assert [widget["type"] for widget in on_disk["layout"]["screens"][0]["widgets"]] == ["clock"]
    assert on_disk["saved_at"] == "2026-12-01T10:00:00+00:00"      # the user did not save: that time stays

    for _ in range(3):                                           # the server starts again, and again
        assert create_app(config).test_client().get("/api/layout").get_json()["revision"] == 8


def test_a_layout_that_needs_no_mending_keeps_its_revision(config, one_clock_layout):
    write_as_saved(config, one_clock_layout)
    assert create_app(config).test_client().get("/api/layout").get_json()["revision"] == 7
    assert json.loads(config.saved_layout_path.read_text(encoding="utf-8"))["revision"] == 7


def test_an_editor_page_that_still_has_such_a_widget_can_save_and_the_widget_is_left_out(config, one_clock_layout):
    from live_channel import save_as_an_editor
    app = create_app(config)
    steps = save_as_an_editor(app, with_a_sundial(one_clock_layout))
    assert steps["draft"][0] == 200 and steps["save"][0] == 200
    saved = app.test_client().get("/api/layout").get_json()["layout"]
    assert [widget["type"] for widget in saved["screens"][0]["widgets"]] == ["clock"]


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
    assert answer["revision"] == 4                    # the user's layout, mended: the revision after 3
    assert city_of(answer["layout"]) == "Haifa"


# ---- A background that is gone -------------------------------------------------------------------------
#
# A background is taken out of the catalog for a reason (a better picture of it, something
# wrong with it). A screen that still names it gets another one, and keeps its widgets. Before
# this, such a layout was refused whole, and the layout the app starts with took its place.

A_BACKGROUND_THAT_IS_GONE = "old-barn"


def with_the_backgrounds(layout, *backgrounds):
    """The layout with one screen for each background; every screen has the first one's widgets."""
    layout = copy.deepcopy(layout)
    widgets = layout["screens"][0]["widgets"]
    layout["screens"] = [{"background": background, "widgets": copy.deepcopy(widgets)} for background in backgrounds]
    return layout


def backgrounds_of(layout):
    return [screen["background"] for screen in layout["screens"]]


def test_the_rules_refuse_a_layout_with_a_background_that_is_gone(one_clock_layout, catalog):
    assert validate_layout(with_the_backgrounds(one_clock_layout, A_BACKGROUND_THAT_IS_GONE), catalog)


def test_a_screen_whose_background_is_gone_gets_one_that_no_other_screen_uses(one_clock_layout, catalog):
    saved = with_the_backgrounds(one_clock_layout, "soft-hills", A_BACKGROUND_THAT_IS_GONE, "calm-sea")
    mended = brought_up_to_the_catalog(saved, catalog)
    # The catalog's order is soft-hills, night-sky, calm-sea, ...: night-sky is the first that is free
    assert backgrounds_of(mended) == ["soft-hills", "night-sky", "calm-sea"]
    assert validate_layout(mended, catalog) == []


def test_the_screen_keeps_its_widgets(one_clock_layout, catalog):
    saved = with_the_backgrounds(one_clock_layout, A_BACKGROUND_THAT_IS_GONE)
    mended = brought_up_to_the_catalog(saved, catalog)
    assert mended["screens"][0]["widgets"] == saved["screens"][0]["widgets"]


def test_two_screens_that_lost_the_same_background_do_not_get_the_same_new_one(one_clock_layout, catalog):
    saved = with_the_backgrounds(one_clock_layout, A_BACKGROUND_THAT_IS_GONE, A_BACKGROUND_THAT_IS_GONE)
    assert backgrounds_of(brought_up_to_the_catalog(saved, catalog)) == ["soft-hills", "night-sky"]


def test_when_every_background_is_in_use_it_gets_the_catalogs_first(one_clock_layout, catalog):
    every_one = [background["id"] for background in catalog.raw["backgrounds"]]
    catalog.raw["max_screens"] = len(every_one) + 1              # for this test: room for one screen more
    saved = with_the_backgrounds(one_clock_layout, *every_one, A_BACKGROUND_THAT_IS_GONE)
    assert backgrounds_of(brought_up_to_the_catalog(saved, catalog)) == every_one + [every_one[0]]


def test_a_background_that_is_there_is_not_touched(one_clock_layout, catalog):
    saved = with_the_backgrounds(one_clock_layout, "forest", "forest", "lavender")
    assert brought_up_to_the_catalog(saved, catalog) == saved


@pytest.mark.parametrize("not_a_name", [None, 7, ["soft-hills"], {"id": "soft-hills"}])
def test_a_background_that_is_not_a_name_is_left_for_the_rules(one_clock_layout, catalog, not_a_name):
    saved = with_the_backgrounds(one_clock_layout, "soft-hills")
    saved["screens"][0]["background"] = not_a_name
    mended = brought_up_to_the_catalog(saved, catalog)
    assert mended["screens"][0]["background"] == not_a_name
    assert validate_layout(mended, catalog)


def test_a_layout_with_a_background_that_is_gone_is_still_the_users_layout_after_a_restart(config, one_clock_layout):
    write_as_saved(config, with_the_backgrounds(one_clock_layout, "calm-sea", A_BACKGROUND_THAT_IS_GONE))
    saved = create_app(config).test_client().get("/api/layout").get_json()
    assert saved["revision"] == 8                                 # mended: a new layout for the device
    assert backgrounds_of(saved["layout"]) == ["calm-sea", "soft-hills"]
    assert [widget["type"] for widget in saved["layout"]["screens"][1]["widgets"]] == ["clock"]


def test_without_the_mending_that_layout_would_be_lost(config, catalog, one_clock_layout):
    write_as_saved(config, with_the_backgrounds(one_clock_layout, "calm-sea", A_BACKGROUND_THAT_IS_GONE))
    store = LayoutStore(config.saved_layout_path, config.default_layout_path, validator=lambda layout: validate_layout(layout, catalog))
    assert store.current().revision == 0                          # the starting layout: this is what must not happen


def test_the_device_is_told_and_gets_a_picture_that_exists(config, one_clock_layout):
    """The device has revision 7, whose second screen names a picture that is gone. After the
    server starts, the heartbeat's answer names another revision; the layout the device then
    fetches has an address for every screen, and each is in the list of pictures it keeps."""
    write_as_saved(config, with_the_backgrounds(one_clock_layout, "calm-sea", A_BACKGROUND_THAT_IS_GONE))
    client = create_app(config).test_client()

    answer = client.post("/api/device/heartbeat", json={"has": {"layout_revision": 7}}).get_json()
    assert answer["layout"] == {"revision": 8}
    fetched = client.get("/api/device/layout").get_json()
    addresses = [screen["background"]["address"] for screen in fetched["screens"]]
    assert addresses == ["static/backgrounds/calm-sea.jpg", "static/backgrounds/soft-hills.jpg"]
    listed = [picture["address"] for picture in client.get("/api/device/backgrounds").get_json()["backgrounds"]]
    assert all(address in listed for address in addresses)


def test_it_is_mended_once_and_not_at_every_start(config, one_clock_layout):
    write_as_saved(config, with_the_backgrounds(one_clock_layout, A_BACKGROUND_THAT_IS_GONE))
    for _ in range(3):
        assert create_app(config).test_client().get("/api/layout").get_json()["revision"] == 8


def test_a_draft_with_a_background_that_is_gone_is_still_the_draft(config, catalog, one_clock_layout):
    config.draft_layout_path.write_text(json.dumps(with_the_backgrounds(one_clock_layout, A_BACKGROUND_THAT_IS_GONE)))
    drafts = DraftStore(
        config.draft_layout_path, validator=lambda layout: validate_layout(layout, catalog),
        updater=lambda layout: brought_up_to_the_catalog(layout, catalog),
    )
    assert backgrounds_of(drafts.current()) == ["soft-hills"]


def test_an_editor_that_sends_a_background_that_is_gone_is_told(config, one_clock_layout):
    """Only a layout that the server kept is mended. A page that sends such a layout hears of it."""
    from live_channel import save_as_an_editor
    steps = save_as_an_editor(create_app(config), with_the_backgrounds(one_clock_layout, A_BACKGROUND_THAT_IS_GONE))
    status, answer = steps["draft"]
    assert status == 400 and "background" in json.dumps(answer)
