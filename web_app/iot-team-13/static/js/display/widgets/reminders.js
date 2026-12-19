// Today's reminders on the display. Size 4x2. No settings.
//
// On a page that has the reminders (the device page, the home page's picture of the display,
// the editors' previews) it shows today's real items, and follows them as they change. In the
// small pictures of the widget types, where a widget is only shown as a sample, it shows the
// example items of data/demo_data.json.
//
// Nothing rings here and nothing is confirmed here: this is a picture of the display, and
// what became of an item is what the real device reported (common/item_status.js). Until it
// reports, an item whose time has passed is "unknown".

import { el } from "../../common/dom.js";
import { hasIcon, icon } from "../../common/icons.js";
import { countWords, pictureOfRow, rowsToShow } from "./reminders_rows.js";

// How many rows fit in the widget.
export const MOST_ROWS = 5;

/**
 * todaysItems: a function that gives today's items as the page's feed has them now
 *              (common/reminders_feed.js), or null before the first answer. Left out, the
 *              widget shows the example items.
 */
export function buildReminders(body, { demoData, todaysItems }) {
  const card = el("div", "reminders");
  body.append(card);

  let drawnFrom;   // the list that is on the screen, to tell when there is a newer one

  function draw() {
    const items = todaysItems ? todaysItems() : demoData.reminders;
    if (items === drawnFrom) return;
    drawnFrom = items;

    const header = el("div", "reminders__header");
    header.append(el("span", "reminders__title", "Today"));
    card.replaceChildren(header);
    card.dataset.state = items === null ? "waiting-for-the-server" : "shown";
    if (items === null) return;

    header.append(el("span", "reminders__count", countWords(items)));
    if (items.length === 0) {
      card.append(el("div", "reminders__nothing", "Nothing for today"));
      return;
    }

    const list = el("div", "reminders__list");
    for (const item of rowsToShow(items, MOST_ROWS)) {
      const pictureName = pictureOfRow(item);
      const row = el("div", `reminders__row reminders__row--${item.status}`);
      row.dataset.picture = pictureName;
      row.dataset.reminderId = item.reminder_id ?? "";   // the device lights up the one that changed
      row.append(
        // An icon this page does not know (a newer catalog than the page) leaves a plain mark.
        icon(hasIcon(pictureName) ? pictureName : "reminder_waiting"),
        el("span", "reminders__time", item.time),
        el("span", "reminders__text", item.text),
      );
      list.append(row);
    }
    card.append(list);
  }

  draw();
  // The example never changes. The real list is looked at again whenever the display asks.
  return todaysItems ? draw : null;
}
