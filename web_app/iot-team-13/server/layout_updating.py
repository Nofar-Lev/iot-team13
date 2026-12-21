"""Bringing a layout that was saved earlier up to today's widget catalog.

The catalog says which settings each kind of widget has. The catalog changes: a setting is
taken out, or one is added. A layout that was saved before the change still has the old
settings, and the rules (layout_validation.py) would refuse it whole: "unknown field". The
server would then show the layout it starts with, and the user's own layout would be gone
without a word.

So a layout that is read from disk is brought up to date first:

    a setting the catalog no longer has    is dropped from the widget
    a setting the catalog has added        is given its default value
    a text the device cannot show          loses the characters it cannot show (a city that was
                                           typed in Hebrew before that was refused); if nothing
                                           is left of it, it is given its default value

Nothing else is touched. Whatever is still wrong after that (a widget of a kind that no
longer exists, a size that was removed) is for the rules to refuse, as before.

This is only for layouts the server kept itself. A layout that an editor sends is not
changed: there the rules answer, so that a page with a mistake hears of it.
"""
from __future__ import annotations

import copy
from typing import Any

from .display_characters import can_be_shown, only_what_can_be_shown
from .widget_catalog import WidgetCatalog


def brought_up_to_the_catalog(layout: Any, catalog: WidgetCatalog) -> Any:
    """A copy of the layout with every widget's settings matching the catalog's list for its
    kind. Something that is not shaped like a layout is handed back as it is."""
    if not isinstance(layout, dict) or not isinstance(layout.get("screens"), list):
        return layout
    updated = copy.deepcopy(layout)
    for screen in updated["screens"]:
        widgets = screen.get("widgets") if isinstance(screen, dict) else None
        if not isinstance(widgets, list):
            continue
        for widget in widgets:
            if not isinstance(widget, dict) or not isinstance(widget.get("settings"), dict):
                continue
            entry = catalog.widget(widget.get("type"))
            if entry is None:
                continue
            settings = widget["settings"]
            widget["settings"] = {
                setting["key"]: _as_it_can_be_shown(settings.get(setting["key"], setting["default"]), setting)
                for setting in entry["settings"]
            }
    return updated


def _as_it_can_be_shown(value: Any, setting: dict[str, Any]) -> Any:
    """A text setting's value without what the device cannot show. Anything else as it is."""
    if setting["kind"] != "text" or not isinstance(value, str) or can_be_shown(value):
        return value
    return only_what_can_be_shown(value).strip() or setting["default"]
