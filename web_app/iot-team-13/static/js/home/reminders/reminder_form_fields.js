// The fields of the reminder form: what to remember, the time, when it repeats, and the icon.
//
// This file builds the fields, fills them in, reads them back as a reminder, and shows a
// problem next to the field it belongs to. Opening the form and saving are reminder_form.js.
//
// The time is two short lists, hours and minutes, so that it is always written the way the
// rest of the app writes it: 24 hours, "17:00". (The browser's own time box follows the
// browser's language, and in American English it would say "05:00 PM".) The date is the
// browser's own box, for its calendar, with the date in words under it.

import { el } from "../../common/dom.js";
import { keepToEnglish } from "../../common/english_only.js";
import { icon } from "../../common/icons.js";
import { pictureOfReminder } from "./reminder_rows.js";
import { dateInFullWords } from "./when_sentence.js";

const REPEAT_CHOICES = [
  { kind: "once", label: "Once" },
  { kind: "daily", label: "Every day" },
  { kind: "weekly", label: "Some days" },
];

/** One of a row of choices: a hidden radio button or tick box, and what is shown for it. */
function choice({ type, groupName, value, className, shown, spokenName }) {
  const input = el("input", "reminder-form__choice-input");
  input.type = type;
  input.name = groupName;
  input.value = value;
  if (spokenName) input.setAttribute("aria-label", spokenName);

  const label = el("label", className);
  label.append(input, shown);
  return { input, label };
}

const twoDigits = (number) => String(number).padStart(2, "0");

/** A list to choose a number from, "00" to howMany - 1, that starts with nothing chosen. */
function numberList(id, spokenName, howMany) {
  const list = el("select", "reminder-form__input reminder-form__input--number");
  list.id = id;
  list.setAttribute("aria-label", spokenName);
  const nothingYet = el("option", "", "--");
  nothingYet.value = "";
  list.append(nothingYet);
  for (let number = 0; number < howMany; number += 1) {
    const option = el("option", "", twoDigits(number));
    option.value = twoDigits(number);
    list.append(option);
  }
  return list;
}

/**
 * catalog: the reminder catalog (api/reminder-catalog): the icons, the days, the longest text.
 * Returns { element, firstField, fill(reminder, today), read(), showProblems(problems),
 *           clearProblems() }.
 */
export function buildFormFields(catalog) {
  const element = el("div", "reminder-form");
  const fields = {};   // by the name the server uses for the field: text, time, repeat, icon

  /** A field: its name over it, its controls, and a place under them for a problem. */
  function addField(name, title, controls, { isGroup = false } = {}) {
    const holder = el(isGroup ? "fieldset" : "div", "reminder-form__field");
    holder.dataset.field = name;

    const heading = el(isGroup ? "legend" : "label", "reminder-form__label", title);
    if (!isGroup) heading.htmlFor = controls[0].id;

    const problem = el("p", "reminder-form__problem");
    problem.id = `reminder-problem-${name}`;
    problem.hidden = true;

    holder.append(heading, ...controls, problem);
    // Whatever was wrong with a field, changing the field takes the message away. This runs
    // before the field's own listeners ("true"), so that one of them can say something new.
    holder.addEventListener("input", () => showProblem(name, null), true);
    element.append(holder);
    fields[name] = { holder, problem, firstControl: holder.querySelector("input, select") };
  }

  function showProblem(name, sentence) {
    const { holder, problem } = fields[name];
    problem.textContent = sentence ?? "";
    problem.hidden = !sentence;
    holder.classList.toggle("reminder-form__field--problem", Boolean(sentence));
    for (const input of holder.querySelectorAll("input, select")) {
      if (sentence) input.setAttribute("aria-describedby", problem.id);
      else input.removeAttribute("aria-describedby");
    }
  }

  // --- What to remember -----------------------------------------------------------------------

  const text = el("input", "reminder-form__input");
  text.type = "text";
  text.id = "reminder-text";
  text.maxLength = catalog.longest_text;
  text.autocomplete = "off";
  addField("text", "What to remember", [text]);
  // What the device cannot show is erased as it is typed, and the field says why.
  keepToEnglish(text, (sentence) => showProblem("text", sentence));

  // --- The time -------------------------------------------------------------------------------

  const hour = numberList("reminder-hour", "Hour", 24);
  const minute = numberList("reminder-minute", "Minutes", 60);
  const time = el("div", "reminder-form__time");
  time.append(hour, el("span", "reminder-form__time-colon", ":"), minute);
  addField("time", "Time", [time], { isGroup: true });

  // Most reminders are on the hour: choosing an hour fills in "00", which can then be changed.
  hour.addEventListener("change", () => {
    if (hour.value !== "" && minute.value === "") minute.value = "00";
  });

  // --- When it repeats: three choices, and under them a date or the days of the week -----------

  const repeatChoices = el("div", "reminder-form__choices");
  const repeatInputs = REPEAT_CHOICES.map(({ kind, label }) => {
    const { input, label: holder } = choice({
      type: "radio", groupName: "reminder-repeat", value: kind,
      className: "reminder-form__choice", shown: el("span", "", label),
    });
    repeatChoices.append(holder);
    return input;
  });

  const date = el("input", "reminder-form__input reminder-form__input--date");
  date.type = "date";
  date.id = "reminder-date";
  date.setAttribute("aria-label", "Date");
  // The same date in words, so that it cannot be misread.
  const dateWords = el("p", "reminder-form__date-words");
  const showDateWords = () => {
    dateWords.textContent = dateInFullWords(date.value, catalog);
  };
  date.addEventListener("input", showDateWords);

  const days = el("div", "reminder-form__days");
  const dayInputs = catalog.days.map((day) => {
    const { input, label: holder } = choice({
      type: "checkbox", groupName: "reminder-day", value: day.id,
      className: "reminder-form__day", shown: el("span", "", day.short_name), spokenName: day.name,
    });
    days.append(holder);
    return input;
  });

  addField("repeat", "Repeat", [repeatChoices, date, dateWords, days], { isGroup: true });

  const chosenRepeat = () => repeatInputs.find((input) => input.checked)?.value ?? "once";

  /** Show the date under "Once", the days under "Some days", and nothing under "Every day". */
  function showWhatGoesWithTheRepeat() {
    date.hidden = chosenRepeat() !== "once";
    dateWords.hidden = date.hidden;
    days.hidden = chosenRepeat() !== "weekly";
  }
  repeatChoices.addEventListener("change", showWhatGoesWithTheRepeat);

  // --- The icon -------------------------------------------------------------------------------

  const icons = el("div", "reminder-form__icons");
  const iconInputs = catalog.icons.map(({ id, name }) => {
    const { input, label: holder } = choice({
      type: "radio", groupName: "reminder-icon", value: id,
      className: "reminder-form__icon", shown: icon(pictureOfReminder(id)), spokenName: name,
    });
    icons.append(holder);
    return input;
  });
  addField("icon", "Icon", [icons], { isGroup: true });

  // --- Filling in, and reading back --------------------------------------------------------------

  /**
   * reminder: the reminder to change, or null for a new one. A new one starts with the usual
   *           icon, "Once" with today's date, and no time yet.
   * today:    today's date on the device's clock, "2026-12-02".
   */
  function fill(reminder, today) {
    const repeat = reminder?.repeat ?? { kind: "once", date: today };

    text.value = reminder?.text ?? "";
    [hour.value, minute.value] = reminder ? reminder.time.split(":") : ["", ""];
    for (const input of repeatInputs) input.checked = input.value === repeat.kind;
    // The parts that do not go with the chosen repeat are filled in too, so that trying
    // another repeat starts from something sensible.
    date.value = repeat.date ?? today;
    date.min = today;
    showDateWords();
    for (const input of dayInputs) input.checked = (repeat.days ?? []).includes(input.value);
    const chosenIcon = reminder?.icon ?? catalog.usual_icon;
    for (const input of iconInputs) input.checked = input.value === chosenIcon;

    showWhatGoesWithTheRepeat();
    clearProblems();
  }

  /** The fields as a reminder, the way the server expects one. The server judges it. */
  function read() {
    const kind = chosenRepeat();
    const repeat = { kind };
    if (kind === "once") repeat.date = date.value;
    if (kind === "weekly") repeat.days = dayInputs.filter((input) => input.checked).map((input) => input.value);
    return {
      text: text.value,
      // Without both an hour and minutes there is no time, and the server says so.
      time: hour.value !== "" && minute.value !== "" ? `${hour.value}:${minute.value}` : "",
      repeat,
      icon: iconInputs.find((input) => input.checked)?.value ?? catalog.usual_icon,
    };
  }

  function clearProblems() {
    for (const name of Object.keys(fields)) showProblem(name, null);
  }

  /** problems: by field, as the server gives them. The keyboard goes to the first of them. */
  function showProblems(problems) {
    clearProblems();
    const named = Object.keys(fields).filter((name) => problems[name]);
    for (const name of named) showProblem(name, problems[name]);
    if (named.length > 0) fields[named[0]].firstControl.focus();
  }

  return { element, firstField: text, fill, read, showProblems, clearProblems };
}
