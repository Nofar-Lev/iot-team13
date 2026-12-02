// Saying when a reminder comes up, in one short sentence:
//
//   "Every day at 08:00"
//   "Every Monday and Thursday at 19:00"
//   "Every Sun, Wed, Thu and Sat at 17:00"
//   "On 9 December at 14:30"
//
// The list of the other days shows it on every line, and the questions before removing a
// reminder repeat it, so it has a file of its own.

const MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];

// One or two days are written in full. From this many days up their names are shortened, so
// that the sentence still fits a line.
const DAYS_FROM_WHICH_NAMES_ARE_SHORT = 3;

/** "A", "A and B", "A, B and C". */
function listInWords(words) {
  if (words.length <= 1) return words.join("");
  return `${words.slice(0, -1).join(", ")} and ${words.at(-1)}`;
}

function daysInWords(dayIds, catalog) {
  // In the order of the week, whatever order they were chosen in.
  const days = catalog.days.filter((day) => dayIds.includes(day.id));
  const short = days.length >= DAYS_FROM_WHICH_NAMES_ARE_SHORT;
  return listInWords(days.map((day) => (short ? day.short_name : day.name)));
}

function dateInWords(date, today) {
  const [year, month, day] = date.split("-").map(Number);
  const sameYear = today.startsWith(`${year}-`);
  // The year is said only when it is not this year.
  return `${day} ${MONTHS[month - 1]}${sameYear ? "" : ` ${year}`}`;
}

/**
 * A date with its day of the week, in words nobody can misread: "Wednesday, 9 December 2026".
 * The form shows it under its date box, because the box itself is written the way the
 * browser's language writes dates, and "12/09/2026" is September to some and December to others.
 *
 * date: "2026-12-09". Returns "" for anything that is not a real date.
 */
export function dateInFullWords(date, catalog) {
  const [year, month, day] = String(date).split("-").map(Number);
  const moment = new Date(Date.UTC(year, month - 1, day));
  const isARealDate = moment.getUTCFullYear() === year && moment.getUTCMonth() === month - 1 && moment.getUTCDate() === day;
  if (!isARealDate) return "";
  // The catalog lists the days Sunday first, which is also how JavaScript counts them.
  return `${catalog.days[moment.getUTCDay()].name}, ${day} ${MONTHS[month - 1]} ${year}`;
}

/**
 * reminder: as the server keeps it: { text, time, repeat, icon }.
 * catalog:  the reminder catalog (api/reminder-catalog), for the names of the days.
 * today:    today's date on the display's clock, as the server gives it: "2026-12-02".
 */
export function whenSentence(reminder, catalog, today) {
  const { repeat, time } = reminder;
  if (repeat.kind === "once") return `On ${dateInWords(repeat.date, today)} at ${time}`;
  if (repeat.kind === "weekly" && repeat.days.length < catalog.days.length) {
    return `Every ${daysInWords(repeat.days, catalog)} at ${time}`;
  }
  // Every day, or all seven days of the week chosen one by one.
  return `Every day at ${time}`;
}
