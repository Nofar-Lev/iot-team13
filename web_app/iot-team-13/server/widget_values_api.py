"""The address at which a web page gets the values of the widgets it shows.

    GET /api/widget-values?city=Haifa&city=Tel+Aviv&rate=USD-ILS

A page asks for what its own display needs: the home page and the page that plays the device
for the saved layout, an editor for the layout that is being changed, which the server may
not have yet. The answer has the same two lists as the device gets with a heartbeat
(widget_values.py), and how long to wait before asking again:

    {"weather": [...], "exchange_rates": [...], "ask_again_in_seconds": 60}

Like a heartbeat, it is answered at once with what the server has: a value that is not there
yet is null now, and is there when the page asks again.

    GET /api/widget-values?city=Lisbon&try_again=1

"Try again", pressed under a city that could not be checked: the weather service is asked
about it now, and not after the minute that the server otherwise waits after a failure.
"""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from .display_characters import can_be_shown
from .widget_catalog import WidgetCatalog
from .widget_values import CHECKING, COULD_NOT_CHECK, WidgetValues

# A display has room for 12 small widgets on a screen. More than this is no display.
MOST_OF_EACH = 30
ASK_AGAIN_IN_SECONDS = 60
# The first answer may have nothing yet: the value is being fetched. The page comes back soon.
ASK_AGAIN_SOON_SECONDS = 2
# A service that did not answer is tried again after a minute (value_keeper.py). A page that
# waits for it looks in more often than usual, to know as soon as it is back.
ASK_AGAIN_WHILE_A_SERVICE_IS_DOWN_SECONDS = 15


def create_widget_values_api(widget_values: WidgetValues, catalog: WidgetCatalog) -> Blueprint:
    widget_values_api = Blueprint("widget_values_api", __name__)
    longest_city = _setting_of(catalog, "weather", "city")["max_length"]
    currencies_from = {choice["value"] for choice in _setting_of(catalog, "exchange_rate", "from")["choices"]}
    currencies_to = {choice["value"] for choice in _setting_of(catalog, "exchange_rate", "to")["choices"]}

    @widget_values_api.get("/api/widget-values")
    def read_widget_values():
        cities = list(dict.fromkeys(request.args.getlist("city")))       # each once, in order
        asked_pairs = list(dict.fromkeys(request.args.getlist("rate")))
        if len(cities) > MOST_OF_EACH or len(asked_pairs) > MOST_OF_EACH:
            return jsonify({"errors": [f"Ask for at most {MOST_OF_EACH} cities and {MOST_OF_EACH} rates at once."]}), 400

        # The same rules as the layout's (layout_validation.py): nothing else is passed on to a
        # service outside.
        if any(city.strip() == "" or len(city) > longest_city or not can_be_shown(city) for city in cities):
            return jsonify({"errors": [f"A city is a name of up to {longest_city} English letters, numbers and signs."]}), 400
        pairs = [tuple(pair.split("-")) for pair in asked_pairs]
        if any(len(pair) != 2 or pair[0] not in currencies_from or pair[1] not in currencies_to for pair in pairs):
            return jsonify({"errors": ['A rate is asked for as "USD-ILS", with currencies that the widget offers.']}), 400

        if request.args.get("try_again") == "1":
            widget_values.try_again(cities)
        values = widget_values.of(cities, pairs)
        states = {entry["state"] for entry in values["weather"]}
        if CHECKING in states:
            ask_again_in = ASK_AGAIN_SOON_SECONDS
        elif COULD_NOT_CHECK in states or any(entry["rate"] is None for entry in values["exchange_rates"]):
            ask_again_in = ASK_AGAIN_WHILE_A_SERVICE_IS_DOWN_SECONDS
        else:
            ask_again_in = ASK_AGAIN_IN_SECONDS
        return jsonify({**values, "ask_again_in_seconds": ask_again_in})

    return widget_values_api


def _setting_of(catalog: WidgetCatalog, widget_type: str, key: str) -> dict:
    return next(setting for setting in catalog.widget(widget_type)["settings"] if setting["key"] == key)
