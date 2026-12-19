# Design decisions: the voice assistant

**Status: decided, not built yet.**

## What it is

A voice assistant on the home page of the web app. The user speaks (or types) a sentence in
the browser. A card on the device's screen shows what is happening: listening, what was heard,
and the result. If the sentence asks for something the app can do, such as adding a reminder,
the app does it after the user confirms. Otherwise it is treated as a question, and a short
answer from an AI model is shown on the screen.

## What the user sees

1. **Nothing happening:** no card; the screen shows its normal layout.
2. **Listening:** the user presses the microphone button in the browser, and a card pops up on
   the screen: "Listening…"
3. **Received:** the card shows what was heard ("You said: remind me to take my pills at
   nine") and "Thinking…"
4. **A detail is missing:** the card asks for it ("At what time?"), and the user answers by
   voice or by typing.
5. **Confirm:** for a command that changes something, the card says what will be done ("Add
   reminder: Take my pills, once, today at 21:00?") with Yes and No. The same question appears in
   the browser; whichever is answered first counts.
6. **Result:** "Added ✓", or the short answer to a question. After a command, the screen then
   switches to the screen that holds the widget it changed (the reminders widget after a
   reminder command) and lights up what changed. The card closes by itself after 15 seconds,
   or with a tap.
7. **No answer:** if the confirmation is not answered within 30 seconds, the card says
   "Cancelled" and nothing is saved.

Typing in the box works the same way as speaking.

## The rules, and why

- **One conversation at a time.** A new sentence while one is waiting replaces it, and the old
  one counts as cancelled. Two questions on one small card would confuse.
- **A ringing reminder always wins.** Its screen covers the voice card: a missed pill matters
  more than a question.
- **The device is offline:** the browser says "The screen is offline", and the confirmation
  happens in the browser only. The admin can still add reminders by voice.
- **Only commands that change data are confirmed.** The AI can misunderstand, and a wrong
  reminder is worse than a second's delay. A question changes nothing, so it is not confirmed.
- **The same rules as the reminders form.** A reminder made by voice is checked by the same
  rules on the server (text up to 25 characters, no time that has passed, and so on). If one is
  broken, the card says why and asks again. The server is the judge, whatever the reminder
  came from.
- **Once, unless the user says it repeats.** "Every day" or "every Sunday" must be in the
  sentence. A reminder that rings once too few is noticed at once; one that repeats by mistake
  keeps ringing.
- **"At nine" is the next nine o'clock,** morning or evening, whichever comes first. The
  confirmation shows the day and the time, so a wrong guess is seen before it is saved.
- **Which reminder?** To change or remove a reminder, the assistant finds it by its text. If
  two match, or none, it asks or says so instead of guessing.
- **Removing a repeating reminder** offers the same choice as the X button: only today, or
  completely.
- **Answers are short**, two or three sentences, because the screen is small.
- **When something fails** (no internet, the AI service does not answer, the speech was not
  understood), the card says so and nothing is saved.

## Commands for now

- Add a reminder
- Change a reminder
- Remove a reminder
- Anything else: a question, answered by the AI

Each command is one entry in a list on the server: its name, the details it needs, and the
small piece of code that carries it out. Adding a command later means adding one entry.

## How it is built

- **One address on the server** receives the sentence as text: `POST api/assistant`.
  The browser turns speech into text before sending it.
- **The server keeps the current conversation**: its stage (listening, thinking, asking,
  waiting for Yes or No, done, cancelled), its texts, and a revision number that grows with
  every change.
- **The AI model is given the sentence and the list of commands.** It answers either "run
  this command with these details" or a short answer to a question. A command is carried out
  by the same code as the reminders form.
- **The device hears of it through the heartbeat.** The heartbeat's answer carries the
  conversation's revision. When it changes, the device fetches the conversation and draws the
  card. So the card can appear up to 2 seconds late.
- **Yes and No on the screen** are sent to the server with a request of their own. In the
  browser, the live channel shows the same stages at once.
- **Show what changed.** Each command names the widget it changes. After the command, the
  device switches to the screen that holds that widget. If no screen holds it, the device stays
  on the result card. Seeing the new reminder in its list is the best proof that it was added.

## Privacy

The browser's speech recognition sends the audio to Google to turn it into text. The text is
then sent to the AI service. Nothing else about the user is sent.

## Later

- A microphone on the device: the microphone button moves onto the card, and the audio goes
  to the server instead of the browser.
- Spoken answers through the device's speaker.
- More commands: a timer and pomodoro, calendar events.