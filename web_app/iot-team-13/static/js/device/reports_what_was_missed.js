// The device reports what became of today's reminders.
//
// A reminder rings on the device, and it is there that Done is pressed, so only the device
// can say what became of it. It tells the server in reports, and the web app shows them.
// Until a report comes, the web app says "Unknown" (common/item_status.js).
//
// This page stands in for the real device, and it is a device that nobody touches: it does
// not ring, and it has no Done to press. So of a reminder whose time has passed it can say
// one true thing: nobody pressed Done. It reports that as "missed", at the same address and
// in the same form as the real device. The server does not know that this is a stand-in.
//
// A report says when the thing happened. This page says the reminder's own time, the
// earliest moment a report about it can have. Of several reports about one reminder the
// latest thing that happened counts, so anything a real device reports about the same
// reminder ("done" at 08:02) counts over this page's "missed".

import { UNKNOWN } from "../common/item_status.js";
import { oneAtATime } from "../common/one_at_a_time.js";

/**
 * The reports to send for an answer about the reminders (common/reminders_feed.js): one
 * "missed" for each of today's items whose time has passed and about which the server has
 * heard nothing. An item that already has a report is left alone, whatever it says.
 */
export function reportsOfWhatWasMissed(answer) {
  return answer.today
    .filter((item) => item.status === UNKNOWN)
    .map((item) => ({
      id: `${item.reminder_id}-${answer.date}-${item.time}-missed`,
      reminder_id: item.reminder_id,
      date: answer.date,
      what: "missed",
      at: `${answer.date}T${item.time}:00`,
    }));
}

/**
 * Returns reportWhatWasMissed(answer): call it with every answer about the reminders that
 * the page takes in. If sending fails, nothing is lost: the item stays "unknown", so the next
 * answer brings it here again, and the page asks for one whenever its connection comes back.
 * A report that goes out twice counts once.
 */
export function createReportingWhatWasMissed() {
  let newestAnswer = null;

  const tellTheServer = oneAtATime(async () => {
    const reports = reportsOfWhatWasMissed(newestAnswer);
    if (reports.length === 0) return;
    // The answer is used up, whether the sending works or not: the same reports are not sent
    // again and again while the server is slow. The next answer is looked at afresh.
    newestAnswer = { ...newestAnswer, today: [] };
    try {
      await fetch("api/device/reports", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ reports }),
      });
    } catch (problem) {
      console.error(problem);
    }
  });

  return function reportWhatWasMissed(answer) {
    newestAnswer = answer;
    return tellTheServer();
  };
}
