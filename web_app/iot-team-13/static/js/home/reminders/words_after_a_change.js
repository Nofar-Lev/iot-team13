// What the card says, for a moment, after a reminder was added, changed or removed.
//
// While the device is connected it says what was done. While the device is away it says what
// that means for the device, because that is the thing to know: the device rings from its
// own copy of the reminders, and that copy is now behind. Removing is the one that matters
// most: the device still has the reminder, and would still ring it.
//
// This file has no page elements in it.

export const ADDED = "added";
export const CHANGED = "changed";
export const REMOVED = "removed";
export const ONLY_TODAY = "only_today";   // today's item of a repeating reminder was taken out
export const CLEARED = "cleared";         // a passed item was cleared from today

const WITH_THE_DEVICE_CONNECTED = {
  [ADDED]: "Reminder added.",
  [CHANGED]: "Reminder changed.",
  [REMOVED]: "Reminder removed.",
  [ONLY_TODAY]: "Removed from today. It is back tomorrow.",
  [CLEARED]: null,   // it only cleared clutter: there is nothing to say
};

const WITH_THE_DEVICE_AWAY = {
  [ADDED]: "Saved. The device will get it when it reconnects.",
  [CHANGED]: "Saved. The device will get it when it reconnects.",
  [REMOVED]: "Removed. The device still has it until it reconnects.",
  [ONLY_TODAY]: "Removed from today. The device will follow when it reconnects.",
  [CLEARED]: "Cleared from today. The device will follow when it reconnects.",
};

/**
 * what:              one of the names above.
 * deviceIsConnected: as the server said with its newest answer.
 * Returns the words, or null when there is nothing to say.
 */
export function wordsAfter(what, deviceIsConnected) {
  return (deviceIsConnected ? WITH_THE_DEVICE_CONNECTED : WITH_THE_DEVICE_AWAY)[what] ?? null;
}
