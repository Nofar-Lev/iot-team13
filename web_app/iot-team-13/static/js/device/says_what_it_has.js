// The device says what it has.
//
// The device keeps its own copy of the reminders, and the server cannot see inside it. So
// when the device has taken a list of reminders in, it says so: with every list the server
// says up to when the list is complete, and the device says that time back. From it the
// server works out which reminders the device does not have yet, and the web app can say so
// ("2 changes waiting for the device to reconnect").
//
// This page stands in for the real device, and "has taken the list in" means here that the
// page has the list. The real device will first store it in its own memory, so that it can
// ring with no internet, and then say the same thing at the same address.
//
// The time is the server's, and is repeated as it came. The device's own clock is not used.

import { oneAtATime } from "../common/one_at_a_time.js";

/**
 * Returns sayWhatItHas(answer): call it with every answer about the reminders that the page
 * takes in (see common/reminders_feed.js). It tells the server, unless the server already
 * knows. If telling fails, nothing is lost: the next answer brings it here again, and the
 * page asks for one whenever its connection comes back.
 */
export function createSayingWhatItHas() {
  let newestListTakenIn = null;     // the "complete_up_to" of the newest answer
  let whatTheServerKnows = null;    // up to when the server believes the device has them

  const tellTheServer = oneAtATime(async () => {
    if (newestListTakenIn === whatTheServerKnows) return;
    const upTo = newestListTakenIn;
    try {
      const answer = await fetch("api/device/reminders-received", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ up_to: upTo }),
      });
      if (answer.ok) whatTheServerKnows = (await answer.json()).has_up_to;
    } catch (problem) {
      console.error(problem);
    }
  });

  return function sayWhatItHas(answer) {
    newestListTakenIn = answer.complete_up_to;
    whatTheServerKnows = answer.device.has_up_to;
    return tellTheServer();
  };
}
