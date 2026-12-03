"""The address where the device says what it has.

    POST /api/device/reminders-received   {"up_to": "2026-12-03T14:32:05.123456Z"}

The device calls it after it has taken in the list of reminders, with the time that came with
the list ("complete_up_to" in the answer of GET /api/reminders). The answer says the time the
server kept. Every open page hears of it on the live channel ("device_reminders"), and asks
for the reminders again, so that what was waiting for the device is no longer shown as waiting.
"""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from .device_sync import DeviceSync
from .live_updates import LiveUpdates
from .server_time import is_a_stamp


def create_device_sync_api(device_sync: DeviceSync, live_updates: LiveUpdates) -> Blueprint:
    device_sync_api = Blueprint("device_sync_api", __name__)

    @device_sync_api.post("/api/device/reminders-received")
    def reminders_received():
        body = request.get_json(silent=True)
        up_to = body.get("up_to") if isinstance(body, dict) else None
        if not is_a_stamp(up_to):
            return jsonify({"errors": ['Say up to when the reminders were received: {"up_to": the time that came with them}.']}), 400

        kept = device_sync.device_says_it_has(up_to)
        live_updates.announce("device_reminders", {"has_up_to": kept})
        return jsonify({"has_up_to": kept})

    return device_sync_api
