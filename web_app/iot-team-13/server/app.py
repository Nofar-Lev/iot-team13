"""Builds the server: loads the catalog, the saved layout and the draft, and connects the addresses to them."""
from __future__ import annotations

from typing import Any, Optional

from flask import Flask, g, redirect, request

from .assistant_api import create_assistant_api
from .assistant_commands import AssistantCommands
from .assistant_gemini import GeminiBrain
from .catalog_api import create_catalog_api
from .config import ServerConfig
from .database import Database
from .day_closing import DayClosing
from .draft_store import DraftStore
from .editing_api import create_editing_api
from .events_api import create_events_api
from .exchange_rate_source import Frankfurter
from .item_reports_store import ItemReportsStore
from .layout_api import create_layout_api
from .layout_store import LayoutStore
from .layout_updating import brought_up_to_the_catalog, without_widgets_of_a_kind_that_is_gone
from .layout_validation import validate_layout
from .live_updates import LiveUpdates
from .device_api import create_device_api, is_a_sign_of_life
from .device_heartbeats import DeviceHeartbeats
from .device_sync import DeviceSync
from .device_sync_api import create_device_sync_api
from .local_time import Clock, device_clock, real_clock
from .one_editor_at_a_time import OneEditorAtATime
from .pages import create_pages
from .past_days_store import PastDaysStore
from .reminder_catalog import ReminderCatalog
from .reminder_store import ReminderStore
from .reminder_validation import problems_of_reminder
from .reminders_api import create_reminders_api
from .timers import RealTimers
from .weather_source import OpenMeteo
from .widget_catalog import WidgetCatalog
from .widget_values import WidgetValues
from .widget_values_api import create_widget_values_api

# A layout is a few kilobytes. Anything much larger is not a layout.
LARGEST_REQUEST_BYTES = 64 * 1024


def create_app(config: Optional[ServerConfig] = None, clock: Optional[Clock] = None, brain: Any = None,
               widget_values: Optional[WidgetValues] = None) -> Flask:
    """clock: the moment it is now, in world time. Left out, it is the real clock; the tests
    hand in a clock that says what they choose. The device's time (for "today" and for the
    times of reminders) and the technical times are both told from it (local_time.py).
    brain: what understands the sentences of the assistant. Left out, it is the AI model.
    widget_values: the weather and the exchange rates, for the widgets that show them. Left
    out, they are fetched from the internet if the settings say so, and are otherwise not known."""
    config = config or ServerConfig()
    clock = clock or real_clock

    # static_folder=None: the pages are served by our own code, not by Flask's default.
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = LARGEST_REQUEST_BYTES

    catalog = WidgetCatalog.load(config.catalog_path)

    def problems_of(layout):
        return validate_layout(layout, catalog)

    def up_to_date(layout):
        # A layout that was kept under an earlier catalog: its widgets' settings are made to
        # match today's, so that a setting that was taken out does not cost the whole layout.
        return brought_up_to_the_catalog(layout, catalog)

    store = LayoutStore(
        saved_layout_path=config.saved_layout_path,
        default_layout_path=config.default_layout_path,
        validator=problems_of,
        updater=up_to_date,
    )
    drafts = DraftStore(config.draft_layout_path, validator=problems_of, updater=up_to_date)

    reminder_catalog = ReminderCatalog.load(config.reminder_catalog_path)
    database = Database(config.database_path)
    reminders = ReminderStore(
        database,
        is_good=lambda reminder: not problems_of_reminder(reminder, reminder_catalog),
        clock=clock,
        device_time_zone=config.device_time_zone,
    )
    item_reports = ItemReportsStore(database)
    day_closing = DayClosing(reminders, PastDaysStore(database), item_reports)
    device_sync = DeviceSync(database)

    live_updates = LiveUpdates()
    device_heartbeats = DeviceHeartbeats(live_updates, RealTimers(), config.device_gone_after_seconds)
    editors = OneEditorAtATime(store, drafts, live_updates, problems_of, config.take_over_seconds)

    time_at_the_device = device_clock(clock, config.device_time_zone)
    assistant_commands = AssistantCommands(
        reminders, reminder_catalog, day_closing, item_reports, live_updates, time_at_the_device)
    brain = brain or GeminiBrain(
        config.gemini_api_key, config.gemini_model, reminder_catalog.longest_text,
        icons=reminder_catalog.icon_ids, usual_icon=reminder_catalog.raw["usual_icon"])

    if widget_values is None:
        from_the_internet = {"weather": OpenMeteo(), "exchange_rates": Frankfurter()} if config.fetch_widget_values else {}
        widget_values = WidgetValues(clock, config.device_time_zone, **from_the_internet)

    # Everything the app serves is under one path (config.app_path). The parts below know
    # their addresses inside the app ("/editor", "/api/layout"); the path is put in front of
    # them here, and nowhere else.
    app_path = config.app_path.rstrip("/")
    app.config["APP_PATH"] = app_path
    for part in (
        create_pages(config.static_dir),
        create_catalog_api(catalog, config.demo_data_path),
        create_widget_values_api(widget_values, catalog),
        create_layout_api(store),
        create_editing_api(editors, as_taken_in=lambda layout: without_widgets_of_a_kind_that_is_gone(layout, catalog)),
        create_reminders_api(
            reminders, reminder_catalog, day_closing, device_sync, live_updates, item_reports,
            clock=device_clock(clock, config.device_time_zone),
        ),
        create_assistant_api(assistant_commands, live_updates, time_at_the_device, brain),
        create_device_sync_api(device_sync, live_updates),
        create_device_api(
            store, catalog, reminders, day_closing, device_sync, live_updates,
            item_reports, clock=clock, device_time_zone=config.device_time_zone,
            heartbeat_seconds=config.device_heartbeat_seconds, widget_values=widget_values,
        ),
        create_events_api(store, live_updates, editors, config.heartbeat_seconds),
    ):
        app.register_blueprint(part, url_prefix=app_path or None)

    if app_path:
        @app.get("/")
        def forward_to_the_app():
            # Someone opened the bare address, out of habit or from an old bookmark.
            return redirect(f"{app_path}/")

    @app.before_request
    def the_device_is_there():
        # Every request of the device shows that it is there, whatever it asks for: a
        # heartbeat, its layout, a picture, a recording (device_heartbeats.py).
        if is_a_sign_of_life(request):
            g.is_the_devices = True
            device_heartbeats.a_request_arrived()

    @app.teardown_request
    def the_devices_request_was_answered(_error):
        # Also when answering failed: the wait for the next sign of life starts either way.
        if g.pop("is_the_devices", False):
            device_heartbeats.its_answer_went_out()

    @app.after_request
    def tell_browsers_not_to_keep_old_copies(response):
        # Answers from the API are never stored. Pages and their files may be stored, but the
        # browser must ask whether they changed before using its copy, so an edit to a page
        # shows up on the next ordinary refresh.
        address_inside_the_app = request.path[len(app_path):] if request.path.startswith(app_path) else request.path
        fresh_every_time = "no-store" if address_inside_the_app.startswith("/api/") else "no-cache"
        response.headers.setdefault("Cache-Control", fresh_every_time)
        return response

    return app
