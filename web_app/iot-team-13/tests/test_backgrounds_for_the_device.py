"""The list of background pictures, for a device that keeps them all in its storage.

Before this the device learned of a picture only when its layout used one, fetched it then,
and lost it at every restart (Documentation/the_device_glitches.md). Now the server tells
which pictures there are, all of them, and a device that keeps them fetches each one once.

The list has a version, and the heartbeat's answer names it for a device that says which
one it has, the way the widgets' values travel.
"""
import json

import pytest

from server.app import create_app
from server.device_answers import backgrounds_for_the_device
from server.widget_catalog import WidgetCatalog


@pytest.fixture
def client(config):
    return create_app(config).test_client()


def the_list(client):
    answer = client.get("/api/device/backgrounds")
    assert answer.status_code == 200
    return answer.get_json()


def heartbeat(client, **has):
    return client.post("/api/device/heartbeat", json={"has": has})


def a_catalog_with(catalog, change):
    """The real catalog with its backgrounds changed: what a later version of the app would ship."""
    raw = json.loads(json.dumps(catalog.raw))
    raw["backgrounds"] = change(raw["backgrounds"])
    return WidgetCatalog(raw=raw)


# ---- The list --------------------------------------------------------------------------------------------

def test_the_list_holds_every_picture_of_the_catalog_in_its_order(client, catalog):
    answer = the_list(client)
    assert set(answer) == {"version", "backgrounds"}
    assert [picture["id"] for picture in answer["backgrounds"]] == [b["id"] for b in catalog.raw["backgrounds"]]
    assert len(answer["backgrounds"]) == 6


def test_each_picture_says_its_name_and_where_it_is(client, catalog):
    files = {background["id"]: background["file"] for background in catalog.raw["backgrounds"]}
    for picture in the_list(client)["backgrounds"]:
        assert set(picture) == {"id", "address"}
        assert picture["address"] == "static/backgrounds/" + files[picture["id"]]
        assert not picture["address"].startswith("/"), "an address the device adds to the app's own, as all of them"


def test_every_picture_of_the_list_is_really_there_and_is_a_jpeg(client):
    for picture in the_list(client)["backgrounds"]:
        fetched = client.get("/" + picture["address"])
        assert fetched.status_code == 200, picture
        assert fetched.mimetype == "image/jpeg"
        assert fetched.get_data()[:2] == b"\xff\xd8", "a JPEG file starts with these two bytes"
        assert int(fetched.headers["Content-Length"]) == len(fetched.get_data()), "the device checks that it got it whole"


def test_the_pictures_a_layout_uses_are_among_them_under_the_same_address(client):
    listed = {picture["id"]: picture["address"] for picture in the_list(client)["backgrounds"]}
    for screen in client.get("/api/device/layout").get_json()["screens"]:
        assert listed[screen["background"]["id"]] == screen["background"]["address"]


def test_it_is_all_of_them_and_not_only_the_ones_on_the_display(client):
    on_the_display = {screen["background"]["id"] for screen in client.get("/api/device/layout").get_json()["screens"]}
    listed = {picture["id"] for picture in the_list(client)["backgrounds"]}
    assert on_the_display < listed


# ---- The version -----------------------------------------------------------------------------------------

def test_the_same_list_has_the_same_version_every_time(client, catalog):
    assert the_list(client)["version"] == the_list(client)["version"] == backgrounds_for_the_device(catalog)["version"]


def test_the_version_is_short_plain_text(client):
    version = the_list(client)["version"]
    assert len(version) == 12 and version.isalnum() and version.isascii()


def test_a_new_picture_is_another_version(catalog):
    more = a_catalog_with(catalog, lambda pictures: pictures + [{"id": "desert", "name": "Desert", "file": "desert.jpg"}])
    assert backgrounds_for_the_device(more)["version"] != backgrounds_for_the_device(catalog)["version"]
    assert backgrounds_for_the_device(more)["backgrounds"][-1] == {"id": "desert", "address": "static/backgrounds/desert.jpg"}


def test_a_picture_taken_away_is_another_version(catalog):
    fewer = a_catalog_with(catalog, lambda pictures: pictures[:-1])
    assert backgrounds_for_the_device(fewer)["version"] != backgrounds_for_the_device(catalog)["version"]


def test_a_picture_that_was_changed_is_a_new_file_and_so_another_version(catalog):
    """A background never changes in place: forest.jpg becomes forest-v2.jpg, with the same id."""
    def a_new_forest(pictures):
        return [{**picture, "file": "forest-v2.jpg"} if picture["id"] == "forest" else picture for picture in pictures]
    changed = a_catalog_with(catalog, a_new_forest)
    assert backgrounds_for_the_device(changed)["version"] != backgrounds_for_the_device(catalog)["version"]


def test_another_name_for_people_to_read_is_not_another_version(catalog):
    """The name is what the editor shows in its list. The device never sees it."""
    renamed = a_catalog_with(catalog, lambda pictures: [{**picture, "name": picture["name"] + "!"} for picture in pictures])
    assert backgrounds_for_the_device(renamed)["version"] == backgrounds_for_the_device(catalog)["version"]


# ---- In the answer to a heartbeat ----------------------------------------------------------------------------

def test_a_device_that_says_which_list_it_has_is_told_the_newest(client):
    answer = heartbeat(client, backgrounds_version="an-old-one").get_json()
    assert answer["backgrounds"] == {"version": the_list(client)["version"]}


def test_a_device_that_has_none_yet_says_so_with_null_and_is_told_too(client):
    assert heartbeat(client, backgrounds_version=None).get_json()["backgrounds"] == {"version": the_list(client)["version"]}


def test_a_device_that_does_not_keep_the_pictures_hears_nothing_of_them(client):
    """The program of before: its answer is what it always was, not a byte longer."""
    assert "backgrounds" not in heartbeat(client, layout_revision=0).get_json()
    assert "backgrounds" not in client.post("/api/device/heartbeat").get_json()


def test_the_mark_adds_little_to_the_answer(client):
    without = heartbeat(client, widget_values_version=None)
    with_it = heartbeat(client, widget_values_version=None, backgrounds_version=None)
    assert 0 < len(with_it.get_data()) - len(without.get_data()) < 60
    assert len(with_it.get_data()) < 500, "still one network packet, with every mark in it"


@pytest.mark.parametrize("not_a_version", [12, False, "", "x" * 41, ["abc"]])
def test_a_version_that_cannot_be_one_is_refused_with_a_sentence(client, not_a_version):
    answer = heartbeat(client, backgrounds_version=not_a_version)
    assert answer.status_code == 400
    assert "backgrounds_version" in answer.get_json()["errors"][0]


def test_the_two_versions_do_not_get_in_each_others_way(client):
    answer = heartbeat(client, widget_values_version="aaa", backgrounds_version="bbb").get_json()
    assert list(answer["widget_values"]) == ["version"] and list(answer["backgrounds"]) == ["version"]
    assert answer["widget_values"]["version"] != answer["backgrounds"]["version"]
