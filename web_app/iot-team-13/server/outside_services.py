"""Asking a service on the internet for JSON: the weather, an exchange rate.

Nothing about the user goes out with a request: only what is asked for (a city's name, two
currencies), and a general name for this program.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Callable

# A widget says "Unknown" when its first answer has not come in ten seconds (widget_values.py),
# but the question is not given up then: an answer that comes later is taken, and shown.
LONGEST_WAIT_SECONDS = 8.0
WHO_ASKS = "smart-screen-server"

# address -> the JSON that came back. The tests hand in their own, and never ask a real service.
GetJson = Callable[[str], Any]


class OutsideServiceFailed(Exception):
    """The service could not be reached, or what it sent back was not what was expected."""


def get_json(address: str) -> Any:
    request = urllib.request.Request(address, headers={"User-Agent": WHO_ASKS, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=LONGEST_WAIT_SECONDS) as answer:
            return json.load(answer)
    except (urllib.error.URLError, OSError, ValueError) as problem:
        raise OutsideServiceFailed(f"{address.split('?')[0]}: {problem}") from None
