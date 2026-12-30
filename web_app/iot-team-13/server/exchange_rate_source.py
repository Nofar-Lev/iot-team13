"""An exchange rate, from Frankfurter (frankfurter.dev).

It gives the European Central Bank's rates, which are set once on every working day. It needs
no key. A rate that changes once a day is right for a table-side screen: it is the bank's
official rate, not a price that is traded.
"""
from __future__ import annotations

from urllib.parse import urlencode

from .outside_services import GetJson, OutsideServiceFailed, get_json

THE_RATES = "https://api.frankfurter.dev/v1/latest"


class Frankfurter:
    def __init__(self, ask: GetJson = get_json):
        self._ask = ask

    def rate(self, from_currency: str, to_currency: str) -> float:
        """How many of to_currency one of from_currency is worth. Raises OutsideServiceFailed."""
        if from_currency == to_currency:
            return 1.0
        answer = self._ask(THE_RATES + "?" + urlencode({"base": from_currency, "symbols": to_currency}))
        try:
            return float(answer["rates"][to_currency])
        except (KeyError, TypeError, ValueError) as problem:
            raise OutsideServiceFailed(f"The exchange rates service answered in a way that was not expected: {problem!r}") from None
