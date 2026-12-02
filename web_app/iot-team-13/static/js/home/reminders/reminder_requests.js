// Asking the server to add or change a reminder.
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
