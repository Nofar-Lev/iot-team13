"""Ask the real services for the widgets' values, by hand, and print what comes back.

The tests never ask a real service: they use stand-ins (tests/stand_in_values.py). This is the
way to see that the real ones still answer as the server expects.

    py tools/try_the_widget_values.py                    Haifa, and three exchange rates
    py tools/try_the_widget_values.py "Tel Aviv" London  these cities, and the rates

It needs the internet, and no key.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from server.exchange_rate_source import Frankfurter  # noqa: E402
from server.outside_services import OutsideServiceFailed  # noqa: E402
from server.weather_source import OpenMeteo  # noqa: E402

PAIRS = [("USD", "ILS"), ("EUR", "ILS"), ("GBP", "USD")]


def main():
    weather = OpenMeteo()
    for city in sys.argv[1:] or ["Haifa"]:
        try:
            found = weather.weather_in(city)
        except OutsideServiceFailed as problem:
            print(f"{city}: the weather service did not answer as expected. {problem}")
            continue
        if found is None:
            print(f"{city}: the weather service knows no city of this name.")
        else:
            print(f"{city}: {found['temperature_celsius']} degrees, {found['condition_label']} "
                  f"(picture: {found['condition']}), high {found['high_celsius']}, low {found['low_celsius']}")

    rates = Frankfurter()
    for from_currency, to_currency in PAIRS:
        try:
            print(f"1 {from_currency} = {rates.rate(from_currency, to_currency)} {to_currency}")
        except OutsideServiceFailed as problem:
            print(f"{from_currency} to {to_currency}: the exchange rates service did not answer as expected. {problem}")


if __name__ == "__main__":
    main()
