// The form that adds a reminder or changes one, shown in the page's dialog.
//
// A click beside the form does nothing: a slip of the hand must not throw away what was just
// typed. Cancel closes it, and so does the Escape key.
//
// The server decides whether a reminder is good. What it refuses comes back by field, and the
// form shows each problem next to its field and stays open.

import { el } from "../../common/dom.js";
import { showToast } from "../../common/toast.js";
import { buildFormFields } from "./reminder_form_fields.js";
import { addReminder, changeReminder } from "./reminder_requests.js";
import { ADDED, CHANGED } from "./words_after_a_change.js";

const COULD_NOT_SAVE = "It could not be saved. Check the connection and try again.";

/**
 * dialog:  the page's dialog (common/dialog.js).
 * catalog: the reminder catalog.
 * onSaved(reminderId, what): called when a reminder was added or changed, with its id and
 *          which of the two it was (words_after_a_change.js), so that the card shows the new
 *          state, the reminder in it, and says what happened. Called with null when the
 *          reminder to change turned out to be gone.
 * Returns { openToAdd(today), openToChange(reminder, today) }.
 */
export function createReminderForm({ dialog, catalog, onSaved }) {
  const fields = buildFormFields(catalog);

  // A problem that belongs to no field: the server could not be reached.
  const generalProblem = el("p", "reminder-form__general-problem");
  generalProblem.setAttribute("role", "alert");
  generalProblem.hidden = true;

  const body = el("div", "reminder-form-holder");
  body.append(fields.element, generalProblem);

  let send = null;          // sends the reminder that is in the fields; set when the form opens
  let whatSavingIs = ADDED;
  let isSaving = false;

  async function save() {
    if (isSaving) return;    // a second press while the first is on its way
    isSaving = true;
    dialog.setBusy(true);
    generalProblem.hidden = true;

    let answer = null;
    try {
      answer = await send(fields.read());
    } catch (problem) {
      console.error(problem);
    }
    isSaving = false;
    dialog.setBusy(false);

    if (answer === null) {
      generalProblem.textContent = COULD_NOT_SAVE;
      generalProblem.hidden = false;
    } else if (answer.ok) {
      dialog.close();
      onSaved(answer.reminder.id, whatSavingIs);
    } else if (answer.gone) {
      dialog.close();
      showToast("This reminder was removed in the meantime.", "problem");
      onSaved(null, null);
    } else {
      fields.showProblems(answer.problems);
    }
  }

  // Enter in one of the boxes saves, as in any form.
  body.addEventListener("keydown", (event) => {
    const inABox = event.target.matches('input[type="text"], input[type="date"]');
    if (event.key === "Enter" && inABox) {
      event.preventDefault();
      save();
    }
  });

  function open({ name, title, saveLabel, reminder, today }) {
    fields.fill(reminder, today);
    generalProblem.hidden = true;
    dialog.show({
      name,
      title,
      body,
      focus: fields.firstField,
      buttons: [
        { name: "save", label: saveLabel, look: "main", onClick: save, staysOpen: true },
        { name: "cancel", label: "Cancel", look: "plain", onClick: () => dialog.close() },
      ],
      onEscape: () => {
        if (!isSaving) dialog.close();
      },
    });
  }

  return {
    /** today: today's date on the display's clock, "2026-12-02". */
    openToAdd(today) {
      send = addReminder;
      whatSavingIs = ADDED;
      open({ name: "add_reminder", title: "Add a reminder", saveLabel: "Add", reminder: null, today });
    },

    openToChange(reminder, today) {
      send = (changed) => changeReminder(reminder.id, changed);
      whatSavingIs = CHANGED;
      open({ name: "edit_reminder", title: "Edit reminder", saveLabel: "Save", reminder, today });
    },
  };
}
