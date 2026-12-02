// Asking the server to add, change, hide or remove a reminder.
//
// The server checks every reminder. One that breaks a rule is refused with the problems by
// field, { time: "This time has already passed." }, which the form shows next to its fields.
//
// Each request answers one of:
//   { ok: true, reminder }          it was kept, and this is how
//   { ok: false, problems }         it was refused; the problems by field
//   { ok: false, gone: true }       the reminder to change is no longer there
// Anything else (the server cannot be reached, or fails) is thrown as an error.
//
// Hiding and removing answer { ok: true }, or { ok: false, gone: true } when the reminder was
// already removed.
//
// The addresses are relative, like every address in the app (see common/server_api.js).

async function send(method, address, reminder) {
  const answer = await fetch(address, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(reminder),
  });
  if (answer.ok) return { ok: true, reminder: (await answer.json()).reminder };
  if (answer.status === 400) return { ok: false, problems: (await answer.json()).problems ?? {} };
  if (answer.status === 404) return { ok: false, gone: true };
  throw new Error(`The server answered ${answer.status} for ${address}`);
}

export const addReminder = (reminder) => send("POST", "api/reminders", reminder);

export const changeReminder = (reminderId, reminder) =>
  send("PUT", `api/reminders/${encodeURIComponent(reminderId)}`, reminder);

async function sendWithNothingInIt(method, address) {
  const answer = await fetch(address, { method });
  if (answer.ok) return { ok: true };
  if (answer.status === 404) return { ok: false, gone: true };
  throw new Error(`The server answered ${answer.status} for ${address}`);
}

/** Remove a reminder for good. */
export const removeReminder = (reminderId) =>
  sendWithNothingInIt("DELETE", `api/reminders/${encodeURIComponent(reminderId)}`);

/** Take a reminder's item out of today's list. The reminder itself stays. */
export const hideReminderToday = (reminderId) =>
  sendWithNothingInIt("POST", `api/reminders/${encodeURIComponent(reminderId)}/hide-today`);
