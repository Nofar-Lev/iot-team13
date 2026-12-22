"""Ask the real weather service, by hand, and print what comes back.

The tests never ask a real service: they use a stand-in (tests/stand_in_values.py). This is the
way to see that the real one still answers as the server expects.

    py tools/try_the_widget_values.py                    Haifa
    py tools/try_the_widget_values.py "Tel Aviv" London  these cities

It needs the internet, and no key.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from server.outside_services import OutsideServiceFailed  # noqa: E402
from server.weather_source import OpenMeteo  # noqa: E402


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


if __name__ == "__main__":
    main()
