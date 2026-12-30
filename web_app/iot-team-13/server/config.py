"""Where the server listens and where its files are."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

WEB_APP_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class ServerConfig:
    # "0.0.0.0" accepts connections from every network the laptop is on, which is what lets a
    # phone reach the server. To accept connections from one network only, put the laptop's
    # address on that network here (for example its address on the private network).
    host: str = "0.0.0.0"
    # There is no default port, on purpose: the port is chosen every time the server starts
    # (run_server.py insists on --port), so the server never lands on a port by accident.
    port: Optional[int] = None

    # The path the app is served at, on a laptop and online alike: its home page is at
    # http://<host>:<port>/iot-team-13/. This is the only place that names it. The pages, the
    # scripts and the styles never mention it: every address in them is relative, so they work
    # under any path. An empty string puts the app at the top of the address.
    app_path: str = "/iot-team-13"

    # How often the live channel sends a "nothing happened" message, in seconds. It is what
    # lets a page notice within a few seconds that the server is gone, and the other way round.
    heartbeat_seconds: float = 2.0

    # Files that ship with the code: the widget catalog, the default layout, the example data.
    data_dir: Path = WEB_APP_DIR / "data"

    # The pages and everything they load.
    static_dir: Path = WEB_APP_DIR / "static"

    # The layout the user saved. Created on the first Save; kept out of the repository.
    saved_layout_path: Path = WEB_APP_DIR / "data" / "saved_layout.json"

    # How long an editor with unsaved changes has to answer when another editor asks to take
    # over, in seconds. No answer in that time counts as approval.
    take_over_seconds: float = 20.0

    # How often the device sends its heartbeat, in seconds. The device does not have this
    # number built in: every answer to a heartbeat says when to send the next one
    # (device_api.py), so changing it here is enough.
    device_heartbeat_seconds: float = 2.0

    # How long after its last sign of life the device is shown as offline, in seconds. It is a
    # number of its own, not a count of intervals. The device sends its next heartbeat that
    # many seconds after its last request was answered, and a request takes about a second, so
    # one comes every 3 seconds or so; a slow one takes up to 5. A shorter time shows an
    # unplugged device sooner, and blinks "offline" when one heartbeat is slow: measured on
    # 57 minutes of a real device, 5 seconds would have done so five times, 7 once, 8 never
    # (Documentation/the_device_glitches.md).
    device_gone_after_seconds: float = 8.0

    # The time zone the device is in. "Today", midnight, and whether a reminder's time has
    # passed are all told on this clock (local_time.py), whatever clock the server's machine keeps.
    device_time_zone: str = "Asia/Jerusalem"

    # Whether the weather and the exchange rates are fetched from services on the internet
    # (widget_values.py). Off here, so that nothing that builds the app, the tests above all,
    # asks a real service without meaning to. run_server.py switches it on.
    fetch_widget_values: bool = False

    # The AI model that understands what is said to the assistant (assistant_gemini.py).
    gemini_model: str = "gemini-3.5-flash-lite"

    # The key for it. It is a secret: it is read from the machine's environment, and is never
    # written in a file of the project. repr=False keeps it out of anything that prints the
    # configuration. None: there is no key, and the assistant says that it is not set up.
    gemini_api_key: Optional[str] = field(default_factory=lambda: os.environ.get("GEMINI_API_KEY") or None, repr=False)

    @property
    def database_path(self) -> Path:
        """The database, kept next to the saved layout: the reminders, and the record of the
        days that have ended (server/database.py)."""
        return self.saved_layout_path.with_name("smart_screen.db")

    @property
    def reminder_catalog_path(self) -> Path:
        return self.data_dir / "reminder_catalog.json"

    @property
    def draft_layout_path(self) -> Path:
        """The layout being worked on in the editor, kept next to the saved one until Save or Discard."""
        return self.saved_layout_path.with_name("draft_layout.json")

    @property
    def catalog_path(self) -> Path:
        return self.data_dir / "widget_catalog.json"

    @property
    def default_layout_path(self) -> Path:
        return self.data_dir / "default_layout.json"

    @property
    def demo_data_path(self) -> Path:
        return self.data_dir / "demo_data.json"
