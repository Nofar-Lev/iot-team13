"""A pretend device for the tests: a small program that talks to the server the way an ESP32 does.

It is not a browser. It opens a connection, sends one ordinary request, reads one answer, and
closes the connection, with nothing done behind its back: no cookies, no scripts, no forwarding
to follow, no connection that stays open. It does what the device's programmers are told to
do, in the same order:

    every few seconds: send a heartbeat that says what it has
    if the answer's layout revision is not the one it has: fetch the layout,
        and each background picture it does not have yet
    if the answer's "complete_up_to" is not the one it has: fetch the reminders

    when something becomes of a reminder (it rang, Done was pressed...): note it as a
        report, send the reports it has, and drop each one the server's answer names

If the server and what the device's programmers are told ever disagree, the tests that use
this fail.
"""
from __future__ import annotations

import http.client
import json
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Optional
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Asked:
    """One request the device sent, and what came back."""
    method: str
    address: str            # inside the app: "api/device/heartbeat"
    status: int
    headers: dict[str, str]   # their names in small letters
    length: int             # of the answer's body, in bytes


class PretendDevice:
    def __init__(self, app_address: str):
        """app_address: where the app is, "http://127.0.0.1:5001/iot-team-13"."""
        where = urlsplit(app_address)
        self._host, self._port = where.hostname, where.port
        self._app_path = where.path.rstrip("/")

        # What the device keeps. All of it survives a lost connection.
        self.layout: Optional[dict[str, Any]] = None
        self.backgrounds: dict[str, bytes] = {}          # by the address the layout gave
        self.reminders: Optional[list[dict[str, Any]]] = None
        self.cleared_today: Optional[dict[str, Any]] = None
        self.reminders_up_to: Optional[str] = None
        self.clock: Optional[dict[str, Any]] = None       # the "now" of the last heartbeat
        self.unsent_reports: list[dict[str, Any]] = []    # kept until the server names them
        self._reports_so_far = 0
        self.wait_seconds: float = 0.2                    # until the server says how long

        self.asked: list[Asked] = []

    # ---- One request, one answer ---------------------------------------------------------

    def _ask(self, method: str, address: str, body: Optional[dict] = None) -> tuple[int, bytes]:
        connection = http.client.HTTPConnection(self._host, self._port, timeout=3)
        try:
            sent = None if body is None else json.dumps(body).encode("utf-8")
            headers = {"Content-Type": "application/json"} if sent is not None else {}
            connection.request(method, f"{self._app_path}/{address}", body=sent, headers=headers)
            answer = connection.getresponse()
            content = answer.read()
            self.asked.append(Asked(
                method, address, answer.status,
                {name.lower(): value for name, value in answer.getheaders()}, len(content),
            ))
            return answer.status, content
        finally:
            connection.close()

    def _ask_for_json(self, method: str, address: str, body: Optional[dict] = None) -> dict[str, Any]:
        status, content = self._ask(method, address, body)
        assert status == 200, f"{method} {address} was answered with {status}: {content[:200]!r}"
        return json.loads(content)

    # ---- The loop ------------------------------------------------------------------------

    def what_it_has(self) -> dict[str, Any]:
        has: dict[str, Any] = {}
        if self.layout is not None:
            has["layout_revision"] = self.layout["revision"]
        if self.reminders_up_to is not None:
            has["reminders_up_to"] = self.reminders_up_to
        return has

    def beat(self) -> dict[str, Any]:
        """One turn of the loop: a heartbeat, and fetching whatever it shows to be new.
        Returns the heartbeat's answer."""
        if self.unsent_reports:
            self.send_its_reports()   # the connection may be back
        answer = self._ask_for_json("POST", "api/device/heartbeat", {"has": self.what_it_has()})
        self.clock = answer["now"]
        self.wait_seconds = answer["ask_again_in_seconds"]

        if self.layout is None or self.layout["revision"] != answer["layout"]["revision"]:
            self._fetch_the_layout()
        if self.reminders_up_to != answer["reminders"]["complete_up_to"]:
            self._fetch_the_reminders()
        return answer

    def _fetch_the_layout(self) -> None:
        self.layout = self._ask_for_json("GET", "api/device/layout")
        for screen in self.layout["screens"]:
            address = screen["background"]["address"]
            if address is not None and address not in self.backgrounds:
                status, picture = self._ask("GET", address)
                assert status == 200, f"The background at {address} was answered with {status}"
                self.backgrounds[address] = picture

    def _fetch_the_reminders(self) -> None:
        answer = self._ask_for_json("GET", "api/device/reminders")
        # The whole list replaces the one it had.
        self.reminders = answer["reminders"]
        self.cleared_today = answer["cleared_today"]
        self.reminders_up_to = answer["complete_up_to"]

    # ---- Reports ---------------------------------------------------------------------------

    def note(self, reminder_id: str, what: str, at: str, until: Optional[str] = None) -> dict[str, Any]:
        """Something became of a reminder's item: "rang", "done", "snoozed" or "missed".
        at: when, on the device's clock, "2026-12-02T08:00:05". The report is kept until
        the server has it; nothing is sent here."""
        self._reports_so_far += 1
        report = {"id": f"report-{self._reports_so_far}", "reminder_id": reminder_id, "date": at[:10], "what": what, "at": at}
        if until is not None:
            report["until"] = until
        self.unsent_reports.append(report)
        return report

    def send_its_reports(self) -> dict[str, Any]:
        """Send every report it still has, and drop the ones the answer names: received,
        or refused. A report whose id did not come back is kept for the next time."""
        answer = self._ask_for_json("POST", "api/device/reports", {"reports": self.unsent_reports})
        named = set(answer["received"]) | {refused["id"] for refused in answer["refused"]}
        self.unsent_reports = [report for report in self.unsent_reports if report["id"] not in named]
        return answer

    # ---- Running by itself -----------------------------------------------------------------

    @contextmanager
    def switched_on(self):
        """The device runs its loop by itself, waiting between turns as long as the server
        asks, until the "with" block ends: then it is switched off. A turn that fails (the
        server is away) is simply tried again at the next one, with everything kept."""
        switched_off = threading.Event()

        def run() -> None:
            while not switched_off.is_set():
                try:
                    self.beat()
                except (OSError, http.client.HTTPException, AssertionError):
                    pass
                switched_off.wait(self.wait_seconds)

        loop = threading.Thread(target=run, daemon=True)
        loop.start()
        try:
            yield self
        finally:
            switched_off.set()
            loop.join(timeout=5)

    # ---- For the tests to look at ----------------------------------------------------------

    def texts(self) -> list[str]:
        return [reminder["text"] for reminder in (self.reminders or [])]

    def asked_since(self, how_many_before: int) -> list[str]:
        """The requests sent after the first how_many_before, as "POST api/device/heartbeat"."""
        return [f"{asked.method} {asked.address}" for asked in self.asked[how_many_before:]]
