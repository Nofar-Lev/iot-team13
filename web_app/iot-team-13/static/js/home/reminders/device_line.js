// The line on the reminders card that says what the device does not have yet.
//
// The device keeps its own copy of the reminders, to ring with no internet, and says up to
// when it has them. The server works out how many reminders differ from what the device has
// (added, changed or removed since), and whether the device is connected right now. This
// file turns that into words. It has no page elements in it.

export const WAITING = "waiting";   // the device is away: the changes wait for it to come back
export const SENDING = "sending";   // the device is here and has not taken the changes yet

const changes = (howMany) => (howMany === 1 ? "1 change" : `${howMany} changes`);

/**
 * device: what the server says about the device with the reminders:
 *         { connected, changes_waiting, ... }.
 * Returns null when the device has everything: then there is nothing to say, and the card
 * shows no line. Otherwise { kind, words }.
 */
export function deviceLine(device) {
  if (device.changes_waiting === 0) return null;
  if (!device.connected) {
    return { kind: WAITING, words: `${changes(device.changes_waiting)} waiting for the device to reconnect` };
  }
  return { kind: SENDING, words: `Sending ${changes(device.changes_waiting)} to the device` };
}
