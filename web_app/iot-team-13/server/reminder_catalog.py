"""What a reminder may hold: the icons, the days of the week, and how long its text may be.

It is one JSON file, like the widget catalog. The web app builds its form from it, the server
checks every reminder against it, and the device draws the same icons.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ReminderCatalog:
    raw: dict[str, Any]

    @classmethod
    def load(cls, path: Path) -> "ReminderCatalog":
        with open(path, encoding="utf-8") as catalog_file:
            return cls(raw=json.load(catalog_file))

    @property
    def longest_text(self) -> int:
        return self.raw["longest_text"]

    @property
    def icon_ids(self) -> list[str]:
        return [icon["id"] for icon in self.raw["icons"]]

    @property
    def day_ids(self) -> list[str]:
        """The days of the week in the order the catalog lists them, Sunday first."""
        return [day["id"] for day in self.raw["days"]]
