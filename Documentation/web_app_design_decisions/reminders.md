# Design decisions: reminders

**Status: built in the web app, on a laptop and on a phone: adding reminders, seeing them,
changing them and removing them, showing today's items, knowing whether the device has every
reminder as it is now, and showing what became of each item once the device reports it. The
ringing itself happens on the device, whose program is not written yet.**

The Smart Screen reminds people of things: the morning pills, a call to the clinic, watering
the plants. This document is about the first piece of that: how the admin manages reminders in
the web app, what the device shows, where it is all kept, and why we built it this way. The
screenshots are of the app itself.

A reminder rings on the device, and it is there that Done is pressed. The web app does not
ring. It shows what the device reports: that a reminder rang, was snoozed, was done, or was
missed.

## Two words

| Word | What it is | Example |
|---|---|---|
| **A reminder** | The rule that the admin writes | "Morning pills, every day at 08:00" |
| **Today's item** | One time that a rule comes due, with what became of it | "Today 08:00, Morning pills: done" |

They are two things because "done" and "missed" belong to a day, not to the rule. Keeping them
apart is also what makes "today at a glance" possible, and later a weekly report.

A reminder has a text (up to 25 characters), a time of day, a repeat (once on a date, every
day, or on chosen days of the week), and one of eight icons.

## What the admin sees

There is no page for reminders and no history to scroll through. One card on the home page
holds everything, in two parts:

- **Today:** today's items in order of time, each with what became of it.
- **On other days:** every reminder that repeats, and every one-time reminder for a later
  date, each with a sentence that says when it comes up. Folded shut until it is opened.

| The card | With "On other days" unfolded |
|---|---|
| <img src="screenshots/reminders/laptop_the_card.jpg" width="430" alt="The reminders card on a laptop: today's five items, two of them marked Missed"> | <img src="screenshots/reminders/laptop_other_days_unfolded.jpg" width="430" alt="The same card with the other days unfolded, and a second Add button under the lists"> |

On a phone it is the same card, full width. A line of "On other days" takes two lines there,
so that a long "when" never squeezes the text out:

| The card on a phone | Unfolded |
|---|---|
| <img src="screenshots/reminders/phone_the_card.jpg" width="250" alt="The reminders card on a phone"> | <img src="screenshots/reminders/phone_other_days_unfolded.jpg" width="250" alt="The other days unfolded on a phone: the text on one line and when it comes up under it"> |

**Why a second list at all.** A reminder for "every Friday" is in nobody's "today" on a
Tuesday. Without the list it could not be seen or corrected until Friday came.

**Why a reminder that repeats is in both parts on a day it is due.** The two lines say
different things. In "Today" it is today's item ("08:00, Morning pills, missed"); in "On other
days" it is the rule ("Every day at 08:00"), which is true on the other days too. So the list
of rules never loses a reminder on the day it is due. Only a one-time reminder for today is in
"Today" alone: it has no other day.

**Why two Add buttons.** The one in the card's header is in sight whatever the list holds.
After scrolling down a long list, nobody should have to scroll back up to add, so a second
button appears under the lists when more than five lines are showing. With a short list there
is only the one; two buttons next to each other would look like a mistake.

**The sentence that says when** stays short: one or two days are written in full ("Every
Monday and Thursday at 19:00"), from three days up their names are shortened ("Every Sun, Tue,
Thu and Sat at 17:00"), and all seven days read "Every day".

## Adding and changing

Add opens a form over the page. Pressing any line opens the same form, filled in, to change
that reminder.

| A new reminder, on a phone | Filled in, on a laptop | Changing a reminder |
|---|---|---|
| <img src="screenshots/reminders/phone_a_new_reminder.jpg" width="230" alt="The form for a new reminder on a phone: the bell, Once, today's date"> | <img src="screenshots/reminders/laptop_add_a_reminder.jpg" width="400" alt="The form filled in for some days of the week"> | <img src="screenshots/reminders/laptop_edit_a_reminder.jpg" width="400" alt="The form opened on an existing one-time reminder"> |

- **A new reminder starts as** the bell, "Once", today's date, and no time yet.
- **After saving, the reminder can be seen.** If it has no item today (it is for another day,
  or it starts tomorrow), "On other days" is unfolded for it; otherwise the card would look as
  if nothing had been saved. Its line is lit up for a moment.
- **A click beside the form does nothing.** A slip of the hand must not throw away what was
  just typed. Cancel closes the form, and so does the Escape key.
- **The time is two short lists, hours and minutes.** The browser's own time box follows the
  browser's language: in American English it shows "05:00 PM" where the rest of the app says
  "17:00". With the lists, the time is written in 24 hours for everyone. Choosing an hour
  fills in ":00", since most reminders are on the hour.
- **The date is also said in words, under its box.** The box keeps the browser's calendar,
  which is pleasant on a phone, but it writes dates the way the browser's language does, and
  "03/10/2026" is March to some people and October to others.

### What the form refuses

The form refuses what cannot work, and says why next to the field it is about. Nothing that
was typed is lost.

| An empty form | A one-time reminder for a time that has passed |
|---|---|
| <img src="screenshots/reminders/phone_what_the_form_refuses.jpg" width="250" alt="An empty form on a phone: 'Write what to remember' and 'Choose a time' under their fields"> | <img src="screenshots/reminders/laptop_a_time_that_has_passed.jpg" width="520" alt="A one-time reminder for 09:00 when it is 10:30: 'This time has already passed'"> |

**A one-time reminder whose time has already passed is refused.** It is most likely a mistake:
the person meant the next day, or every day. Accepting it would show a reminder whose time
has passed the moment it is made, which looks like a fault.

**One exception: a one-time reminder whose time has passed today can still have its text or
icon corrected.** The refusal is there to catch a slip in choosing the time, and fixing a typo is
no slip. Moving it to another time that has passed is still refused.

**A text holds English letters, digits and the signs of a keyboard, and nothing else.** The
device draws a reminder with a font that has only those: a Hebrew letter or an emoji comes out
there as an empty square. So such a text is refused when it is written, with the rule next to
the field: "English letters, numbers and signs only." A reminder that the web app shows and
the device cannot would be worse. The other ways were to translate the text, which only the
assistant could do and which shows the user words they did not write, and to give the device
a Hebrew font and right-to-left text, which is work on the device for later.

**In the form, such a character is erased as soon as it is in the box,** and the same sentence
appears under the box until the next good letter. So in the form there is nothing to refuse
afterwards. Erasing, and not blocking keys, treats typing, pasting, dictation and a
keyboard's suggestions alike. A phone's keyboard holds the word that is being typed, and
changing the box in the middle of that doubles letters, so there the word is erased when it
is done. The server's check stays: the assistant, and any program that calls the server, do
not go through the box. The same is done in every box whose text goes to the device: a
widget's text in the editor (the weather's city, the stock's symbol), and the assistant's box.

**Signs that a phone puts in by itself are not refused.** A phone turns the apostrophe of "Mom's"
into a curly one, and two dashes into a long one. Nobody means anything by them, so they are
kept as the plain signs they stand for.

**The server is the judge.** The form sends what was filled in, and shows the server's answer
next to the fields. There is one set of rules, in one place, so the form cannot drift away
from what the server accepts.

## Removing: the small X

Every line has an X. What it does depends on what would be lost:

| Where the X is | What it does |
|---|---|
| Today's item that is **over**: done, missed, or its time passed with no word from the device | Clears it from today. No question: it only removes clutter |
| A **one-time** reminder | Removes it at once. No question |
| Today's item that is **not over** (still to come, ringing, or snoozed), of a reminder that **repeats** | Asks: **Only today** / **Remove completely** / Cancel |
| A reminder that **repeats**, under "On other days" | Asks: **Delete** / Cancel |

| The X on today's item of a repeating reminder | The X on a repeating reminder of another day |
|---|---|
| <img src="screenshots/reminders/phone_x_on_a_repeating_reminder_today.jpg" width="250" alt="'Remove Evening pills?' with Only today, Remove completely and Cancel"> | <img src="screenshots/reminders/laptop_x_on_a_repeating_reminder_of_another_day.jpg" width="520" alt="'Delete Call grandma?' with Delete and Cancel"> |

**Why only a reminder that repeats is asked about.** A one-time reminder removed by a slip is
typed again in ten seconds. A repeating one is something a person relies on, and there is no
undo. Asking about everything would teach people to press "yes" without reading.

**Why "Only today".** Skipping today's pills is not the same as never wanting the reminder
again. The question says that the reminder stays under "On other days", and afterwards the
card says "Removed from today. It is back tomorrow", so nobody wonders whether they deleted it.

**A click beside one of these questions is a Cancel,** and so is the Escape key. Unlike the
form, a question holds nothing that could be lost.

## Today, and midnight

- **"Today" is about today.** During the day every item stays visible, whatever became of it.
  At midnight the list starts fresh.
- **A reminder's first item is the first one after it was set.** Set at ten in the evening
  for seven every morning, it has nothing for this morning: at seven it did not exist, so
  nothing was missed. It is listed under "On other days" at once, and starts tomorrow. The
  same holds when a reminder's time or repeat is changed.
- **What became of an item is the device's to say,** not the clock's. The next section is
  about that.
- **The day is the device's day.** "Today", midnight, and "has 08:00 passed?" need one clock
  that everyone agrees on. The machine the server runs on keeps world time, hours away from
  ours, and a browser abroad has yet another clock. So the server has one setting, the time
  zone the device is in, and every page gets its "today" from the server.
- **The page stays right by itself.** With its answer, the server says how long the answer
  stays true: until the next item's time passes, or until midnight. The page asks again then.
  An item's time passes, and the list starts fresh, with nobody touching anything. A phone
  that wakes the page up asks at once, so it never shows yesterday's list.

## What became of an item

A reminder rings on the device, and Done is pressed on the device. So only the device knows
what became of an item, and it tells the server: it **reports**. The web app shows what was
reported, and changes by itself the moment a report arrives.

| The item says | It means | Who says so |
|---|---|---|
| nothing | Its time has not come | The clock |
| **Unknown**, in grey | Its time has passed, and the device has not said what happened | The clock, and the device's silence |
| **Ringing** | It rang, and nobody has answered yet | The device |
| **Snoozed until 10:45** | Someone asked to be reminded again | The device |
| **Done** | Done was pressed | The device |
| **Missed** | It rang and nobody answered | The device |

| Every kind at once, on a laptop | On a phone |
|---|---|
| <img src="screenshots/reminders_and_the_device/laptop_the_device_reported.jpg" width="520" alt="The reminders card with the device online: Morning pills Done, Call the clinic Missed, Vitamins Missed, Stretch Snoozed until 10:45, A short walk Ringing, and three items still to come"> | <img src="screenshots/reminders_and_the_device/phone_the_device_reported.jpg" width="230" alt="The same card on a phone"> |

- **The server does not guess.** Before the device could report, the web app decided "missed"
  by the clock: an item whose time had passed was missed. That can say "Missed" about pills
  that were taken. Now "Missed" is said only when the device says that nobody answered, and
  until the device speaks the truthful word is "Unknown".
- **"Unknown" says why.** Its label carries the mark of no communication with the device, the
  same drawing as "Device offline". A device that is working reports within seconds, so
  "Unknown" is seen when the device is away or silent, which is exactly when nobody knows.
- **The last thing that happened counts.** A reminder can ring, be snoozed, ring again and be
  done. Each is a report with the time it happened, and the item shows the latest, whatever
  order the reports arrive in.
- **A report can be late.** A device with no internet keeps its reports and sends them when it
  is back. The item, or the record of a day that has ended, is corrected then.
- **An item that is ringing or snoozed is not over.** It counts with the items still to come,
  in the line under the card's title and on the display's widget.
- **A reminder that was moved starts fresh.** If it rang at 08:00, was done, and was then
  moved to 18:00, the item at 18:00 is a new one. A report counts only if it is from after
  the reminder became as it is now.
- **The page that plays the device reports too.** It plays a device that nobody touches: it
  does not ring and has no Done. So of a reminder whose time has passed it reports "missed",
  which is why the pictures of this document that were taken with that page show "Missed".

How the reports travel, and why this way, is in
[how the device talks to the server](talking_to_the_device.md).

## Past days are remembered

At midnight the items leave the home page, and the server writes the day down: every item that
was due, and what became of it. Nothing shows this record yet. A weekly report ("the pills
were taken on six days out of seven") will be built on it, and a day that was not written down
cannot be brought back later, so it is kept from the first day.

- **A line says how the item ended:** "done" or "missed", as the device reported. An item the
  device said nothing about, or that was still ringing or snoozed when the day ended, is
  written down as "unknown".
- **A report that arrives after the day was written down corrects its line.** A Done that was
  pressed on Wednesday with no internet, and reaches the server on Thursday, turns
  Wednesday's "unknown" into "done".
- **A line copies the item's text, time and icon** as they were that day. It does not point at
  the reminder, so the record stays true after the reminder is changed or removed.
- **An item that was cleared with the X is still recorded,** marked as hidden. Clearing tidies
  the page; it does not undo what happened.
- **The server has no clock that rings at midnight.** A day is closed the first time anyone
  asks about reminders after it ended, before that request is answered. So a change that is
  made to the reminders on Wednesday can never alter what is written about Tuesday. Days in which nobody
  asked, or in which the server was off, are all written down the next time it is asked.

## Everyone sees a change at once

A reminder that is added on a phone appears on a laptop's home page with nobody refreshing.
Every page keeps one connection open to the server (the same one that announces a saved
layout), and the server announces every change of the reminders on it. The device hears of it
within two seconds, at its next heartbeat (see
[how the device talks to the server](talking_to_the_device.md)).

The display editor needed stricter rules for two pages at once (see
[one editor at a time](one_editor_at_a_time.md)), because work in progress could be lost
there. Here nothing is ever in progress: each change is saved the moment it is made. So the
rule is short: **a page shows what the server has.**

- A form or a question that is open stays open while the lists behind it change, with
  everything that was typed.
- If two people change the same reminder in the same second, the later change stays, and both
  see it.
- A page that lost its connection asks for the whole list again when the connection is back.
  It cannot know what it missed, and the list is small.

## On the device

The reminders widget of the device's display shows today's items. The pictures here are of the
page that plays the device, of the home page's picture of the display, and of the editor.

| An ordinary day | An empty day | More items than rows |
|---|---|---|
| <img src="screenshots/reminders/display_today.jpg" width="330" alt="The display: Today, 3 to come, and five rows, two of them marked as missed"> | <img src="screenshots/reminders/display_nothing_for_today.jpg" width="330" alt="The display's widget saying 'Nothing for today'"> | <img src="screenshots/reminders/display_a_full_day.jpg" width="330" alt="The display on a day with eight items: the five that are still to come, the last one with a text of the full 25 characters"> |

- **A row is** a picture, the time and the text. An item still to come shows the picture of
  its reminder; any other shows the mark of what became of it (a tick for done, a question
  mark for unknown, and so on). The corner says how much of today is ahead.
- **The widget has five rows. On a day with more items, the ones still to come get the rows
  first,** and what room is left goes to the items that were over most recently. A display is
  looked at to see what is coming. The corner still counts every item to come. An item that
  is ringing or snoozed counts as still to come.
- **A text may be 25 characters, and that fits a line.** Reminders are short, and a line of
  the widget holds about 35 ordinary characters, which leaves room for larger letters on the
  small screen. Only a text of unusually wide letters is too wide for the line, and that one
  is cut with "…"; the home page always shows the whole text.
- **The device follows a change within two seconds,** and **without a connection it keeps
  what it shows** and goes on ringing.
- **The icons are a small fixed set of eight,** because the device has to draw the same
  pictures, and each one costs it memory.

The real device does not get today's items ready-made. It gets every reminder as a rule and
works out each day what is due, so that it goes on by itself with no internet, after midnight
too. What it asks the server for, field by field, is in
[the server's API for the device](../server_api_for_the_device.md), with the rule for "is this
reminder due on this day" and cases to check a program against. The rule for the five rows is
written apart from any page, so that the device can follow the same one.

## Knowing what the device has

The device has to ring on time even with no internet. So it cannot ask the server at the
moment a reminder is due: it keeps its own copy of the reminders and rings from that copy.

A copy can be out of date. If the device is not connected when a reminder is added, it does
not have it and will not ring it. Worse, if a reminder is **removed** while the device is not
connected, the device still has it and will still ring, and on the page nothing is left to
look at. The web app therefore knows, and says, what the device does not have yet.

| A reminder saved while the device is away | One removed while it is away | On a phone |
|---|---|---|
| <img src="screenshots/reminders/laptop_a_reminder_saved_while_the_device_is_away.jpg" width="400" alt="The card after a reminder was saved with the device offline: '1 change waiting for the device to reconnect', a mark on the new reminder, and 'Saved. The device will get it when it reconnects.'"> | <img src="screenshots/reminders/laptop_a_reminder_removed_while_the_device_is_away.jpg" width="400" alt="The card after a reminder was removed with the device offline: '2 changes waiting', and 'Removed. The device still has it until it reconnects.'"> | <img src="screenshots/reminders/phone_changes_waiting_for_the_device.jpg" width="210" alt="The same line and the same mark on a phone"> |

| The device is away: what is waiting, and what came too late |
|---|
| <img src="screenshots/reminders_and_the_device/laptop_the_device_is_away.jpg" width="560" alt="The card with the device offline: '2 changes waiting for the device to reconnect'; a grey mark on Afternoon tea, which is still to come; a dark red mark on Vitamins, whose time has passed; 'Unknown' on Call the clinic and on Stretch; 'Done' on Morning pills"> |

**What the admin sees.**

- **A line on the card, only when something is waiting:** "2 changes waiting for the device to
  reconnect". It counts removals too, which is the reason it exists: a removed reminder has
  no line of its own to carry a mark. When the device has everything, there is no line.
- **A small grey mark on each reminder that the device does not have as it is now.** Only on
  those; a tick on every other line would be clutter. In the picture above it is on
  "Afternoon tea", which was added while the device was away and is still to come.
- **The same mark in dark red, when it is too late.** "Vitamins" was added for 10:00 while the
  device was away, and 10:00 has passed: the device never rang it, and now cannot. Its line
  does not say "Unknown", because it is not unknown: it is known that the device did not have
  it. The two marks are grey and dark red, and not two shades of one colour, so that they are
  told apart at a glance.
- **"Unknown" on what came due while the device was away.** The device had "Call the clinic"
  and "Stretch", their time has passed, and nobody knows what happened until the device is
  back and reports.
- **A word at the moment of saving.** With the device away, "Reminder added" becomes "Saved.
  The device will get it when it reconnects", and "Reminder removed" becomes "Removed. The
  device still has it until it reconnects".
- **All of it goes away by itself** when the device comes back and takes the reminders.

**How the app knows: the device says what it has.** The server cannot see inside the device.

- Every reminder carries the time it was **last modified**.
- With the list of reminders, the server says up to when the list is complete.
- When the device has taken the list in, it says that time back, in its next heartbeat, and
  the server keeps it.
- What the device does not have yet is every reminder that was modified after that time.

**Why the device has to say it.** "The server sent the list" is not "the device has it": the
connection can drop in the middle, and the real device has to store the list before it
counts. Only the device knows that it did. Until it says so, the app says "Sending 1 change
to the device" and never claims that the change arrived.

**Why a time on every reminder, and not a counter of changes.** A counter would do for this.
A time does the same job, can be read by a person, and is what merging will need on the day a
reminder can also be added on the device itself: each side then has to tell which of them
changed a reminder last.

**Removing marks a reminder as deleted; it is not erased at once.** An erased reminder would
have nothing left to carry a "last modified", and the device could not be told that it is
gone. Marked as deleted, a removal is a change like any other and follows the same rule. No
page ever sees a deleted reminder, and it is erased for good once the device has heard of it.

**Two kinds of time, which do not mix.**

- **A reminder's time is the device's time.** "08:00" means eight o'clock where the device is.
- **Anything technical is the server's time:** "last modified", what the device has, logs. The
  device does not use its own clock for these: it repeats the time the server gave it. So no
  clock has to agree with another.

**The small things.**

- **A change is a reminder that differs.** Change one reminder three times while the device is
  away, and one change is waiting.
- **"Sending" is said only if it lasts.** It is said only if it is still true a second and a
  half after a save. With the page that plays the device a change arrives in a tenth of a
  second, and saying "Sending" would only make a line flash on the card each time. A real
  device hears of a change at its next heartbeat and says that it has it in the one after, so
  with it the line shows for a few seconds and then goes. If it stays, the device is
  connected and is not taking the changes.
- **The words are chosen at the moment of saving.** The page asks the server whether the device
  is connected right then; it does not go by what it heard earlier.
- **A device that never connected is a device that is away.** The app assumes that the device
  exists and belongs to whoever uses it.
- **The page that plays the device says what it has too,** so all of this can be shown without
  a board. In the tests the device is also played by a small program that is not a browser,
  at the real device's own addresses, the way the ESP32 will use them.

How the device and the server carry this conversation, and why not through MQTT, is in
[how the device talks to the server](talking_to_the_device.md).

## Where reminders are kept: a database

The reminders and the record of past days are kept in a database, SQLite. The layout of the
display stays in a file.

**Why a database, and not files.**

- **The record of past days is many small facts, and it only grows.** A file has to be read
  whole and written whole for every change. A database adds a row.
- **We will ask it questions.** "How often were the morning pills missed this week" is one
  question to a database. With a file, the server reads everything and counts by hand.
- **It keeps the data safe by itself.** Two changes at the same moment, or a crash in the
  middle of saving, are the database's job. With files we had to write that care ourselves,
  and it holds only while the server is a single program.
- To be fair to the files: at the size of one device they would work. The database is the
  fitting tool for this kind of data, not a rescue from something broken.

**Why SQL, and why SQLite.**

- **The data is tables.** Every reminder has the same fields; every past item has the same
  fields. That fixed shape is what SQL is made for. A document database is at its best when
  records differ from one another, which ours do not.
- **The questions are counting and grouping,** by day and by reminder: the strong side of SQL.
- **Only our server talks to the database.** The great strength of a cloud database such as
  Firebase's is that pages and devices talk to it directly. Here a server already stands in
  between: it checks every reminder, tells the time on the device's clock, and announces the
  changes. So all we need is a place to keep rows.
- **SQLite is a whole database in one file, inside our server.** It comes with Python: nothing
  to install, no second program to keep running, no account, no keys, nothing that can be
  down on its own.
- Its limit, said plainly: SQLite serves one machine. A product with thousands of devices
  would move to a larger SQL database, and the tables and the questions would stay as they
  are.

**Why the layout is not in it.** The layout is one nested document, always read whole and
saved whole: the editor saves all of it and the device reads all of it. Nobody ever asks for
"the widgets that...". Tables answer questions about parts, and there are none to ask. Each
kind of data is kept in the shape it has: a document as a file, rows in a database.

**The tables.**

| Table | One row is |
|---|---|
| `reminders` | A reminder: its text, time, icon, and when it repeats; when it was last modified; and whether it was removed and is waiting for the device to hear of it |
| `hidden_items` | A reminder whose item was taken out of one day's list with the X |
| `past_items` | One item of a day that has ended, with what became of it |
| `item_reports` | One thing the device reported about an item: it rang, it was snoozed, Done was pressed, nobody answered. Every report is kept as it came |
| `facts` | Single values: the revision number of the reminders, the last day written down, and up to when the device has the reminders |

A change is saved whole or not at all: adding a reminder and raising the revision number, or
writing all of a day's items, happen together. Nothing is held in memory between two requests,
so the file is the one truth.

## Edge cases, and what happens in each

| Case | What happens |
|---|---|
| A reminder for "every Friday", looked for on a Tuesday | It is under "On other days", with when it comes up |
| A one-time reminder is set for a time that has passed | Refused, with "This time has already passed" next to the time |
| A typo in a one-time reminder whose time has already passed today | The text and the icon can be corrected. Another passed time is refused |
| A reminder is set in the evening for an hour of the morning, every day | It is accepted and starts tomorrow. Today shows no item for this morning |
| The time of a reminder is moved, in the evening, to an hour that has passed | The same: no item today for the new time, and tomorrow it comes up as usual |
| "Some days" is chosen and no day is switched on | Refused, with "Choose at least one day" |
| The X of a reminder that repeats is pressed by mistake | It asks first, and Cancel, Escape and a click beside the question all change nothing |
| "Only today" was pressed | Today's item is gone, the reminder stays under "On other days", and tomorrow it is back |
| An item that is over is cleared with its X | It leaves the page and stays in the day's record, marked as hidden |
| Save, or an X, is pressed twice quickly | The second press does nothing while the first is on its way |
| The server cannot be reached while saving | The form says so and keeps what was typed. It can be tried again |
| A reminder is removed elsewhere while its form is open | Saving says "This reminder was removed in the meantime", and brings nothing back |
| A change arrives from another page while a form is being filled in | The lists behind the form follow. The form and what was typed stay |
| Two people change the same reminder at the same moment | The later change stays, and both pages show it |
| A page lost its connection for a while | When it is back, the page asks for the list again and shows the newest one |
| An item's time passes while the page is open | It turns to "Unknown" by itself, and to what the device reports as soon as it reports |
| The device reports that Done was pressed | The item says "Done" on every open page, at once |
| Done was pressed while the device had no internet | The report arrives when the device is back, with the time it really happened. The item, or the record of that day if it has ended, is corrected |
| The same report arrives twice | It counts once |
| A reminder is added, and its time passes before the device ever gets it | Its line shows a dark red mark and no "Unknown": the device did not have it in time. When the device takes it after all, the device says what became of it |
| An item is ringing or snoozed, and its X is pressed | It is not over, so the X treats it like an item still to come |
| Midnight passes while the page is open | The list starts fresh by itself |
| A phone slept through midnight with the page open | On waking, the page asks at once. It does not show yesterday's list |
| Nobody opens the app for three days, or the server was off | Each of those days is written down the next time the server is asked |
| The first thing that happens in the morning is a change | Yesterday is written down first, as it was, and only then the change is made |
| A reminder is removed after its time today | Today's item still goes into the day's record: the item happened |
| The server's machine keeps world time | "Today" is told on the device's clock, from one setting |
| The browser's language is American English | The time is still chosen and shown in 24 hours, and the date is also said in words |
| A day has more items than the display's widget has rows | The items still to come get the rows, and the corner counts all of them |
| A text is too wide for a line | On the home page it goes on to a second line. On the display a text of ordinary letters always fits; one of unusually wide letters is cut with "…" |
| A text is typed that looks like code for a page | It is shown as the text that was typed, on every page |
| The device loses its connection | It keeps what it shows, and catches up when the connection is back |
| A reminder is added while the device is away | The card says so when it is saved, counts it as waiting, and marks it. When the device is back and takes it, the line and the mark go away by themselves |
| A reminder is removed while the device is away | The card says that the device still has it, and counts it as waiting |
| A reminder is added and removed again while the device is away | Nothing is waiting because of it: the device never had it. It is erased at once |
| The same reminder is changed several times while the device is away | One change is waiting |
| The device connects, and loses the connection before it says what it has | The changes still count as waiting. Nothing is assumed |
| The device is connected and does not take a change | After a second and a half the card says "Sending 1 change to the device", and stays that way |
| The device was reset and has nothing | It says so, takes the list, and says what it has |
| The device claims to have reminders up to a time that has not come yet | It is believed up to now, not beyond |
| Two changes are saved in the same instant, or the server's clock is set back | Every change still gets a later time than the one before it |
| The server learns that the device is gone only after a few seconds (5, for a device that sends heartbeats) | A change made in those seconds is "being sent", then "waiting for the device to reconnect". It is never shown as arrived |
| The database file is damaged | It is set aside under another name, not deleted, and a new one is begun, so that the server starts |
| A new version of the app is uploaded from a laptop | The laptop's own database is never sent. The reminders that are online stay |

## How it is built, in short

- **The server keeps the rules.** It checks every reminder, works out today's items and the
  reminders of the other days on the device's clock, closes a day when it has ended, and
  announces every change. A page cannot go around the rules, because the server has no other
  way to keep a reminder.
- **The rule that turns reminders into today's items reads no clock and no file.** The day,
  the moment and the reminders are handed to it, so every case can be tried, midnight
  included, without waiting for it.
- **Every page has one copy of the reminders,** which all of its parts read: on the home page,
  the card and the picture of the display. The page asks the server once, and its parts can
  never disagree.
- **What became of an item is the last thing reported about it.** Every report is kept as it
  came, and the status is worked out from them at the moment a page asks.
- **What the device has is one stored time.** The line, the count and the marks are all worked
  out from it and from each reminder's "last modified", at the moment a page asks.
- **The form and the questions use the dialog that the display editor already had.** It is
  written once, for every page.

## How it is tested

- **The rules,** on the server, with a clock that the tests set: which reminder comes up on
  which day, the minute an item's time passes, midnight, days in which nobody asked, a
  one-time reminder after its day; and what an item says for every kind of report, in every
  order, late and twice.
- **The database:** what survives a restart, a change that fails in the middle, a damaged
  file, two copies of the server over one database.
- **The words** on the page, apart from any page: the sentence that says when, the question
  texts, which rows the display shows.
- **The whole thing in a real browser,** as a laptop and as a phone: adding each kind of
  repeat, changing, every row of the X's table, what the form refuses, the fold. Then with a
  laptop and a phone open at once, each following the other, and with the server stopped and
  started in the middle.
- **What the device has,** with a home page and the page that plays the device: adding and
  removing while the device page is closed, opening it and watching the line and the marks
  go, a device that cannot say what it has, a laptop and a phone agreeing.
- **A pretend device:** a small program that is not a browser, which talks to the real server
  the way the ESP32 will: it takes the reminders, says what it has, reports, loses the server
  and comes back, while a real browser shows the home page following it.
- **The tests themselves were checked:** for each rule, the code was broken on purpose in one
  place, to see that a test notices. Where none did, a test was added.

## What we considered and did not choose

| Alternative | Why not |
|---|---|
| A page of their own for reminders, with a history of every time one came up | A list of every morning's pills is clutter, not help. The history is the weekly report's job, and the record for it is already kept |
| One list called "All reminders", holding every reminder | It showed today's reminders twice, and its name suggested that "Today" was not the whole of today |
| Leaving a reminder out of the second list on the days it is due | The reminder vanished from the list of rules every morning, so one could not see at a glance what repeats |
| Asking before every removal | People stop reading a question that is always asked. Now it is asked only where something would really be lost |
| Never asking | A reminder that someone relies on would be gone at one slip, with no undo |
| Accepting a one-time reminder for a time that has passed | It would appear as passed the moment it was made, which looks like a fault |
| Showing today's item of a repeating reminder that was set after its time | The same fault: an item for an hour at which the reminder did not exist yet |
| The browser's own box for the time | It shows 12 hours or 24 hours depending on the browser's language, and the rest of the app says 24 |
| Each browser telling "today" by its own clock | A laptop abroad would show a different "today" from the device it manages |
| Deciding "Missed" by the clock, when an item's time has passed | It was how the app worked before the device could report. It can say "Missed" about pills that were taken. Only the device knows, so until it reports the item says "Unknown" |
| "Unknown" also for a reminder that never reached the device in time | That one is not unknown: the device did not have it, so it did not ring. It gets a mark of its own |
| Two shades of one colour for "not on the device yet" and "too late" | At the size of a small mark they could not be told apart. One is grey and the other dark red |
| Keeping reminders in files | Fine at this size, but the record of past days only grows, and we will want to count in it |
| A cloud document database | Its strength is pages and devices talking to it directly. Our server already stands in between, and our data is tables |
| The layout in the database too | It is one nested document that is always read and saved whole. Tables would add work and answer no question |
| Assuming that the device has whatever the server sent | The connection can drop in the middle, and a device has to store a list before it has it. The app would claim more than it knows |
| A counter of changes, not a time on every reminder | Enough for today, but it cannot say which side changed a reminder last, which merging will need |
| Erasing a removed reminder at once | Nothing would be left to tell the device that it is gone, and the device would go on ringing it |
| A mark on every reminder, a tick or a cross | Most reminders are on the device most of the time. A mark only where something is missing is seen; a tick on every line is not |
| Saying "Sending" with every save | With a device that works it would flash for a tenth of a second each time, and teach people to ignore the line |
| Pages asking the server every few seconds | The live connection already exists, and with it a change shows at once and an idle page asks nothing |

## What this does not cover

- **The ringing itself, on the device:** for how long a reminder rings, how long a snooze is
  and how many are allowed, and when the device gives up and reports "missed". The web app
  shows whatever the device reports.
- **Changes made on the device itself,** such as a reminder added there. Both sides can then
  change the list while they are apart, and the two lists have to be merged. The time on
  every reminder and the mark on a removed one are the ground for it.
- **An "Undo"** after a removal. It would also be the way back after "Only today" was pressed
  by mistake; for now a one-time reminder for today stands in.
- **Saying or typing a reminder in plain language.** It will end in the same form, filled in,
  for the admin to confirm.
- **The weekly report,** phone notifications, a calendar, and adding items on the device
  itself.
- **Who may see and change the reminders.** That belongs to connecting a device with its
  owner in the web app, which is a piece of its own.
