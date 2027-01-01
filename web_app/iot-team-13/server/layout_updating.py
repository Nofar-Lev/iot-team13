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
    a widget of a kind the catalog no      is dropped from its screen. The rest of the layout
    longer has                             stays: one widget that is gone is no reason to lose
                                           the screens around it
    a background the catalog no longer     the screen gets another one: a background that no
    has                                    other screen of the layout uses, when there is one,
                                           as a new screen does in the editor; otherwise the
                                           catalog's first. A background is decoration, and it
                                           was taken out for a reason: the screen and its
                                           widgets stay, and its owner can choose another

Nothing else is touched. Whatever is still wrong after that (a size that was removed) is for
the rules to refuse, as before.

A layout that had to be changed is a new layout for the device, so the store gives it the next
revision number (layout_store.py): the device then fetches it, and stops showing what is no
longer there.

This is only for layouts the server kept itself. A layout that an editor sends is not
changed: there the rules answer, so that a page with a mistake hears of it.

With one exception: a widget of a kind that is gone is left out of a layout that an editor
sends as well (without_widgets_of_a_kind_that_is_gone). A page that was open since before
the kind was taken out still has such a widget, and it is no mistake of the page's: its work
is taken, without that widget.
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
    updated = without_widgets_of_a_kind_that_is_gone(layout, catalog)
    _give_another_background_where_one_is_gone(updated["screens"], catalog)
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


def without_widgets_of_a_kind_that_is_gone(layout: Any, catalog: WidgetCatalog) -> Any:
    """A copy of the layout without the widgets of a kind that the catalog no longer has.
    Anything that is not shaped like a widget stays where it is: the rules say what is wrong
    with it. Something that is not shaped like a layout is handed back as it is."""
    if not isinstance(layout, dict) or not isinstance(layout.get("screens"), list):
        return layout
    kept = copy.deepcopy(layout)
    for screen in kept["screens"]:
        widgets = screen.get("widgets") if isinstance(screen, dict) else None
        if isinstance(widgets, list):
            widgets[:] = [widget for widget in widgets if not _is_of_a_kind_that_is_gone(widget, catalog)]
    return kept


def _give_another_background_where_one_is_gone(screens: list[Any], catalog: WidgetCatalog) -> None:
    """Every screen that names a background the catalog no longer has gets another one, in
    place. A screen that names none, or something that is not a name, is left for the rules."""
    in_the_catalog = [background["id"] for background in catalog.raw["backgrounds"]]    # in the catalog's order
    if not in_the_catalog:
        return
    for screen in screens:
        if not isinstance(screen, dict) or not isinstance(screen.get("background"), str):
            continue
        if screen["background"] in in_the_catalog:
            continue
        # Looked up again for every screen: two screens that lost the same background do not
        # get the same new one, as long as there are backgrounds left.
        in_use = [other["background"] for other in screens
                  if isinstance(other, dict) and isinstance(other.get("background"), str)]
        not_in_use = [background for background in in_the_catalog if background not in in_use]
        screen["background"] = not_in_use[0] if not_in_use else in_the_catalog[0]


def _is_of_a_kind_that_is_gone(widget: Any, catalog: WidgetCatalog) -> bool:
    """Whether this is a widget whose kind was once in the catalog and is not any more: it
    names a kind, as a widget does, and the catalog has none of that name."""
    return isinstance(widget, dict) and isinstance(widget.get("type"), str) and catalog.widget(widget["type"]) is None


def _as_it_can_be_shown(value: Any, setting: dict[str, Any]) -> Any:
    """A text setting's value without what the device cannot show. Anything else as it is."""
    if setting["kind"] != "text" or not isinstance(value, str) or can_be_shown(value):
        return value
    return only_what_can_be_shown(value).strip() or setting["default"]
