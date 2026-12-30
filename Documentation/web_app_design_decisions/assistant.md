# Design decisions: the voice assistant

**Status: on the web app, adding, changing and removing reminders by typing or saying a sentence works,
understood by Gemini, which also answers questions. The Voice page works on the web page that
plays the device, and on the real device in a copy of its program (`ESP32/ESP32_development_steps/voice`).
Being tried there: the device's own microphone. Not done yet: putting it into the device's real program.**

## What it is

A voice assistant on the home page of the web app. The user speaks (or types) a sentence in
the browser. A page of its own on the device, the **Voice page**, shows what is happening:
listening, what was heard, and the result. If the sentence asks for something the app can do,
such as adding a reminder, the app does it after the user confirms. Otherwise it is treated as
a question, and a short answer from an AI model is shown on the screen.

## What the user sees

1. **Nothing happening:** the device shows its normal screens. The Voice page is the last one, and
   can be reached with a swipe like any other.
2. **Listening:** the user presses the microphone button in the browser, and the device opens the
   Voice page by itself: "Listening…"
3. **Received:** the page shows what was heard ("You said: remind me to take my pills at
   nine") and "Thinking…"
4. **A detail is missing:** the page asks for it ("At what time?"), and the user answers by
   voice or by typing.
5. **Confirm:** for a command that changes something, the page says what will be done ("Add
   reminder: Take my pills, once, today at 21:00?") with Yes and No. The same question appears in
   the browser; whichever is answered first counts.
6. **Result:** "Added ✓", or the short answer to a question. About 2 seconds after a command, the
   device goes to the screen that holds the widget it changed (the reminders widget after a
   reminder command) and lights up what changed. On the web app the result goes away after 15
   seconds.
7. **No answer:** if the confirmation is not answered within 30 seconds, the page says
   "Cancelled" and nothing is saved.

Typing in the box works the same way as speaking.

## The rules, and why

- **One conversation at a time.** A new sentence while one is waiting replaces it, and the old
  one counts as cancelled. Two questions on one small screen would confuse.
- **The Voice page is built in, and always last.** It is not part of the saved layout, so nobody
  can delete it in the display editor. It is a page and not a pop-up, because the microphone
  button needs a place that is always there. The button appears on it only once the device's
  own microphone works.
- **A clarifying question waits 60 seconds.** After that, "at nine" is a sentence of its own.
- **Yes and No are pressed, not spoken.** The question has to be read anyway, so whoever reads it
  is near enough to press. Pressing the microphone while a Yes is awaited drops that command and
  starts a new one, to say it again differently. "Yes", "no" and "cancel" may be typed, alone.
- **A clarifying question can be answered by voice,** and stays in sight meanwhile. If nothing is
  heard, it waits again.
- **The page follows the conversation, for whoever is taking part in it.** The conversation
  opens under the box and grows with every step, and on a phone that is below the edge of the
  screen: the question and its buttons would be hidden until the person scrolled, again after
  every step. So the page scrolls by itself, by the least that shows all of it, and stays with
  it when something above changes size, as the list does after a Yes. Only on the page where
  the person typed, spoke or pressed a button: a page that is only looking on is never moved.
- **Two seconds with no new words mean that the person has finished.** The browser would decide
  so at the first short pause, and cut off "do sport every day... at 5 am" before the time.
  Pressing the microphone again finishes sooner. What was heard is then sent without pressing
  Send, which is safe, because nothing is saved without a Yes.
- **The microphone gives up after 20 seconds.**
- **The device's microphone ends with a second tap, or after 15 seconds.** It does not notice by
  itself that the person has finished.
- **Leaving the page while speaking throws the recording away,** and so does a ringing reminder.
  Nothing was asked yet, so there is nothing to keep. A question that was being answered waits again.
- **A recording that is on its way cannot be taken back.** The second tap said that it was
  finished, and nothing is saved without a Yes.
- **A recording without words is not a sentence.** The page says that nothing was heard, or asks
  its question again.
- **The microphone works on a phone only at an https address.** That is the browsers' rule (the
  one exception is `localhost`). The online server has one.
- **No screen has the reminders widget:** a temporary page shows it for 10 seconds, and says how
  to keep it. The saved layout is not touched: it may be full, someone may be editing it, and
  asking for a reminder should not change a screen that someone designed.
- **The change cannot be seen in the widget** (it is not for today, or there is no row for it):
  the device stays on the Voice page for 15 seconds, and the words say when the reminder comes.
- **An answer, or a problem, stays until the user leaves.** Nobody knows how fast someone reads.
  A long text is scrolled up and down; Done goes back to the page that was on before, and a
  swipe sideways works as everywhere.
- **Leaving the page during a question is not a No.** A swipe can be a slip. The question goes on
  waiting, and is cancelled when its time is over. Nothing is ever saved without a Yes.
- **A ringing reminder freezes the question** (on the real device). When the ringing is over, the
  question is back with its full time.
- **A ringing reminder always wins.** Its screen covers the Voice page: a missed pill matters
  more than a question.
- **The device is offline:** the browser says "The screen is offline", and the confirmation
  happens in the browser only. The admin can still add reminders by voice.
- **Only commands that change data are confirmed.** The AI can misunderstand, and a wrong
  reminder is worse than a second's delay. A question changes nothing, so it is not confirmed.
- **English only.** The device's font has English letters, digits and signs, and the device
  shows the conversation: what was said, and the answer. So the box erases any other character
  as it is typed, with "English letters, numbers and signs only." under it, like the
  reminders form. A sentence that was spoken cannot be erased that way. If it asks for a
  reminder, the time is kept, the text is refused by the reminders' own rule, and the
  assistant asks for it again. If it is a question, the answer is "English only." and not
  the AI's. In both cases "You said: ..." is left out: a sentence that was refused, and that
  the device would show as squares, is not worth showing.
- **The AI's own answer is in English letters too.** Its instructions say so. A question in
  English can still talk it into another letter ("show me the first letter of the Hebrew
  alphabet"), and it likes curly apostrophes, which the device cannot draw either. So before
  an answer is shown, what the device cannot show is taken out of it, and the curly signs
  are made plain. A sentence with a gap in it is good enough for a case that should not
  happen. Our code judges this, not the AI: one rule in one place, the same every time.
- **The same rules as the reminders form.** A reminder made by voice is checked by the same
  rules on the server (text up to 25 characters, no time that has passed, and so on). If one is
  broken, the page says why and asks again. The server is the judge, whatever the reminder
  came from.
- **Once, unless the user says it repeats.** "Every day" or "every Sunday" must be in the
  sentence. A reminder that rings once too few is noticed at once; one that repeats by mistake
  keeps ringing.
- **The AI chooses the reminder's picture.** A reminder has one of eight icons, and the AI is
  offered exactly those, taken from the reminders' catalog: "take my pills" gets the pill,
  "drink water" the water. It is a choice from a closed list by meaning, which is what such a
  model is good at, and it shows that the sentence was understood and not only written down.
- **The picture is not asked about.** The Yes is there because a misunderstanding can cost
  something: a wrong time, or a reminder removed. A picture is only graphics, and the pencil
  in the list changes it in two taps. So the question stays words only, and the picture
  comes with the reminder.
- **A picture that is not one of ours becomes the bell,** the usual one. Models now and then
  name a thing that is not on the list.
- **New words get a new picture, and a new time does not.** Renaming "pills" to "call mom"
  changes the picture with the words. Moving a reminder by an hour leaves the picture alone:
  the user may have chosen it by hand.
- **"At nine" is the next nine o'clock,** morning or evening, whichever comes first. The
  confirmation shows the day and the time, so a wrong guess is seen before it is saved.
- **The AI only says whether the user was explicit about morning or evening.** Its
  instructions say that a time up to twelve with nothing to show which is meant, such as "at
  eight" or "at 8:30", does not say it, and that a time such as 17:00 can only be the
  afternoon. That is all it has to judge; which eight o'clock it is then is decided by our
  rule above.
- **What makes the half of the day clear is "a time after twelve", not "a 24-hour time".** The
  first wording of the instructions listed "a 24-hour time" among the things that make it
  clear. A spoken "at eight" is written down as "at 8:00", which looks like one. That is the
  likeliest reason for what was seen: the AI answered that the half was clear, 8:00 was taken
  as the morning, and at half past five in the afternoon the user was told that the time had
  passed.
- **The server double-checks what the AI reports about morning and evening.** This is one
  place where a wrong reading puts a reminder on the wrong half of the day, so it is read
  twice, by two readers that fail in different ways. The AI reads the sentence and reports
  whether the user said which half of the day is meant. The server then looks at the user's
  own sentence for a sign of it, from a list. The AI's "it was said" counts only when the
  server finds such a sign. When the two do not agree, the time is taken as the next one
  ("eight" is the next eight o'clock), and the server's log notes that they disagreed.
  It is about reliability: an AI model answers the same question differently now and then,
  and a list of words answers it the same way every time.

  The signs the server looks for, anywhere in the sentence:

  | In words | |
  |---|---|
  | The morning | morning, mornings, dawn, sunrise, daybreak, breakfast, wake, wakes, waking, wake-up, get up, first thing |
  | The middle of the day | noon, noontime, midday, mid-day, lunch, lunchtime |
  | The afternoon and the evening | afternoon, afternoons, evening, evenings, dusk, sunset, dinner, dinnertime, supper |
  | The night | night, nights, tonight, tonite, nighttime, midnight, bedtime, after dark |
  | A time that is counted from now | minute, minutes, min, mins, hour, hours, hr, hrs, second, seconds, now |

  | In the way the time is written | For example |
  |---|---|
  | Am or pm right after a number | 8am, 8:30 pm, 8 p.m., 8 a m |
  | A.m. or p.m. with its dots | eight a.m., eight p. m. |
  | A m or p m as two letters | eight a m, eight p m |
  | Pm as a word | eight pm |
  | Am as a word, but not after I | eight am |
  | An hour from 13 to 23 on the clock | 20:00, 17.30 |
  | An hour written with a zero in front | 08:00, 07.45 |
  | Four digits with no sign between them | 0800, 1430 |

  The server does not read the time itself, which the AI does. It only looks for a sign, so it
  does not matter how the hour and the minutes were said: "eight forty am" and "twenty to
  nine in the morning" are both seen.
- **The list is generous on purpose.** A sentence that has a sign from the list is handled as
  it would be with no second check: the AI is believed. So a word too many costs nothing but
  a little of the protection ("remind me to buy breakfast at eight" trusts the AI). A sign
  that is missing is the costly side: the AI rightly reports "the morning", the server does
  not see why, and takes the next eight o'clock. Adding to the list is therefore always safe.
- **There is a third reading: the user's.** The question before a reminder is saved says the
  day and the time ("Add reminder: Stretch, once, today at 20:00?"). Whatever the two
  readers made of the sentence, nothing is saved until the user has seen it and said Yes.
- **Which reminder?** To change or remove a reminder, the assistant finds it by its text. If
  two match, or none, it asks or says so instead of guessing.
- **A reminder can also be named by its place:** "the second reminder", "the last one". It counts
  today's list on the website, from the top. The other days need a name, because their list is
  folded. The device's widget has only 5 rows, so on a full day its second row can be another
  one: the question names the reminder before anything is saved. "Which one?" numbers its
  choices, and then the place counts those.
- **Changing keeps what was not mentioned.** The question shows how it was and how it will be.
- **"Move it to ten" stays in the same half of the day:** from 21:00 to 22:00, and from 08:00 to
  10:00. People say which half only when it changes.
- **Changing a repeating reminder changes all its days.** For one day only, the assistant says
  that it cannot: changing every day would be more than was asked for.
- **A change is checked again after the Yes.** If someone changed the reminder in the meantime,
  nothing is saved, because the Yes was about what was shown.
- **Removing a repeating reminder** offers the same choice as the X button: only today, or
  completely.
- **Answers are short**, two or three sentences, because the screen is small.
- **When something fails** (no internet, the AI service does not answer, the speech was not
  understood), the page says so and nothing is saved.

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
- **The device cannot do that, so it sends the sound:** `POST api/assistant/sound`, a WAV file.
  Gemini writes down the words, and they are then understood by a second request, exactly like a
  typed sentence. One request could do both, but then the same words could be understood in two
  ways, and the page could not show what was heard.
- **The server makes an MP3 of it before it goes to Gemini,** a tenth of the size. Measured on a phone's
  hotspot with a weak signal: sending 5 seconds of plain sound took 11 to 38 seconds, with no AI at all.
- **Only that address takes more than 64 KB:** 15 seconds of sound are 480 KB.
- **The server keeps the current conversation**: its stage (listening, thinking, asking,
  waiting for Yes or No, done, cancelled), its texts, and a revision number that grows with
  every change.
- **The AI model is given the sentence and the list of commands.** It answers either "run
  this command with these details" or a short answer to a question. A command is carried out
  by the same code as the reminders form.
- **The AI only reads, and our code decides.** Gemini says which command was meant and with which
  details. Our code says which detail is missing, which nine o'clock "nine" is, whether the
  reminder follows the rules, and which reminder "pills" is. What a plain rule can decide is not
  left to the AI, so it always comes out the same, and a mistake of the AI is seen in the
  question before anything is saved.
- **A long text is shortened by the AI** to what a reminder may hold. The question shows it.
- **When the AI does not answer** in about 10 seconds, or its free limit is used up, the page says
  so and nothing is saved. There is no simpler stand-in for that moment: it would understand
  less, and guess wrong just when nobody expects it.
- **The key is in the environment of the server** (`GEMINI_API_KEY`), never in the project.
- **The tests never ask Gemini.** They use a stand-in with a few sentence patterns
  (`tests/fake_brain.py`). `tools/try_the_assistant.py` asks the real one, by hand.
- **The device hears of it through the heartbeat.** The heartbeat's answer carries the
  conversation's revision. When it changes, the device fetches the conversation and opens the
  Voice page. So it can appear up to 2 seconds late.
- **Yes and No on the screen** are sent to the server with a request of their own. In the
  browser, the live channel shows the same stages at once.
- **Show what changed.** Each command names the widget it changes. After the command, the
  device switches to the first screen that holds that widget. Seeing the new reminder in its list is the best proof that it was added.

## Privacy

The browser's speech recognition sends the audio to Google to turn it into text. The device's
microphone records only between the two taps; the server sends that recording to Gemini, and keeps
no copy. The text is
then sent to the AI service, Gemini, with the date and the time, and with what was understood
before a clarifying question. The list of reminders is not sent: so "my medicine" does not find
"Take my pills", and the user has to use a word of the reminder, or its place in the list. "Which
one?" does send the names that are in that question. Google is asked not to keep the
request for later retrieval. On the free tier, Google may use what is sent to improve its
products.

## Later

- Spoken answers through the device's speaker.
- More commands: a timer and pomodoro, calendar events.