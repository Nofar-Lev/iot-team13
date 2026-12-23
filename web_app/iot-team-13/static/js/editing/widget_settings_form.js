// Shared by the desktop editor and the phone editor: the form is the same for both, and each
// editor gives it its own place and its own look.
//
// The settings of the selected widget. The form is built from the widget catalog, so a new
// setting in the catalog appears here without any change to this file.
//
// The kinds of setting: "choice" (one of a few values), "toggle" (on or off), "text", and
// "number".

import { el } from "../common/dom.js";
import { keepToEnglish, onlyWhatCanBeShown } from "../common/english_only.js";
import { icon } from "../common/icons.js";

// Choices are shown as a row of buttons when their labels are short, and as a drop-down list
// when they are long.
const LONGEST_LABELS_FOR_BUTTON_ROW = 26;

// What the line under the City box says about a city that was typed and is not accepted yet.
const ABOUT_A_CITY = {
  checking: "Checking the city...",
  not_found: "City not found",
  could_not_check: "The city could not be checked: the weather service is not answering",
};
// How long Save waits for a city that is being checked, before it gives up on it.
const LONGEST_WAIT_FOR_A_CHECK_MS = 10000;

/**
 * widgetValues: the page's feed of the weather and the exchange rates
 *               (common/widget_values_feed.js). With it, a city is accepted only when the
 *               weather service knows it (see textControl). Left out, any city is taken.
 * Returns { settled() }: a promise of whether nothing in the form is waiting to be accepted
 *               any more. Save waits for it.
 */
export function setUpWidgetSettingsForm(panelElement, state, { widgetValues } = {}) {
  // The rows of the form being shown, so their visibility can be updated.
  let shownRows = [];
  // What each text box of the form does to look again at what it has to say under it.
  let lookingAgain = [];
  // The City box of the form being shown, if it has one: { settled() }.
  let cityBeingChecked = null;

  widgetValues?.subscribe(() => {
    for (const lookAgain of lookingAgain) lookAgain();
  });

  // --- One control per kind of setting --------------------------------------------------------

  function choiceControl(setting, widget) {
    const totalLabelLength = setting.choices.reduce((sum, choice) => sum + choice.label.length, 0);

    if (totalLabelLength > LONGEST_LABELS_FOR_BUTTON_ROW) {
      const list = el("select", "field__select");
      for (const choice of setting.choices) {
        const option = el("option", "", choice.label);
        option.value = choice.value;
        list.append(option);
      }
      list.value = widget.settings[setting.key];
      list.addEventListener("change", () => changeSetting(setting.key, list.value));
      return list;
    }

    const buttonRow = el("div", "choice-row");
    for (const choice of setting.choices) {
      const button = el("button", "choice-row__button", choice.label);
      button.type = "button";
      button.dataset.value = choice.value;
      button.addEventListener("click", () => {
        changeSetting(setting.key, choice.value);
        markChosen();
      });
      buttonRow.append(button);
    }
    function markChosen() {
      for (const button of buttonRow.children) {
        const isChosen = button.dataset.value === widget.settings[setting.key];
        button.classList.toggle("choice-row__button--chosen", isChosen);
        button.setAttribute("aria-pressed", String(isChosen));
      }
    }
    markChosen();
    return buttonRow;
  }

  function toggleControl(setting, widget) {
    const checkbox = el("input", "switch");
    checkbox.type = "checkbox";
    checkbox.checked = widget.settings[setting.key];
    checkbox.addEventListener("change", () => changeSetting(setting.key, checkbox.checked));
    return checkbox;
  }

  /**
   * A box for a text. problem: the line under the box, for what the box has to say.
   *
   * A city is a text that the world has a say about. Where the page has a feed of values,
   * the City box of a weather widget does not hand what is typed to the widget at once: it
   * has the weather service asked first (through the server), and
   *   - a city that is found becomes the widget's city;
   *   - a city that is not found, or that could not be checked, is refused like an empty
   *     box: the box turns red and says why, the widget keeps its last good city, and the box
   *     goes back to it when it is left.
   */
  function textControl(setting, widget, problem, tryAgainButton) {
    const input = el("input", "field__input");
    input.type = "text";
    input.maxLength = setting.max_length;
    input.value = widget.settings[setting.key];
    input.spellcheck = false;
    input.autocomplete = "off";

    const isACity = Boolean(widgetValues) && widget.type === "weather" && setting.key === "city";
    // The city that was typed and is not accepted yet. null: nothing is waiting.
    let cityThatWaits = null;
    const stateOfTheCity = () => (cityThatWaits === null ? null : widgetValues.stateOf(cityThatWaits));

    function stopWaiting() {
      if (cityThatWaits === null) return;
      cityThatWaits = null;
      widgetValues.stopChecking();
    }

    // The line under the box has two things it can say: that something was erased from what
    // was typed, and what became of a city that waits. What was just typed comes first.
    let aboutWhatWasTyped = null;
    function showProblem() {
      const state = stateOfTheCity();
      const sentence = aboutWhatWasTyped ?? (state && state !== "found" ? ABOUT_A_CITY[state] : null);
      problem.textContent = sentence ?? "";
      problem.hidden = !sentence;
      // "Checking..." is no problem: it is said in a calm colour, over a line that moves.
      problem.classList.toggle("field__problem--checking", !aboutWhatWasTyped && state === "checking");
      // The weather service did not answer: it may answer now.
      tryAgainButton.hidden = aboutWhatWasTyped !== null || state !== "could_not_check";
      if (isACity) input.classList.toggle("field__input--invalid", input.value.trim() === "" || (state !== null && state !== "checking" && state !== "found"));
    }

    /** The check of the city that waits may have come back: a city that is found is taken. */
    function lookAtTheCheck() {
      if (stateOfTheCity() === "found") {
        const city = cityThatWaits;
        stopWaiting();
        changeSetting(setting.key, city);
      }
      showProblem();
    }
    lookingAgain.push(lookAtTheCheck);

    // What the device cannot show is erased as it is typed, and the line under the box says
    // why. This comes before the listener below, which then reads the cleaned text.
    keepToEnglish(input, (sentence) => {
      aboutWhatWasTyped = sentence;
      showProblem();
    });

    input.addEventListener("input", () => {
      if (setting.uppercase) input.value = input.value.toUpperCase();
      // While a phone's keyboard is in the middle of a word, the box has not been cleaned yet:
      // the widget is given only what the device can show of it.
      const text = onlyWhatCanBeShown(input.value).text;
      // An empty box is not a valid value. The widget keeps the last good one until the user
      // types something.
      const isEmpty = text.trim() === "";
      if (!isACity) {
        input.classList.toggle("field__input--invalid", isEmpty);
        if (!isEmpty) changeSetting(setting.key, text);
        return;
      }
      const city = text.trim();
      if (isEmpty || city === widget.settings[setting.key]) {
        stopWaiting();                 // nothing to ask about
      } else {
        cityThatWaits = city;
        widgetValues.check(city);      // the answer comes to lookAtTheCheck
      }
      lookAtTheCheck();
    });
    // Pressing "Try again" must not count as leaving the box, or the city would be given up
    // before it is tried: the press does not take the cursor out of the box.
    tryAgainButton.addEventListener("pointerdown", (event) => event.preventDefault());
    tryAgainButton.addEventListener("mousedown", (event) => event.preventDefault());
    tryAgainButton.addEventListener("click", () => {
      widgetValues.tryAgain();
      lookAtTheCheck();
    });

    input.addEventListener("blur", (event) => {
      // A city that is still being checked stays in the box: its answer is on the way, and
      // Save waits for it. Anything else that was not accepted is given up.
      if (stateOfTheCity() === "checking" || event.relatedTarget === tryAgainButton) return;
      stopWaiting();
      input.value = widget.settings[setting.key];
      input.classList.remove("field__input--invalid");
      aboutWhatWasTyped = null;
      showProblem();
    });

    if (isACity) {
      cityBeingChecked = {
        /** Whether no city is waiting any more: it was taken, or nothing was typed. */
        async settled() {
          const giveUpAt = Date.now() + LONGEST_WAIT_FOR_A_CHECK_MS;
          while (cityThatWaits !== null) {
            lookAtTheCheck();
            if (cityThatWaits === null) break;
            if (stateOfTheCity() !== "checking" || Date.now() > giveUpAt) return false;
            await new Promise((resume) => setTimeout(resume, 100));
          }
          return true;
        },
      };
    }
    return input;
  }

  function numberControl(setting, widget) {
    const input = el("input", "field__input");
    input.type = "number";
    input.min = setting.min;
    input.max = setting.max;
    input.step = 1;
    input.value = widget.settings[setting.key];
    input.addEventListener("input", () => {
      const number = Number(input.value);
      const isAllowed = input.value !== "" && Number.isInteger(number) && number >= setting.min && number <= setting.max;
      input.classList.toggle("field__input--invalid", !isAllowed);
      if (isAllowed) changeSetting(setting.key, number);
    });
    return input;
  }

  /** problem, tryAgainButton: the row's line for a problem, and its button. Only a text box uses them. */
  function controlFor(setting, widget, problem, tryAgainButton) {
    if (setting.kind === "choice") return choiceControl(setting, widget);
    if (setting.kind === "toggle") return toggleControl(setting, widget);
    if (setting.kind === "text") return textControl(setting, widget, problem, tryAgainButton);
    return numberControl(setting, widget);
  }

  // --- The form -------------------------------------------------------------------------------

  /** The setting's name. Clicking it puts the cursor in the control, where that makes sense. */
  function labelFor(setting, control) {
    const isSingleField = control.tagName === "INPUT" || control.tagName === "SELECT";
    if (!isSingleField) return el("span", "field__label", setting.label);
    control.id = `setting-${setting.key}`;
    const label = el("label", "field__label", setting.label);
    label.htmlFor = control.id;
    return label;
  }

  function changeSetting(key, value) {
    state.changeSetting(key, value);
    showOnlyRowsThatApply();
  }

  /** A setting with "visible_when" is shown only while other settings have the named values. */
  function showOnlyRowsThatApply() {
    const widget = state.selectedWidget();
    if (!widget) return;
    for (const { setting, row } of shownRows) {
      const conditions = Object.entries(setting.visible_when ?? {});
      row.hidden = !conditions.every(([key, value]) => widget.settings[key] === value);
    }
  }

  function rebuild() {
    panelElement.replaceChildren();
    shownRows = [];
    lookingAgain = [];
    cityBeingChecked = null;
    widgetValues?.stopChecking();     // a city that waited in the form that is replaced

    const widget = state.selectedWidget();
    if (!widget) {
      panelElement.append(el("p", "panel__hint", "Click a widget on the display to change its settings."));
      return;
    }

    const catalogWidget = state.catalogWidget(widget.type);
    const title = el("div", "settings__title");
    title.append(
      el("span", "settings__name", catalogWidget.name),
      el("span", "settings__size", widget.size.replace("x", " × ")),
    );
    panelElement.append(title);

    for (const setting of catalogWidget.settings) {
      const row = el("div", `field field--${setting.kind}`);
      row.dataset.settingKey = setting.key;
      const problem = el("p", "field__problem");
      problem.hidden = true;
      const tryAgainButton = el("button", "field__try-again", "Try again");
      tryAgainButton.type = "button";
      tryAgainButton.hidden = true;
      const control = controlFor(setting, widget, problem, tryAgainButton);
      row.append(labelFor(setting, control), control);
      if (setting.kind === "text") row.append(problem, tryAgainButton);
      panelElement.append(row);
      shownRows.push({ setting, row });
    }
    if (catalogWidget.settings.length === 0) {
      panelElement.append(el("p", "panel__hint", "This widget has no settings."));
    }
    showOnlyRowsThatApply();

    const removeButton = el("button", "button button--quiet settings__remove");
    removeButton.type = "button";
    removeButton.append(icon("trash"), el("span", "", "Remove widget"));
    removeButton.addEventListener("click", () => state.removeWidget(state.selectedIndex()));
    panelElement.append(removeButton);
  }

  state.subscribe((kindOfChange) => {
    // Not on "settings": rebuilding the form while the user types in it would take the
    // cursor out of the box.
    if (kindOfChange !== "settings" && kindOfChange !== "background") rebuild();
  });
  rebuild();

  return {
    /** A promise of whether nothing in the form is waiting to be accepted any more. */
    settled: () => (cityBeingChecked ? cityBeingChecked.settled() : Promise.resolve(true)),
  };
}
