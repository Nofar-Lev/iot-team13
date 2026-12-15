// The reminders card of the home page: today's items, and under them, folded shut, the
// reminders of the other days. Add opens the form for a new reminder; pressing a line opens
// the form for that reminder; the small X on a line hides or removes it.
//
// The card shows what the server has, as the page's feed has it (common/reminders_feed.js).
// The feed keeps itself up to date: an item turns to "Unknown" and the list starts fresh at
// midnight with nobody touching the page, and a reminder that is added on a phone appears on
// a laptop's page at once. Nothing is ever "in progress" here that could be lost: every
// change is saved the moment it is made. A form or a question that is open stays open while
// the lists behind it change.

import { el } from "../../common/dom.js";
import { icon } from "../../common/icons.js";
import { SENDING, deviceLine } from "./device_line.js";
import { createReminderForm } from "./reminder_form.js";
import { otherDaysRow, todaysRow } from "./reminder_rows.js";
import { createRemoving } from "./removing.js";
import { needsSecondAddButton } from "./second_add_button.js";
import { todaysSummary } from "./todays_summary.js";
import { whenSentence } from "./when_sentence.js";
import { wordsAfter } from "./words_after_a_change.js";
import { showToast } from "../../common/toast.js";

/**
 * catalog:  the reminder catalog (api/reminder-catalog).
 * dialog:   the page's dialog (common/dialog.js), where the form and the questions are shown.
 * feed:     the page's reminders (common/reminders_feed.js).
 * elements: the parts of the card that are already in the page: { card, summary, deviceLine,
 *           todaysList, fold, otherDaysList, addButton, addButtonBelow }.
 */
// "Sending 2 changes to the device" is said only if it is still true after this long.
const SENDING_IS_SAID_AFTER_MS = 1500;

export function setUpRemindersCard({ catalog, dialog, feed, elements }) {
  const { card, summary, todaysList, fold, otherDaysList, addButton, addButtonBelow } = elements;
  const deviceLineElement = elements.deviceLine;

  let shown = null;                    // the server's last answer, or null before the first
  let otherDaysAreUnfolded = false;

  // --- Adding and changing ----------------------------------------------------------------------

  // After a change of its own the page asks the server at once, and does not wait for the news.
  const form = createReminderForm({ dialog, catalog, onSaved: showTheSavedReminder });

  /**
   * After a change this page made: show the new lists, and say for a moment what happened.
   * The words depend on whether the device is connected (words_after_a_change.js), which the
   * server says with the new lists, so they are chosen after those have arrived.
   * what: which change it was, or null when there is nothing to say.
   */
  async function showTheNewStateAndSay(what) {
    await feed.refresh();
    const words = what !== null && shown !== null ? wordsAfter(what, shown.device.connected) : null;
    if (words !== null) showToast(words, "success");
  }

  /**
   * After a reminder was added or changed: show the new lists, and make sure the reminder
   * can be seen in them. One that has an item today is in sight already. One that has none
   * (it is for another day, or it starts tomorrow) would be saved without anything on the
   * card seeming to change, so the other days are unfolded for it. Its line is lit up for a
   * moment either way, so that the eye finds it.
   */
  async function showTheSavedReminder(reminderId, what) {
    await showTheNewStateAndSay(what);
    if (reminderId === null || shown === null) return;

    const isInToday = shown.today.some((item) => item.reminder_id === reminderId);
    if (!isInToday && !otherDaysAreUnfolded && shown.other_days.some((reminder) => reminder.id === reminderId)) {
      otherDaysAreUnfolded = true;
      showFoldAndSecondButton();
    }

    const list = isInToday ? todaysList : otherDaysList;
    const line = [...list.children].find((one) => one.dataset.reminderId === reminderId);
    if (!line) return;
    line.classList.add("reminder--just-saved");
    line.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }

  const reminderWithId = (reminderId) => shown.reminders.find((one) => one.id === reminderId);

  function openReminder(reminderId) {
    const reminder = reminderWithId(reminderId);
    if (reminder) form.openToChange(reminder, shown.date);
  }

  // --- The small X ----------------------------------------------------------------------------

  const removing = createRemoving({ dialog, catalog, onChanged: showTheNewStateAndSay });

  function xOnTodaysItem(reminderId) {
    const item = shown.today.find((one) => one.reminder_id === reminderId);
    const reminder = reminderWithId(reminderId);
    if (item && reminder) removing.xOnTodaysItem(item, reminder, shown.date);
  }

  function xOnOtherDays(reminderId) {
    const reminder = reminderWithId(reminderId);
    if (reminder) removing.xOnOtherDays(reminder, shown.date);
  }

  for (const button of [addButton, addButtonBelow]) {
    button.prepend(icon("plus"));
    // Until the server has answered once, the form would not know which day it is.
    button.disabled = true;
    button.addEventListener("click", () => form.openToAdd(shown.date));
  }

  // --- The fold over the other days, and the second Add button under a long list -----------------

  function showFoldAndSecondButton() {
    const howManyOtherDays = shown ? shown.other_days.length : 0;
    const howManyToday = shown ? shown.today.length : 0;

    fold.hidden = howManyOtherDays === 0;
    fold.setAttribute("aria-expanded", String(otherDaysAreUnfolded));
    fold.replaceChildren(
      icon(otherDaysAreUnfolded ? "down" : "forward"),
      el("span", "", "On other days"),
      el("span", "reminders-fold__count", `(${howManyOtherDays})`),
    );
    otherDaysList.hidden = howManyOtherDays === 0 || !otherDaysAreUnfolded;

    addButtonBelow.hidden = !needsSecondAddButton(howManyToday, howManyOtherDays, otherDaysAreUnfolded);
  }

  fold.addEventListener("click", () => {
    otherDaysAreUnfolded = !otherDaysAreUnfolded;
    showFoldAndSecondButton();
  });

  // --- What the device does not have yet ---------------------------------------------------------

  let sendingShowsLater = null;   // the timer that shows "Sending..." if it is still true by then

  function putDeviceLine(line) {
    deviceLineElement.replaceChildren(icon(line.kind === SENDING ? "connected" : "not_connected"), el("span", "", line.words));
    deviceLineElement.dataset.kind = line.kind;
    deviceLineElement.hidden = false;
    // The marks on the lines go with the line: they show while it does (home.css).
    card.dataset.saysWhatTheDeviceLacks = "true";
  }

  function takeDeviceLineAway() {
    deviceLineElement.hidden = true;
    delete card.dataset.saysWhatTheDeviceLacks;
  }

  /**
   * Changes that wait for a device that is away are said at once. "Sending" is true for a
   * moment after every change while the device is connected: saying it at once would make a
   * line flash on the card with each save. So it is said only if it is still true after a
   * while, which means that the device is connected and is not taking the changes.
   */
  function showDeviceLine(device) {
    const line = deviceLine(device);
    const isShowingSending = !deviceLineElement.hidden && deviceLineElement.dataset.kind === SENDING;

    if (line !== null && line.kind === SENDING) {
      if (isShowingSending) putDeviceLine(line);                       // already said: keep the count right
      else {
        takeDeviceLineAway();
        if (sendingShowsLater === null) {
          sendingShowsLater = setTimeout(() => {
            sendingShowsLater = null;
            const lineByNow = shown ? deviceLine(shown.device) : null;
            if (lineByNow !== null && lineByNow.kind === SENDING) putDeviceLine(lineByNow);
          }, SENDING_IS_SAID_AFTER_MS);
        }
      }
      return;
    }

    clearTimeout(sendingShowsLater);
    sendingShowsLater = null;
    if (line === null) takeDeviceLineAway();
    else putDeviceLine(line);
  }

  // --- Showing what the server has --------------------------------------------------------------

  function show(answer) {
    shown = answer;
    summary.textContent = todaysSummary(answer.today, answer.reminders.length);

    // The reminders that the device does not have yet, as they are now: their lines are marked.
    const waitingForDevice = new Set(answer.device.waiting_reminder_ids);

    todaysList.replaceChildren(...answer.today.map((item) => todaysRow(item, {
      onOpen: openReminder, onX: xOnTodaysItem, isWaitingForDevice: waitingForDevice.has(item.reminder_id),
    })));
    todaysList.hidden = answer.today.length === 0;

    otherDaysList.replaceChildren(...answer.other_days.map((reminder) => otherDaysRow(
      reminder, whenSentence(reminder, catalog, answer.date),
      { onOpen: openReminder, onX: xOnOtherDays, isWaitingForDevice: waitingForDevice.has(reminder.id) },
    )));
    showFoldAndSecondButton();
    showDeviceLine(answer.device);
    addButton.disabled = false;
    addButtonBelow.disabled = false;

    // For whoever looks at the page from outside (the tests): what is shown, and of which day.
    card.dataset.revision = String(answer.revision);
    card.dataset.date = answer.date;
    card.dataset.state = "shown";
  }

  function showThatItCouldNotLoad() {
    summary.textContent = "The reminders could not be loaded. Trying again.";
    card.dataset.state = "not-loaded";
  }

  showFoldAndSecondButton();
  feed.subscribe(show, showThatItCouldNotLoad);
}
