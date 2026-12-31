# Design decision: how the device talks to the server

**Status: decided. The server's side is built, tested and online. The ESP32's side is not
written yet.**

The device and the web app meet at the server. The device has to get the layout of its
display and its reminders from there, hear of a change soon after it is made, and say back
what it has and what became of each reminder. This document is about how that conversation
is carried: what we chose, what we looked at and did not choose, and why.

What exactly travels, field by field, is in
[the server's API for the device](../server_api_for_the_device.md). This document is the
reasons.

## What we chose

**The device always starts. It sends ordinary web requests over https, and the first of them
is a heartbeat every 2 seconds.** The server never calls the device, and no connection stays
open between them.

| The device wants to | It does this |
|---|---|
| Say that it is there and what it has, and hear the time and whether anything is new | Sends a **heartbeat**, every 2 seconds |
| Get the reminders, or the layout | Asks for them, when a heartbeat's answer shows that they changed |
| Get a background picture | Asks for it, at the address the layout gives |
| Say what became of a reminder (it rang, Done was pressed, it was snoozed) | Sends a **report**, when it happens |

A heartbeat here is something that is sent because of a clock, and not because something
happened. Its answer is small: the time, a "version" of the layout and one of the reminders,
and how long to wait before the next heartbeat. The device compares the two versions with what
it has and fetches what is new. That is its only way to hear of a change.

```text
every 2 seconds:
    heartbeat      "I am here, and this is what I have"
                   the answer: the time, and what is newest
    if the reminders on the server are not the ones I have: fetch them
    if the layout on the server is not the one I have:      fetch it

when something becomes of a reminder:
    report         "Morning pills, today: done, at 08:02"
```

## Why a heartbeat, and not a connection that stays open

The web pages hear of changes on a connection that the server keeps open and writes news to.
Our first decision was the same for the device, and it was changed.

**The heartbeat is the one way that is known to work on an ESP32.** Sending a request every
few seconds is something every ESP32 library does. Holding a connection open for hours, and
reading lines from it as they arrive, has no ready-made library there, would have to be
written by hand, and nobody had shown that it holds on our board. A course project should not
rest on something we are not sure will work.

What we looked at:

| Way | Why not |
|---|---|
| **The heartbeat alone** | **Chosen** |
| The heartbeat always, and the open connection as a doorbell that only means "send a heartbeat now" | Changes would arrive at once, and nothing depends on the connection. But it is a second path for the device's programmers to build and for us to describe and test |
| The open connection, falling back to asking when it fails | The device has to tell correctly that the connection failed, switch, and switch back. That telling is the part that is hard to get right |
| The open connection alone | Fastest, and a risk we could not test without the board |

**What it costs.** A change reaches the device within 2 seconds, not at once. The web app
knows that it arrived within 4 seconds. A device that was unplugged is shown as offline after
8 seconds.

**The pace is the server's to set.** Every answer to a heartbeat says how long to wait before
the next one, so the device has no number built in, and the pace can be changed without
programming the device again.

**Why 2 seconds, and offline after 8.** Quick enough to show without waiting, and calm enough
for the device. A heartbeat every second would be faster still, but a device that opens a new
https connection for each one needs about a second for it.

The 8 seconds are a number of their own, not a count of intervals, and they were measured.
At first the limit was 5. It was raised together with a change of the device's pace that is
decided and not built yet: the device is to send its next heartbeat 2 seconds after its last
request was answered, where today it is 2 seconds after the last heartbeat was sent. The 2
seconds are then a rest, in which two requests never overlap and the chip has time for its
own work; and a heartbeat comes about every 3 seconds. On 57 minutes of a real device, most
heartbeats took 0.9 seconds and a few took 3 to 5, on a phone's hotspot. With that pace, a
limit of 5 would have shown a working device as offline five times in that hour, 7 once, and
8 never. Ten was
weighed too, and is longer than needed: when a device is unplugged, the web app should say
so soon. A short limit shows an unplugged device sooner, and blinks "offline" whenever one
heartbeat is slow; 8 is the shortest that did not.

**Every request of the device is a sign of life, not only a heartbeat.** The device makes one
request at a time. While it fetches its layout or a picture, or sends a recording, no
heartbeat can come, and it is there all the same. So the device says on each of its requests
that it is the device's (a header, `X-Smart-Screen-Device`), and the server takes any of them
as a sign of life. (The server does this now; the device's program does not send the header
yet.) And while the server is still answering one, which for a recording takes
many seconds, the device is not gone: the 8 seconds are counted from the moment the answer
went out. Without the header only a heartbeat counts, so that a person who tries an address
in a browser does not make the web app say "Device online".

The open connection stays on the server for the web pages, which go on hearing of changes at
once.

## What the heartbeat carries, and why

**The time.** The device takes its time from the heartbeat's answer: the date, the time of
day and the weekday where the device is. In our tests on a phone hotspot the internet's time
service (NTP) got no answer, and the device needs no other source this way.

**What is newest, as "versions".** A number that grows when a layout is saved, and a time
that moves when any reminder changes. The device asks "is this the one I have?", never "is it
newer than mine?", so no clock has to agree with another.

Two more travel the same way, for a device that says it follows them: the version of the
widgets' values, and the version of the list of background pictures. **The heartbeat's answer
carries only such marks, and no data.** It is then short whatever is on the display, about
400 bytes, and arrives in one piece; the device fetches what is new from an address of its
own, when it is free. At first the widgets' values were inside every answer, which was
simpler. That made the answer about 1,800 bytes for a display with six cities, and reading an
answer that arrives in two pieces is what restarted the device every minute or two
([the investigation](../the_device_glitches.md)). A device with the earlier program names no
version, and is answered as before. That is kept only until the device's program asks by
version; then the earlier way is taken out of the server (decided on 31 December).

**What the device has.** The server cannot see inside the device. So with every heartbeat the
device says which layout and which list of reminders it holds, by repeating the versions it
was given. From that the web app can say "2 changes waiting for the device to reconnect", and
stop saying it when the device has them (see [reminders](reminders.md)).

- **Why inside the heartbeat, and not in a request of its own:** one address fewer to build
  and to get wrong, and the server knows what the device has from every heartbeat, not only
  when the device remembers to say.
- **What follows from "a heartbeat is sent because of a clock":** the device does not send an
  extra one after it stored a new list. It says so in its next regular heartbeat, which is
  why the web app knows after two intervals, not one.

## The device gets rules, and the whole list every time

**The server sends every reminder as a rule** ("Morning pills, every day at 08:00"), and not a
ready-made list of what is due today. The device works out each day what is due.

- **Why:** the device then stands on its own. It goes on ringing with no internet, and after
  midnight too, when a ready-made "today" would have run out.
- **Why not both, the rules and today's list:** a first version of the device could have
  shown something sooner. But a device that leans on the ready-made list shows nothing after
  a midnight without the server, and there would be two ways to do one thing.
- **What it costs the device's side:** the rule for "is this reminder due on this day" has to
  be written there too. The document for the device's programmers gives it in full, with
  thirteen cases to check a program against, and those cases are run through the server's own
  rule in our tests.

**The whole list, never only what changed.** The device replaces its list with the new one.
It is small (about 150 bytes a reminder), and a list that is replaced can never drift away
from the server's. With "only what changed", one change applied wrongly would stay wrong for
ever.

## What the device reports, and "Unknown"

A reminder rings on the device, and it is there that Done is pressed. So only the device
knows what became of it, and it tells the server in reports: it rang, it was snoozed, Done
was pressed, nobody answered.

**The server does not guess.** Until the device reports, an item whose time has passed says
"Unknown" in the web app. It says "Missed" only when the device says that nobody answered.
Before reports existed the web app decided "missed" by the clock, which could say it about
pills that were taken.

| Point | Decision, and why |
|---|---|
| Reports can be late | A device with no internet keeps its reports and sends them when it is back. Each says when the thing happened, on the device's clock. A Done from Wednesday that arrives on Thursday corrects Wednesday's record |
| Reports can arrive twice | The device keeps a report until the server's answer names it, and sends it again if no answer came. A report that is the same in everything counts once |
| Several reports about one item | The last thing that happened counts, whatever order they arrive in |
| One report is not understood | It comes back named, with a sentence that says why, and the others are kept. Refusing the whole request would leave a device sending the same queue for ever |
| The team's rules for ringing | How long a snooze is, how many are allowed, and when a ringing reminder counts as missed are the device's to follow. The reports carry whatever is decided |

## The alternative: MQTT

MQTT is a way of passing messages that was made for small devices. It is built around a
program in the middle, the **broker**:

- Nobody talks to anybody directly. Everyone connects to the broker.
- The broker keeps named notice boards, called **topics**.
- Anyone can pin a note to a board (**publish**), and everyone who asked to watch that board
  (**subscribe**) gets the note at once.
- A note can be left pinned (**retained**), so that someone who connects later still finds the
  last one.
- A device can leave a note with the broker in advance, to be pinned if the device vanishes
  (a **last will**).

```text
What we chose                        With MQTT

  web pages                            web pages
      |                                    |
   server  <------>  device             server  <----->  broker  <----->  device
```

A unit test for it is written, against a public broker
(`Unit Tests/new-screen/network/MQTT_test`). It has not been run on the board, and with this
decision it stays as a record of what was looked at.

### Why not MQTT

**1. It needs a second program, kept running next to our server.** A broker has to be
installed, started with the machine, given passwords and encryption, and watched. It is one
more thing that can be down while everything else is up. A public broker, like the one a
quick test uses, has no passwords at all: anyone can read our messages and write their own.

**2. The server would stop being the only door.** Today everything goes through the server.
It checks every reminder, tells the time on the device's clock, writes each finished day down,
and announces changes. With a broker, the device talks to the broker and not to the server,
so the server has to connect to the broker too and listen in. Then there are two ways into
the system, the pages' and the device's, each to be built, secured and tested, and they have
to agree.

**3. The two things MQTT is known for, we have.**

| MQTT's feature | What it is for | How we do it |
|---|---|---|
| A retained note | A device that was away finds what it missed | The device says which list it has, and the server knows exactly what it lacks. The web app shows it: "2 changes waiting for the device to reconnect" |
| A last will | Others learn that a device vanished | The server notices that the heartbeats stopped, after 8 seconds. A broker waits one and a half times the device's "I am alive" interval: about 15 seconds as our test sets it, more than 20 with the library's own setting |

A retained note also holds only the last note of each board. Ours answers a sharper question:
not "what was the last message" but "which reminders differ from what the device has", with
removed ones included.

**4. It travels on a port of its own, and unusual ports are often closed.** Web traffic uses
one port, which every network leaves open. MQTT uses another. We have met this already: in
our tests on a phone hotspot the internet's time service, which also has a port of its own,
got no answer. The final demonstration runs on a phone hotspot.

**5. Every request gets an answer, and an answer can be as long as it needs to be.** When
the device reports that Done was pressed, the server answers, and the device knows that it
arrived. The MQTT library that is usual on the ESP32 (PubSubClient) sends its messages
without a confirmation, and takes messages of up to 256 bytes unless it is told otherwise; a
list of reminders is longer than that.

**6. The conversation can be tried without the device.** Ordinary web requests can be sent by
anything: a browser shows the reminders as the device will get them, and our tests play the
device with a small program (see below).

### Where MQTT would be the better choice

- **Many devices talking to each other,** with no one program that all of it passes through.
  We have one device and one server.
- **Devices on batteries,** which must send as little as possible and sleep in between. Ours
  is plugged in.
- **Networks that are slow or cut out all the time.** MQTT's messages are smaller than web
  requests.

If the project grew into one of these, the decision would be looked at again. What we built
does not stand in the way: "the device says which list it has, and the server knows what it
lacks" works the same whichever way the messages are carried.

## Smaller decisions

| Point | Decision, and why |
|---|---|
| https | The online server answers only over https. For now the device does not check the server's certificate: it connects from the first day, and everything still travels encrypted, though the device would also believe a fake server. A wrong certificate file is a common reason for a device that does not connect. Whether the check is expected is a question we put to the course staff |
| Background pictures | The device fetches them from the server, at the address the layout gives, and keeps them. A background that is added in the web app then reaches the device with no new firmware. A picture never changes under the same address, so the device never fetches one twice |
| Addresses for the device | The device has its own few addresses, apart from the pages'. What a page needs and what a small device needs are different, and each can change without the other |
| A request with a mistake | It is answered with a sentence that says what is wrong, written for whoever programs the device |
| A forgotten header | The device's JSON is read whether or not the request says that it is JSON. A small program easily forgets that line, and the answer it used to get pointed at something else |
| A two-way open connection (WebSocket) | It lets the device send news as well as hear it. The device has little to say, and says it in a request. One more thing to get right on the ESP32, for no gain here |
| A cloud database that the device and the pages both talk to | Our server already stands in the middle, and has to: it is the one that checks, keeps the rules of the editor, and knows the time |

## Edge cases, and what happens in each

| Case | What happens |
|---|---|
| The device connects after changes were made | Its first heartbeat shows that the reminders differ from what it has. It fetches them all, and its next heartbeat says so. The web app stops showing them as waiting |
| The connection is lost | The device keeps what it has and goes on showing and ringing. The web app shows "Device offline" after 8 seconds. When the connection is back, the next heartbeat tells the device whether anything changed, and it sends the reports it kept |
| The server is restarted | The same, from the device's side. What the device had said it has, and what it reported, are kept in the database |
| One heartbeat is lost on the way | Nothing: the next one comes some 3 seconds later, and the device is shown as offline only after 8 seconds of silence |
| A change is made, and the device does not take it | The web app says "Sending 1 change to the device", and never claims that it arrived |
| A reminder is added, and its time passes before the device ever gets it | The web app marks it in dark red: the device did not get it in time. It is not "Unknown", since it is known that the device never rang it |
| A report arrives a day late | The record of that day is corrected |
| The same report arrives twice | It counts once |
| Midnight, with no connection | The device works out the new day from the reminders it has. Nothing has to be fetched |
| The network closes unusual ports | Nothing changes: everything travels as ordinary web traffic |
| The phone's hotspot blocks the server's name (it answers `0.0.0.0` for it) | No request can leave the device, and it reports that no connection could be opened. The device keeps what it has and goes on. The cure is on the network's side: another hotspot, or the filter switched off |

## How we know a device can use it

We do not have the device's program, and cannot run anything on the board from the server's
side. What was done:

- **A pretend device in the tests.** A small program, not a browser, that talks to the real
  server over the network the plain way an ESP32 does: one request, one answer, no cookies,
  nothing done behind its back. It follows the document for the device's programmers step by
  step: start with nothing, hear of a change, fetch, say what it has, report, lose the server,
  come back.
- **The document cannot drift from the server.** Every example in it is compared with what the
  server really answers, by a test; so are its tables of fields and widgets, and its numbers.
- **Answers that a small device handles easily:** small (a heartbeat's answer is under 300
  bytes), with their length given at the start, in plain JSON.
- **A page of the web app plays the device** for showing the app without a board. Of a
  reminder whose time has passed it reports "missed", since it has no Done to press. It
  reports at the real device's address, and the server cannot tell it from a real device.

**On the real board:** the first heartbeat was sent from the board over a phone hotspot and
answered by the online server, and the web app said "Device online". After it, the board ran
the heartbeat loop.

Then the whole path of a reminder ran on the board, in both directions. A reminder was added
in the web app for a few minutes ahead. The board, drawing with its screen lying on its side,
listed it. At the reminder's time the board rang, with sound. "Done" was touched on the
board, and the web app showed "Done". That one run covers the time taken from the server, the
reminders, and the reports.

After that the device's program was completed, step by step, on the board: the layout
with its background pictures and its screens, snoozing, a reminder that nobody answers, the
battery clock that keeps the time with no internet, and the room sensor. The program is
`ESP32/smart_screen/`, and [`device_program.md`](../device_program.md) says how it works and
what its known limits are.

That first try also found something no test on a laptop could: the request failed until the
hotspot was changed, because the first phone's network answered `0.0.0.0` for the server's
name. A phone or its mobile company can filter names this way. The server and the program
were both right. So the device prints where the network says the server is before its first
request, and the network to be used at a presentation is tried beforehand.

## What this does not cover

- **The ESP32's own program.**
- **What the widgets show:** the weather and the exchange rate. They come with the answer to
  every heartbeat, and have a document of their own: [`widget_values.md`](widget_values.md).
- **Who a device belongs to,** and how it proves it. Today there is one device, and nobody is
  asked who they are.
- **Changes made on the device itself,** such as a reminder added there. Then both sides can
  change the list while they are apart, and the two lists have to be merged.
- **The page that plays the device still hears of changes on the open connection,** as the
  other pages do. Moving it to the heartbeat, so that it behaves in every way as the ESP32
  will, is planned.
