// Turning a moment in time into the text the clock and the date show.
// The month and day names are written out here (not taken from the browser), so that every
// browser shows the same text, and so that the device can later use the same lists.

const WEEKDAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
const MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];

const twoDigits = (number) => String(number).padStart(2, "0");

/** The pieces of a clock face: { time: "9:05", seconds: "07" or null, period: "AM" or null }. */
export function clockFace(moment, clockSettings) {
  const hours = moment.getHours();
  const minutes = twoDigits(moment.getMinutes());
  const seconds = clockSettings.show_seconds ? twoDigits(moment.getSeconds()) : null;

  if (clockSettings.format === "12h") {
    const hoursOnDial = hours % 12 === 0 ? 12 : hours % 12;
    return { time: `${hoursOnDial}:${minutes}`, seconds, period: hours < 12 ? "AM" : "PM" };
  }
  return { time: `${twoDigits(hours)}:${minutes}`, seconds, period: null };
}

/** The date in its two forms: "Sun 15 Nov", or "Sunday" above "15 November". */
export function dateText(moment, style) {
  const weekday = WEEKDAYS[moment.getDay()];
  const month = MONTHS[moment.getMonth()];
  const day = moment.getDate();
  if (style === "long") return { weekday, dayAndMonth: `${day} ${month}` };
  return { line: `${weekday.slice(0, 3)} ${day} ${month.slice(0, 3)}` };
}
