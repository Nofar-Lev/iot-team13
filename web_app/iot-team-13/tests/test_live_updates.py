"""Who is listening, and who gets told what."""
import queue

import pytest

from live_channel import NO_WAIT, waiting_news
from server.live_updates import LiveUpdates


def test_an_announcement_reaches_every_listener():
    live_updates = LiveUpdates()
    home, editor = live_updates.add_listener("home"), live_updates.add_listener("editor")
    live_updates.announce("layout", {"revision": 3})
    assert waiting_news(home) == [("layout", {"revision": 3})]
    assert waiting_news(editor) == [("layout", {"revision": 3})]


def test_a_listener_with_no_news_waits_and_then_gives_up():
    listener = LiveUpdates().add_listener("home")
    with pytest.raises(queue.Empty):
        listener.next_news(wait_seconds=NO_WAIT)


def test_the_device_is_offline_until_a_device_page_listens():
    live_updates = LiveUpdates()
    assert not live_updates.device_is_online()
    live_updates.add_listener("home")
    assert not live_updates.device_is_online()
    live_updates.add_listener("device")
    assert live_updates.device_is_online()


def test_the_others_are_told_when_the_device_comes_online():
    live_updates = LiveUpdates()
    home = live_updates.add_listener("home")
    device = live_updates.add_listener("device")
    assert waiting_news(home) == [("device", {"online": True})]
    assert waiting_news(device) == []   # the device does not need to be told about itself


def test_everyone_is_told_when_the_last_device_leaves():
    live_updates = LiveUpdates()
    home = live_updates.add_listener("home")
    first_device = live_updates.add_listener("device")
    second_device = live_updates.add_listener("device")
    waiting_news(home)

    live_updates.remove_listener(first_device)
    assert live_updates.device_is_online()
    assert waiting_news(home) == []   # one device is still there

    live_updates.remove_listener(second_device)
    assert not live_updates.device_is_online()
    assert waiting_news(home) == [("device", {"online": False})]


def test_a_removed_listener_hears_nothing_more():
    live_updates = LiveUpdates()
    home = live_updates.add_listener("home")
    live_updates.remove_listener(home)
    live_updates.announce("layout", {"revision": 1})
    assert waiting_news(home) == []


def test_removing_a_listener_twice_is_harmless():
    live_updates = LiveUpdates()
    home = live_updates.add_listener("home")
    device = live_updates.add_listener("device")
    waiting_news(home)
    live_updates.remove_listener(device)
    live_updates.remove_listener(device)
    assert waiting_news(home) == [("device", {"online": False})]


def test_a_page_that_stopped_reading_does_not_block_the_others():
    live_updates = LiveUpdates()
    stuck, healthy = live_updates.add_listener("home"), live_updates.add_listener("home")
    for revision in range(500):
        live_updates.announce("layout", {"revision": revision})
        healthy.next_news(wait_seconds=NO_WAIT)
    assert len(waiting_news(stuck)) < 500   # the stuck page lost news, and nothing broke


def test_every_listener_has_an_id_of_its_own():
    live_updates = LiveUpdates()
    ids = {live_updates.add_listener("editor").id for _ in range(50)}
    assert len(ids) == 50


def test_news_for_one_listener_reaches_only_that_one():
    live_updates = LiveUpdates()
    first, second = live_updates.add_listener("editor"), live_updates.add_listener("editor")
    live_updates.tell(first.id, "taken_over", {"changes": "none"})
    assert waiting_news(first) == [("taken_over", {"changes": "none"})]
    assert waiting_news(second) == []


def test_news_for_a_listener_that_is_gone_is_dropped():
    live_updates = LiveUpdates()
    editor = live_updates.add_listener("editor")
    live_updates.remove_listener(editor)
    live_updates.tell(editor.id, "taken_over", {"changes": "none"})
    assert waiting_news(editor) == []


def test_a_listener_is_connected_until_it_is_removed():
    live_updates = LiveUpdates()
    editor = live_updates.add_listener("editor")
    assert live_updates.is_connected(editor.id, "editor")
    live_updates.remove_listener(editor)
    assert not live_updates.is_connected(editor.id, "editor")


def test_a_listener_is_only_connected_as_what_it_is():
    live_updates = LiveUpdates()
    home = live_updates.add_listener("home")
    assert not live_updates.is_connected(home.id, "editor")
    assert not live_updates.is_connected("made-up-id", "editor")


def test_heartbeats_that_keep_coming_put_the_device_online():
    live_updates = LiveUpdates()
    home = live_updates.add_listener("home")
    live_updates.set_device_heartbeats(keep_coming=True)
    assert live_updates.device_is_online()
    live_updates.set_device_heartbeats(keep_coming=True)   # said again: not news
    assert waiting_news(home) == [("device", {"online": True})]

    live_updates.set_device_heartbeats(keep_coming=False)
    assert not live_updates.device_is_online()
    assert waiting_news(home) == [("device", {"online": False})]
